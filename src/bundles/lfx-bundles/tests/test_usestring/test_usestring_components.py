"""Unit tests for the String components with mocked HTTP calls.

Requests are intercepted at ``httpx.Client.request``, so the tests exercise the
real endpoint, headers, payloads and error handling of the client.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import httpx
import pytest
from lfx.custom.custom_component.component import Component
from lfx_bundles.usestring.usestring_common import API_BASE_URL
from lfx_bundles.usestring.usestring_fetch import StringFetchComponent
from lfx_bundles.usestring.usestring_search import StringSearchComponent

# Placeholder credential for the mocked API (not a real key).
API_KEY = "test-string-api-key-placeholder"  # pragma: allowlist secret

SEARCH_RESULTS = [
    {
        "position": 1,
        "title": "Langflow",
        "url": "https://www.langflow.org/",
        "displayUrl": "https://www.langflow.org",
        "snippet": "Langflow is a low-code tool for building AI agents.",
        "source": None,
    },
    {"position": 2, "title": "Only a title", "url": "https://example.com/", "snippet": ""},
]


def _response(
    status_code: int = 200,
    *,
    json_body: Any = None,
    text: str | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    request = httpx.Request("POST", API_BASE_URL)
    if text is not None:
        return httpx.Response(status_code, text=text, headers=headers, request=request)
    return httpx.Response(status_code, json=json_body, headers=headers, request=request)


def _search(**values) -> StringSearchComponent:
    component = StringSearchComponent()
    component.set(**{"api_key": API_KEY, "query": "langflow agents", **values})
    return component


def _fetch(**values) -> StringFetchComponent:
    component = StringFetchComponent()
    component.set(**{"api_key": API_KEY, "url": "https://www.langflow.org/", **values})
    return component


@pytest.mark.unit
@pytest.mark.parametrize("component_class", [StringSearchComponent, StringFetchComponent])
def test_input_names_do_not_shadow_component_attributes(component_class: type[Component]) -> None:
    shadowed = [inp.name for inp in component_class.inputs if hasattr(Component, inp.name)]
    assert not shadowed, f"{component_class.__name__} inputs shadow Component attributes: {shadowed}"


@pytest.mark.unit
@pytest.mark.parametrize("component_class", [StringSearchComponent, StringFetchComponent])
def test_metadata(component_class: type[Component]) -> None:
    component = component_class()
    assert component.icon == "String"
    assert component.documentation.startswith("https://usestring.ai/docs")
    api_key = next(inp for inp in component_class.inputs if inp.name == "api_key")
    assert api_key.required is True


@pytest.mark.unit
class TestStringSearch:
    def test_search_posts_the_query_with_a_bearer_key(self) -> None:
        with patch("httpx.Client.request", return_value=_response(json_body={"results": SEARCH_RESULTS})) as request:
            data = _search(api_key=f"  {API_KEY}  ").search()

        method, url = request.call_args.args
        assert method == "POST"
        assert url == f"{API_BASE_URL}/v1/search"
        assert request.call_args.kwargs["headers"] == {"Authorization": f"Bearer {API_KEY}"}
        assert request.call_args.kwargs["json"] == {"query": "langflow agents", "engine": "google", "searchCount": 10}
        assert [item.text for item in data] == [SEARCH_RESULTS[0]["snippet"], "Only a title"]
        assert data[0].data["url"] == "https://www.langflow.org/"
        assert "source" not in data[0].data

    def test_optional_filters_are_sent(self) -> None:
        component = _search(engine="brave", country=" gb ", language="en", date_range="week")
        with patch("httpx.Client.request", return_value=_response(json_body={"results": []})) as request:
            component.search()

        assert request.call_args.kwargs["json"] == {
            "query": "langflow agents",
            "engine": "brave",
            "searchCount": 10,
            "country": "GB",
            "language": "en",
            "dateRange": "week",
        }

    @pytest.mark.parametrize(("max_results", "expected"), [(0, 1), (-5, 1), (25, 25), (500, 300)])
    def test_max_results_is_clamped_to_the_api_range(self, max_results: int, expected: int) -> None:
        with patch("httpx.Client.request", return_value=_response(json_body={"results": []})) as request:
            _search(max_results=max_results).search()

        assert request.call_args.kwargs["json"]["searchCount"] == expected

    def test_zero_results_is_an_empty_list(self) -> None:
        with patch("httpx.Client.request", return_value=_response(json_body={"results": [], "zeroResults": True})):
            data = _search().search()

        assert data == []

    def test_empty_query_makes_no_request(self) -> None:
        with patch("httpx.Client.request") as request:
            data = _search(query="   ").search()

        request.assert_not_called()
        assert data[0].data["error"] == "Enter a search query."

    def test_missing_api_key_makes_no_request(self) -> None:
        with patch("httpx.Client.request") as request:
            data = _search(api_key="").search()

        request.assert_not_called()
        assert data[0].data["error"].startswith("Enter a String API key.")

    def test_invalid_key_error_is_labelled(self) -> None:
        body = {"error": "Invalid API key", "code": "invalid_api_key"}
        with patch("httpx.Client.request", return_value=_response(401, json_body=body)):
            data = _search().search()

        assert data[0].data["error"] == "String rejected the API key (401): Invalid API key"

    def test_rate_limit_error_is_returned_and_key_is_redacted(self) -> None:
        body = {"error": "Too Many Requests", "message": f"Quota exceeded for {API_KEY}"}
        with patch("httpx.Client.request", return_value=_response(429, json_body=body)):
            data = _search().search()

        error = data[0].data["error"]
        assert error.startswith("String rate limit or plan quota exceeded (429)")
        assert API_KEY not in error

    def test_key_cut_at_the_detail_limit_is_still_redacted(self) -> None:
        # The key straddles the 300-character cap on the echoed detail.
        body = {"message": "x" * 290 + API_KEY}
        with patch("httpx.Client.request", return_value=_response(500, json_body=body)):
            data = _search().search()

        assert API_KEY[:10] not in data[0].data["error"]

    def test_non_json_response_is_an_error(self) -> None:
        with patch("httpx.Client.request", return_value=_response(text="<html>bad gateway</html>")):
            data = _search().search()

        assert "not JSON" in data[0].data["error"]

    def test_response_without_results_list_is_an_error(self) -> None:
        with patch("httpx.Client.request", return_value=_response(json_body={"organic": []})):
            data = _search().search()

        assert "without a results list" in data[0].data["error"]

    def test_timeout_is_an_error(self) -> None:
        with patch("httpx.Client.request", side_effect=httpx.ReadTimeout("slow")):
            data = _search(timeout=2.5).search()

        assert data[0].data["error"] == "String request timed out after 2.5 seconds."

    def test_unreachable_api_is_an_error(self) -> None:
        with patch("httpx.Client.request", side_effect=httpx.ConnectError("connection refused")):
            data = _search().search()

        assert data[0].data["error"].startswith("Could not reach the String API: ConnectError")

    def test_dataframe_output_has_one_row_per_result(self) -> None:
        with patch("httpx.Client.request", return_value=_response(json_body={"results": SEARCH_RESULTS})):
            frame = _search().search_dataframe()

        assert len(frame) == len(SEARCH_RESULTS)
        assert list(frame["url"]) == [item["url"] for item in SEARCH_RESULTS]


@pytest.mark.unit
class TestStringFetch:
    def test_fetch_asks_for_markdown(self) -> None:
        markdown = "# Langflow\n\nBuild agents."
        response = _response(text=markdown, headers={"x-status-code": "200", "content-type": "text/markdown"})
        with patch("httpx.Client.request", return_value=response) as request:
            page = _fetch().fetch_page()

        method, url = request.call_args.args
        assert method == "POST"
        assert url == f"{API_BASE_URL}/v1/fetch"
        assert request.call_args.kwargs["headers"] == {"Authorization": f"Bearer {API_KEY}"}
        assert request.call_args.kwargs["json"] == {"url": "https://www.langflow.org/", "format": "markdown"}
        assert page.text == markdown
        assert page.data == {"url": "https://www.langflow.org/", "status_code": 200, "text": markdown}

    def test_destination_status_is_reported_with_the_page(self) -> None:
        response = _response(text="# Not found", headers={"x-status-code": "404"})
        with patch("httpx.Client.request", return_value=response):
            page = _fetch().fetch_page()

        assert page.text == "# Not found"
        assert page.data["status_code"] == 404

    def test_missing_status_header_is_none(self) -> None:
        with patch("httpx.Client.request", return_value=_response(text="plain text")):
            page = _fetch().fetch_page()

        assert page.data["status_code"] is None

    def test_options_are_sent_only_when_set(self) -> None:
        with patch("httpx.Client.request", return_value=_response(text="")) as request:
            _fetch(main_content_only=True, country_code=" de ").fetch_page()

        assert request.call_args.kwargs["json"] == {
            "url": "https://www.langflow.org/",
            "format": "markdown",
            "mainContentOnly": True,
            "countryCode": "DE",
        }

    @pytest.mark.parametrize(
        "url", ["", "example.com", "file:///etc/passwd", "ftp://example.com/x", "https://[example"]
    )
    def test_rejects_non_http_urls_without_a_request(self, url: str) -> None:
        with patch("httpx.Client.request") as request:
            page = _fetch(url=url).fetch_page()

        request.assert_not_called()
        assert "absolute http(s) URL" in page.data["error"]

    def test_missing_api_key_makes_no_request(self) -> None:
        with patch("httpx.Client.request") as request:
            page = _fetch(api_key="   ").fetch_page()

        request.assert_not_called()
        assert page.data["error"].startswith("Enter a String API key.")

    def test_refused_destination_is_an_error(self) -> None:
        body = {"error": "Forbidden", "statusCode": 403, "message": "The target domain is not allowed."}
        with patch("httpx.Client.request", return_value=_response(403, json_body=body)):
            page = _fetch().fetch_page()

        assert page.data["error"] == "String API error (403): The target domain is not allowed."

    def test_unreachable_api_is_an_error(self) -> None:
        with patch("httpx.Client.request", side_effect=httpx.ConnectError("connection refused")):
            page = _fetch().fetch_page()

        assert page.data["error"].startswith("Could not reach the String API: ConnectError")
