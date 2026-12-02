import uuid

from .protocol import require
from .snapshots import element
from .storage import output_path


async def screenshot(home, s, filename=None, full_page=False, ref=None, clip=None):
    require(
        sum(bool(v) for v in (full_page, ref, clip)) <= 1,
        "INVALID_ARGUMENT",
        "Choose one of full-page, ref or clip.",
    )
    path = output_path(home, s.task, "screenshots", filename or f"shot-{uuid.uuid4().hex[:8]}.png")
    try:
        require(path.suffix.lower() == ".png", "INVALID_FILENAME", "Screenshots use .png.")
        if ref:
            await (await element(s, ref)).screenshot(path=str(path), type="png")
        else:
            await s.page.screenshot(path=str(path), type="png", full_page=full_page, clip=clip)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    import struct

    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    return {"path": str(path), "width": width, "height": height, "url": s.page.url}
