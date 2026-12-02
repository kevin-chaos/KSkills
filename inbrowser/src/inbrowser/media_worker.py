"""Isolated yt-dlp worker. Credentials enter via stdin, never command arguments or disk."""

import json
import sys

from .downloads import cookie_jar


def main():
    payload = json.load(sys.stdin)
    try:
        import yt_dlp

        class QuietLogger:
            def debug(self, *_):
                pass

            info = warning = error = debug

        def progress(data):
            print(
                json.dumps(
                    {
                        "bytes": data.get("downloaded_bytes", 0),
                        "total_bytes": data.get("total_bytes") or data.get("total_bytes_estimate"),
                    }
                ),
                flush=True,
            )

        def match(info, *, incomplete=False):
            if info.get("is_live"):
                return "Live recording is not supported in this release."
            if info.get("has_drm"):
                return "DRM content is not supported."

        options = {
            "outtmpl": payload["template"],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "logger": QuietLogger(),
            "progress_hooks": [progress],
            "match_filter": match,
            "max_filesize": payload["max_bytes"],
            "socket_timeout": 30,
            "retries": 2,
            "windowsfilenames": True,
            "restrictfilenames": True,
            "overwrites": False,
        }
        if payload.get("audio_only"):
            options["format"] = "bestaudio/best"
        elif payload.get("format"):
            options["format"] = payload["format"]
        with yt_dlp.YoutubeDL(options) as downloader:
            import http.cookiejar

            downloader.cookiejar.set_policy(
                http.cookiejar.DefaultCookiePolicy(
                    strict_ns_domain=http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain
                )
            )
            for cookie in cookie_jar(payload["cookies"]):
                downloader.cookiejar.set_cookie(cookie)
            downloader.download([payload["url"]])
        print(json.dumps({"finished": True}), flush=True)
    except Exception:
        print(json.dumps({"failed": True}), flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
