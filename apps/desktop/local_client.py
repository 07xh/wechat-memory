"""Scoped local stdio client for a trusted, already authorized message provider."""
import json
import queue
import re
import threading
import time
from datetime import datetime

from audit import audit, decode
from preview import read_pages, search, WindowFull

VERSION = "2025-03-26"
TOOL = "wechat_get_messages"


class ProviderError(RuntimeError):
    pass


class LocalClient:
    """One bounded, serial session. The application supplies the trusted process."""

    required = {TOOL}
    voice = False

    def __init__(self, process, allowed, timeout=15):
        self.proc = process
        self.allowed = frozenset(allowed) if isinstance(allowed, (set, frozenset)) else frozenset()
        self.timeout = timeout
        self.sequence = 0
        self.lock = threading.Lock()
        self.closed = False
        self._requests = queue.SimpleQueue()
        self._io = threading.Thread(target=self._exchange, name="memory-stdio", daemon=True)
        self._io.start()

    def _exchange(self):
        # One blocking pipe worker per session. The caller owns the deadline.
        for item in iter(self._requests.get, None):
            data, notify, replies = item
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
                replies.put(True if notify else self.proc.stdout.readline(4_000_001))
            except (OSError, ValueError):
                replies.put(None)
                return
            finally:
                del item, data, replies

    def close(self):
        if self.closed:
            return
        self.closed = True
        self._requests.put(None)
        try:
            if self.proc.poll() is None:
                self.proc.kill()
            try:
                self.proc.wait(timeout=5)
            except Exception:
                pass
            self._io.join(timeout=1)
        finally:
            for stream in (self.proc.stdin, self.proc.stdout):
                try:
                    if stream:
                        stream.close()
                except OSError:
                    pass

    def __exit__(self, *_):
        self.close()

    def __enter__(self):
        try:
            self.deadline = time.monotonic() + self.timeout
            hello = self._rpc("initialize", {"protocolVersion": VERSION,
                "clientInfo": {"name": "wechat-memory", "version": "0.2.0"}, "capabilities": {}})
            if hello.get("protocolVersion") != VERSION:
                raise ProviderError("协议不兼容")
            self._rpc("notifications/initialized", {}, notify=True)
            tools = self._rpc("tools/list", {})["tools"]
            self.tools = {t.get("name") for t in tools}
            if not self.required.issubset(self.tools):
                raise ProviderError("缺少消息查询工具")
            return self
        except BaseException:
            self.close()
            raise

    def _rpc(self, method, params, notify=False):
        if self.closed:
            raise ProviderError("会话已关闭")
        self.sequence += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            msg["id"] = self.sequence
        replies = queue.SimpleQueue()
        self._requests.put((json.dumps(msg).encode() + b"\n", notify, replies))
        try:
            raw = replies.get(timeout=max(0, self.deadline - time.monotonic()))
            if notify and raw is True:
                return
            if not raw or len(raw) > 4_000_000 or not raw.endswith(b"\n"):
                raise ValueError
            reply = json.loads(raw)
            if (not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0"
                    or type(reply.get("id")) is not int or reply["id"] != self.sequence
                    or "error" in reply or not isinstance(reply.get("result"), dict)):
                raise ValueError
            return reply["result"]
        except (queue.Empty, ValueError, RecursionError):
            self.close()
            raise ProviderError("本地服务超时或响应异常，请重新建立会话") from None

    def _page(self, chat, offset, start, end, media=False, limit=300):
        if chat not in self.allowed or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}@chatroom", chat):
            raise PermissionError("必须明确授权群 ID")
        def local(ts):
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        return self._rpc("tools/call", {"name": TOOL, "arguments": {
            "chat": chat, "start_time": local(start), "end_time": local(end),
            "offset": offset, "limit": limit, "include_media": media, "transcribe_voice": self.voice}})

    def lookup(self, chat, start, end, keyword, limit=20):
        with self.lock:
            self.deadline = time.monotonic() + self.timeout
            rows = read_pages(lambda *a: decode(self._page(*a)), chat, self.allowed, start, end)
            return search(rows, keyword, limit)

    def reconcile(self, chat, start, end, tasks, *, counts=None):
        with self.lock:
            self.deadline = time.monotonic() + self.timeout
            pending = [(start, end)]
            output = []
            calls = 0

            def fetch(*args):
                nonlocal calls
                calls += 1
                if calls > 500:
                    raise ValueError("本轮请求超限")
                return self._page(*args)

            while pending:
                left, right = pending.pop()
                try:
                    part = audit(fetch, chat, self.allowed, left, right, tasks, counts=counts)
                except WindowFull:
                    if left == right:
                        raise
                    mid = (left + right) // 2
                    pending.extend([(mid + 1, right), (left, mid)])
                    continue
                if len(output) + len(part) > 30000:
                    raise ValueError("候选数量超限")
                output.extend(part)
            return output
