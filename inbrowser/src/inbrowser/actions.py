from .protocol import require, web_url
from .snapshots import element


async def action(s, op, args):
    if op == "navigate":
        await s.page.goto(web_url(args["url"]), wait_until="domcontentloaded")
    elif op == "click":
        await (await element(s, args["ref"])).click()
    elif op == "fill":
        await (await element(s, args["ref"])).fill(args["text"])
    elif op == "press":
        await (await element(s, args["ref"])).press(args["key"])
    elif op == "select":
        await (await element(s, args["ref"])).select_option(args["value"])
    elif op == "scroll":
        await s.page.mouse.wheel(args.get("x", 0), args.get("y", 700))
    elif op == "wait":
        require(0 <= args["milliseconds"] <= 10000, "INVALID_ARGUMENT", "Wait must be 0�C10000 ms.")
        await s.page.wait_for_timeout(args["milliseconds"])
    elif op == "tab-new":
        s.page = await s.context.new_page()
        if args.get("url"):
            await s.page.goto(web_url(args["url"]), wait_until="domcontentloaded")
    elif op == "tab-select":
        require(
            args["tab"] in s.pages and not s.pages[args["tab"]].is_closed(),
            "TAB_NOT_FOUND",
            "Unknown or closed tab.",
        )
        s.page = s.pages[args["tab"]]
        await s.page.bring_to_front()
    elif op == "tab-close":
        require(
            len([p for p in s.pages.values() if not p.is_closed()]) > 1,
            "LAST_TAB",
            "Close the session instead of its last tab.",
        )
        await s.page.close()
        s.page = next(p for p in s.pages.values() if not p.is_closed())
    else:
        require(False, "UNKNOWN_COMMAND", "Unsupported browser action.")
    s.clear_refs()
    return s.info()
