# Search1API Python SDK

Official synchronous and asynchronous Python clients for Search1API.

API documentation: [search1api.com/docs](https://s1.dev/docs)

## Install

```bash
pip install search1api
```

## Search

```python
from search1api import Search1API

client = Search1API()  # reads SEARCH1API_API_KEY
response = client.search(
    "latest AI agent frameworks",
    max_results=10,
    crawl_results=3,
)

for result in response["results"]:
    print(result["title"], result["link"])
```

`search_service` selects one engine (`google` by default), for example `bing`,
`bingcn`, `yandex`, `reddit`, `github`, `arxiv`, `wikipedia`, or `grokipedia`.
`page` requests a later results page on engines with native pagination
(`bing`, `bingcn`, `baidu`, `grokipedia`). Results carry `published_date` when the source
exposes one. Engine-specific fields are in each result's optional `metadata`:
GitHub uses `metadata.kind`, `metadata.stars`, `metadata.language`, and
`metadata.num_comments`; Hacker News news results use `metadata.story_url`,
`metadata.points`, and `metadata.num_comments`. The former top-level paths
are removed in 0.4.0; `published_date` stays at the top level.

Use the client as a context manager when it owns the HTTP connection pool:

```python
with Search1API("your-api-key") as client:
    print(client.usage())
```

## Async

```python
from search1api import AsyncSearch1API

async with AsyncSearch1API() as client:
    response = await client.search("latest AI agent frameworks")
```

## Ask

`ask` sends a natural-language request and lets Search1API choose the engines
and time window. It returns at most 10 results ranked by relevance, and
`intent` reports what was searched:

```python
answer = client.ask("What are developers saying about Bun 1.3 this month?")

print(answer["intent"]["sources"], answer["intent"]["time_range"])
for result in answer["results"]:
    print(result["relevance"], result["source"], result["title"], result["link"])
```

A completed request costs 5 credits. Ask is not available with pay-per-request
payments, and its default timeout is 45 seconds. Use `search` when you already
know which engine and keywords you want.

## Maps

`maps` searches Google Maps and returns one page of up to 20 places. Each place
has a name, place ID and Maps link, plus address, phone, website, rating,
review count, coordinates and opening hours when available:

```python
places = client.maps(
    "coffee shops",
    location={"latitude": 40.7455, "longitude": -74.0083, "zoom": 15},
    max_results=10,
)

for place in places["results"]:
    print(place["name"], place.get("rating"), place.get("address"))
```

A completed page costs 3 credits, including a confirmed empty page.
`max_results` only trims the page and does not lower the price. Request `page`
2-6 with the same query and `location` for more places; each page is billed
separately. Maps is not available with pay-per-request payments.

## Crawl highlights

Pass `highlights` to `crawl()` (or put it in each `crawl_batch()` item) to get
only the passages of the page that answer a query, copied verbatim in page
order, instead of the whole page. That keeps your agent's context, and its
token bill, small:

```python
page = client.crawl(
    "https://example.com/pricing",
    highlights={"query": "How much does the team plan cost?"},
)
print(page["results"]["highlights"])
```

`content` is left out unless you set `"include_content": True`. If highlights
can't be built, `highlights_error` is set and `content` carries the full page.
Highlights add 2 credits per page, charged only when they are returned.

## Deepcrawl

`deepcrawl` starts a task and waits for it to finish:

```python
result = client.deepcrawl("https://example.com", type="all")
print(result["zipUrl"])
```

`max_pages` (1-1000, default 1000) caps the number of pages. `include_paths`
and `exclude_paths` (up to 20 rules each) are matched against the URL path: a
rule without `*` is a path prefix on segment boundaries (`/docs` matches
`/docs/api` but not `/docsearch`); a rule with `*` must match the whole path,
and `*` also matches `/`. Exclusion wins, and `max_pages` applies after the path
rules, in discovery order. `format="json"` returns the pages in the result
instead of a ZIP:

```python
result = client.deepcrawl(
    "https://example.com",
    max_pages=50,
    include_paths=["/docs"],
    format="json",
)

for page in result.get("pages", []):
    print(page["url"], page["title"], len(page["content"]))
```

Each page has `url`, `title` (may be `None`) and `content` as Markdown.
`pages` is omitted when the result is larger than 5 MB; download `resultUrl`
instead, a JSON file with the same `pages` and `failed` lists. Finished tasks
also report `stats` (`discovered`, `matched`, `skipped`, `crawled`, `failed`)
and `failed` (`url`, `error`). A task costs 20 credits regardless of page count.

Use `start_deepcrawl`, `get_deepcrawl_status`, and `wait_for_deepcrawl` when
the application needs to control persistence or polling itself.

## Screenshot

Screenshot responses are binary image bytes rather than JSON:

```python
from pathlib import Path

screenshot = client.screenshot(
    "https://example.com",
    format="png",
    full_page=True,
)

Path("screenshot.png").write_bytes(screenshot["data"])
print(screenshot["content_type"], screenshot.get("request_id"))
```

An X (Twitter) post link (`x.com` or `twitter.com` `/status/`) is drawn as a
post card with the author, text, photos or video poster, quoted post and
counts, instead of a browser capture. `tweet` styles the card:

```python
card = client.screenshot(
    "https://x.com/jack/status/20",
    color_scheme="dark",
    tweet={"background": "ocean", "show_metrics": False},
)
```

`tweet` takes `theme`, `width` (300-1000), `scale` (1-3), `background`
(`none`, `light`, `dark`, `sunset`, `ocean`, `forest`, `candy`) and
`show_metrics`; `enabled: False` captures x.com in the browser instead. Each
screenshot costs 2 credits.

## Datasets

`query_dataset` answers a question from a verified fact dataset instead of the
open web. Each fact comes with its confidence, how many independent sources
state it, whether sources disagree, and source links:

```python
answer = client.query_dataset(
    "gta6", "how do I lose a wanted level fast", max_results=3
)

if answer["found"]:
    for fact in answer["results"]:
        print(fact["fact"], fact["confidence"], fact["sources"][0]["url"])
```

When `found` is false the results are only the closest facts and the request is
free; otherwise it costs 1 credit. `list_datasets()` lists the datasets and what
they cover, free.

## Extract

`extract` pulls structured fields out of one page. Both `prompt` and
`response_format` are required; wrap your JSON Schema as
`{"type": "json_schema", "json_schema": <schema>}`:

```python
response = client.extract(
    "https://example.com/product",
    prompt="Extract the product name and price.",
    response_format={
        "type": "json_schema",
        "json_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "price": {"type": "number"},
            },
        },
    },
)

print(response["results"])
```

A request without either field raises `UnprocessableEntityError` (`422`).

The clients also support news, crawl, sitemap, trending, usage, and
batch operations exposed by the Search1API HTTP API. Requests time out after
30 seconds and retry `429` and transient `5xx` responses twice by default.
Authentication, payment, and validation errors are never retried. Deepcrawl
task creation and feedback are not retried automatically because they are not
idempotent.

## Feedback

`feedback` reports a Search1API problem, missing capability, or confusing
documentation. It is free. Do not include credentials or personal data:

```python
client.feedback(
    "Results for this query have no publication dates",
    category="feature_request",
    request_id="the x-search1api-request-id of the original request",
)
```

## Development

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
ruff format --check .
ruff check .
mypy src/search1api
pytest
python -m build
```

The checked-in OpenAPI snapshot is used to verify that the client covers every
public operation.

## License

MIT
