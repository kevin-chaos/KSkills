import asyncio
import uuid
from dataclasses import dataclass, field

from playwright.async_api import async_playwright

from .protocol import require, web_url
from .storage import identifier


@dataclass
class Session:
    id: str
    account: str | None
    task: str
    context: object
    headless: bool
    page: object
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
        self.browsers = {}

    async def create(self, account=None, task=None, url=None, headless=False, channel=None):
        require(channel in (None, "chrome", "msedge"), "INVALID_CHANNEL", "Use chromium, chrome or msedge.")
        require(
            not account or not any(s.account == account for s in self.items.values()),
            "ACCOUNT_BUSY",
            "This account already has an active session.",
        )
        record = self.accounts.get(account) if account else None
        state = self.accounts.state(account) if account else None
        if not self.playwright:
            self.playwright = await async_playwright().start()
        key = (headless, channel)
        if key not in self.browsers or not self.browsers[key].is_connected():
            self.browsers[key] = await self.playwright.chromium.launch(headless=headless, channel=channel)
        context = await self.browsers[key].new_context(
            storage_state=state, accept_downloads=True, viewport={"width": 1280, "height": 900}
        )
        sid = uuid.uuid4().hex[:12]
        try:
            task = identifier(task or sid)
            page = await context.new_page()
            s = Session(sid, account, task, context, headless, page)
            s.save_enabled = bool(state)
            s.register(page)
            context.on("page", s.register)
            context.set_default_timeout(15000)
            if url or record:
                await page.goto(web_url(url or record["entry_url"]), wait_until="domcontentloaded")
            self.items[sid] = s
            return s.info()
        except BaseException:
            await context.close()
            raise

    def get(self, sid):
        require(sid in self.items, "SESSION_NOT_FOUND", "Unknown session; list sessions or create a new one.")
        return self.items[sid]

    async def save(self, s):
        if s.account and s.save_enabled and not s.paused:
            self.accounts.save(s.account, await s.context.storage_state(indexed_db=True))
            s.persistence_error = None

    async def close(self, sid):
        s = self.get(sid)
        try:
            await self.save(s)
        finally:
            await s.context.close()
            del self.items[sid]
        return {"closed": sid}

    async def shutdown(self):
        for sid in list(self.items):
            try:
                await self.close(sid)
            except Exception:
                pass
        for browser in self.browsers.values():
            await browser.close()
        if self.playwright:
            await self.playwright.stop()
