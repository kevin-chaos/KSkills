import json
from datetime import datetime, timezone

from filelock import FileLock

from .credentials import Vault
from .protocol import require, web_url
from .storage import atomic_json, identifier, read_json


class Accounts:
    def __init__(self, home):
        self.home = home
        self.directory = home / "accounts"
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.vault = Vault(home)

    def path(self, account):
        return self.directory / f"{identifier(account)}.json"

    def get(self, account):
        path = self.path(account)
        require(path.exists(), "ACCOUNT_NOT_FOUND", "Unknown account ID.")
        return read_json(path)

    @staticmethod
    def public(record):
        return {k: v for k, v in record.items() if k != "storage_state_encrypted"}

    def list(self):
        return [self.public(read_json(p)) for p in sorted(self.directory.glob("*.json"))]

    def create(self, account, label, url, aliases=None):
        path = self.path(account)
        with FileLock(str(path) + ".lock"):
            require(not path.exists(), "ACCOUNT_EXISTS", "Account ID already exists.")
            record = {
                "schema_version": 1,
                "account_id": account,
                "label": label,
                "entry_url": web_url(url),
                "aliases": aliases or [],
                "has_login_state": False,
            }
            atomic_json(path, record)
        return self.public(record)

    def state(self, account):
        encrypted = self.get(account).get("storage_state_encrypted")
        return json.loads(self.vault.decrypt(encrypted)) if encrypted else None

    def save(self, account, state):
        path = self.path(account)
        with FileLock(str(path) + ".lock"):
            record = self.get(account)
            record.update(
                storage_state_encrypted=self.vault.encrypt(json.dumps(state)),
                has_login_state=True,
                updated_at=datetime.now(timezone.utc).isoformat(),
            )
            atomic_json(path, record)
        return self.public(record)
