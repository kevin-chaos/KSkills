"""Execute user-supplied JavaScript in the active page, never in the Python host."""

import asyncio
import json

from playwright.async_api import Error as PlaywrightError

from .protocol import BrowserError, require


async def execute(s, script, arg=None, timeout_ms=15000):
    require(
        isinstance(script, str) and 0 < len(script.encode("utf-8")) <= 256000,
        "INVALID_ARGUMENT",
        "JavaScript must contain 1–256000 UTF-8 bytes.",
    )
    require(
        isinstance(timeout_ms, int) and not isinstance(timeout_ms, bool) and 1 <= timeout_ms <= 60000,
        "INVALID_ARGUMENT",
        "JavaScript timeout must be 1–60000 milliseconds.",
    )
    s.clear_refs()

    async def work():
        try:
            value = await s.page.evaluate(script, arg)
            try:
                encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
            except (TypeError, ValueError):
                raise BrowserError(
                    "JS_RESULT_INVALID",
                    "Return a JSON-compatible value.",
                    {
                        "stage": "javascript_result",
                        "session_id": s.id,
                        "operation_may_have_succeeded": True,
                    },
                ) from None
            if len(encoded.encode("utf-8")) > 1000000:
                raise BrowserError(
                    "JS_RESULT_TOO_LARGE",
                    "JavaScript result exceeds 1 MB; return a smaller value.",
                    {
                        "stage": "javascript_result",
                        "session_id": s.id,
                        "operation_may_have_succeeded": True,
                    },
                )
            return {"value": value, "untrusted_content": True}
        except PlaywrightError:
            raise BrowserError(
                "JS_EXECUTION_FAILED",
                "JavaScript execution failed or its page context was lost. Inspect before retrying.",
                {
                    "stage": "javascript",
                    "session_id": s.id,
                    "operation_may_have_succeeded": True,
                },
            ) from None
        finally:
            s.clear_refs()

    task = s.pending_js = asyncio.create_task(work())
    # Retrieve late exceptions without discarding the task/result or pretending JS was stopped.
    task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
    done, _ = await asyncio.wait({task}, timeout=timeout_ms / 1000)
    if not done:
        raise BrowserError(
            "JS_TIMEOUT",
            "JavaScript may still be running. Check status; do not repeat actions. "
            "Automation is blocked until execution finishes; close the session if it remains stuck.",
            {
                "stage": "javascript",
                "session_id": s.id,
                "operation_may_have_succeeded": True,
                "execution_may_continue": True,
            },
        )
    return task.result()
