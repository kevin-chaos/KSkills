import uuid


async def snapshot(s):
    s.clear_refs()
    prefix = uuid.uuid4().hex[:8]
    elements = []
    locator = s.page.locator(
        "a,button,input,textarea,select,[role=button],[role=link],[contenteditable=true]"
    )
    count = await locator.count()
    for i in range(min(count, 500)):
        item = locator.nth(i)
        if not await item.is_visible():
            continue
        handle = await item.element_handle()
        if not handle:
            continue
        details = await handle.evaluate("""el => ({tag:el.tagName.toLowerCase(),
            role:el.getAttribute('role'), type:el.getAttribute('type'),
            name:el.getAttribute('aria-label') || el.getAttribute('placeholder') ||
                 (el.innerText || '').slice(0,160), href:el.getAttribute('href')})""")
        ref = f"{prefix}-{i}"
        s.refs[ref] = handle
        elements.append({"ref": ref, **details})
    text = await s.page.locator("body").inner_text()
    return {
        "url": s.page.url,
        "title": await s.page.title(),
        "text": text[:30000],
        "truncated": len(text) > 30000,
        "elements": elements,
        "elements_truncated": count > 500,
        "untrusted_content": True,
    }


async def element(s, ref):
    from .protocol import require

    handle = s.refs.get(ref)
    require(handle is not None, "STALE_REF", "Take a new snapshot before using this element.")
    require(
        await handle.evaluate("el => el.isConnected"), "STALE_REF", "Element detached; take a new snapshot."
    )
    return handle
