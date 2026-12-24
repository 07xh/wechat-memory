"""Upstream wechat-readonly-mcp discovery, readiness checks, and single-instance guards."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from local_client import LocalClient, ProviderError

UPSTREAM_REPO = "Sereneoned/wechat-readonly-mcp"
LOCK_FILE = Path(__file__).resolve().with_name("upstream.lock")
if not LOCK_FILE.exists():
    LOCK_FILE = Path(__file__).resolve().parents[2] / "upstream.lock"
DEFAULT_HOME = Path.home() / ".wechat-memory"


def expected_upstream_revision() -> str:
    try:
        data = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
        return str(data.get("revision") or "")
    except (OSError, ValueError):
        return ""


def discover_upstream_server() -> Path | None:
    """Locate an installed Sereneoned/wechat-readonly-mcp server/mcp_server.py."""
    env_dir = os.environ.get("WECHAT_READONLY_MCP_DIR", "").strip()
    candidates: list[Path] = []
    if env_dir:
        p = Path(env_dir)
        candidates.append(p / "server" / "mcp_server.py" if p.is_dir() else p)
    home = Path.home()
    candidates.extend([
        DEFAULT_HOME / "upstream" / "wechat-readonly-mcp" / "server" / "mcp_server.py",
        home / ".wechat-readonly-mcp" / "server" / "mcp_server.py",
        home / ".gemini" / "antigravity" / "plugins" / "wechat-readonly-mcp" / "server" / "mcp_server.py",
        home / "wechat-readonly-mcp" / "server" / "mcp_server.py",
    ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def discover_python_runtime() -> Path:
    """Prefer the dedicated wechat-memory venv, then .wechat-cli py312-venv, then current Python."""
    home = Path.home()
    candidates = [
        DEFAULT_HOME / "venv" / "Scripts" / "python.exe",
        DEFAULT_HOME / "venv" / "bin" / "python",
        home / ".wechat-cli" / "py312-venv" / "Scripts" / "python.exe",
        Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else Path(sys.executable),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return Path(sys.executable).resolve()


def default_data_dir() -> Path:
    data_dir = DEFAULT_HOME / "upstream-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def migrate_existing_keys_if_needed(data_dir: Path | None = None) -> bool:
    """Safely copy existing local all_keys.json if destination has none. Never logs key content."""
    target_dir = data_dir or default_data_dir()
    target = target_dir / "all_keys.json"
    if target.exists() or target.is_symlink():
        return False
    sources = [
        Path.home() / ".wechat-readonly-mcp" / "all_keys.json",
        Path.home() / ".wechat-cli" / "all_keys.json",
    ]
    for src in sources:
        if src.is_file() and not src.is_symlink():
            target_dir.mkdir(parents=True, exist_ok=True)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            try:
                data = src.read_bytes()
                fd = os.open(str(target), flags, 0o600)
                try:
                    os.write(fd, data)
                finally:
                    os.close(fd)
                return True
            except FileExistsError:
                return False
    return False


def build_upstream_command(
    python_exe: Path | None = None,
    server_script: Path | None = None,
    data_dir: Path | None = None,
    account: str = "",
) -> list[str]:
    py = python_exe or discover_python_runtime()
    srv = server_script or discover_upstream_server()
    if srv is None:
        raise FileNotFoundError("未找到本机 wechat-readonly-mcp 服务脚本")
    cmd = [str(py), "-u", str(srv), "--data-dir", str(data_dir or default_data_dir())]
    if account.strip():
        cmd.extend(["--account", account.strip()])
    return cmd


def check_runtime_dependencies(python_exe: Path | None = None) -> dict[str, bool]:
    """Check core and optional multimedia dependencies in the target Python runtime."""
    modules = {
        "pycryptodome": "Crypto",
        "zstandard": "zstandard",
        "pypdf": "pypdf",
        "pymupdf": "fitz",
        "python-docx": "docx",
        "openpyxl": "openpyxl",
        "python-pptx": "pptx",
        "pillow": "PIL",
        "pyav": "av",
        "sherpa-onnx": "sherpa_onnx",
    }
    py = python_exe or discover_python_runtime()
    if py.resolve() == Path(sys.executable).resolve():
        return {name: importlib.util.find_spec(mod) is not None for name, mod in modules.items()}
    probe = (
        "import importlib.util, json; "
        f"mods = {json.dumps(modules)}; "
        "print(json.dumps({k: importlib.util.find_spec(v) is not None for k, v in mods.items()}))"
    )
    try:
        from connect import sanitized_env
        proc = subprocess.run(
            [str(py), "-c", probe],
            capture_output=True,
            text=True,
            timeout=10,
            env=sanitized_env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {name: False for name in modules}


def probe_upstream_status(cmd: list[str], timeout: int = 20) -> dict:
    """Start upstream MCP server silently, verify handshake + tools + wechat_status, then stop."""
    from connect import sanitized_env
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        shell=False,
        env=sanitized_env(),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        with LocalClient(proc, set(), timeout=timeout) as client:
            tools = sorted(client.tools)
            status_info: dict = {}
            if "wechat_status" in client.tools:
                client.deadline = time.monotonic() + timeout
                raw = client._rpc("tools/call", {"name": "wechat_status", "arguments": {}})
                if not raw.get("isError"):
                    text = raw["content"][0]["text"]
                    parsed = json.loads(text)
                    data = parsed.get("data", parsed)
                    if isinstance(data, dict):
                        # Only keep safe non-sensitive operational fields
                        for key in (
                            "ok", "read_only", "platform", "available_accounts_count",
                            "databases_unlocked", "message_shards", "received_files_on_disk",
                            "v2_image_key_cached", "voice_db_unlocked", "asr_ready",
                            "cached_voice_transcripts",
                        ):
                            if key in data:
                                status_info[key] = data[key]
            return {
                "ready": bool(status_info.get("ok", True)),
                "tool_count": len(tools),
                "has_file_reader": "wechat_read_file" in client.tools,
                "has_image_reader": "wechat_get_image" in client.tools,
                "has_voice_reader": "wechat_get_voice" in client.tools,
                "has_sessions": "wechat_list_sessions" in client.tools,
                "status": status_info,
            }
    except (OSError, ValueError, KeyError, ProviderError) as exc:
        return {"ready": False, "error": str(exc)}


class SingleInstanceGuard:
    """OS-backed single-instance file lock preventing duplicate desktop/worker runs."""

    def __init__(self, lock_path: Path):
        self.lock_path = Path(lock_path)
        self._fd: int | None = None

    def acquire(self) -> bool:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self.lock_path.is_symlink():
            return False
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        except OSError:
            return False
        try:
            if sys.platform == "win32":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
            self._fd = fd
            return True
        except OSError:
            try:
                os.close(fd)
            except OSError:
                pass
            return False

    def release(self) -> None:
        if self._fd is not None:
            fd = self._fd
            self._fd = None
            try:
                if sys.platform == "win32":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(fd)
            except OSError:
                pass

    def __enter__(self):
        if not self.acquire():
            raise RuntimeError("已有另一个微信记忆实例正在运行")
        return self

    def __exit__(self, *_):
        self.release()


def _pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == 259  # STILL_ACTIVE
            return False
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False
