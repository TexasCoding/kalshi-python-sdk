"""Base client with shared HTTP transport logic, retry, and error handling.

Provides both sync and async transports. Resource methods are transport-agnostic
and dispatch to whichever transport the client was constructed with.
"""

from __future__ import annotations

import asyncio
import email.utils
import logging
import math
import random
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from kalshi._constants import AUTH_HEADER_PREFIX
from kalshi.auth import KalshiAuth
from kalshi.config import KalshiConfig
from kalshi.errors import (
    KalshiAuthError,
    KalshiConflictError,
    KalshiError,
    KalshiNetworkError,
    KalshiNotFoundError,
    KalshiPoolExhaustedError,
    KalshiRateLimitError,
    KalshiServerError,
    KalshiTimeoutError,
    KalshiValidationError,
)

logger = logging.getLogger("kalshi")

RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}
# DELETE excluded: cancel/batch_cancel are not safely idempotent
RETRYABLE_METHODS = {"GET", "HEAD", "OPTIONS"}

# _map_error body-size guards: refuse to parse and never let one error
# message dominate a log line / Sentry payload.
MAX_ERROR_BODY_BYTES = 16 * 1024
MAX_ERROR_MESSAGE_CHARS = 1024

# #323: parallel cap on the success path. ``response.json()`` (and any
# caller-supplied ``rest_json_loads``) materialises the full body into a
# Python object graph that typically inflates 5-10x over wire size. A
# compromised reverse proxy, a hijacked DNS entry, or a backend regression
# streaming an oversize list-orders payload could OOM a serverless function
# before the parse completes. 64 MiB is comfortably above the largest
# legitimate Kalshi list endpoint response while still bounding memory.
MAX_RESPONSE_BODY_BYTES = 64 * 1024 * 1024


def _map_error(response: httpx.Response) -> KalshiError:
    """Map an HTTP error response to the appropriate SDK exception."""
    status = response.status_code

    # #203: cap body buffering. If the server advertises an oversized body,
    # short-circuit before httpx materialises it into memory. We still fall
    # through to status dispatch so the typed exception class is preserved
    # (#252) — only the message changes.
    content_length = response.headers.get("content-length")
    suppressed: bool = False
    if content_length:
        try:
            if int(content_length) > MAX_ERROR_BODY_BYTES:
                suppressed = True
        except ValueError:
            pass  # malformed Content-Length — fall through to normal parse

    body: dict[str, Any]
    if suppressed:
        body = {}
        message = f"HTTP {status} (body {content_length} bytes, suppressed)"
    else:
        try:
            body = response.json()
        except Exception:
            body = {}
        raw_message = body.get("message") or body.get("error") or response.text or f"HTTP {status}"
        # Truncate to bound log-line and exception-message size.
        message = str(raw_message)[:MAX_ERROR_MESSAGE_CHARS]

    if status in (400, 422):
        details = body.get("details") or body.get("errors")
        return KalshiValidationError(
            message=message,
            status_code=status,
            details=details if isinstance(details, dict) else None,
        )
    if status in (401, 403):
        return KalshiAuthError(message=message, status_code=status)
    if status == 404:
        return KalshiNotFoundError(message=message, status_code=status)
    if status == 409:
        return KalshiConflictError(
            message=message,
            status_code=status,
            retry_after=_parse_retry_after(response),
        )
    if status in (408, 429, 504) or status >= 500:
        retry_after_val = _parse_retry_after(response)
        if status == 429:
            return KalshiRateLimitError(
                message=message, status_code=status, retry_after=retry_after_val
            )
        # #251: 408 Request Timeout and 504 Gateway Timeout carry the same
        # "may have committed" semantic as a transport-level timeout. Route
        # them to KalshiTimeoutError so callers can branch on it (e.g.,
        # reconcile via client_order_id before retrying an order create).
        if status in (408, 504):
            return KalshiTimeoutError(
                message=message, status_code=status, retry_after=retry_after_val
            )
        return KalshiServerError(
            message=message, status_code=status, retry_after=retry_after_val
        )

    return KalshiError(message=message, status_code=status)


