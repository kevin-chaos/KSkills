from datetime import datetime, timezone


async def extract(s, kind="text", selector=None):
    root = s.page.locator(selector or "body").first
    if kind == "text":
        content = await root.inner_text()
    elif kind == "links":
        content = await root.locator("a[href]").evaluate_all(
            "els => els.map(e => ({text:e.innerText,url:e.href}))"
        )
    else:
        content = await root.locator("table").evaluate_all(
            "els => els.map(t => [...t.rows].map(r => [...r.cells].map(c => c.innerText)))"
        )
    return {
        "url": s.page.url,
        "title": await s.page.title(),
        "account_id": s.account,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "content": content,
        "untrusted_content": True,
    }
