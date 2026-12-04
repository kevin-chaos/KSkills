"""Browser selection and local verification shared by installation and normal opens."""

from contextlib import suppress

from filelock import FileLock
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout

from .protocol import BrowserError, failure
from .storage import atomic_json, read_json

CHANNELS = ("msedge", "chrome", "chromium")
INSTALLABLE = {"BROWSER_NOT_INSTALLED", "BROWSER_LAUNCH_FAILED", "BROWSER_LAUNCH_TIMEOUT"}


def launch_error(error, headless, channel, stage="launch"):
    # Raw Playwright logs may include private paths, environment variables or URLs.
    message = str(error).lower()
    code, fact = "BROWSER_LAUNCH_FAILED", "Browser launch failed; root cause is unknown."
    if stage == "probe":
        code, fact = "BROWSER_PROBE_FAILED", "Browser launched but local page verification failed."
    elif "executable doesn't exist" in message or ("distribution" in message and "not found" in message):
        code, fact = "BROWSER_NOT_INSTALLED", "Playwright could not find the requested browser executable."
    elif any(x in message for x in ("access is denied", "permission denied", "eacces")):
        code, fact = "BROWSER_ACCESS_DENIED", "The operating system reported access denied."
    elif any(x in message for x in ("no space left", "disk full", "not enough space on the disk")):
        code, fact = "BROWSER_DISK_FULL", "The operating system reported insufficient disk space."
    elif any(x in message for x in ("missing x server", "$display", "cannot open display")):
        code, fact = "BROWSER_DISPLAY_UNAVAILABLE", "The browser reported an unavailable display."
    elif "missing dependencies" in message or "error while loading shared libraries" in message:
        code, fact = "BROWSER_DEPENDENCIES_MISSING", "The browser reported missing system libraries."
    elif isinstance(error, PlaywrightTimeout):
        code, fact = "BROWSER_LAUNCH_TIMEOUT", "Browser launch did not finish within the time limit."
    return BrowserError(
        code,
        fact,
        {
            "stage": stage,
            "channel": channel,
            "headless": headless,
            "session_created": False,
            "operation_may_have_succeeded": False,
            "next_step": "Read references/installation.md; inspect evidence before repair.",
        },
    )


class Browsers:
    def __init__(self, home):
        self.path = home / "browser-selection.json"
        self.running = {}

    def preferences(self):
        try:
            value = read_json(self.path)
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def remember(self, headless, channel):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.path) + ".lock", timeout=5):
            prefs = self.preferences()
            prefs["headless" if headless else "headed"] = channel
            atomic_json(self.path, prefs)

    async def acquire(self, playwright, headless=False, channel=None):
        preferred = self.preferences().get("headless" if headless else "headed")
        candidates = (
            [channel]
            if channel
            else list(dict.fromkeys(([preferred] if preferred in CHANNELS else []) + list(CHANNELS)))
        )
        attempts = []
        for candidate in candidates:
            key = (headless, candidate)
            cached = self.running.get(key)
            if cached and cached.is_connected():
                return cached, candidate
            browser = None
            stage = "launch"
            try:
                browser = await playwright.chromium.launch(
                    headless=headless, channel=None if candidate == "chromium" else candidate, timeout=10000
                )
                stage = "probe"
                context = await browser.new_context()
                try:
                    page = await context.new_page()
                    page.set_default_timeout(5000)
                    await page.set_content(
                        '<input id="q"><button onclick="document.querySelector(\'h1\').textContent='
                        "document.querySelector('input').value\">Go</button><h1>Ready</h1>"
                    )
                    await page.locator("#q").fill("inbrowser-ready")
                    await page.locator("button").click()
                    if await page.locator("h1").inner_text() != "inbrowser-ready":
                        raise PlaywrightError("Local interaction verification failed")
                    await page.screenshot(timeout=5000)
                finally:
                    await context.close()
            except PlaywrightError as error:
                if browser:
                    with suppress(PlaywrightError):
                        await browser.close()
                diagnostic = launch_error(error, headless, candidate, stage)
                attempts.append(failure(diagnostic.code, str(diagnostic), diagnostic.details)["error"])
                if channel:
                    raise diagnostic from None
                continue
            except BaseException:
                if browser:
                    with suppress(PlaywrightError):
                        await browser.close()
                raise
            try:
                self.remember(headless, candidate)
            except (OSError, TimeoutError):
                await browser.close()
                raise BrowserError(
                    "BROWSER_SELECTION_SAVE_FAILED", "Cannot save browser selection."
                ) from None
            self.running[key] = browser
            return browser, candidate
        raise BrowserError(
            "NO_USABLE_BROWSER",
            "No browser passed local verification.",
            {
                "stage": "browser_selection",
                "headless": headless,
                "attempts": attempts,
                "session_created": False,
                "operation_may_have_succeeded": False,
                "chromium_install_recommended": bool(attempts)
                and all(a["code"] in INSTALLABLE for a in attempts),
                "next_step": "Read references/installation.md; obtain any required installation authorization.",
            },
        )

    async def close(self):
        for browser in self.running.values():
            with suppress(PlaywrightError):
                await browser.close()
        self.running.clear()


async def check(home, headless=False, channel=None):
    from playwright.async_api import async_playwright

    manager = Browsers(home)
    async with async_playwright() as playwright:
        try:
            _, selected = await manager.acquire(playwright, headless, channel)
            return {
                "verified": True,
                "channel": selected,
                "headless": headless,
                "checks": ["launch", "read", "fill", "click", "screenshot"],
                "user_visibility_confirmed": False,
            }
        finally:
            await manager.close()
