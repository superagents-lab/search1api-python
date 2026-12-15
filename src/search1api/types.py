from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, TypedDict, Union

JsonPrimitive = Union[bool, float, int, str, None]
JsonValue = Union[JsonPrimitive, List["JsonValue"], Dict[str, "JsonValue"]]
TimeRange = Literal["day", "week", "month", "year"]
SearchEngine = Literal[
    "google",
    "bing",
    "bingcn",
    "duckduckgo",
    "yahoo",
    "yandex",
    "youtube",
    "x",
    "reddit",
    "github",
    "arxiv",
    "wechat",
    "bilibili",
    "imdb",
    "wikipedia",
    "grokipedia",
    "baidu",
    "360",
    "quark",
]
NewsEngine = Literal["google", "bing", "duckduckgo", "yahoo", "hackernews", "reuters"]
CrawlType = Literal["sitemap", "all"]
DeepcrawlFormat = Literal["zip", "json"]
ScreenshotFormat = Literal["png", "jpeg", "webp"]
ScreenshotWaitUntil = Literal["domcontentloaded", "load", "networkidle"]


class SearchRequestRequired(TypedDict):
    query: str


class SearchRequest(SearchRequestRequired, total=False):
    search_service: SearchEngine
    max_results: int
    page: int
    crawl_results: int
    image: bool
    include_sites: List[str]
    exclude_sites: List[str]
    language: str
    time_range: TimeRange


class SearchResultRequired(TypedDict):
    title: str
    link: str
    snippet: str


class SearchResultMetadata(TypedDict, total=False):
    kind: Literal["repo", "issue", "pr", "discussion"]
    stars: int
    language: str
    num_comments: int
    points: int
    story_url: str


class SearchResult(SearchResultRequired, total=False):
    content: str
    published_date: str
    metadata: SearchResultMetadata


class SearchResponseRequired(TypedDict):
    searchParameters: SearchRequest
    results: List[SearchResult]


class SearchResponse(SearchResponseRequired, total=False):
    images: List[str]


NewsResponse = SearchResponse


class NewsRequestRequired(TypedDict):
    query: str


class NewsRequest(NewsRequestRequired, total=False):
    search_service: NewsEngine
    max_results: int
    crawl_results: int
    image: bool
    include_sites: List[str]
    exclude_sites: List[str]
    language: str
    time_range: TimeRange


class AskIntent(TypedDict):
    search_query: str
    sources: List[str]
    time_range: Optional[TimeRange]


class AskResultRequired(TypedDict):
    title: str
    link: str
    snippet: str
    source: str
    relevance: float


class AskResult(AskResultRequired, total=False):
    published_date: str


class AskError(TypedDict):
    source: str
    message: str


class AskResponse(TypedDict):
    query: str
    intent: AskIntent
    results: List[AskResult]
    errors: List[AskError]


class MapsLocationRequired(TypedDict):
    latitude: float
    longitude: float


class MapsLocation(MapsLocationRequired, total=False):
    zoom: float


class MapsCoordinates(TypedDict):
    latitude: float
    longitude: float


class MapsOpeningHours(TypedDict, total=False):
    monday: str
    tuesday: str
    wednesday: str
    thursday: str
    friday: str
    saturday: str
    sunday: str


class MapsPlaceRequired(TypedDict):
    position: int
    name: str
    place_id: str
    maps_url: str


class MapsPlace(MapsPlaceRequired, total=False):
    address: str
    phone: str
    website: str
    thumbnail: str
    category: str
    categories: List[str]
    rating: float
    review_count: int
    coordinates: MapsCoordinates
    opening_hours: MapsOpeningHours
    open_state: str
    price: str
    description: str


class MapsParametersRequired(TypedDict):
    query: str
    country: str
    language: str
    page: int
    max_results: int


class MapsParameters(MapsParametersRequired, total=False):
    location: MapsLocation


class MapsResponse(TypedDict):
    searchParameters: MapsParameters
    results: List[MapsPlace]


FeedbackCategory = Literal["bug", "feature_request", "docs", "other"]


class FeedbackAgent(TypedDict, total=False):
    name: str
    model: str


class FeedbackResponse(TypedDict):
    id: str
    status: Literal["new"]


class BatchItemRequired(TypedDict):
    success: bool
    cost: int


class BatchItem(BatchItemRequired, total=False):
    data: SearchResponse
    error: Dict[str, Any]