def _parse_delta_seconds(raw: str) -> float | None:
    """Parse a Retry-After / X-Retry-After delta-seconds value."""
    try:
        val = float(raw)
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    if val < 0:
        return 0.0
    return val


def _parse_retry_after(response: httpx.Response) -> float | None:
    """Parse RFC 7231 §7.1.3 Retry-After to seconds; ``None`` if absent/unparseable (#267, #322).

    When ``Retry-After`` is absent, falls back to ``X-Retry-After`` using the
    same delta-seconds parsing (quote 409 ``quote_timed_out``). A present but
    unparseable ``Retry-After`` does not fall back.
    """
    raw = response.headers.get("Retry-After")
    if raw:
        delta = _parse_delta_seconds(raw)
        if delta is not None:
            return delta
        # RFC 7231 §7.1.3: Retry-After may also be an HTTP-date.
        try:
            dt = email.utils.parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            dt = None
        if dt is None:
            logger.debug(
                "Retry-After %r is neither delta-seconds nor HTTP-date; "
                "falling back to computed backoff",
                raw,
            )
            return None
        # RFC 5322 dates without a tz are interpreted as UTC by
        # parsedate_to_datetime; ensure aware before subtracting.
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        http_delta = (dt - datetime.now(tz=UTC)).total_seconds()
        # Clamp negatives (date in the past) to 0 — retry immediately.
        return max(0.0, http_delta)
    x_raw = response.headers.get("X-Retry-After")
    if not x_raw:
        return None
    return _parse_delta_seconds(x_raw)


def _compute_backoff(attempt: int, config: KalshiConfig) -> float:
    """Exponential backoff with AWS "Full Jitter".

    Spreads colliding retries evenly across the full backoff window, so
    parallel clients that hit a rate limit at the same time don't bunch up
    in a narrow sub-window (the failure mode of fixed-magnitude jitter).
    Formula: ``sleep = random_uniform(0, min(cap, base * 2 ** attempt))``.
    Reference: https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/
    """
    capped = min(config.retry_base_delay * (2**attempt), config.retry_max_delay)
    return float(random.uniform(0, capped))


def _would_exceed_budget(start: float, delay: float, total_timeout: float | None) -> bool:
    """#193: True iff sleeping ``delay`` now would push past ``total_timeout``."""
    if total_timeout is None:
        return False
    return (time.monotonic() - start) + delay > total_timeout



def _assert_read_base_url(read_base_url: str | None, base_path: str) -> None:
    """Both hosts share the trading path; a mismatch would sign a different URL."""
    if read_base_url is None:
        return
    read_path = urlparse(read_base_url).path
    if read_path != base_path:
        raise ValueError(
            "read_base_url path must equal the trading base path "
            f"({base_path!r}); got {read_path!r}"
        )


def _httpx_url(read_base_url: str | None, method_upper: str, path: str) -> str:
    """Absolute read-host URL for GET when configured; otherwise the relative path."""
    if read_base_url is not None and method_upper == "GET":
        return read_base_url + path
    return path


def _assert_no_auth_headers(h: Mapping[str, str] | None) -> None:
    """Reject caller-supplied ``KALSHI-ACCESS-*`` keys (case-insensitive).

    #298: auth headers are SDK-managed (RSA-PSS signed per attempt) and
    must not be set via ``extra_headers``. No-op if no leak is found.
    """
    if not h:
        return
    leaked = [k for k in h if k.lower().startswith(AUTH_HEADER_PREFIX)]
    if leaked:
        raise ValueError(
            f"extra_headers must not include KALSHI-ACCESS-* keys "
            f"(got: {sorted(leaked)!r}). These are reserved for "
            f"SDK-managed RSA-PSS signing and cannot be overridden."
        )


