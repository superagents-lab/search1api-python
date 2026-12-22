"""Social Media API and E-commerce API: endpoint catalog and client namespaces.

``PLATFORM_ENDPOINTS`` is the one list of endpoints. ``client.social`` and
``client.ecommerce`` are built from it, and so are the errors that list the
valid platforms and endpoints. ``tests/test_client.py`` keeps it equal to the
``/social`` and ``/ecommerce`` paths of the bundled OpenAPI snapshot.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Generic, List, Mapping, Tuple, TypeVar

from .errors import UnknownEndpointError

# category -> platform -> endpoints, as they appear in the request path
# ``/{category}/{platform}/{endpoint}``.
PLATFORM_ENDPOINTS: Mapping[str, Mapping[str, Tuple[str, ...]]] = {
    "social": {
        "x": (
            "search",
            "profile",
            "user/posts",
            "post",
            "post/replies",
            "post/thread",
            "trends",
        ),
        "instagram": (
            "search",
            "reels/search",
            "profile",
            "user/posts",
            "post",
            "post/comments",
        ),
        "facebook": ("profile", "profile/posts"),
        "tiktok": ("profile", "video"),
        "youtube": (
            "search",
            "channel",
            "video",
            "video/transcript",
            "video/comments",
        ),
        "reddit": ("search", "subreddit", "post", "post/comments"),
    },
    "ecommerce": {
        "amazon": (
            "search",
            "search/suggestions",
            "product",
            "product/offers",
            "bestsellers",
        ),
        "walmart": ("search", "product", "product/reviews"),
        "ebay": ("search", "product"),
        "etsy": ("search", "product"),
        "flipkart": ("search", "product"),
        "myntra": ("search", "product"),
        "google_shopping": ("search",),
        "wayfair": ("product",),
    },
}

R = TypeVar("R")
# (category, platform, endpoint, params) -> the response, or its coroutine on
# the asynchronous client.
_Send = Callable[[str, str, str, Dict[str, Any]], R]


def method_name(endpoint: str) -> str:
    """``user/posts`` is called as ``user_posts``."""
    return endpoint.replace("/", "_")


def _unknown_platform(category: str, platform: object) -> str:
    valid = ", ".join(PLATFORM_ENDPOINTS[category])
    return f"Unknown {category} platform {platform!r}. Valid platforms: {valid}."


def _unknown_endpoint(category: str, platform: str, endpoint: object) -> str:
    valid = ", ".join(PLATFORM_ENDPOINTS[category][platform])
    return (
        f"Unknown {category} endpoint {endpoint!r} for platform {platform!r}. "
        f"Valid endpoints: {valid}."
    )


def resolve_endpoint(category: str, platform: str, endpoint: str) -> str:
    """Return the endpoint as it appears in the request path.

    Accepts the path form (``user/posts``) and the method form
    (``user_posts``). Raises ``UnknownEndpointError`` naming the valid
    platforms or endpoints otherwise.
    """
    platforms = PLATFORM_ENDPOINTS[category]
    if not isinstance(platform, str) or platform not in platforms:
        raise UnknownEndpointError(_unknown_platform(category, platform))
    wanted = endpoint.strip("/") if isinstance(endpoint, str) else endpoint
    for known in platforms[platform]:
        if wanted == known or wanted == method_name(known):
            return known
    raise UnknownEndpointError(_unknown_endpoint(category, platform, endpoint))


class PlatformEndpoints(Generic[R]):
    """The endpoints of one platform, e.g. ``client.social.x``.

    Each endpoint is a method that takes the request parameters as keyword
    arguments: ``client.social.x.user_posts(handle="nasa")``.
    """

    def __init__(self, category: str, platform: str, send: _Send[R]) -> None:
        self._category = category
        self._platform = platform
        self._send = send
        for endpoint in PLATFORM_ENDPOINTS[category][platform]:
            setattr(self, method_name(endpoint), self._method(endpoint))

    @property
    def endpoints(self) -> List[str]:
        """Endpoints of this platform, as they appear in the request path."""
        return list(PLATFORM_ENDPOINTS[self._category][self._platform])

    def _method(self, endpoint: str) -> Callable[..., R]:
        category, platform, send = self._category, self._platform, self._send

        def call(**params: Any) -> R:
            return send(category, platform, endpoint, params)

        call.__name__ = method_name(endpoint)
        call.__qualname__ = f"{category}.{platform}.{call.__name__}"
        call.__doc__ = (
            f"``GET /{category}/{platform}/{endpoint}``. Keyword arguments are "
            "sent as query parameters; ``None`` values are left out."
        )
        return call

    # Only reached for names that are not endpoints of this platform.
    def __getattr__(self, name: str) -> Callable[..., R]:
        if name.startswith("_"):
            raise AttributeError(name)
        raise AttributeError(_unknown_endpoint(self._category, self._platform, name))

    def __repr__(self) -> str:
        return f"<search1api {self._category}.{self._platform}>"


class EndpointGroup(Generic[R]):
    """``client.social`` or ``client.ecommerce``.

    Call it with a platform and an endpoint, or use the platform attributes;
    both send the same request::

        client.social("x", "user/posts", handle="nasa")
        client.social.x.user_posts(handle="nasa")
    """

    def __init__(self, category: str, send: _Send[R]) -> None:
        self._category = category
        self._send = send
        for platform in PLATFORM_ENDPOINTS[category]:
            setattr(self, platform, PlatformEndpoints(category, platform, send))

    @property
    def platforms(self) -> List[str]:
        """Platforms of this API."""
        return list(PLATFORM_ENDPOINTS[self._category])

    def __call__(self, platform: str, endpoint: str, **params: Any) -> R:
        resolved = resolve_endpoint(self._category, platform, endpoint)
        return self._send(self._category, platform, resolved, params)

    # Only reached for names that are not platforms of this API.
    def __getattr__(self, name: str) -> PlatformEndpoints[R]:
        if name.startswith("_"):
            raise AttributeError(name)
        raise AttributeError(_unknown_platform(self._category, name))

    def __repr__(self) -> str:
        return f"<search1api {self._category}>"
