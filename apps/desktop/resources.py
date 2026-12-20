"""Group-scoped resource inventory and explicitly selected local file previews."""
from pathlib import Path
import time
from audit import decode
from preview import read_pages
from rules import redact_message

EXTENSIONS = {".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".csv", ".md", ".zip",
              ".jpg", ".jpeg", ".png", ".webp"}
PAGE = 3000


def selected_file(row, root):
    if not root or not Path(root).is_absolute() or row.get("file_exists") is not True:
        raise PermissionError
    base = Path(root).resolve(strict=True)
    path = Path(row["file_path"])
    if (not base.is_dir() or base.parent == base or not path.is_absolute()
            or path.name != row["file_name"] or path.suffix.lower() not in EXTENSIONS
            or path.resolve(strict=True) != path or not path.is_relative_to(base)
            or ".." in path.parts or ":" in path.name or not path.is_file()):
        raise PermissionError
    stat = path.stat()
    if stat.st_size > 20 * 1024 * 1024 or stat.st_nlink != 1:
        raise PermissionError
    return path, stat


def resources(client, chat, start, end, command, item, root, offset):
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        rows = read_pages(lambda *a: decode(client._page(*a, media=command in {"file", "ocr", "zip-list"})),
                          chat, client.allowed, start, end)
        index = {f'{r["timestamp"]}-{r["local_id"]}': r for r in rows
                 if r.get("type") in {"image", "file", "voice", "link", "merged_forward"}}
        if command == "resources":
            if offset < 0:
                raise ValueError
            return {"total": len(index), "next_offset": offset + 100 if offset + 100 < len(index) else None,
                    "items": [
                {"item": key, "type": r["type"], "time": r["timestamp"],
                 "name": redact_message(r.get("file_name") or r["text"], 120)}
                for key, r in list(reversed(list(index.items())))[offset:offset+100]]}
        if command == "transcribe":
            row = index.get(item)
            if not row or row["type"] != "voice" or offset:
                raise PermissionError
            voice_id = row["local_id"]
        elif command in {"ocr", "zip-list"}:
            row = index.get(item)
            if not row or row["type"] not in {"image", "file"} or offset:
                raise PermissionError
            path, before = selected_file(row, root)
        elif (command != "file" or "wechat_read_file" not in client.tools or item not in index
                or index[item]["type"] != "file" or not 0 <= offset < 30000):
            raise PermissionError
    # Voice delegation takes its own lock. OCR and ZIP processing need no pipe.
    if command == "transcribe":
        from multimedia import transcribe_voice
        return transcribe_voice(client, chat, voice_id)
    if command in {"ocr", "zip-list"}:
        from multimedia import offline_ocr_image, safe_zip_preview
        import zipfile
        try:
            result = offline_ocr_image(path) if command == "ocr" else safe_zip_preview(path)
        except (zipfile.BadZipFile, ImportError, RuntimeError) as exc:
            raise ValueError("本地解析失败，请检查附件或离线引擎") from exc
        _, after = selected_file(row, root)
        if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("附件已变更")
        return result
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        title = index[item]["file_name"].casefold()
        if sum(1 for row in index.values() if row.get("type") == "file"
               and row["file_name"].casefold() == title) != 1:
            raise PermissionError("同名附件归属不明确")
        path, before = selected_file(index[item], root)
        size = min(PAGE, 30000-offset)
        if size < 100:
            raise ValueError
        data = decode(client._rpc("tools/call", {"name": "wechat_read_file", "arguments": {
            "path_or_name": str(path), "offset_chars": offset, "max_chars": size}}))
        after = path.stat()
        meta = data["meta"]
        if (data.get("ok") is not True or Path(meta["path"]) != path
                or meta["size_bytes"] != before.st_size
                or (before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_ino, after.st_size, after.st_mtime_ns)):
            raise ValueError
        if data["kind"] == "image":
            return {"kind": "image", "width": meta.get("width"), "height": meta.get("height")}
        if data["kind"] != "text" or data["offset_chars"] != offset or len(data["text"]) > size:
            raise ValueError
        following = offset + len(data["text"])
        more = bool(data["has_more"])
        return {"kind": "text", "text": redact_message(data["text"], size),
                "next_offset": following if more and offset < following <= 29900 else None,
                "truncated": more and following > 29900}
