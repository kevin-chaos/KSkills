from .protocol import require


async def begin(s, url=None):
    require(not s.headless, "HEADLESS_SESSION", "Create a headed session to let the user log in.")
    require(s.account, "NO_ACCOUNT", "Login persistence requires a named account.")
    s.paused = True
    s.save_enabled = False
    s.clear_refs()
    if url:
        from .protocol import web_url

        await s.page.goto(web_url(url), wait_until="domcontentloaded")
    await s.page.bring_to_front()
    return {
        "status": "LOGIN_REQUIRED",
        "session_id": s.id,
        "account_id": s.account,
        "message": "Ask the user to log in in the browser, verify the account, then resume.",
        "url": s.page.url,
    }


async def resume(s, accounts, confirmed_account):
    require(s.paused, "NOT_PAUSED", "Session is not under user control.")
    require(confirmed_account == s.account, "ACCOUNT_MISMATCH", "Confirm the actual logged-in account ID.")
    # Confirmation is supplied by the agent after the user verifies identity; no universal site detector exists.
    accounts.save(s.account, await s.context.storage_state(indexed_db=True))
    s.paused = False
    s.save_enabled = True
    s.persistence_error = None
    s.clear_refs()
    return s.info()