class BatchSummary(TypedDict):
    total: int
    successful: int
    failed: int
    totalCost: int


class BatchResponse(TypedDict):
    results: List[BatchItem]
    summary: BatchSummary


class CrawlHighlightsRequired(TypedDict):
    query: str


class CrawlHighlights(CrawlHighlightsRequired, total=False):
    """Return only the passages of the page that answer ``query`` (1-1000 chars).

    ``include_content`` (default False) also returns the whole page in ``content``.
    2 extra credits per page, charged only when highlights are returned.
    """

    include_content: bool


class CrawlSummary(TypedDict, total=False):
    """Return a short model-written summary of the page in ``summary``.

    ``prompt`` (up to 4000 chars) says what to focus on and how the summary
    should read; without it: an overview sentence and up to 6 key points.
    ``include_content`` (default False) also returns the whole page in
    ``content``. 2 extra credits per page, charged only when returned.
    """

    prompt: str
    include_content: bool


class CrawlRequestRequired(TypedDict):
    url: str


class CrawlRequest(CrawlRequestRequired, total=False):
    enableFallback: bool
    highlights: CrawlHighlights
    summary: CrawlSummary


class CrawlResultRequired(TypedDict):
    title: str
    link: str


class CrawlResult(CrawlResultRequired, total=False):
    # Left out when highlights or summary were requested, unless include_content is True.
    content: str
    # With highlights: the relevant passages, verbatim, in page order.
    highlights: List[str]
    # Set when highlights could not be built; content then holds the full page.
    highlights_error: str
    # With summary: a short summary of the page.
    summary: str
    # Set when the summary could not be written; content then holds the full page.
    summary_error: str
    metadata: Dict[str, Any]


class CrawlResponse(TypedDict):
    crawlParameters: Dict[str, str]
    results: CrawlResult


class ScreenshotViewport(TypedDict, total=False):
    width: int
    height: int
    device_scale_factor: float


TweetBackground = Literal["none", "light", "dark", "sunset", "ocean", "forest", "candy"]


class TweetCardOptions(TypedDict, total=False):
    """Options for X (Twitter) post URLs, which are drawn as a post card."""

    enabled: bool
    """``False`` captures x.com in the browser instead of drawing a card."""
    theme: Literal["light", "dark"]
    """Card theme; defaults to ``color_scheme``."""
    width: int
    """Card width in CSS pixels, 300-1000 (default 550)."""
    scale: int
    """Pixel density, 1-3 (default 2)."""
    background: TweetBackground
    """Background around the card (default ``none``)."""
    show_metrics: bool
    """Show reply, repost, like and view counts (default ``True``)."""


class ScreenshotResponseRequired(TypedDict):
    data: bytes
    content_type: str


class ScreenshotResponse(ScreenshotResponseRequired, total=False):
    request_id: str


class SitemapResponse(TypedDict):
    links: List[str]


class TrendingResult(TypedDict, total=False):
    title: str
    url: str
    description: Optional[str]


class TrendingResponse(TypedDict):
    trendingParameters: Dict[str, Any]
    results: List[TrendingResult]


class ExtractResponseFormat(TypedDict):
    """Shape of the extract result: your JSON Schema, wrapped."""

    type: Literal["json_schema"]
    json_schema: Dict[str, Any]
    """The JSON Schema of the result itself, not wrapped in ``{name, schema}``."""


class ExtractResponse(TypedDict):
    success: bool
    extractParameters: Dict[str, str]
    results: Any


class DeepcrawlAcceptedResponse(TypedDict):
    taskId: str
    status: str


class DeepcrawlStatusResponseRequired(TypedDict):
    taskId: str


class DeepcrawlStats(TypedDict):
    discovered: int
    matched: int
    skipped: int
    crawled: int
    failed: int


class DeepcrawlFailedPage(TypedDict):
    url: str
    error: str


class DeepcrawlPage(TypedDict):
    url: str
    title: Optional[str]
    content: str


class DeepcrawlStatusResponse(DeepcrawlStatusResponseRequired, total=False):
    status: str
    success: bool
    message: str
    error: Optional[str]
    r2Key: str
    zipUrl: Optional[str]
    format: DeepcrawlFormat
    stats: DeepcrawlStats
    failed: List[DeepcrawlFailedPage]
    resultUrl: Optional[str]
    pages: List[DeepcrawlPage]


class UsageResponse(TypedDict):
    usage: int
    user_id: Optional[str]
    credential_type: str
    client_id: Optional[str]


