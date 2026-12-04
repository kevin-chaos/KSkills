import asyncio
import uuid
from contextlib import suppress
from dataclasses import dataclass, field

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright

from .browsers import Browsers
from .protocol import BrowserError, require, web_url
from .storage import identifier


@dataclass
class Session:
    id: str
    account: str | None
    task: str
    context: object
    headless: bool
    page: object
    channel: str = "chromium"
    pending_js: asyncio.Task | None = None
    pages: dict = field(default_factory=dict)
    refs: dict = field(default_factory=dict)
    media: dict = field(default_factory=dict)
    paused: bool = False
    save_enabled: bool = False
    persistence_error: str | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def info(self):
        return {
            "session_id": self.id,
            "account_id": self.account,
            "task_id": self.task,
            "status": "USER_CONTROL" if self.paused else "READY",
            "headless": self.headless,
            "channel": self.channel,
            "javascript_running": bool(self.pending_js and not self.pending_js.done()),
            "persistence_error": self.persistence_error,
            "tabs": [
                {"tab_id": k, "url": p.url, "active": p == self.page}
                for k, p in self.pages.items()
                if not p.is_closed()
            ],
        }

    def register(self, page):
        tab = uuid.uuid4().hex[:10]
        self.pages[tab] = page
        page.on("framenavigated", lambda frame: self.clear_refs() if frame == page.main_frame else None)
        page.on("response", lambda response: self.capture(response))

    def clear_refs(self):
        handles = list(self.refs.values())
        self.refs.clear()
        if handles:
            asyncio.ensure_future(asyncio.gather(*(h.dispose() for h in handles), return_exceptions=True))

    def capture(self, response):
        content_type = response.headers.get("content-type", "").lower()
        if (
            content_type.startswith(("audio/", "video/"))
            or "mpegurl" in content_type
            or "dash+xml" in content_type
        ):
            if response.url not in [m["url"] for m in self.media.values()] and len(self.media) < 300:
                self.media[uuid.uuid4().hex[:10]] = {
                    "url": response.url,
                    "type": content_type,
                    "source": "network",
                }


class Sessions:
    def __init__(self, accounts):
        self.accounts = accounts
        self.items = {}
        self.playwright = None
        self.browser_manager = Browsers(accounts.home)

    async def create(self, account=None, task=None, url=None, headless=False, channel=None):
        require(
            channel in (None, "chromium", "chrome", "msedge"),
            "INVALID_CHANNEL",
            "Use chromium, chrome or msedge.",
        )
        require(
            not account or not any(s.account == account for s in self.items.values()),
            "ACCOUNT_BUSY",
            "This account already has an active session.",
        )
        record = self.accounts.get(account) if account else None
        state = self.accounts.state(account) if account else None
        target = web_url(url or record["entry_url"]) if url or record else None
        sid = uuid.uuid4().hex[:12]
        task = identifier(task or sid)
        if not self.playwright:
            try:
                self.playwright = await async_playwright().start()
            except (PlaywrightError, OSError):
                raise BrowserError(
                    "BROWSER_DRIVER_FAILED",
                    "Playwright driver could not start.",
                    {
                        "stage": "driver",
                        "session_created": False,
                        "operation_may_have_succeeded": False,
                    },
                ) from None
        browser, selected = await self.browser_manager.acquire(self.playwright, headless, channel)
        try:
            context = await browser.new_context(
                storage_state=state, accept_downloads=True, viewport={"width": 1280, "height": 900}
            )
        except PlaywrightError:
            raise BrowserError(
                "BROWSER_CONTEXT_FAILED",
                "Browser launched but session creation failed. Check browser status.",
                {
                    "stage": "context",
                    "channel": selected,
                    "session_created": False,
                    "operation_may_have_succeeded": False,
                },
            ) from None
        stage = "page"
        try:
            page = await context.new_page()
            s = Session(sid, account, task, context, headless, page, channel=selected)
            s.save_enabled = bool(state)
            s.register(page)
            context.on("page", s.register)
            context.set_default_timeout(15000)
            if target:
                stage = "navigation"
                await page.goto(target, wait_until="domcontentloaded")
            self.items[sid] = s
            return s.info()
        except PlaywrightError as error:
            code = "BROWSER_PAGE_FAILED"
            if stage == "navigation":
                code = (
                    "BROWSER_NAVIGATION_TIMEOUT"
                    if isinstance(error, PlaywrightTimeout)
                    else "BROWSER_NAVIGATION_FAILED"
                )
            raise BrowserError(
                code,
                f"Browser launched but initial {stage} failed; the new session was closed. "
                "Inspect website/network access separately from browser installation.",
                {
                    "stage": stage,
                    "channel": selected,
                    "session_created": False,
                    "operation_may_have_succeeded": stage == "navigation",
                },
            ) from None
        finally:
            if sid not in self.items:
                with suppress(PlaywrightError):
                    await context.close()

    def get(self, sid):
        require(sid in self.items, "SESSION_NOT_FOUND", "Unknown session; list sessions or create a new one.")
        return self.items[sid]

    async def save(self, s):
        if s.account and s.save_enabled and not s.paused and not (s.pending_js and not s.pending_js.done()):
            self.accounts.save(s.account, await s.context.storage_state(indexed_db=True))
            s.persistence_error = None

    async def close(self, sid):
        s = self.get(sid)
        try:
            await self.save(s)
        finally:
            await s.context.close()
            if s.pending_js:
                s.pending_js.cancel()
                await asyncio.gather(s.pending_js, return_exceptions=True)
            del self.items[sid]
        return {"closed": sid}

    async def shutdown(self):
        for sid in list(self.items):
            try:
                await self.close(sid)
            except Exception:
                pass
        await self.browser_manager.close()
        if self.playwright:
            await self.playwright.stop()
