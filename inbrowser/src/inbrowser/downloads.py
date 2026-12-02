import http.cookiejar
import uuid

import httpx

from .protocol import require, web_url
from .snapshots import element
from .storage import output_path


def cookie_jar(cookies):
    jar = http.cookiejar.CookieJar(
        policy=http.cookiejar.DefaultCookiePolicy(
            strict_ns_domain=http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain
        )
    )
    for c in cookies:
        domain = c["domain"]
        jar.set_cookie(
            http.cookiejar.Cookie(
                version=0,
                name=c["name"],
                value=c["value"],
                port=None,
                port_specified=False,
                domain=domain,
                domain_specified=domain.startswith("."),
                domain_initial_dot=domain.startswith("."),
                path=c.get("path", "/"),
                path_specified=True,
                secure=c.get("secure", False),
                expires=int(c["expires"]) if c.get("expires", -1) > 0 else None,
                discard=c.get("expires", -1) <= 0,
                comment=None,
                comment_url=None,
                rest={},
            )
        )
    return jar


async def direct(home, s, url, filename, record, max_bytes=1073741824):
    web_url(url)
    require(max_bytes > 0, "INVALID_ARGUMENT", "max-bytes must be positive.")
    path = output_path(home, s.task, "downloads", filename or f"download-{uuid.uuid4().hex[:8]}.bin")
    part = path.with_name(path.name + ".part")
    # Browser resolves cookie scope for the exact URL. Redirects are handled separately and re-scoped.
    current = url
    completed = False
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
            for _ in range(11):
                cookies = await s.context.cookies([current])
                client.cookies.clear()
                client.cookies.update(cookie_jar(cookies))
                async with client.stream("GET", current) as response:
                    if response.is_redirect:
                        from urllib.parse import urljoin

                        current = web_url(urljoin(current, response.headers["location"]))
                        continue
                    require(
                        response.status_code < 400,
                        "HTTP_ERROR",
                        f"Server returned HTTP {response.status_code}.",
                    )
                    length = int(response.headers.get("content-length", 0))
                    require(length <= max_bytes, "SIZE_LIMIT", "Download exceeds max-bytes.")
                    with part.open("xb") as f:
                        async for chunk in response.aiter_bytes():
                            record["bytes"] += len(chunk)
                            require(record["bytes"] <= max_bytes, "SIZE_LIMIT", "Download exceeds max-bytes.")
                            f.write(chunk)
                    part.replace(path)
                    completed = True
                    return {"path": str(path), "bytes": path.stat().st_size}
            require(False, "TOO_MANY_REDIRECTS", "Download redirected too many times.")
    finally:
        part.unlink(missing_ok=True)
        if not completed:
            path.unlink(missing_ok=True)


async def browser_download(home, s, ref, filename, record):
    async with s.lock:
        require(not s.paused, "USER_CONTROL", "Resume before downloading.")
        async with s.page.expect_download(timeout=30000) as pending:
            await (await element(s, ref)).click()
        download = await pending.value
        path = output_path(home, s.task, "downloads", filename or download.suggested_filename)
        try:
            await download.save_as(str(path))
            require(not await download.failure(), "DOWNLOAD_FAILED", "Browser download failed.")
            record["bytes"] = path.stat().st_size
            return {"path": str(path), "bytes": record["bytes"]}
        except BaseException:
            await download.cancel()
            path.unlink(missing_ok=True)
            raise
        finally:
            s.clear_refs()
