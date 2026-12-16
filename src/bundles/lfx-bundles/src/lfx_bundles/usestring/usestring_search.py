"""Search the web with String."""

from __future__ import annotations

from lfx.custom.custom_component.component import Component
from lfx.io import DropdownInput, FloatInput, IntInput, MessageTextInput, Output, SecretStrInput
from lfx.log.logger import logger
from lfx.schema.data import Data
from lfx.schema.dataframe import DataFrame

from lfx_bundles.usestring.usestring_common import (
    API_KEY_INFO,
    DEFAULT_TIMEOUT_SECONDS,
    DOCUMENTATION_URL,
    StringAPIError,
    string_post,
)

ENGINES = ["google", "brave", "duckduckgo"]
DATE_RANGES = ["any", "hour", "day", "week", "month", "year"]
MAX_RESULTS_LIMIT = 300


class StringSearchComponent(Component):
    """Run a String web search and return one row per result."""

    display_name = "String Search"
    description = "Search the web with String Web Access and return the ranked results."
    documentation = f"{DOCUMENTATION_URL}/api-reference/search"
    icon = "String"
    name = "StringSearch"

    inputs = [
        SecretStrInput(
            name="api_key",
            display_name="String API Key",
            info=API_KEY_INFO,
            required=True,
        ),
        MessageTextInput(
            name="query",
            display_name="Search Query",
            info="The query to search the web for. Search operators such as site: and quoted phrases work.",
            required=True,
            tool_mode=True,
        ),
        DropdownInput(
            name="engine",
            display_name="Engine",
            info="The search engine to query.",
            options=ENGINES,
            value="google",
            advanced=True,
        ),
        IntInput(
            name="max_results",
            display_name="Max Results",
            info=(
                f"The number of results to return, from 1 to {MAX_RESULTS_LIMIT}. "
                "Google returns about 10 results per page, and each page is billed as one search."
            ),
            value=10,
            advanced=True,
        ),
        MessageTextInput(
            name="country",
            display_name="Country",
            info="Search as if from this country, as a two-letter code such as US or GB. Leave empty for US.",
            advanced=True,
        ),
        MessageTextInput(
            name="language",
            display_name="Language",
            info="The language of the results, as a language code such as en or pt-BR.",
            advanced=True,
        ),
        DropdownInput(
            name="date_range",
            display_name="Date Range",
            info="Only return pages published within this window. Google only.",
            options=DATE_RANGES,
            value="any",
            advanced=True,
        ),
        FloatInput(
            name="timeout",
            display_name="Timeout (seconds)",
            info="How long to wait for String to answer.",
            value=DEFAULT_TIMEOUT_SECONDS,
            advanced=True,
        ),
    ]

    outputs = [
        Output(display_name="Table", name="dataframe", method="search_dataframe"),
    ]

    def _payload(self, query: str) -> dict[str, object]:
        """Build the request body, sending optional filters only when they are set."""
        max_results = min(max(int(self.max_results or 1), 1), MAX_RESULTS_LIMIT)
        payload: dict[str, object] = {
            "query": query,
            "engine": str(self.engine or "google"),
            "searchCount": max_results,
        }
        country = str(self.country or "").strip()
        if country:
            payload["country"] = country.upper()
        language = str(self.language or "").strip()
        if language:
            payload["language"] = language
        date_range = str(self.date_range or "any")
        if date_range != "any":
            payload["dateRange"] = date_range
        return payload

    def search(self) -> list[Data]:
        """Return one ``Data`` per result, with the snippet (or the title) as ``text``."""
        query = str(self.query or "").strip()
        if not query:
            error = "Enter a search query."
            self.status = error
            return [Data(data={"error": error, "text": error})]

        try:
            response = string_post(
                "/v1/search",
                self._payload(query),
                api_key=self.api_key,
                timeout=float(self.timeout or DEFAULT_TIMEOUT_SECONDS),
            )
            try:
                body = response.json()
            except ValueError as exc:
                msg = "String API returned a search response that is not JSON."
                raise StringAPIError(msg) from exc
            results = body.get("results") if isinstance(body, dict) else None
            if not isinstance(results, list):
                msg = "String API returned a search response without a results list."
                raise StringAPIError(msg)
        except StringAPIError as exc:
            logger.error(str(exc))
            self.status = str(exc)
            return [Data(data={"error": str(exc), "text": str(exc)})]

        data = [
            Data(
                data={
                    **{key: value for key, value in item.items() if value is not None},
                    "text": str(item.get("snippet") or item.get("title") or ""),
                }
            )
            for item in results
            if isinstance(item, dict)
        ]
        self.status = data
        return data

    def search_dataframe(self) -> DataFrame:
        """Return the search results as a table, one row per result."""
        return DataFrame(self.search())