class HealthResponseRequired(TypedDict):
    status: str


class HealthResponse(HealthResponseRequired, total=False):
    timestamp: str
    version: str


class DatasetSource(TypedDict):
    source: str
    site: Optional[str]
    url: str


class DatasetFact(TypedDict):
    id: str
    fact: str
    question: str
    relevance: float
    confidence: float
    corroborated_by: int
    contested: bool
    conflicting_claims: List[str]
    sources: List[DatasetSource]
    attributes: Dict[str, Any]
    updated_at: str


class DatasetQueryResponseRequired(TypedDict):
    dataset: str
    query: str
    found: bool
    results: List[DatasetFact]


class DatasetQueryResponse(DatasetQueryResponseRequired, total=False):
    query_en: str
    """English translation used for matching, for non-English queries."""


class DatasetStats(TypedDict):
    by_type: Dict[str, int]
    by_source: Dict[str, int]
    multi_source_facts: int
    contested_facts: int


class DatasetInfoRequired(TypedDict):
    dataset: str
    title: str
    description: str
    fact_count: int
    updated_at: str


class DatasetInfo(DatasetInfoRequired, total=False):
    stats: DatasetStats


class DatasetListResponse(TypedDict):
    datasets: List[DatasetInfo]


PlatformErrorType = Literal[
    "invalid_params", "not_found", "unknown_endpoint", "upstream_unavailable"
]
"""``APIStatusError.type`` of a Social Media API or E-commerce API error."""


class Pagination(TypedDict):
    next_cursor: Optional[str]
    """Send as ``cursor`` for the next page; None on the last page."""
    has_more: bool


class PlatformResponseRequired(TypedDict):
    success: bool
    platform: str
    endpoint: str
    data: Dict[str, Any]
    """One object under a key named after what was requested (``profile``,
    ``post``, ``video``, ``product``, ...) or a list in ``items``."""
    credits_used: int
    request_id: str


class PlatformResponse(PlatformResponseRequired, total=False):
    """Answer of ``client.social`` and ``client.ecommerce``."""

    pagination: Pagination
    """List endpoints only."""


# Standard shapes inside ``data``. Fields without a value are left out, and a
# platform may add fields of its own.


class SocialAuthor(TypedDict, total=False):
    id: str
    handle: str
    name: str
    avatar: str
    verified: bool


class SocialProfile(TypedDict, total=False):
    id: str
    handle: str
    name: str
    bio: str
    url: str
    avatar: str
    verified: bool
    private: bool
    followers_count: int
    following_count: int
    posts_count: int
    likes_count: int
    external_links: List[Any]
    location: str
    created_at: str


class SocialMedia(TypedDict, total=False):
    type: Literal["image", "video", "audio"]
    url: str
    thumbnail: str
    width: int
    height: int
    duration_seconds: float


class SocialPost(TypedDict, total=False):
    """A post or a video. Videos carry ``title`` and ``description`` instead
    of ``text``."""

    id: str
    url: str
    text: str
    title: str
    description: str
    created_at: str
    author: SocialAuthor
    like_count: int
    comment_count: int
    share_count: int
    view_count: int
    media: List[SocialMedia]
    hashtags: List[str]
    language: str


class SocialComment(TypedDict, total=False):
    id: str
    text: str
    created_at: str
    author: SocialAuthor
    like_count: int
    reply_count: int


class ProductPrice(TypedDict, total=False):
    amount: float
    currency: str
    raw: str
    """The price as displayed, such as ``$19.99``."""


class ProductSeller(TypedDict, total=False):
    name: str
    url: str
    rating: float


class Product(TypedDict, total=False):
    id: str
    url: str
    title: str
    brand: str
    price: ProductPrice
    original_price: ProductPrice
    rating: float
    reviews_count: int
    images: List[str]
    availability: str
    seller: ProductSeller
    description: str
    features: List[str]
    specifications: Dict[str, Any]
    variants: List[Any]
    categories: List[Any]


class ProductSearchItem(TypedDict, total=False):
    position: int
    id: str
    url: str
    title: str
    price: ProductPrice
    original_price: ProductPrice
    rating: float
    reviews_count: int
    image: str
    sponsored: bool
    badges: List[str]


class ProductReview(TypedDict, total=False):
    id: str
    title: str
    text: str
    rating: float
    author: str
    created_at: str
    verified: bool
