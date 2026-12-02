import asyncio
from pathlib import Path

import pytest

from inbrowser.protocol import BrowserError


async def finished(service, jid):
    for _ in range(200):
        status = service.jobs.get(jid)
        if status["status"] not in ("RUNNING", "QUEUED"):
            return status
        await asyncio.sleep(0.1)
    raise AssertionError("Download did not finish")


async def test_authenticated_direct_browser_and_limits(service, site):
    sid = (await service.dispatch("open", {"url": site + "/login", "headless": True}))["session_id"]
    a = {"session": sid}
    job = await service.dispatch("download", {**a, "url": site + "/redirect", "filename": "private.txt"})
    result = await finished(service, job["job_id"])
    assert result["status"] == "COMPLETED", result
    assert Path(result["result"]["path"]).read_bytes() == b"private content"
    job = await service.dispatch("download", {**a, "url": site + "/file", "max_bytes": 1})
    result = await finished(service, job["job_id"])
    assert result["error"]["code"] == "SIZE_LIMIT"
    await service.dispatch("navigate", {**a, "url": site})
    snap = await service.dispatch("snapshot", a)
    ref = next(e["ref"] for e in snap["elements"] if e["name"] == "Download")
    job = await service.dispatch("download", {**a, "ref": ref})
    result = await finished(service, job["job_id"])
    assert result["status"] == "COMPLETED", result
    assert Path(result["result"]["path"]).read_bytes() == b"downloaded content"


async def test_cancel_and_close_guard(service, site):
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    job = await service.dispatch("download", {"session": sid, "url": site + "/slow"})
    with pytest.raises(BrowserError, match="cancel downloads"):
        await service.dispatch("close", {"session": sid})
    await asyncio.sleep(0.1)
    cancelled = await service.dispatch("download-cancel", {"job": job["job_id"]})
    assert cancelled["status"] == "CANCELLED"
    assert not list(service.home.rglob("*.part"))
    await service.dispatch("close", {"session": sid})


async def test_media_discovery_and_download(service, site):
    pytest.importorskip("yt_dlp")
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    discovered = await service.dispatch("media-list", {"session": sid})
    candidate = next(m for m in discovered["media"] if m["url"].endswith("audio.wav"))
    job = await service.dispatch("media-download", {"session": sid, "media": candidate["media_id"]})
    result = await finished(service, job["job_id"])
    assert result["status"] == "COMPLETED", result
    assert Path(result["result"]["files"][0]["path"]).read_bytes().startswith(b"RIFF")
