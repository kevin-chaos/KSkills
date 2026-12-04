import asyncio
import hmac
import os
import secrets

from aiohttp import web
from filelock import FileLock
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout

from . import actions, downloads, extraction, javascript, login, media, screenshots
from .accounts import Accounts
from .exports import export
from .jobs import Jobs
from .protocol import BrowserError, failure, require, success
from .sessions import Sessions
from .snapshots import snapshot
from .storage import atomic_json


class Service:
    def __init__(self, home):
        self.home = home
        self.accounts = Accounts(home)
        self.sessions = Sessions(self.accounts)
        self.jobs = Jobs()
        self.stop = asyncio.Event()
        self.admin_lock = asyncio.Lock()

    async def dispatch(self, op, a):
        if op == "ping":
            return {"version": "0.1.0", "pid": os.getpid()}
        if op == "accounts":
            return self.accounts.list()
        if op == "account-add":
            return self.accounts.create(a["account"], a["label"], a["url"], a.get("alias"))
        if op == "open":
            async with self.admin_lock:
                return await self.sessions.create(
                    a.get("account"), a.get("task"), a.get("url"), a.get("headless", False), a.get("channel")
                )
        if op == "sessions":
            return [s.info() for s in self.sessions.items.values()]
        if op == "download-status":
            return self.jobs.get(a["job"])
        if op == "download-cancel":
            return await self.jobs.cancel(a["job"])
        if op == "stop":
            self.stop.set()
            return {"stopping": True}
        s = self.sessions.get(a["session"])
        async with s.lock:
            if op == "status":
                return s.info()
            if op == "close":
                require(
                    not self.jobs.active(s.id), "DOWNLOAD_BUSY", "Finish or cancel downloads before closing."
                )
                return await self.sessions.close(s.id)
            require(
                not (s.pending_js and not s.pending_js.done()),
                "JS_RUNNING",
                "Previous JavaScript is still running. Check status or close the session.",
            )
            if op == "login":
                require(
                    not self.jobs.active(s.id),
                    "DOWNLOAD_BUSY",
                    "Finish or cancel downloads before user control.",
                )
                return await login.begin(s, a.get("url"))
            if op == "resume":
                return await login.resume(s, self.accounts, a["confirm_account"])
            require(
                not s.paused,
                "USER_CONTROL",
                "User controls this session. Wait for confirmation, then resume.",
            )
            if op == "js":
                result = await javascript.execute(
                    s, a.get("script"), a.get("arg"), a.get("timeout_ms", 15000)
                )
            elif op == "snapshot":
                result = await snapshot(s)
            elif op == "extract":
                result = await extraction.extract(s, a.get("kind", "text"), a.get("selector"))
                if a.get("format"):
                    result = export(self.home, s, result, a["format"], a.get("filename"))
                elif len(str(result["content"])) > 30000:
                    saved = export(self.home, s, result)
                    result = {**saved, "preview": str(result["content"])[:30000], "truncated": True}
            elif op == "screenshot":
                clip = dict(zip(("x", "y", "width", "height"), a["clip"])) if a.get("clip") else None
                result = await screenshots.screenshot(
                    self.home, s, a.get("filename"), a.get("full_page", False), a.get("ref"), clip
                )
            elif op == "media-list":
                result = await media.list_media(s)
            elif op == "download":
                require(
                    bool(a.get("url")) != bool(a.get("ref")), "INVALID_ARGUMENT", "Use either url or ref."
                )
                if a.get("url"):
                    result = self.jobs.start(
                        s.id,
                        lambda r: downloads.direct(
                            self.home, s, a["url"], a.get("filename"), r, a.get("max_bytes", 1073741824)
                        ),
                    )
                else:
                    result = self.jobs.start(
                        s.id,
                        lambda r: downloads.browser_download(self.home, s, a["ref"], a.get("filename"), r),
                    )
            elif op == "media-download":
                require(
                    bool(a.get("url")) != bool(a.get("media")), "INVALID_ARGUMENT", "Use either url or media."
                )
                if a.get("media"):
                    require(a["media"] in s.media, "MEDIA_NOT_FOUND", "List media first.")
                url = a.get("url") or s.media[a["media"]]["url"]
                result = self.jobs.start(
                    s.id,
                    lambda r: media.download_media(
                        self.home,
                        s,
                        url,
                        r,
                        a.get("audio_only", False),
                        a.get("format"),
                        a.get("max_bytes", 1073741824),
                        a.get("timeout", 1800),
                    ),
                )
            else:
                result = await actions.action(s, op, a)
            try:
                await self.sessions.save(s)
            except Exception:
                s.persistence_error = "AUTH_SAVE_FAILED"
                result["warning"] = {
                    "code": "AUTH_SAVE_FAILED",
                    "operation_succeeded": True,
                    "message": "Operation succeeded but login state could not be saved. "
                    "Check keyring/disk; do not repeat the operation.",
                }
            return result


async def serve(home):
    runtime = home / "runtime"
    runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = FileLock(str(runtime / "server.lock"), timeout=0)
    with lock:
        service = Service(home)
        token = secrets.token_urlsafe(32)

        async def handle(request):
            # No CORS, no browser origins; token authenticates local CLI calls.
            if request.headers.get("Origin") or not hmac.compare_digest(
                request.headers.get("Authorization", ""), "Bearer " + token
            ):
                return web.json_response(
                    failure("UNAUTHORIZED", "Local authentication required."), status=403
                )
            payload = {}
            try:
                payload = await request.json()
                result = await service.dispatch(payload["command"], payload.get("args", {}))
                return web.json_response(success(result))
            except BrowserError as e:
                return web.json_response(failure(e.code, str(e), e.details))
            except PlaywrightTimeout:
                return web.json_response(
                    failure(
                        "BROWSER_TIMEOUT",
                        "Browser operation timed out. Inspect before retrying.",
                        {"stage": payload.get("command"), "operation_may_have_succeeded": True},
                    )
                )
            except PlaywrightError:
                return web.json_response(
                    failure(
                        "BROWSER_ERROR",
                        "Browser operation failed. Check browser installation, "
                        "session status and page state.",
                        {"stage": payload.get("command"), "operation_may_have_succeeded": True},
                    )
                )
            except (KeyError, TypeError, ValueError):
                return web.json_response(failure("INVALID_ARGUMENT", "Missing or invalid command arguments."))
            except Exception:
                return web.json_response(
                    failure("INTERNAL_ERROR", "Operation failed; check environment and session state.")
                )

        app = web.Application(client_max_size=1024 * 1024)
        app.router.add_post("/command", handle)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = runner.addresses[0][1]
        atomic_json(runtime / "server.json", {"port": port, "token": token, "pid": os.getpid()})

        async def checkpoint():
            while True:
                await asyncio.sleep(30)
                for s in list(service.sessions.items.values()):
                    try:
                        async with s.lock:
                            await service.sessions.save(s)
                    except Exception:
                        s.persistence_error = "AUTH_SAVE_FAILED"

        saver = asyncio.create_task(checkpoint())
        try:
            await service.stop.wait()
        finally:
            saver.cancel()
            await asyncio.gather(saver, return_exceptions=True)
            await service.jobs.shutdown()
            await service.sessions.shutdown()
            await runner.cleanup()
            (runtime / "server.json").unlink(missing_ok=True)
