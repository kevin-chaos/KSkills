import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken

from .protocol import BrowserError


class Vault:
    def __init__(self, home):
        self.home = home

    def cipher(self):
        key = os.environ.get("INBROWSER_KEY")
        if not key:
            try:
                import keyring
                from keyring.backends.fail import Keyring as FailKeyring

                backend = keyring.get_keyring()
                if isinstance(backend, FailKeyring) or "plaintext" in type(backend).__module__.lower():
                    raise RuntimeError("No secure keyring")
                account = hashlib.sha256(str(self.home.resolve()).encode()).hexdigest()
                key = keyring.get_password("inbrowser", account)
                if not key:
                    key = Fernet.generate_key().decode()
                    keyring.set_password("inbrowser", account, key)
            except Exception:
                raise BrowserError(
                    "KEYRING_UNAVAILABLE",
                    "Unlock/configure the OS keyring or set INBROWSER_KEY "
                    "to a Fernet key through a secure environment. No plaintext fallback.",
                ) from None
        try:
            return Fernet(key.encode())
        except Exception:
            raise BrowserError("INVALID_KEY", "INBROWSER_KEY is not a valid Fernet key.") from None

    def encrypt(self, plaintext):
        return self.cipher().encrypt(plaintext.encode()).decode()

    def decrypt(self, token):
        try:
            return self.cipher().decrypt(token.encode()).decode()
        except InvalidToken:
            raise BrowserError(
                "AUTH_DECRYPT_FAILED", "Login state cannot be decrypted on this user/path/key."
            ) from None
