from urllib.parse import urlparse


class BrowserError(Exception):
    def __init__(self, code: str, message: str, details=None):
        self.code = code
        self.details = details
        super().__init__(message)


def require(condition, code, message):
    if not condition:
        raise BrowserError(code, message)


def web_url(value: str) -> str:
    parsed = urlparse(value)
    require(
        parsed.scheme in ("http", "https") and bool(parsed.hostname),
        "INVALID_URL",
        "Only absolute HTTP(S) URLs are supported.",
    )
    require(not parsed.username and not parsed.password, "INVALID_URL", "URL credentials are not supported.")
    return value


def success(result):
    return {"ok": True, "result": result}


def failure(code, message, details=None):
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"ok": False, "error": error}
