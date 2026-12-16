"""Fetch a web page with String and return its content as markdown."""

from __future__ import annotations

from lfx.custom.custom_component.component import Component
from lfx.io import BoolInput, FloatInput, MessageTextInput, Output, SecretStrInput
from lfx.log.logger import logger
from lfx.schema.data import Data

from lfx_bundles.usestring.usestring_common import (
    API_KEY_INFO,
    DEFAULT_TIMEOUT_SECONDS,
    DOCUMENTATION_URL,
    StringAPIError,
    require_http_url,
    string_post,
)


class StringFetchComponent(Component):
    """Fetch one page through String.

    String loads the page on its own servers, rendering JavaScript when the page
    needs it, so this component only sends the URL to ``request.usestring.ai``
    and never opens a connection to the page itself.
    """

    display_name = "String Fetch"
    description = "Fetch a web page with String Web Access and return its content as markdown."
    documentation = f"{DOCUMENTATION_URL}/api-reference/fetch"
    icon = "String"
    name = "StringFetch"

    inputs = [
        SecretStrInput(
            name="api_key",
            display_name="String API Key",
            info=API_KEY_INFO,
            required=True,
        ),
        MessageTextInput(
            name="url",
            display_name="URL",
            info="The http(s) URL of the page to fetch.",
            required=True,
            tool_mode=True,
        ),
        BoolInput(
            name="main_content_only",
            display_name="Main Content Only",
            info="Remove navigation, sidebars and footers, and keep the page's main content.",
            value=False,
            advanced=True,
        ),
        MessageTextInput(
            name="country_code",
            display_name="Country",
            info="Load the page from this country, as a two-letter code such as US or GB. Leave empty for any.",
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
        Output(display_name="Page", name="page", method="fetch_page"),
    ]

    def fetch_page(self) -> Data:
        """Return the page as one ``Data`` with the markdown content as ``text``."""
        try:
            url = require_http_url(self.url)
            payload: dict[str, object] = {"url": url, "format": "markdown"}
            if self.main_content_only:
                payload["mainContentOnly"] = True
            country = str(self.country_code or "").strip()
            if country:
                payload["countryCode"] = country.upper()
            response = string_post(
                "/v1/fetch",
                payload,
                api_key=self.api_key,
                timeout=float(self.timeout or DEFAULT_TIMEOUT_SECONDS),
            )
        except StringAPIError as exc:
            logger.error(str(exc))
            self.status = str(exc)
            return Data(data={"error": str(exc), "text": str(exc)})

        # String answers 200 for any page it fetched; the page's own status is in x-status-code.
        status = response.headers.get("x-status-code", "")
        page = Data(
            data={
                "url": url,
                "status_code": int(status) if status.isdigit() else None,
                "text": response.text,
            }
        )
        self.status = page
        return page
