import json
import uuid

from .storage import atomic_json, output_path


def export(home, s, data, format="json", filename=None):
    path = output_path(home, s.task, "pages", filename or f"page-{uuid.uuid4().hex[:8]}.{format}")
    if format == "json":
        atomic_json(path, data)
    else:
        content = data["content"]
        if not isinstance(content, str):
            content = "```json\n" + json.dumps(content, ensure_ascii=False, indent=2) + "\n```"
        path.write_text(
            f"# {data['title']}\n\nSource: {data['url']}\n\n"
            f"Captured: {data['captured_at']}\n\nAccount: {s.account or 'anonymous'}\n\n" + content,
            encoding="utf-8",
        )
    return {"path": str(path), "bytes": path.stat().st_size, "url": data["url"]}
