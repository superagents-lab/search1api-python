# Changelog

## 0.11.2 - 2026-12-22

- `client.social.instagram.search(query=...)` finds accounts by name or username, and `client.social.instagram.reels_search(query=..., cursor=...)` finds reels by keyword. The bundled OpenAPI snapshot includes both paths, and Reddit `search` takes `time` with any `sort`.

## 0.11.1 - 2026-12-21

`Search1API()` and `AsyncSearch1API()` read the API key from `SEARCH1API_KEY`, the name the CLI, the MCP server, the docs and `s1 keys create --env` use. `SEARCH1API_API_KEY` still works as a fallback; when both are set, `SEARCH1API_KEY` wins. The bundled OpenAPI snapshot is synced with the API (search and news descriptions now state per-10-results pricing).

## 0.11.0 - 2026-12-15

`crawl()` on `Search1API` and `AsyncSearch1API` takes a `summary` keyword argument (`CrawlSummary`: `prompt`, `include_content`; `{}` for the default summary), and `crawl_batch()` items accept the same `summary` key. `results["summary"]` then holds a short model-written summary of the page, following `prompt` when given; `content` is left out unless `include_content` is True, and `summary_error` is set (with the full `content`) when the summary can't be written. 2 extra credits per page, only when a summary is returned. Combines with `highlights`. The bundled OpenAPI snapshot is re-synced with the contract.

## 0.10.0 - 2026-12-11

Adds the Social Media API and the E-commerce API on `Search1API` and `AsyncSearch1API`. `client.social` reads public profiles, posts, videos and comments from X, Instagram, Facebook, TikTok, YouTube and Reddit; `client.ecommerce` searches products and reads product details, offers and reviews from Amazon, Walmart, eBay, Etsy, Flipkart, Myntra and Google Shopping. Each platform is an attribute and each endpoint a method with keyword parameters, such as `client.social.x.user_posts(handle="nasa")` or `client.ecommerce.amazon.search(query="wireless earbuds", page=2)`; `client.social(platform, endpoint, **params)` and `client.ecommerce(platform, endpoint, **params)` send the same `GET /{social|ecommerce}/{platform}/{endpoint}` request. Responses are `PlatformResponse` (`success`, `platform`, `endpoint`, `data`, `pagination` on list endpoints, `credits_used`, `request_id`), and `search1api.types` adds the standard objects inside `data` (`SocialProfile`, `SocialPost`, `SocialComment`, `Product`, `ProductSearchItem`, `ProductReview`). An unknown platform or endpoint raises the new `UnknownEndpointError` (also a `ValueError`) with the valid names before any request is sent. `APIStatusError` gains `type`: `invalid_params`, `not_found`, `unknown_endpoint` or `upstream_unavailable` for errors of these APIs, `None` otherwise. 1 credit per successful call, 3 for Instagram and 2 for Google Shopping search; errors and empty lists are free. The bundled OpenAPI snapshot is re-synced with the contract.

## 0.9.0 - 2026-12-10

`crawl()` on `Search1API` and `AsyncSearch1API` takes a `highlights` keyword argument (`CrawlHighlights`: `query`, `include_content`), and `crawl_batch()` items accept the same `highlights` key. `results["highlights"]` then holds only the passages that answer the query, verbatim and in page order; `content` is left out unless `include_content` is True, and `highlights_error` is set (with the full `content`) when highlights can't be built. 2 extra credits per page, only when highlights are returned. `CrawlResult.content` is now optional. The bundled OpenAPI snapshot is re-synced with the live contract.

## 0.8.0 - 2026-12-04

`screenshot()` on `Search1API` and `AsyncSearch1API` takes a `tweet` keyword argument (`TweetCardOptions`: `enabled`, `theme`, `width` 300-1000, `scale` 1-3, `background`, `show_metrics`). An X post link (`x.com` or `twitter.com` `/status/`) is drawn as a post card instead of a browser capture; `tweet` styles it, and `enabled: False` keeps the browser capture. Adds `query_dataset(dataset, query, max_results=...)` for `POST /dataset` (facts from a verified dataset with confidence, corroboration, conflicts and sources; 1 credit, free when nothing is found) and `list_datasets()` for `GET /dataset` (free). The bundled OpenAPI snapshot is re-synced with the live contract.

## 0.7.0 - 2026-11-09

Breaking: `extract()` on `Search1API` and `AsyncSearch1API` requires the keyword arguments `prompt` and `response_format`, matching the API. `response_format` is typed as `ExtractResponseFormat` (in `search1api.types`): `{"type": "json_schema", "json_schema": <your JSON Schema>}`. The API never accepted a request without them; it now rejects one with `422` and an `errors` array instead of `400`, which the client raises as `UnprocessableEntityError`. The bundled OpenAPI snapshot records the required fields, the request example and `TARGET_BAD_REQUEST` in `failureCategory`.

## 0.6.1 - 2026-11-05

The `X-Search1API-Client` request header now reports the installed version (`python/0.6.1`). Since 0.3.0 it had always said `python/0.3.0`. The version lives in `search1api/_version.py` and a test keeps it equal to `pyproject.toml`. No API changes.

## 0.6.0 - 2026-11-05

Adds keyword arguments to `start_deepcrawl` and `deepcrawl` on `Search1API` and `AsyncSearch1API`: `max_pages` (1-1000, default 1000, applied after the path rules in discovery order), `include_paths` and `exclude_paths` (up to 20 URL path rules each; a rule without `*` is a path prefix on segment boundaries, a rule with `*` matches the whole path; exclusion wins) and `format` (`"zip"`, the default, or `"json"`). Unset arguments are not sent. `DeepcrawlStatusResponse` adds `format`, `stats` (`discovered`, `matched`, `skipped`, `crawled`, `failed`), `failed` (`url`, `error`) and, for `format="json"`, `resultUrl` and `pages` (`url`, `title`, Markdown `content`; omitted above 5 MB, use `resultUrl`). Still 20 credits per task. The bundled OpenAPI snapshot is re-synced with the live contract.

## 0.5.0 - 2026-11-03

Adds `maps(query, ...)` on `Search1API` and `AsyncSearch1API` for `POST /maps`: one Google Maps page of up to 20 places with name, place ID and Maps link, plus address, phone, website, rating, review count, coordinates and opening hours when available. Keyword arguments: `country`, `language`, `location` (`latitude`, `longitude`, optional `zoom`), `page` (1-6, pages after the first need `location`) and `max_results`. 3 credits per completed page; API key or OAuth only. The bundled OpenAPI snapshot also records the 50-item batch limit for search, news and crawl.

## 0.4.0 - 2026-10-12

Breaking: search/news engine-specific fields move from each result's top level to optional `metadata` (`kind`, `stars`, `language`, `num_comments`, `points`, `story_url`). Read e.g. `result.metadata.stars` instead of `result.stars`. `published_date` stays at the top level. No legacy field aliases.
