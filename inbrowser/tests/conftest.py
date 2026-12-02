import io
import wave

import pytest
import pytest_asyncio
from aiohttp import web
from cryptography.fernet import Fernet

from inbrowser.server import Service


@pytest.fixture(autouse=True)
def temporary_key(monkeypatch):
    monkeypatch.setenv("INBROWSER_KEY", Fernet.generate_key().decode())


@pytest_asyncio.fixture
async def service(tmp_path):
    instance = Service(tmp_path)
    yield instance
    await instance.jobs.shutdown()
    await instance.sessions.shutdown()


@pytest_asyncio.fixture
async def site():
    app = web.Application()

    async def index(request):
        user = request.cookies.get("user", "anonymous")
        return web.Response(
            text=f"""<!doctype html><title>Test page</title>
            <h1>Hello {user}</h1><input aria-label="Message"><button id="change"
            onclick="document.querySelector('h1').innerText='Changed'">Change</button>
            <a href="/file" download="sample.txt">Download</a>
            <a href="/page2" target="_blank">Popup</a>
            <table><tr><th>Name</th></tr><tr><td>Alice</td></tr></table>
            <audio src="/audio.wav" controls></audio>
            <div style="height:1400px">Long page</div>""",
            content_type="text/html",
        )

    async def login(request):
        user = request.query.get("user", "alice")
        response = web.Response(text=f"<title>Logged in</title><h1>{user}</h1>", content_type="text/html")
        response.set_cookie("user", user, httponly=True)
        return response

    async def file(request):
        return web.Response(
            body=b"downloaded content", headers={"Content-Disposition": 'attachment; filename="sample.txt"'}
        )

    async def protected(request):
        if request.cookies.get("user") != "alice":
            return web.Response(status=401)
        return web.Response(body=b"private content")

    async def audio(request):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(8000)
            wav.writeframes(b"\x00\x00" * 8000)
        return web.Response(body=buffer.getvalue(), content_type="audio/wav")

    async def redirect(request):
        raise web.HTTPFound("/private")

    async def slow(request):
        import asyncio

        response = web.StreamResponse()
        await response.prepare(request)
        try:
            for _ in range(100):
                await response.write(b"x" * 1024)
                await asyncio.sleep(0.05)
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        return response

    app.router.add_get("/", index)
    app.router.add_get("/page2", index)
    app.router.add_get("/login", login)
    app.router.add_get("/file", file)
    app.router.add_get("/private", protected)
    app.router.add_get("/redirect", redirect)
    app.router.add_get("/audio.wav", audio)
    app.router.add_get("/slow", slow)
    runner = web.AppRunner(app)
    await runner.setup()
    server = web.TCPSite(runner, "127.0.0.1", 0)
    await server.start()
    yield f"http://127.0.0.1:{runner.addresses[0][1]}"
    await runner.cleanup()
