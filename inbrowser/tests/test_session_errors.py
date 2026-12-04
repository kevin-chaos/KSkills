from unittest.mock import AsyncMock, Mock

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout

from inbrowser.browsers import Browsers, launch_error
from inbrowser.protocol import BrowserError
from inbrowser.storage import atomic_json


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ("Executable doesn't exist at SECRET", "BROWSER_NOT_INSTALLED"),
        ("Missing X server or $DISPLAY SECRET", "BROWSER_DISPLAY_UNAVAILABLE"),
        ("Host system is missing dependencies SECRET", "BROWSER_DEPENDENCIES_MISSING"),
        ("Access is denied SECRET", "BROWSER_ACCESS_DENIED"),
        ("Target closed SECRET", "BROWSER_LAUNCH_FAILED"),
    ],
)
def test_launch_errors_are_actionable_and_sanitized(message, code):
    error = launch_error(PlaywrightError(message), False, "msedge")
    assert error.code == code
    assert "SECRET" not in str(error)
    assert error.details["stage"] == "launch"
    assert not error.details["operation_may_have_succeeded"]


def fake_browser():
    locator = Mock(fill=AsyncMock(), click=AsyncMock(), inner_text=AsyncMock(return_value="inbrowser-ready"))
    page = Mock(set_content=AsyncMock(), locator=Mock(return_value=locator), screenshot=AsyncMock())
    context = Mock(new_page=AsyncMock(return_value=page), close=AsyncMock())
    browser = Mock(
        new_context=AsyncMock(return_value=context), close=AsyncMock(), is_connected=Mock(return_value=True)
    )
    return browser, context, page


async def test_selection_reuses_local_and_cached_browser(tmp_path):
    browser, context, _ = fake_browser()
    launch = AsyncMock(side_effect=[PlaywrightError("Executable doesn't exist"), browser])
    pw = Mock(chromium=Mock(launch=launch))
    manager = Browsers(tmp_path)
    _, selected = await manager.acquire(pw)
    assert selected == "chrome"
    assert [c.kwargs["channel"] for c in launch.call_args_list] == ["msedge", "chrome"]
    assert manager.preferences() == {"headed": "chrome"}
    context.close.assert_awaited_once()
    await manager.acquire(pw)
    assert launch.await_count == 2
    await manager.close()
    browser.close.assert_awaited_once()


async def test_preferred_selection_is_mode_specific(tmp_path):
    atomic_json(tmp_path / "browser-selection.json", {"headed": "chromium", "headless": "chrome"})
    browser, _, _ = fake_browser()
    pw = Mock(chromium=Mock(launch=AsyncMock(return_value=browser)))
    manager = Browsers(tmp_path)
    await manager.acquire(pw, True)
    assert pw.chromium.launch.call_args.kwargs["channel"] == "chrome"
    assert manager.preferences()["headed"] == "chromium"
    await manager.close()


@pytest.mark.parametrize("explicit", [None, "msedge"])
async def test_selection_reports_all_attempts_or_explicit_failure(tmp_path, explicit):
    pw = Mock(chromium=Mock(launch=AsyncMock(side_effect=PlaywrightError("Executable doesn't exist SECRET"))))
    with pytest.raises(BrowserError) as caught:
        await Browsers(tmp_path).acquire(pw, channel=explicit)
    if explicit:
        assert caught.value.code == "BROWSER_NOT_INSTALLED"
        assert pw.chromium.launch.await_count == 1
    else:
        assert caught.value.code == "NO_USABLE_BROWSER"
        assert len(caught.value.details["attempts"]) == 3
        assert caught.value.details["chromium_install_recommended"]
    assert "SECRET" not in str(caught.value.details)


async def test_environment_blocker_does_not_recommend_download(tmp_path):
    pw = Mock(chromium=Mock(launch=AsyncMock(side_effect=PlaywrightError("Access is denied"))))
    with pytest.raises(BrowserError) as caught:
        await Browsers(tmp_path).acquire(pw)
    assert not caught.value.details["chromium_install_recommended"]


async def test_probe_failure_closes_candidate_and_does_not_persist(tmp_path):
    browser, context, page = fake_browser()
    page.screenshot.side_effect = PlaywrightTimeout("SECRET")
    pw = Mock(chromium=Mock(launch=AsyncMock(return_value=browser)))
    manager = Browsers(tmp_path)
    with pytest.raises(BrowserError, match="local page") as caught:
        await manager.acquire(pw, channel="chromium")
    assert caught.value.code == "BROWSER_PROBE_FAILED"
    context.close.assert_awaited_once()
    browser.close.assert_awaited_once()
    assert not manager.preferences()


@pytest.mark.parametrize(
    ("stage", "error", "code"),
    [
        ("new_context", PlaywrightError("SECRET"), "BROWSER_CONTEXT_FAILED"),
        ("goto", PlaywrightError("https://private/?token=SECRET"), "BROWSER_NAVIGATION_FAILED"),
        ("goto", PlaywrightTimeout("SECRET"), "BROWSER_NAVIGATION_TIMEOUT"),
    ],
)
async def test_open_failure_stage_and_cleanup(service, stage, error, code):
    page = Mock(goto=AsyncMock(), is_closed=Mock(return_value=False))
    context = Mock(new_page=AsyncMock(return_value=page), close=AsyncMock())
    browser = Mock(new_context=AsyncMock(return_value=context))
    service.sessions.playwright = Mock(stop=AsyncMock())
    service.sessions.browser_manager.acquire = AsyncMock(return_value=(browser, "chromium"))
    owner = {"new_context": browser, "goto": page}[stage]
    getattr(owner, stage).side_effect = error
    if stage == "goto":
        context.close.side_effect = PlaywrightError("already disconnected")
    with pytest.raises(BrowserError) as caught:
        await service.dispatch("open", {"url": "https://example.com"})
    assert caught.value.code == code
    assert "SECRET" not in str(caught.value)
    assert not service.sessions.items
    if stage == "goto":
        context.close.assert_awaited_once()
    getattr(owner, stage).side_effect = None
    context.close.side_effect = None
    result = await service.dispatch("open", {})
    assert result["session_id"] in service.sessions.items
