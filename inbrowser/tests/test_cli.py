import asyncio
import json
import os
import sys

import httpx

from inbrowser.storage import read_json


async def invoke(home, *args):
    env = os.environ.copy()
    env["INBROWSER_HOME"] = str(home)
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "inbrowser.cli",
        *args,
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(process.communicate(), 45)
    assert process.returncode == 0, (stdout, stderr)
    return json.loads(stdout)


async def test_cli_persistent_daemon_and_authentication(tmp_path, site):
    try:
        opened = await invoke(tmp_path, "open", "--url", site, "--headless")
        sid = opened["result"]["session_id"]
        snap = await invoke(tmp_path, "snapshot", "--session", sid)
        assert "Hello anonymous" in snap["result"]["text"]
        script = tmp_path / "页面操作.js"
        script.write_text(
            "value => { document.querySelector('h1').textContent = value; return value; }", encoding="utf-8"
        )
        value = await invoke(
            tmp_path, "js", "--session", sid, "--file", str(script), "--arg", '"中文内容 🧪"'
        )
        assert value["result"]["value"] == "中文内容 🧪"
        read = await invoke(
            tmp_path, "js", "--session", sid, "--script", "document.querySelector('h1').textContent"
        )
        assert read["result"]["value"] == "中文内容 🧪"
        info = read_json(tmp_path / "runtime/server.json")
        async with httpx.AsyncClient(trust_env=False) as client:
            url = f"http://127.0.0.1:{info['port']}/command"
            denied = await client.post(url, json={"command": "ping"})
            assert denied.status_code == 403
            origin = await client.post(
                url,
                headers={"Authorization": "Bearer " + info["token"], "Origin": "https://example.com"},
                json={"command": "ping"},
            )
            assert origin.status_code == 403
            failed = await client.post(
                url,
                headers={"Authorization": "Bearer " + info["token"]},
                json={"command": "js", "args": {"session": sid, "script": "() => {throw Error('SECRET')}"}},
            )
            error = failed.json()["error"]
            assert error["code"] == "JS_EXECUTION_FAILED"
            assert error["details"]["operation_may_have_succeeded"]
            assert "SECRET" not in failed.text
        await invoke(tmp_path, "close", "--session", sid)
    finally:
        await invoke(tmp_path, "stop")
        for _ in range(100):
            if not (tmp_path / "runtime/server.json").exists():
                break
            await asyncio.sleep(0.1)
        assert not (tmp_path / "runtime/server.json").exists()
