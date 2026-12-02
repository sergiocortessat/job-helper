"""Tests de `infrastructure/linkedin/session.py` con un Playwright falso."""

from typing import Any

import pytest
from playwright.sync_api import Error as PlaywrightError

from job_helper.infrastructure.linkedin.session import DEFAULT_CDP_URL, connect
from job_helper.shared.errors import BrowserUnavailableError


class FakePage:
    pass


class FakeContext:
    def __init__(self) -> None:
        self.pages_opened: list[FakePage] = []
        self.closed = False

    def new_page(self) -> FakePage:
        page = FakePage()
        self.pages_opened.append(page)
        return page

    def close(self) -> None:
        self.closed = True


class FakeBrowser:
    def __init__(self, contexts: list[FakeContext]) -> None:
        self.contexts = contexts
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FakeChromium:
    def __init__(self, browser: FakeBrowser | None, error: Exception | None = None) -> None:
        self._browser = browser
        self._error = error
        self.cdp_urls: list[str] = []

    def connect_over_cdp(self, url: str) -> FakeBrowser:
        self.cdp_urls.append(url)
        if self._error is not None:
            raise self._error
        assert self._browser is not None
        return self._browser

    def launch(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("connect no debe lanzar un navegador")

    def launch_persistent_context(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("connect no debe lanzar un contexto persistente")


class FakePlaywright:
    def __init__(self, chromium: FakeChromium) -> None:
        self.chromium = chromium


@pytest.mark.parametrize("url", [None, "http://127.0.0.1:9333"])
def test_connect_over_cdp(url: str | None) -> None:
    first, second = FakeContext(), FakeContext()
    browser = FakeBrowser([first, second])
    chromium = FakeChromium(browser)

    page = (
        connect(FakePlaywright(chromium))
        if url is None
        else connect(  # type: ignore[arg-type]
            FakePlaywright(chromium),  # type: ignore[arg-type]
            url,
        )
    )

    assert chromium.cdp_urls == [url or DEFAULT_CDP_URL]
    assert first.pages_opened == [page]
    assert second.pages_opened == []
    assert not browser.closed
    assert not first.closed
    assert not second.closed


def test_default_cdp_url() -> None:
    assert DEFAULT_CDP_URL == "http://127.0.0.1:9222"


def test_connect_browser_unavailable() -> None:
    cause = PlaywrightError("connection refused")
    chromium = FakeChromium(None, error=cause)

    with pytest.raises(BrowserUnavailableError) as info:
        connect(FakePlaywright(chromium), "http://127.0.0.1:9999")  # type: ignore[arg-type]

    assert info.value.__cause__ is cause


def test_connect_browser_without_contexts() -> None:
    browser = FakeBrowser([])
    chromium = FakeChromium(browser)

    with pytest.raises(BrowserUnavailableError):
        connect(FakePlaywright(chromium))  # type: ignore[arg-type]

    assert not browser.closed
