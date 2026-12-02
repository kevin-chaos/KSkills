from pathlib import Path

import pytest

from inbrowser.protocol import BrowserError


async def test_interaction_extraction_screenshots_and_tabs(service, site):
    opened = await service.dispatch("open", {"url": site, "headless": True})
    sid = opened["session_id"]
    a = {"session": sid}
    shot = await service.dispatch("snapshot", a)
    assert "Hello anonymous" in shot["text"]
    button = next(e["ref"] for e in shot["elements"] if e["name"] == "Change")
    picture = await service.dispatch("screenshot", {**a, "ref": button})
    assert Path(picture["path"]).read_bytes().startswith(b"\x89PNG")
    await service.dispatch("click", {**a, "ref": button})
    with pytest.raises(BrowserError, match="new snapshot"):
        await service.dispatch("click", {**a, "ref": button})
    content = await service.dispatch("extract", a)
    assert "Changed" in content["content"]
    table = await service.dispatch("extract", {**a, "kind": "tables"})
    assert table["content"] == [[["Name"], ["Alice"]]]
    exported = await service.dispatch("extract", {**a, "format": "md"})
    assert "Changed" in Path(exported["path"]).read_text(encoding="utf-8")
    full = await service.dispatch("screenshot", {**a, "full_page": True})
    assert full["height"] > 900
    clip = await service.dispatch("screenshot", {**a, "clip": [0, 0, 100, 120]})
    assert (clip["width"], clip["height"]) == (100, 120)
    tabs = await service.dispatch("tab-new", {**a, "url": site + "/page2"})
    assert len(tabs["tabs"]) == 2
    await service.dispatch("tab-close", a)
    await service.dispatch("close", a)
    assert not service.sessions.items


async def test_detached_ref_and_input_value_not_exposed(service, site):
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    a = {"session": sid}
    snap = await service.dispatch("snapshot", a)
    field = next(e["ref"] for e in snap["elements"] if e["name"] == "Message")
    await service.dispatch("fill", {**a, "ref": field, "text": "sensitive-input"})
    snap = await service.dispatch("snapshot", a)
    assert "sensitive-input" not in str(snap)
    ref = next(e["ref"] for e in snap["elements"] if e["name"] == "Change")
    await service.sessions.get(sid).page.locator("#change").evaluate("el => el.remove()")
    with pytest.raises(BrowserError, match="detached"):
        await service.dispatch("click", {**a, "ref": ref})