def _ci_merge(*layers: Mapping[str, str] | None) -> dict[str, str]:
    """Case-insensitive, last-layer-wins header merge.

    #298: plain ``dict`` unpacking is case-sensitive, so case-mismatched
    keys co-exist on the wire (httpx ships both raw header lines). This
    merge drops the earlier-case key when a later layer supplies the same
    lowercase form, so the rightmost layer cleanly wins.
    """
    out: dict[str, str] = {}
    lower_to_canonical: dict[str, str] = {}
    for layer in layers:
        if not layer:
            continue
        for k, v in layer.items():
            lk = k.lower()
            canonical = lower_to_canonical.get(lk)
            if canonical is not None and canonical != k:
                out.pop(canonical, None)
            lower_to_canonical[lk] = k
            out[k] = v
    return out


class SyncTransport:
    """Synchronous HTTP transport using httpx.Client."""

    def __init__(
        self,
        auth: KalshiAuth | None,
        config: KalshiConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        read_base_url: str | None = None,
    ) -> None:
        self._auth = auth
        self._config = config
        # Cached once: base_url is immutable on a frozen KalshiConfig.
        self._base_path = urlparse(config.base_url).path
        _assert_read_base_url(read_base_url, self._base_path)
        self._read_base_url = read_base_url
        # #341: extra_headers merged per-request via _ci_merge; attaching here would duplicate it.
        client_kwargs: dict[str, Any] = {
            "base_url": config.base_url,
            "timeout": config.timeout,
            "transport": transport,
            "http2": config.http2,
        }
        if config.limits is not None:
            client_kwargs["limits"] = config.limits
        self._client = httpx.Client(**client_kwargs)
        self._closed: bool = False

    @property
    def is_authenticated(self) -> bool:
        """Whether this transport has auth credentials configured."""
        return self._auth is not None

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Make an authenticated HTTP request with retry logic.

        ``extra_headers`` are merged per-request on top of
        ``config.extra_headers`` (so a per-call ``X-Request-ID`` overrides a
        client-default one), but the ``KALSHI-ACCESS-*`` auth headers always
        win — callers cannot forge them via ``extra_headers``.
        """
        # #298: reject KALSHI-ACCESS-* in caller-supplied extra_headers
        # before any merging — auth headers are SDK-signed per attempt and
        # the only safe behaviour is a hard error at the boundary.
        _assert_no_auth_headers(extra_headers)
        if json is not None and content is not None:
            raise TypeError("request() accepts `json=` or `content=`, not both.")
        # P1.6: canonicalize trailing slash BEFORE both signing and httpx call
        # so the wire path and the signed payload stay byte-identical. Root "/"
        # is preserved.
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/") or "/"
        # #342: normalize verb once. Used by auth-sign, the httpx call, log
        # statements, and method-class checks across every retry attempt.
        method_upper = method.upper()
        # Sign with path-only (not full URL). Kalshi expects: /trade-api/v2/endpoint
        sign_path = self._base_path + path
        # GET on a configured read host uses an absolute URL; other methods
        # keep the relative path against config.base_url.
        request_url = _httpx_url(self._read_base_url, method_upper, path)
        last_error: KalshiError | None = None
        # #193: wall-clock budget across the whole request including retries.
        start = time.monotonic()
        total_timeout = self._config.total_timeout
        # #262: header layers config_extra/per_call_extra/body_headers are
        # loop-invariant; only auth_headers changes per attempt (fresh
        # timestamp). Merge the invariant base once outside the loop.
        # Order matters: config defaults < per-request overrides
        #               < body-helper headers < signed auth.
        # #298: case-insensitive merge — plain dict unpacking would leave
        # case-mismatched duplicates (e.g. user 'content-type' beside SDK
        # 'Content-Type'), and httpx 0.28 ships both raw header lines.
        base_headers: dict[str, str] = _ci_merge(
            self._config.extra_headers,
            extra_headers,
            headers,
        )

        for attempt in range(self._config.max_retries + 1):
            auth_headers = self._auth.sign_request(method_upper, sign_path) if self._auth else {}
            # auth_headers keys are case-canonical (always uppercase
            # KALSHI-ACCESS-*) and base_headers is already case-deduped by
            # _ci_merge above, so a plain dict-unpack is safe here (#298).
            merged_headers = {**base_headers, **auth_headers}

            logger.debug(
                "Request: %s %s (attempt %d/%d)",
                method_upper,
                path,
                attempt + 1,
                self._config.max_retries + 1,
            )

            try:
                response = self._client.request(
                    method=method_upper,
                    url=request_url,
                    params=params,
                    json=json,
                    content=content,
                    headers=merged_headers,
                )
            except httpx.PoolTimeout as e:
                # #204: pool exhaustion never reached the wire — safe to retry
                # even for POST/DELETE.
                last_error = KalshiPoolExhaustedError(
                    f"Connection pool exhausted on {method_upper} {path}. "
                    f"Raise KalshiConfig.limits.max_connections."
                )
                if attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from None
                    logger.warning(
                        "Pool exhausted on %s %s, retrying in %.1fs",
                        method,
                        path,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                raise last_error from e
            except httpx.TimeoutException as e:
                # F-O-09: don't interpolate httpx exception strings — they
                # include the full URL with query string and can leak
                # token-like values into uncaught-exception sinks. The
                # underlying exception is preserved via `__cause__`.
                last_error = KalshiTimeoutError(f"Request timed out: {method_upper} {path}")
                if method_upper in RETRYABLE_METHODS and attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from None
                    logger.warning("Timeout on %s %s, retrying in %.1fs", method, path, delay)
                    time.sleep(delay)
                    continue
                raise last_error from e
            except httpx.TransportError as e:
                # #240: TCP/TLS/DNS/protocol faults. Idempotent verbs retry on
                # any transport error; non-idempotent verbs only retry on
                # ConnectError (mirrors PoolTimeout — request never reached
                # the wire, so no partial-commit risk). ReadError/WriteError/
                # RemoteProtocolError on POST/DELETE may indicate the server
                # accepted bytes already; surface them so the caller can
                # reconcile via client_order_id.
                last_error = KalshiNetworkError(f"Network error: {method_upper} {path}")
                pre_wire = isinstance(e, httpx.ConnectError)
                idempotent = method_upper in RETRYABLE_METHODS
                if (idempotent or pre_wire) and attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from e
                    logger.warning(
                        "Network error on %s %s, retrying in %.1fs",
                        method,
                        path,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                raise last_error from e
            except httpx.HTTPError as e:
                raise KalshiError(f"HTTP error: {method_upper} {path}") from e

            logger.debug("Response: %s %s → %d", method_upper, path, response.status_code)

            if response.is_success:
                return response

            error = _map_error(response)
            last_error = error

            # Only retry safe methods on transient errors
            should_retry = (
                response.status_code in RETRYABLE_STATUS_CODES
                and method_upper in RETRYABLE_METHODS
                and attempt < self._config.max_retries
            )

            if not should_retry:
                raise error

            # #322: Retry-After is honored for any retryable status that
            # advertises it (429 + 408/503/504/other 5xx). #321: apply Full
            # Jitter on top of the server's hint — a synchronized client
            # fleet hitting the same Retry-After would otherwise re-stampede
            # the rate limit on the same tick. Floor is the server hint
            # (clamped at retry_max_delay); ceiling is retry_max_delay.
            # ``is not None`` — not truthy — so Retry-After: 0 ("retry
            # immediately") still adds jitter on top instead of falling
            # through to plain backoff.
            if error.retry_after is not None:
                floor = min(error.retry_after, self._config.retry_max_delay)
                delay = min(
                    floor + _compute_backoff(attempt, self._config),
                    self._config.retry_max_delay,
                )
            else:
                delay = _compute_backoff(attempt, self._config)

            if _would_exceed_budget(start, delay, total_timeout):
                raise error from None

            logger.warning(
                "%s %s returned %d, retrying in %.1fs (attempt %d/%d)",
                method_upper,
                path,
                response.status_code,
                delay,
                attempt + 1,
                self._config.max_retries,
            )
            time.sleep(delay)

        # Should not reach here, but just in case
        if last_error:
            raise last_error
        raise KalshiError("Max retries exhausted")

    def close(self) -> None:
        """Close the underlying httpx client. Idempotent for sequential callers (#301).

        Concurrent close() across threads is not race-free — ``_closed`` is
        checked-then-set without a lock — but the worst case degrades to
        one redundant httpx ``Client.close()`` (itself idempotent), so the
        practical contract holds.
        """
        if self._closed:
            return
        self._closed = True
        self._client.close()

    def clear_cookie(self, name: str) -> None:
        """Drop a cookie (all domains/paths) from the httpx jar.

        Used by the Klear session client to invalidate a stale ``session``
        cookie before a re-login, so a prior account's cookie is never replayed.
        """
        self._client.cookies.delete(name)


class AsyncTransport:
    """Asynchronous HTTP transport using httpx.AsyncClient."""

    def __init__(
        self,
        auth: KalshiAuth | None,
        config: KalshiConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        read_base_url: str | None = None,
    ) -> None:
        self._auth = auth
        self._config = config
        # Cached once: base_url is immutable on a frozen KalshiConfig.
        self._base_path = urlparse(config.base_url).path
        _assert_read_base_url(read_base_url, self._base_path)
        self._read_base_url = read_base_url
        # #341: extra_headers merged per-request via _ci_merge; attaching here would duplicate it.
        client_kwargs: dict[str, Any] = {
            "base_url": config.base_url,
            "timeout": config.timeout,
            "transport": transport,
            "http2": config.http2,
        }
        if config.limits is not None:
            client_kwargs["limits"] = config.limits
        self._client = httpx.AsyncClient(**client_kwargs)
        self._closed: bool = False

    @property
    def is_authenticated(self) -> bool:
        """Whether this transport has auth credentials configured."""
        return self._auth is not None

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Make an authenticated async HTTP request with retry logic.

        See :meth:`SyncTransport.request` for ``extra_headers`` semantics.
        """
        # #298: reject KALSHI-ACCESS-* in caller-supplied extra_headers
        # before any merging — auth headers are SDK-signed per attempt and
        # the only safe behaviour is a hard error at the boundary.
        _assert_no_auth_headers(extra_headers)
        if json is not None and content is not None:
            raise TypeError("request() accepts `json=` or `content=`, not both.")

        # P1.6: canonicalize trailing slash BEFORE both signing and httpx call.
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/") or "/"
        # #342: normalize verb once; see SyncTransport.request.
        method_upper = method.upper()
        # Sign with path-only (not full URL). Kalshi expects: /trade-api/v2/endpoint
        sign_path = self._base_path + path
        # GET on a configured read host uses an absolute URL; other methods
        # keep the relative path against config.base_url.
        request_url = _httpx_url(self._read_base_url, method_upper, path)
        last_error: KalshiError | None = None
        # #193: wall-clock budget across the whole request including retries.
        start = time.monotonic()
        total_timeout = self._config.total_timeout
        # #262: see SyncTransport.request — hoist invariant header layers
        # out of the retry loop; only auth_headers changes per attempt.
        # Order matters: config defaults < per-request overrides
        #               < body-helper headers < signed auth.
        # #298: case-insensitive merge — plain dict unpacking would leave
        # case-mismatched duplicates (e.g. user 'content-type' beside SDK
        # 'Content-Type'), and httpx 0.28 ships both raw header lines.
        base_headers: dict[str, str] = _ci_merge(
            self._config.extra_headers,
            extra_headers,
            headers,
        )

        for attempt in range(self._config.max_retries + 1):
            if self._auth:
                auth_headers = await self._auth.sign_request_async(method_upper, sign_path)
            else:
                auth_headers = {}
            # auth_headers keys are case-canonical (always uppercase
            # KALSHI-ACCESS-*) and base_headers is already case-deduped by
            # _ci_merge above, so a plain dict-unpack is safe here (#298).
            merged_headers = {**base_headers, **auth_headers}

            logger.debug(
                "Async request: %s %s (attempt %d/%d)",
                method_upper,
                path,
                attempt + 1,
                self._config.max_retries + 1,
            )

            try:
                response = await self._client.request(
                    method=method_upper,
                    url=request_url,
                    params=params,
                    json=json,
                    content=content,
                    headers=merged_headers,
                )
            except httpx.PoolTimeout as e:
                # #204: pool exhaustion never reached the wire — safe to retry
                # even for POST/DELETE.
                last_error = KalshiPoolExhaustedError(
                    f"Connection pool exhausted on {method_upper} {path}. "
                    f"Raise KalshiConfig.limits.max_connections."
                )
                if attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from None
                    logger.warning(
                        "Pool exhausted on %s %s, retrying in %.1fs",
                        method,
                        path,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise last_error from e
            except httpx.TimeoutException as e:
                # F-O-09: see sync transport above.
                last_error = KalshiTimeoutError(f"Request timed out: {method_upper} {path}")
                if method_upper in RETRYABLE_METHODS and attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from None
                    logger.warning("Timeout on %s %s, retrying in %.1fs", method, path, delay)
                    await asyncio.sleep(delay)
                    continue
                raise last_error from e
            except httpx.TransportError as e:
                # #240: see SyncTransport above for the retry rules.
                last_error = KalshiNetworkError(f"Network error: {method_upper} {path}")
                pre_wire = isinstance(e, httpx.ConnectError)
                idempotent = method_upper in RETRYABLE_METHODS
                if (idempotent or pre_wire) and attempt < self._config.max_retries:
                    delay = _compute_backoff(attempt, self._config)
                    if _would_exceed_budget(start, delay, total_timeout):
                        raise last_error from e
                    logger.warning(
                        "Network error on %s %s, retrying in %.1fs",
                        method,
                        path,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise last_error from e
            except httpx.HTTPError as e:
                raise KalshiError(f"HTTP error: {method_upper} {path}") from e

            logger.debug("Async response: %s %s → %d", method_upper, path, response.status_code)

            if response.is_success:
                return response

            error = _map_error(response)
            last_error = error

            should_retry = (
                response.status_code in RETRYABLE_STATUS_CODES
                and method_upper in RETRYABLE_METHODS
                and attempt < self._config.max_retries
            )

            if not should_retry:
                raise error

            # #321/#322: jittered Retry-After on any retryable status that
            # carries the header. See SyncTransport for the rationale.
            if error.retry_after is not None:
                floor = min(error.retry_after, self._config.retry_max_delay)
                delay = min(
                    floor + _compute_backoff(attempt, self._config),
                    self._config.retry_max_delay,
                )
            else:
                delay = _compute_backoff(attempt, self._config)

            if _would_exceed_budget(start, delay, total_timeout):
                raise error from None

            logger.warning(
                "%s %s returned %d, retrying in %.1fs (attempt %d/%d)",
                method_upper,
                path,
                response.status_code,
                delay,
                attempt + 1,
                self._config.max_retries,
            )
            await asyncio.sleep(delay)

        if last_error:
            raise last_error
        raise KalshiError("Max retries exhausted")

    async def close(self) -> None:
        """Close the underlying httpx async client. Idempotent (#301).

        #333: ``aclose()`` is awaited BEFORE ``_closed`` flips. If the
        surrounding task is cancelled at the ``await`` point (or aclose
        raises for any other reason) the flag stays ``False`` so a
        follow-up ``close()`` on the same instance actually drains the
        pool instead of returning a silent no-op. ``httpx.AsyncClient.
        aclose`` is itself idempotent, so the retried call is safe.
        """
        if self._closed:
            return
        await self._client.aclose()
        self._closed = True

    def clear_cookie(self, name: str) -> None:
        """Drop a cookie (all domains/paths) from the httpx jar.

        Used by the Klear session client to invalidate a stale ``session``
        cookie before a re-login, so a prior account's cookie is never replayed.
        """
        self._client.cookies.delete(name)
