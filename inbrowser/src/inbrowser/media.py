import asyncio
import importlib.util
import json
import sys
import uuid

import psutil

from .protocol import require, web_url
from .storage import output_path


async def list_media(s):
    elements = await s.page.locator(
        "audio,video,source"
    ).evaluate_all("""els => els.map(e => ({
        url:e.currentSrc || e.src, type:e.type || e.tagName.toLowerCase(), source:'dom'})).filter(e => e.url)""")
    for item in elements:
        if item["url"] not in [m["url"] for m in s.media.values()]:
            s.media[uuid.uuid4().hex[:10]] = item
    return {
        "media": [{"media_id": mid, **data} for mid, data in s.media.items()],
        "note": "Candidates only; blob URLs and DRM may not be downloadable.",
    }


def kill_tree(pid):
    try:
        parent = psutil.Process(pid)
        children = parent.children(recursive=True)
        for child in children:
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass
        parent.kill()
    except psutil.NoSuchProcess:
        pass


def directory_bytes(directory):
    size = 0
    for path in directory.rglob("*"):
        try:
            if path.is_file():
                size += path.stat().st_size
        except FileNotFoundError:
            # yt-dlp renames .part files while progress events are consumed.
            continue
    return size


async def download_media(
    home, s, url, record, audio_only=False, format=None, max_bytes=1073741824, timeout=1800
):
    web_url(url)
    require(
        importlib.util.find_spec("yt_dlp") is not None,
        "MEDIA_DEPENDENCY_MISSING",
        "Run scripts/install.py --media to install yt-dlp. FFmpeg is needed for merging.",
    )
    require(max_bytes > 0 and 0 < timeout <= 86400, "INVALID_ARGUMENT", "Invalid download limits.")
    marker = output_path(home, s.task, "downloads", f"media-{uuid.uuid4().hex[:12]}", directory_output=True)
    payload = {
        "url": url,
        "cookies": await s.context.cookies(),
        "template": str(marker / "%(id)s.%(ext)s"),
        "audio_only": audio_only,
        "format": format,
        "max_bytes": max_bytes,
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "inbrowser.media_worker",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    completed = False

    async def consume():
        process.stdin.write(json.dumps(payload).encode())
        await process.stdin.drain()
        process.stdin.close()
        async for line in process.stdout:
            event = json.loads(line)
            if "bytes" in event:
                record.update(event)
            require(
                directory_bytes(marker) <= max_bytes,
                "SIZE_LIMIT",
                "Media exceeds max-bytes.",
            )
        await process.wait()

    try:
        await asyncio.wait_for(consume(), timeout=timeout)
        files = [p for p in marker.iterdir() if p.is_file() and p.suffix not in (".part", ".ytdl", ".temp")]
        require(
            process.returncode == 0 and bool(files),
            "MEDIA_DOWNLOAD_FAILED",
            "Media download failed or was unsupported. Check site access, yt-dlp and FFmpeg.",
        )
        require(sum(p.stat().st_size for p in files) <= max_bytes, "SIZE_LIMIT", "Media exceeds max-bytes.")
        completed = True
        return {"files": [{"path": str(p), "bytes": p.stat().st_size} for p in files]}
    finally:
        if process.returncode is None:
            kill_tree(process.pid)
            await process.wait()
        if not completed:
            # This directory is freshly created for this job only.
            import shutil

            shutil.rmtree(marker)
