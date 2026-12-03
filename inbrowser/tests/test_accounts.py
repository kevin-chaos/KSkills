import json

import pytest
from cryptography.fernet import Fernet

from inbrowser.accounts import Accounts
from inbrowser.protocol import BrowserError
from inbrowser.storage import output_path


def test_encrypted_roundtrip_and_public_metadata(tmp_path):
    accounts = Accounts(tmp_path)
    accounts.create("work", "Work", "https://example.com", ["company"])
    state = {"cookies": [{"name": "token", "value": "SECRET-COOKIE"}], "origins": []}
    accounts.save("work", state)
    assert accounts.state("work") == state
    assert "SECRET-COOKIE" not in accounts.path("work").read_text()
    assert "storage_state_encrypted" not in json.dumps(accounts.list())
    assert accounts.list()[0]["has_login_state"]


def test_key_change_fails_closed(tmp_path, monkeypatch):
    accounts = Accounts(tmp_path)
    accounts.create("a", "A", "https://example.com")
    accounts.save("a", {"cookies": [], "origins": []})
    monkeypatch.setenv("INBROWSER_KEY", Fernet.generate_key().decode())
    with pytest.raises(BrowserError, match="cannot be decrypted"):
        accounts.state("a")


@pytest.mark.parametrize("name", ["../escape", "a/b", "a\\b", "CON", "x:stream", "..", "a."])
def test_output_paths_cannot_escape(tmp_path, name):
    with pytest.raises(BrowserError):
        output_path(tmp_path, "task", "downloads", name)


def test_account_id_and_duplicate(tmp_path):
    accounts = Accounts(tmp_path)
    with pytest.raises(BrowserError):
        accounts.create("../escape", "A", "https://example.com")
    accounts.create("a", "A", "https://example.com")
    with pytest.raises(BrowserError, match="already exists"):
        accounts.create("a", "B", "https://example.com")


def test_media_cookie_scope():
    from urllib.request import Request

    from inbrowser.downloads import cookie_jar

    jar = cookie_jar(
        [
            {
                "name": "token",
                "value": "secret",
                "domain": "example.com",
                "path": "/private",
                "secure": True,
                "expires": -1,
            }
        ]
    )
    for url, allowed in [
        ("https://example.com/private/file", True),
        ("https://sub.example.com/private/file", False),
        ("http://example.com/private/file", False),
        ("https://example.com/public", False),
        ("https://other.com/private/file", False),
    ]:
        request = Request(url)
        jar.add_cookie_header(request)
        assert bool(request.get_header("Cookie")) is allowed


def test_output_reservation_prevents_concurrent_overwrite(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    def reserve(_):
        try:
            return output_path(tmp_path, "task", "downloads", "same.txt")
        except BrowserError:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(8)))
    assert sum(result is not None for result in results) == 1


def test_default_data_directory_for_source_and_installed_package(tmp_path, monkeypatch):
    from inbrowser import storage

    monkeypatch.delenv("INBROWSER_HOME", raising=False)
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text("name: inbrowser")
    monkeypatch.setattr(storage, "__file__", str(skill / "src/storage.py"))
    assert storage.data_home() == skill / "data"
    monkeypatch.setattr(storage, "__file__", str(tmp_path / "site-packages/inbrowser/storage.py"))
    assert storage.data_home() == storage.Path.home() / ".inbrowser"
