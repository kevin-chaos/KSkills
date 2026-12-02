import pytest

from inbrowser.protocol import BrowserError


async def test_login_resume_persistence_and_isolation(service, site):
    for account in ("alice", "bob"):
        service.accounts.create(account, account, site)
    sid = (await service.dispatch("open", {"account": "alice", "headless": True}))["session_id"]
    s = service.sessions.get(sid)
    with pytest.raises(BrowserError, match="active session"):
        await service.dispatch("open", {"account": "alice", "headless": True})
    with pytest.raises(BrowserError, match="headed session"):
        await service.dispatch("login", {"session": sid})
    # Simulate the visible-window capability in CI, while exercising the actual login protocol.
    s.headless = False
    await service.dispatch("login", {"session": sid, "url": site + "/login?user=alice"})
    with pytest.raises(BrowserError, match="User controls"):
        await service.dispatch("snapshot", {"session": sid})
    with pytest.raises(BrowserError, match="Confirm"):
        await service.dispatch("resume", {"session": sid, "confirm_account": "bob"})
    assert service.accounts.state("alice") is None
    await service.dispatch("resume", {"session": sid, "confirm_account": "alice"})
    await s.page.evaluate("""async () => {
        localStorage.setItem('test-preference', 'preserved');
        await new Promise((resolve, reject) => {
            const req = indexedDB.open('login-state', 1);
            req.onupgradeneeded = () => req.result.createObjectStore('tokens');
            req.onerror = reject;
            req.onsuccess = () => {
                const db = req.result;
                const tx = db.transaction('tokens', 'readwrite');
                tx.objectStore('tokens').put('test-token', 'session');
                tx.oncomplete = () => { db.close(); resolve(); };
                tx.onerror = reject;
            };
        });
    }""")
    await service.dispatch("close", {"session": sid})
    for account, expected in (("alice", "alice"), ("bob", "anonymous")):
        current = (await service.dispatch("open", {"account": account, "headless": True}))["session_id"]
        result = await service.dispatch("snapshot", {"session": current})
        assert f"Hello {expected}" in result["text"]
        page = service.sessions.get(current).page
        preference = await page.evaluate("localStorage.getItem('test-preference')")
        assert preference == ("preserved" if account == "alice" else None)
    saved = service.accounts.state("alice")
    assert saved["origins"][0]["indexedDB"][0]["name"] == "login-state"


async def test_paused_close_does_not_overwrite_account(service, site):
    service.accounts.create("a", "A", site)
    original = {"cookies": [], "origins": []}
    service.accounts.save("a", original)
    sid = (await service.dispatch("open", {"account": "a", "headless": True}))["session_id"]
    s = service.sessions.get(sid)
    s.headless = False
    await service.dispatch("login", {"session": sid, "url": site + "/login?user=wrong"})
    await service.dispatch("close", {"session": sid})
    assert service.accounts.state("a") == original
