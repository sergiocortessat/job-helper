"""Conexión al Chrome de la persona por CDP. Nunca lanza ni cierra un navegador."""

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Playwright

from job_helper.shared.errors import BrowserUnavailableError

DEFAULT_CDP_URL = "http://127.0.0.1:9222"


def connect(playwright: Playwright, cdp_url: str = DEFAULT_CDP_URL) -> Page:
    """Se conecta por CDP y abre una pestaña nueva en el contexto de la sesión ya iniciada.

    No cierra el navegador ni el contexto: son de la persona.
    """
    try:
        browser = playwright.chromium.connect_over_cdp(cdp_url)
    except PlaywrightError as error:
        raise BrowserUnavailableError(cdp_url, str(error)) from error
    if not browser.contexts:
        raise BrowserUnavailableError(cdp_url, "Chrome no tiene ningún contexto abierto")
    return browser.contexts[0].new_page()
