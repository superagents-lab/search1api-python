import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest

from search1api import (
    AsyncSearch1API,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    PaymentRequiredError,
    Search1API,
    Search1APIConfigurationError,
    Search1APIError,
    UnknownEndpointError,
    UnprocessableEntityError,
    __version__,
)
from search1api._platforms import PLATFORM_ENDPOINTS, method_name
from search1api.types import ExtractResponseFormat


def json_response(status_code, body, request):
    return httpx.Response(status_code, json=body, request=request)


def test_requires_api_key(monkeypatch):
    monkeypatch.delenv("SEARCH1API_KEY", raising=False)
    monkeypatch.delenv("SEARCH1API_API_KEY", raising=False)
    with pytest.raises(Search1APIConfigurationError):
        Search1API()


@pytest.mark.parametrize(
    "env, expected",
    [
        ({"SEARCH1API_KEY": "new-name"}, "new-name"),
        ({"SEARCH1API_API_KEY": "old-name"}, "old-name"),
        ({"SEARCH1API_KEY": "new-name", "SEARCH1API_API_KEY": "old-name"}, "new-name"),
    ],
)
def test_reads_api_key_from_environment(monkeypatch, env, expected):
    monkeypatch.delenv("SEARCH1API_KEY", raising=False)
    monkeypatch.delenv("SEARCH1API_API_KEY", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    seen = []

    def handler(request):
        seen.append(request.headers["Authorization"])
        return json_response(200, {"results": []}, request)

    client = Search1API(client=httpx.Client(transport=httpx.MockTransport(handler)))
    client.search("q")
    assert seen == [f"Bearer {expected}"]


@pytest.mark.parametrize("method", ["search", "news"])
@pytest.mark.parametrize("asynchronous", [False, True])
def test_preserves_nested_metadata(method, asynchronous):
    body = {
        "searchParameters": {"query": "q"},
        "results": [
            {
                "title": "Thread",
                "link": "https://example.com/thread",
                "snippet": "Discussion",
                "published_date": "2026-10-12",
                "metadata": {"num_comments": 0},
            }
        ],
    }
    transport = httpx.MockTransport(lambda request: json_response(200, body, request))

    async def run():
        async with httpx.AsyncClient(transport=transport) as http_client:
            async with AsyncSearch1API("test-key", client=http_client) as client:
                return await getattr(client, method)("q")

    if asynchronous:
        response = asyncio.run(run())
    else:
        with httpx.Client(transport=transport) as http_client:
            with Search1API("test-key", client=http_client) as client:
                response = getattr(client, method)("q")
    assert response == body
    assert response["results"][0]["metadata"]["num_comments"] == 0
    assert "num_comments" not in response["results"][0]


def test_rejects_invalid_retry_and_timeout_settings():
    with pytest.raises(Search1APIConfigurationError, match="max_retries"):
        Search1API("test-key", max_retries=-1)
    with pytest.raises(Search1APIConfigurationError, match="timeout"):
        Search1API("test-key", timeout=0)
    with pytest.raises(Search1APIConfigurationError, match="retry_delay"):
        Search1API("test-key", retry_delay=-1)


def test_search_maps_parameters_and_authentication():
    seen = []

    def handler(request):
        seen.append(request)
        return json_response(
            200,
            {
                "searchParameters": {
                    "query": "agent sdk",
                    "max_results": 3,
                    "crawl_results": 0,
                    "image": False,
                    "include_sites": [],
                    "exclude_sites": [],
                },
                "results": [],
            },
            request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.search(
        "agent sdk",
        search_service="google",
        max_results=3,
        include_sites=["search1api.com"],
    )

    assert len(seen) == 1
    assert seen[0].headers["authorization"] == "Bearer test-key"
    assert json.loads(seen[0].content) == {
        "query": "agent sdk",
        "search_service": "google",
        "max_results": 3,
        "include_sites": ["search1api.com"],
    }
    http_client.close()


def test_screenshot_returns_bytes_and_response_metadata():
    seen = []
    image = b"\x89PNG"

    def handler(request):
        seen.append(request)
        return httpx.Response(
            200,
            content=image,
            headers={
                "Content-Type": "image/png",
                "X-Request-Id": "req_screenshot_1",
            },
            request=request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    result = client.screenshot(
        "https://example.com",
        full_page=True,
        viewport={"width": 1280, "height": 720, "device_scale_factor": 2},
        wait_until="networkidle",
    )

    assert result == {
        "data": image,
        "content_type": "image/png",
        "request_id": "req_screenshot_1",
    }
    assert seen[0].headers["accept"] == "image/png"
    assert json.loads(seen[0].content) == {
        "url": "https://example.com",
        "full_page": True,
        "viewport": {
            "width": 1280,
            "height": 720,
            "device_scale_factor": 2,
        },
        "wait_until": "networkidle",
    }
    http_client.close()


def test_screenshot_sends_x_post_card_options():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(
            200,
            content=b"\x89PNG",
            headers={"Content-Type": "image/png"},
            request=request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.screenshot(
        "https://x.com/jack/status/20",
        color_scheme="dark",
        tweet={"background": "ocean", "show_metrics": False, "scale": 1},
    )

    assert json.loads(seen[0].content) == {
        "url": "https://x.com/jack/status/20",
        "color_scheme": "dark",
        "tweet": {"background": "ocean", "show_metrics": False, "scale": 1},
    }
    http_client.close()


def test_query_and_list_datasets():
    seen = []
    answer = {"dataset": "gta6", "query": "wanted level", "found": True, "results": []}

    def handler(request):
        seen.append(request)
        body = answer if request.method == "POST" else {"datasets": []}
        return httpx.Response(200, json=body, request=request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    assert client.query_dataset("gta6", "wanted level", max_results=3) == answer
    assert client.list_datasets() == {"datasets": []}

    assert seen[0].method == "POST"
    assert str(seen[0].url) == "https://api.search1api.com/dataset"
    assert json.loads(seen[0].content) == {
        "dataset": "gta6",
        "query": "wanted level",
        "max_results": 3,
    }
    assert seen[1].method == "GET"
    assert str(seen[1].url) == "https://api.search1api.com/dataset"
    http_client.close()


def test_authentication_errors_are_not_retried():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return json_response(401, {"message": "Invalid API key"}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("bad-key", client=http_client, max_retries=2)

    with pytest.raises(AuthenticationError) as exc_info:
        client.usage()

    assert exc_info.value.status_code == 401
    assert calls == 1
    http_client.close()


def test_rate_limits_are_retried():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return json_response(429, {"message": "slow down"}, request)
        return json_response(
            200,
            {
                "usage": 99,
                "user_id": "user_1",
                "credential_type": "api_key",
                "client_id": None,
            },
            request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client, max_retries=1, retry_delay=0)

    assert client.usage()["usage"] == 99
    assert calls == 2
    http_client.close()


EXTRACT_FORMAT: ExtractResponseFormat = {
    "type": "json_schema",
    "json_schema": {"type": "object", "properties": {"title": {"type": "string"}}},
}


def test_extract_sends_prompt_and_response_format():
    seen = []

    def handler(request):
        seen.append(request)
        return json_response(
            200,
            {
                "success": True,
                "extractParameters": {"url": "https://example.com"},
                "results": {"title": "Example Domain"},
            },
            request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    result = client.extract(
        "https://example.com",
        prompt="Extract the page title.",
        response_format=EXTRACT_FORMAT,
    )

    assert result["results"] == {"title": "Example Domain"}
    assert seen[0].url.path == "/extract"
    assert json.loads(seen[0].content) == {
        "url": "https://example.com",
        "prompt": "Extract the page title.",
        "response_format": EXTRACT_FORMAT,
    }
    http_client.close()


def test_extract_validation_error_raises_unprocessable_entity():
    def handler(request):
        return json_response(
            422,
            {
                "ok": False,
                "error": "Unprocessable Entity",
                "message": "prompt is required and cannot be empty",
                "errors": [{"field": "prompt", "code": "too_small"}],
            },
            request,
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    with pytest.raises(UnprocessableEntityError):
        client.extract(
            "https://example.com", prompt=" ", response_format=EXTRACT_FORMAT
        )
    http_client.close()


def test_async_extract_sends_prompt_and_response_format():
    async def run():
        seen = []

        async def handler(request):
            seen.append(request)
            return json_response(
                200,
                {
                    "success": True,
                    "extractParameters": {"url": "https://example.com"},
                    "results": {"title": "Example Domain"},
                },
                request,
            )

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        client = AsyncSearch1API("test-key", client=http_client)
        try:
            await client.extract(
                "https://example.com",
                prompt="Extract the page title.",
                response_format=EXTRACT_FORMAT,
            )
        finally:
            await http_client.aclose()
        return seen

    seen = asyncio.run(run())
    assert json.loads(seen[0].content)["response_format"] == EXTRACT_FORMAT


def test_deepcrawl_starts_and_polls():
    responses = [
        (202, {"taskId": "task_1", "status": "queued"}),
        (200, {"taskId": "task_1", "status": "processing"}),
        (
            200,
            {
                "taskId": "task_1",
                "status": "completed",
                "success": True,
                "zipUrl": "https://example.com/result.zip",
            },
        ),
    ]

    def handler(request):
        status, body = responses.pop(0)
        return json_response(status, body, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    result = client.deepcrawl(
        "https://example.com", type="all", poll_interval=0, timeout=1
    )

    assert result["success"] is True
    assert responses == []
    http_client.close()


def test_deepcrawl_task_creation_is_not_retried():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return json_response(502, {"message": "temporary failure"}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client, max_retries=2, retry_delay=0)

    with pytest.raises(InternalServerError, match="temporary failure"):
        client.start_deepcrawl("https://example.com")

    assert calls == 1
    http_client.close()


DEEPCRAWL_JSON_RESULT = {
    "taskId": "task_2",
    "status": "completed",
    "success": True,
    "format": "json",
    "stats": {"discovered": 12, "matched": 4, "skipped": 1, "crawled": 2, "failed": 1},
    "failed": [{"url": "https://example.com/docs/broken", "error": "HTTP 404"}],
    "resultUrl": "https://example.com/result.json",
    "pages": [
        {"url": "https://example.com/docs", "title": "Docs", "content": "# Docs"},
        {"url": "https://example.com/docs/api", "title": None, "content": "API"},
    ],
}


def test_deepcrawl_sends_scope_and_json_format():
    seen = []
    responses = [
        (202, {"taskId": "task_2", "status": "queued"}),
        (200, DEEPCRAWL_JSON_RESULT),
    ]

    def handler(request):
        seen.append(request)
        status, body = responses.pop(0)
        return json_response(status, body, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    result = client.deepcrawl(
        "https://example.com",
        max_pages=3,
        include_paths=["/docs"],
        exclude_paths=["/docs/internal/*"],
        format="json",
        poll_interval=0,
        timeout=1,
    )

    assert result == DEEPCRAWL_JSON_RESULT
    assert [page["url"] for page in result["pages"]] == [
        "https://example.com/docs",
        "https://example.com/docs/api",
    ]
    assert result["stats"]["skipped"] == 1
    assert str(seen[0].url) == "https://api.search1api.com/deepcrawl"
    assert json.loads(seen[0].content) == {
        "url": "https://example.com",
        "max_pages": 3,
        "include_paths": ["/docs"],
        "exclude_paths": ["/docs/internal/*"],
        "format": "json",
    }
    assert str(seen[1].url) == "https://api.search1api.com/deepcrawl/status/task_2"
    http_client.close()


def test_start_deepcrawl_sends_only_set_fields():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return json_response(202, {"taskId": "task_3", "status": "queued"}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.start_deepcrawl("https://example.com")
    client.start_deepcrawl("https://example.com", type="sitemap", max_pages=1)

    assert seen == [
        {"url": "https://example.com"},
        {"url": "https://example.com", "type": "sitemap", "max_pages": 1},
    ]
    http_client.close()


def test_async_deepcrawl_sends_scope_and_json_format():
    async def run():
        seen = []
        responses = [
            (202, {"taskId": "task_2", "status": "queued"}),
            (200, {"taskId": "task_2", "status": "processing"}),
            (200, DEEPCRAWL_JSON_RESULT),
        ]

        async def handler(request):
            seen.append(request)
            status, body = responses.pop(0)
            return json_response(status, body, request)

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        client = AsyncSearch1API("test-key", client=http_client)
        try:
            result = await client.deepcrawl(
                "https://example.com",
                type="all",
                max_pages=3,
                include_paths=["/docs"],
                exclude_paths=["/docs/internal/*"],
                format="json",
                poll_interval=0,
                timeout=1,
            )
        finally:
            await http_client.aclose()

        assert result["pages"][1]["title"] is None
        assert result["failed"] == DEEPCRAWL_JSON_RESULT["failed"]
        assert result["resultUrl"] == "https://example.com/result.json"
        assert json.loads(seen[0].content) == {
            "url": "https://example.com",
            "type": "all",
            "max_pages": 3,
            "include_paths": ["/docs"],
            "exclude_paths": ["/docs/internal/*"],
            "format": "json",
        }
        assert responses == []

    asyncio.run(run())


def test_search_sends_page_and_new_engines():
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return json_response(200, {"results": []}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.search("kubernetes", search_service="bingcn", page=2)
    client.search("Alan Turing", search_service="grokipedia")

    assert bodies == [
        {"query": "kubernetes", "search_service": "bingcn", "page": 2},
        {"query": "Alan Turing", "search_service": "grokipedia"},
    ]
    http_client.close()


def test_ask_sends_only_the_query_with_a_longer_timeout():
    seen = []
    body = {
        "query": "recent papers on speculative decoding",
        "intent": {
            "search_query": "speculative decoding",
            "sources": ["arxiv"],
            "time_range": None,
        },
        "results": [
            {
                "title": "Speculative decoding survey",
                "link": "https://arxiv.org/abs/1",
                "snippet": "Survey",
                "source": "arxiv",
                "relevance": 0.88,
            }
        ],
        "errors": [],
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    assert client.ask(body["query"]) == body
    request = seen[0]
    assert request.method == "POST"
    assert str(request.url) == "https://api.search1api.com/ask"
    assert json.loads(request.content) == {"query": body["query"]}
    assert request.extensions["timeout"]["read"] == 45.0
    http_client.close()


def test_maps_sends_location_and_paging():
    seen = []
    body = {
        "searchParameters": {
            "query": "coffee shops",
            "country": "us",
            "language": "en",
            "location": {"latitude": 40.7455, "longitude": -74.0083, "zoom": 15},
            "page": 2,
            "max_results": 5,
        },
        "results": [
            {
                "position": 21,
                "name": "Example Coffee",
                "place_id": "ChIJ123",
                "maps_url": "https://www.google.com/maps/search/?api=1&query=Example",
                "rating": 4.6,
            }
        ],
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    response = client.maps(
        "coffee shops",
        location={"latitude": 40.7455, "longitude": -74.0083, "zoom": 15},
        page=2,
        max_results=5,
    )

    assert response == body
    assert str(seen[0].url) == "https://api.search1api.com/maps"
    assert json.loads(seen[0].content) == {
        "query": "coffee shops",
        "location": {"latitude": 40.7455, "longitude": -74.0083, "zoom": 15},
        "page": 2,
        "max_results": 5,
    }
    http_client.close()


def test_async_maps():
    async def run():
        async def handler(request):
            assert json.loads(request.content) == {"query": "ramen", "country": "jp"}
            return json_response(
                200,
                {
                    "searchParameters": {
                        "query": "ramen",
                        "country": "jp",
                        "language": "en",
                        "page": 1,
                        "max_results": 20,
                    },
                    "results": [],
                },
                request,
            )

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        client = AsyncSearch1API("test-key", client=http_client)
        try:
            assert (await client.maps("ramen", country="jp"))["results"] == []
        finally:
            await http_client.aclose()

    asyncio.run(run())


def test_feedback_is_sent_once_without_retries():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        return json_response(503, {"ok": False, "message": "unavailable"}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client, max_retries=2, retry_delay=0)

    with pytest.raises(InternalServerError, match="unavailable"):
        client.feedback(
            "Need publication dates",
            category="feature_request",
            request_id="req_1",
            agent={"name": "codex"},
        )

    assert calls == [
        {
            "message": "Need publication dates",
            "category": "feature_request",
            "request_id": "req_1",
            "agent": {"name": "codex"},
        }
    ]
    http_client.close()


def test_async_ask_and_feedback():
    async def run():
        paths = []

        async def handler(request):
            paths.append(request.url.path)
            if request.url.path == "/feedback":
                return json_response(201, {"id": "fb_1", "status": "new"}, request)
            return json_response(
                200,
                {
                    "query": "q",
                    "intent": {"search_query": "q", "sources": [], "time_range": None},
                    "results": [],
                    "errors": [],
                },
                request,
            )

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        client = AsyncSearch1API("test-key", client=http_client)
        try:
            assert (await client.ask("q"))["results"] == []
            assert await client.feedback("docs typo") == {"id": "fb_1", "status": "new"}
        finally:
            await http_client.aclose()
        assert paths == ["/ask", "/feedback"]

    asyncio.run(run())


def test_async_client_uses_the_same_api_shape():
    async def run():
        async def handler(request):
            return json_response(
                200,
                {
                    "usage": 42,
                    "user_id": "user_1",
                    "credential_type": "api_key",
                    "client_id": None,
                },
                request,
            )

        http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        client = AsyncSearch1API("test-key", client=http_client)
        try:
            response = await client.usage()
            assert response["usage"] == 42
        finally:
            await http_client.aclose()

    asyncio.run(run())


def test_sdk_covers_every_public_openapi_operation():
    contract_path = (
        Path(__file__).resolve().parents[1] / "openapi" / "search1api.openapi.json"
    )
    contract = json.loads(contract_path.read_text())
    # /social and /ecommerce are one operation per platform endpoint; the SDK
    # builds them from PLATFORM_ENDPOINTS, which must list exactly those paths.
    platform_paths = {
        path
        for path in contract["paths"]
        if path.startswith(("/social/", "/ecommerce/"))
    }
    assert platform_paths == {
        f"/{category}/{platform}/{endpoint}"
        for category, platforms in PLATFORM_ENDPOINTS.items()
        for platform, endpoints in platforms.items()
        for endpoint in endpoints
    }
    for path in platform_paths:
        assert list(contract["paths"][path]) == ["get"]

    operation_ids = sorted(
        operation["operationId"]
        for path, operations in contract["paths"].items()
        if path not in platform_paths
        for operation in operations.values()
    )

    operation_methods = {
        "ask": "ask",
        "crawl": "crawl",
        "deepcrawl": "start_deepcrawl",
        "deepcrawlStatus": "get_deepcrawl_status",
        "extract": "extract",
        "feedback": "feedback",
        "health": "health",
        "listDatasets": "list_datasets",
        "maps": "maps",
        "news": "news",
        "queryDataset": "query_dataset",
        "search": "search",
        "screenshot": "screenshot",
        "sitemap": "sitemap",
        "trending": "trending",
        "usage": "usage",
    }

    assert operation_ids == sorted(operation_methods)
    for method in operation_methods.values():
        assert callable(getattr(Search1API, method))
        assert callable(getattr(AsyncSearch1API, method))


def test_version_matches_pyproject():
    pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
    match = re.search(r'^version = "([^"]+)"$', pyproject, re.M)
    assert match is not None
    assert __version__ == match.group(1)


def test_client_header_reports_package_version():
    seen = []

    def handler(request):
        seen.append(request)
        return json_response(200, {"links": []}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.sitemap("https://example.com")

    assert seen[0].headers["X-Search1API-Client"] == f"python/{__version__}"


@pytest.mark.parametrize("asynchronous", [False, True])
def test_crawl_sends_highlights(asynchronous):
    seen = []
    body = {
        "crawlParameters": {"url": "https://example.com/a"},
        "results": {
            "title": "A",
            "link": "https://example.com/a",
            "highlights": ["The answer is 42."],
        },
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    highlights = {"query": "what is the answer", "include_content": True}
    if asynchronous:

        async def run():
            http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            client = AsyncSearch1API("test-key", client=http_client)
            result = await client.crawl("https://example.com/a", highlights=highlights)
            await http_client.aclose()
            return result

        result = asyncio.run(run())
    else:
        http_client = httpx.Client(transport=httpx.MockTransport(handler))
        client = Search1API("test-key", client=http_client)
        result = client.crawl("https://example.com/a", highlights=highlights)
        http_client.close()

    assert result["results"]["highlights"] == ["The answer is 42."]
    assert json.loads(seen[0].content) == {
        "url": "https://example.com/a",
        "highlights": {"query": "what is the answer", "include_content": True},
    }


@pytest.mark.parametrize("asynchronous", [False, True])
def test_crawl_sends_summary(asynchronous):
    seen = []
    body = {
        "crawlParameters": {"url": "https://example.com/a"},
        "results": {
            "title": "A",
            "link": "https://example.com/a",
            "summary": "Short.",
        },
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    summary = {"prompt": "key points", "include_content": True}
    if asynchronous:

        async def run():
            http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            client = AsyncSearch1API("test-key", client=http_client)
            result = await client.crawl("https://example.com/a", summary=summary)
            await http_client.aclose()
            return result

        result = asyncio.run(run())
    else:
        http_client = httpx.Client(transport=httpx.MockTransport(handler))
        client = Search1API("test-key", client=http_client)
        result = client.crawl("https://example.com/a", summary=summary)
        http_client.close()

    assert result["results"]["summary"] == "Short."
    assert json.loads(seen[0].content) == {
        "url": "https://example.com/a",
        "summary": {"prompt": "key points", "include_content": True},
    }


@pytest.mark.parametrize("asynchronous", [False, True])
def test_trending_x_sends_country_and_woeid(asynchronous):
    seen = []
    body = {
        "trendingParameters": {},
        "results": [{"title": "Punch", "url": "https://x.com/search?q=Punch"}],
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    if asynchronous:

        async def run():
            http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            client = AsyncSearch1API("test-key", client=http_client)
            await client.trending("x", country="US", max_results=5)
            await client.trending("x", woeid=2459115)
            await http_client.aclose()

        asyncio.run(run())
    else:
        http_client = httpx.Client(transport=httpx.MockTransport(handler))
        client = Search1API("test-key", client=http_client)
        client.trending("x", country="US", max_results=5)
        client.trending("x", woeid=2459115)
        http_client.close()

    assert json.loads(seen[0].content) == {
        "search_service": "x",
        "max_results": 5,
        "country": "US",
    }
    assert json.loads(seen[1].content) == {"search_service": "x", "woeid": 2459115}


PLATFORM_CALLS = [
    (
        "social",
        "x",
        "user/posts",
        {"handle": "nasa", "cursor": "abc", "url": None},
        "handle=nasa&cursor=abc",
    ),
    (
        "social",
        "youtube",
        "video/transcript",
        {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "language": None},
        "url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ",
    ),
    (
        "ecommerce",
        "amazon",
        "search",
        {"query": "wireless earbuds", "page": 2},
        "query=wireless+earbuds&page=2",
    ),
    ("ecommerce", "amazon", "product", {"id": "B0BSHF7WHW", "country": "us"}, None),
    ("ecommerce", "google_shopping", "search", {"query": "desk lamp"}, None),
]


@pytest.mark.parametrize("style", ["generic", "namespace"])
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("category,platform,endpoint,params,query", PLATFORM_CALLS)
def test_social_and_ecommerce_send_get_with_query_params(
    category, platform, endpoint, params, query, asynchronous, style
):
    seen = []
    body = {
        "success": True,
        "platform": platform,
        "endpoint": endpoint,
        "data": {"items": [{"id": "1"}]},
        "pagination": {"next_cursor": "next", "has_more": True},
        "credits_used": 1,
        "request_id": "req_1",
    }

    def handler(request):
        seen.append(request)
        return json_response(200, body, request)

    def call(client):
        group = getattr(client, category)
        if style == "generic":
            return group(platform, endpoint, **params)
        return getattr(getattr(group, platform), method_name(endpoint))(**params)

    if asynchronous:

        async def run():
            http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            client = AsyncSearch1API("test-key", client=http_client)
            result = await call(client)
            await http_client.aclose()
            return result

        result = asyncio.run(run())
    else:
        http_client = httpx.Client(transport=httpx.MockTransport(handler))
        client = Search1API("test-key", client=http_client)
        result = call(client)
        http_client.close()

    assert result == body
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == f"/{category}/{platform}/{endpoint}"
    assert seen[0].headers["authorization"] == "Bearer test-key"
    assert seen[0].content == b""
    assert dict(seen[0].url.params) == {
        key: str(value) for key, value in params.items() if value is not None
    }
    if query is not None:
        assert seen[0].url.query.decode() == query


def test_generic_call_accepts_the_method_form_of_an_endpoint():
    seen = []

    def handler(request):
        seen.append(request)
        return json_response(200, {"success": True}, request)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Search1API("test-key", client=http_client)

    client.social("x", "user_posts", handle="nasa")
    client.ecommerce("walmart", "product/reviews", id="5689919121")

    assert [request.url.path for request in seen] == [
        "/social/x/user/posts",
        "/ecommerce/walmart/product/reviews",
    ]
    http_client.close()


@pytest.mark.parametrize("client_class", [Search1API, AsyncSearch1API])
def test_namespaces_expose_exactly_the_catalog(client_class):
    transport = httpx.MockTransport(lambda request: httpx.Response(500))
    if client_class is Search1API:
        client = client_class("test-key", client=httpx.Client(transport=transport))
    else:
        client = client_class("test-key", client=httpx.AsyncClient(transport=transport))
    for category, platforms in PLATFORM_ENDPOINTS.items():
        group = getattr(client, category)
        assert group.platforms == list(platforms)
        assert {name for name in vars(group) if not name.startswith("_")} == set(
            platforms
        )
        for platform, endpoints in platforms.items():
            namespace = getattr(group, platform)
            assert namespace.endpoints == list(endpoints)
            methods = {name for name in vars(namespace) if not name.startswith("_")}
            assert methods == {method_name(endpoint) for endpoint in endpoints}
            assert len(methods) == len(endpoints)
            for name in methods:
                assert callable(getattr(namespace, name))
                assert name in dir(namespace)


@pytest.mark.parametrize("client_class", [Search1API, AsyncSearch1API])
def test_unknown_platform_or_endpoint_fails_before_any_request(client_class):
    def handler(request):
        raise AssertionError("no request expected")

    transport = httpx.MockTransport(handler)
    if client_class is Search1API:
        client = client_class("test-key", client=httpx.Client(transport=transport))
    else:
        client = client_class("test-key", client=httpx.AsyncClient(transport=transport))

    with pytest.raises(UnknownEndpointError) as endpoint_error:
        client.social("x", "followers", handle="nasa")
    message = str(endpoint_error.value)
    assert "'followers'" in message
    assert message.endswith(
        "Valid endpoints: search, profile, user/posts, post, post/replies, post/thread, trends."
    )
    assert isinstance(endpoint_error.value, ValueError)
    assert isinstance(endpoint_error.value, Search1APIError)

    with pytest.raises(UnknownEndpointError, match="Valid platforms: amazon, "):
        client.ecommerce("amazno", "product", id="B0BSHF7WHW")
    with pytest.raises(UnknownEndpointError, match="Unknown social platform 'amazon'"):
        client.social("amazon", "product")

    with pytest.raises(AttributeError, match="Valid endpoints: profile, video"):
        client.social.tiktok.followers
    with pytest.raises(AttributeError, match="Valid platforms: x, instagram"):
        client.social.myspace
    assert not hasattr(client.ecommerce.amazon, "reviews")


@pytest.mark.parametrize(
    "status,error_type,error_class",
    [
        (400, "invalid_params", BadRequestError),
        (404, "not_found", NotFoundError),
        (404, "unknown_endpoint", NotFoundError),
        (502, "upstream_unavailable", InternalServerError),
    ],
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_platform_errors_expose_type_and_message(
    status, error_type, error_class, asynchronous
):
    body = {
        "success": False,
        "error": {"type": error_type, "message": "Send handle or url."},
        "credits_used": 0,
    }

    def handler(request):
        return httpx.Response(
            status, json=body, headers={"X-Request-Id": "req_2"}, request=request
        )

    transport = httpx.MockTransport(handler)
    with pytest.raises(error_class) as error:
        if asynchronous:

            async def run():
                async with httpx.AsyncClient(transport=transport) as http_client:
                    client = AsyncSearch1API(
                        "test-key", client=http_client, max_retries=0
                    )
                    await client.social.x.profile()

            asyncio.run(run())
        else:
            with httpx.Client(transport=transport) as http_client:
                client = Search1API("test-key", client=http_client, max_retries=0)
                client.social.x.profile()

    assert error.value.type == error_type
    assert str(error.value) == "Send handle or url."
    assert error.value.status_code == status
    assert error.value.body == body
    assert error.value.request_id == "req_2"


@pytest.mark.parametrize(
    "status,label,error_class",
    [
        (401, "Unauthorized", AuthenticationError),
        (402, "Payment Required", PaymentRequiredError),
    ],
)
def test_gateway_errors_on_platform_endpoints_keep_their_message(
    status, label, error_class
):
    body = {"error": label, "message": "Check your API key and credits.", "ok": False}
    transport = httpx.MockTransport(
        lambda request: json_response(status, body, request)
    )
    with httpx.Client(transport=transport) as http_client:
        client = Search1API("test-key", client=http_client)
        with pytest.raises(error_class) as error:
            client.ecommerce.amazon.product(id="B0BSHF7WHW")

    assert str(error.value) == "Check your API key and credits."
    assert error.value.type is None
    assert error.value.status_code == status


def test_platform_rate_limits_are_retried():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                429,
                json={
                    "error": "Too Many Requests",
                    "message": "Slow down",
                    "ok": False,
                },
                headers={"Retry-After": "0"},
                request=request,
            )
        return json_response(200, {"success": True, "credits_used": 1}, request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = Search1API("test-key", client=http_client, retry_delay=0)
        result = client.social.reddit.search(query="python")

    assert result["credits_used"] == 1
    assert calls == 2
