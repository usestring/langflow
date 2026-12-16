"""Shared HTTP plumbing for the String components.

String Web Access is a web search and page fetch API for AI agents. Both
components call the fixed host ``https://request.usestring.ai`` with the API key
as a Bearer token. String loads each page on its own servers, so Langflow only
sends the query or the URL and never connects to the page itself.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

API_BASE_URL = "https://request.usestring.ai"
DOCUMENTATION_URL = "https://usestring.ai/docs"
DEFAULT_TIMEOUT_SECONDS = 120.0

API_KEY_INFO = "Your String API key. Create one at https://portal.usestring.ai."  # pragma: allowlist secret

# Upper bound on the response text echoed into an error message.
_ERROR_DETAIL_LIMIT = 300
_STATUS_LABELS = {
    401: "String rejected the API key (401)",
    429: "String rate limit or plan quota exceeded (429)",
}


class StringAPIError(Exception):
    """A String request failed; the message is safe to show in the component output."""


def secret_value(value: Any) -> str:
    """Unwrap a ``SecretStr``-like value into a stripped plain string (empty when unset)."""
    if hasattr(value, "get_secret_value"):
        value = value.get_secret_value()
    return str(value or "").strip()


def require_http_url(value: Any) -> str:
    """Return the stripped URL, or raise when it is not an absolute http(s) URL."""
    url = str(value or "").strip()
    try:
        parsed = urlsplit(url)
        valid = parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except ValueError:  # e.g. an unmatched bracket in the host
        valid = False
    if not valid:
        msg = f"Enter an absolute http(s) URL, such as https://example.com; got {url!r}."
        raise StringAPIError(msg)
    return url


def _redact(text: str, api_key: str) -> str:
    """Replace the API key in text with ***."""
    return text.replace(api_key, "***") if api_key else text


def _error_detail(response: httpx.Response) -> str:
    """Pull the human-readable message out of an error response."""
    try:
        body = response.json()
    except ValueError:
        return response.text.strip()
    if not isinstance(body, dict):
        return ""
    return str(body.get("message") or body.get("error") or "")


def _error_message(response: httpx.Response, api_key: str) -> str:
    """Build a short, key-free error message from a failed API response."""
    # Redact before truncating, so a key cut at the limit cannot leak in part.
    detail = _redact(_error_detail(response), api_key)[:_ERROR_DETAIL_LIMIT]
    label = _STATUS_LABELS.get(response.status_code, f"String API error ({response.status_code})")
    return f"{label}: {detail}" if detail else label


def string_post(path: str, payload: dict[str, Any], *, api_key: Any, timeout: float) -> httpx.Response:
    """POST ``payload`` as JSON to a String endpoint and return the successful response.

    Raises:
        StringAPIError: On a missing key, a transport error, or a non-2xx status.
    """
    key = secret_value(api_key)
    if not key:
        msg = "Enter a String API key. Create one at https://portal.usestring.ai."
        raise StringAPIError(msg)
    headers = {"Authorization": f"Bearer {key}"}
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.request("POST", f"{API_BASE_URL}{path}", json=payload, headers=headers)
    except httpx.TimeoutException as exc:
        msg = f"String request timed out after {timeout:g} seconds."
        raise StringAPIError(msg) from exc
    except httpx.RequestError as exc:
        msg = f"Could not reach the String API: {type(exc).__name__}: {_redact(str(exc), key)}"
        raise StringAPIError(msg) from exc
    if not response.is_success:
        raise StringAPIError(_error_message(response, key))
    return response
