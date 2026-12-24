"""Multimedia helpers reusing upstream wechat-readonly-mcp (images, ZIP, voice, optional offline OCR)."""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
from pathlib import Path
import re
import time
import zipfile

from audit import decode
from local_client import ProviderError
from rules import redact_message


def decrypt_image(client, chat: str, *, md5: str = "", dat_path: str = "") -> dict:
    """Delegate V2/WXGF image decryption to upstream wechat_get_image (strictly read-only)."""
    if chat not in client.allowed or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", chat):
        raise PermissionError("必须明确授权群 ID")
    if "wechat_get_image" not in client.tools:
        raise ProviderError("上游服务未提供图片解密工具 wechat_get_image")
    args: dict = {"chat": chat}
    if md5:
        args["md5"] = md5
    if dat_path:
        args["dat_path"] = dat_path
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        data = decode(client._rpc("tools/call", {"name": "wechat_get_image", "arguments": args}))
    return {
        "ok": bool(data.get("ok", True)),
        "path": data.get("output_path") or data.get("path"),
        "width": data.get("width"),
        "height": data.get("height"),
        "resolution_tier": data.get("resolution_tier"),
    }


def transcribe_voice(client, chat: str, local_id: int) -> dict:
    """Delegate on-demand offline voice transcription to upstream wechat_get_voice."""
    if chat not in client.allowed or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", chat):
        raise PermissionError("必须明确授权群 ID")
    if "wechat_get_voice" not in client.tools:
        raise ProviderError("上游服务未提供离线语音转写工具 wechat_get_voice")
    if type(local_id) is not int or local_id <= 0:
        raise ValueError("语音消息编号无效")
    with client.lock:
        client.deadline = time.monotonic() + client.timeout
        data = decode(client._rpc("tools/call", {
            "name": "wechat_get_voice",
            "arguments": {"chat": chat, "local_id": int(local_id)},
        }))
    text = data.get("text") or data.get("transcript")
    if data.get("ok", True) is not True or not isinstance(text, str) or not text.strip():
        raise ProviderError("语音转写未取得有效文本")
    return {
        "ok": bool(data.get("ok", True)),
        "cached": bool(data.get("cached", False)),
        "duration_ms": data.get("duration_ms"),
        "text": redact_message(text, 2000),
    }


def safe_zip_preview(zip_path: Path, max_entries: int = 100) -> dict:
    """Safely list ZIP entries without extracting anything to disk (blocks zip-slip/zip-bomb)."""
    path = Path(zip_path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != ".zip" or path.stat().st_size > 50 * 1024 * 1024:
        raise PermissionError("不支持或超过大小限制的 ZIP 文件")
    if type(max_entries) is not int or not 1 <= max_entries <= 100:
        raise ValueError("目录条数超限")
    entries = []
    with zipfile.ZipFile(path, "r") as zf:
        for info in zf.infolist()[:max_entries]:
            name = info.filename
            # Fix common Windows Chinese CP437 filename mojibake when UTF-8 flag is absent
            if not (info.flag_bits & 0x800):
                try:
                    name = name.encode("cp437").decode("gbk")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            name = name.replace("\\", "/")
            if ":" in name or ".." in Path(name).parts or name.startswith(("/", "\\")):
                continue
            entries.append({
                "name": redact_message(name, 160),
                "size": info.file_size,
                "compressed": info.compress_size,
                "is_dir": info.is_dir(),
            })
        total = len(zf.infolist())
    return {"total_entries": total, "truncated": total > max_entries, "entries": entries}


def offline_ocr_available() -> str | None:
    """Return available local offline OCR engine name, or None if not installed."""
    if importlib.util.find_spec("rapidocr_onnxruntime") is not None:
        return "rapidocr"
    if shutil.which("tesseract"):
        return "tesseract"
    return None


def offline_ocr_image(image_path: Path) -> dict:
    """Run strictly local offline OCR on an authorized image path when an engine is installed."""
    path = Path(image_path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
        raise ValueError("不支持的图片格式")
    engine = offline_ocr_available()
    if engine == "rapidocr":
        from rapidocr_onnxruntime import RapidOCR
        ocr = RapidOCR()
        result, _ = ocr(str(path))
        lines = [item[1] for item in (result or []) if len(item) >= 2 and isinstance(item[1], str)]
        return {"ok": True, "engine": "rapidocr", "text": redact_message("\n".join(lines), 4000)}
    if engine == "tesseract":
        from connect import sanitized_env
        def local(*args):
            try:
                return subprocess.run([shutil.which("tesseract"), *args], check=True, timeout=30,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      env=sanitized_env(),
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.decode("utf-8", errors="replace")
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("本机 OCR 未完成") from exc
        installed = set(local("--list-langs").splitlines())
        languages = [name for name in ("chi_sim", "eng") if name in installed]
        if not languages:
            raise ValueError("未检测到中文或英文识别语言包")
        text = local(str(path), "stdout", "-l", "+".join(languages))
        return {"ok": bool(text.strip()), "engine": "tesseract", "languages": languages,
                "hint": "" if "chi_sim" in languages else "缺少简体中文语言包，仅识别英文",
                "text": redact_message(text, 4000)}
    return {
        "ok": False,
        "engine": None,
        "text": "",
        "hint": "本机未安装离线 OCR 引擎（可选安装 rapidocr-onnxruntime 以启用离线识图）",
    }
