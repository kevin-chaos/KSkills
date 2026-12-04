import asyncio

import pytest

from inbrowser.protocol import BrowserError


async def test_js_actions_arguments_and_refs(service, site):
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    snap = await service.dispatch("snapshot", {"session": sid})
    result = await service.dispatch(
        "js",
        {
            "session": sid,
            "script": """async value => {
        document.querySelector('input').value = value;
        document.querySelector('#change').click();
        return {text: document.querySelector('h1').innerText, value: document.querySelector('input').value};
    }""",
            "arg": "中文参数",
        },
    )
    assert result == {"value": {"text": "Changed", "value": "中文参数"}, "untrusted_content": True}
    with pytest.raises(BrowserError) as caught:
        await service.dispatch("click", {"session": sid, "ref": snap["elements"][0]["ref"]})
    assert caught.value.code == "STALE_REF"
    assert (await service.dispatch("js", {"session": sid, "script": "() => undefined"}))["value"] is None
    s = service.sessions.get(sid)
    s.paused = True
    with pytest.raises(BrowserError) as caught:
        await service.dispatch("js", {"session": sid, "script": "1"})
    assert caught.value.code == "USER_CONTROL"


async def test_js_timeout_keeps_session_guarded_until_done(service, site):
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    with pytest.raises(BrowserError) as caught:
        await service.dispatch(
            "js", {"session": sid, "script": "() => new Promise(() => {})", "timeout_ms": 10}
        )
    assert caught.value.code == "JS_TIMEOUT"
    assert caught.value.details["operation_may_have_succeeded"]
    assert (await service.dispatch("status", {"session": sid}))["javascript_running"]
    with pytest.raises(BrowserError) as caught:
        await service.dispatch("snapshot", {"session": sid})
    assert caught.value.code == "JS_RUNNING"
    # Even a confirmed account must be closable without waiting for JS/storage_state.
    s = service.sessions.get(sid)
    s.account = "pending-account"
    s.save_enabled = True
    await asyncio.wait_for(service.dispatch("close", {"session": sid}), 5)
    assert sid not in service.sessions.items


async def test_js_late_completion_unblocks_and_errors_are_sanitized(service, site):
    sid = (await service.dispatch("open", {"url": site, "headless": True}))["session_id"]
    with pytest.raises(BrowserError, match="still be running"):
        await service.dispatch(
            "js", {"session": sid, "script": "() => new Promise(r => setTimeout(r, 150))", "timeout_ms": 1}
        )
    await asyncio.wait_for(asyncio.shield(service.sessions.get(sid).pending_js), 5)
    assert not (await service.dispatch("status", {"session": sid}))["javascript_running"]
    with pytest.raises(BrowserError) as caught:
        await service.dispatch("js", {"session": sid, "script": '() => {throw Error("PRIVATE_TOKEN")} '})
    assert caught.value.code == "JS_EXECUTION_FAILED"
    assert "PRIVATE_TOKEN" not in str(caught.value)
    assert (await service.dispatch("js", {"session": sid, "script": "1+2"}))["value"] == 3
