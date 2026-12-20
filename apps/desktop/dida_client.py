"""Dida365 (滴答清单) MCP client & write-safe sync engine.

Supports direct HTTP MCP (https://mcp.dida365.com with PAT, matching Academic-OS)
and defaults strictly to read-only / dry-run reconciliation unless write_enabled=True
is explicitly confirmed by the user. Never deletes existing tasks automatically.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from dedup_store import DedupStore, stable_source_key, stable_task_key
from task_subject import normalize_task_subject

ENDPOINT = "https://mcp.dida365.com"
TICKTICK_HOST = urllib.parse.urlsplit(ENDPOINT).hostname or ""
PROTOCOL = "2025-03-26"
CLIENT_TZ = "Asia/Shanghai"
TZ = timezone(timedelta(hours=8))
MAX_RESPONSE = 2_000_000

SOURCE_TAG = "微信来源"
CHANGE_TAG = "微信变更待确认"
SOURCE_MARKER = "【校序微信消息ID:"
TASK_KEY_MARKER = "【校序微信任务键:"
MARKER_RE = re.compile(r"【校序微信(?:消息ID|任务键):([A-Za-z0-9_-]{8,64})】")


class DidaError(RuntimeError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "禁止重定向", headers, fp)


class _DidaProxyHandler(urllib.request.ProxyHandler):
    def https_open(self, req):
        return self.proxy_open(req, self.proxies.get("https"), "https")

    def proxy_open(self, req, proxy, proxy_type):
        host = urllib.parse.urlsplit(req.full_url).hostname or ""
        if host.casefold() == TICKTICK_HOST:
            return None
        return super().proxy_open(req, proxy, proxy_type)


def _unprotect_dpapi_b64(encoded: str) -> str:
    """Decrypt a Windows DPAPI base64 blob in memory for the current user only. Never logs plaintext."""
    if not encoded or os.name != "nt":
        return ""
    import base64
    import ctypes
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    raw = base64.b64decode(encoded)
    buf = ctypes.create_string_buffer(raw, len(raw))
    in_blob = _BLOB(len(raw), buf)
    out_blob = _BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if not crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        return ""
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData).decode("utf-8").strip()
    finally:
        kernel32.LocalFree(out_blob.pbData)


def load_dida_token(config: dict | None = None) -> str:
    """Resolve Dida365 PAT from env, private token file, or opted-in local Windows DPAPI bridge. Never logs token."""
    env_tok = os.environ.get("DIDA365_MCP_TOKEN", "").strip()
    if env_tok:
        return env_tok
    if config and isinstance(config.get("didaTokenFile"), str) and config["didaTokenFile"].strip():
        p = Path(config["didaTokenFile"].strip())
        if p.is_file():
            return p.read_text(encoding="utf-8").strip()
    if config and config.get("useExistingDidaDpapi") is True:
        bridge = Path.home() / ".wechat-cli" / "xiaoxu-bridge.json"
        if bridge.is_file():
            try:
                data = json.loads(bridge.read_text(encoding="utf-8-sig"))
                blob = str(data.get("ticktickTokenDpapi") or "").strip()
                if blob:
                    return _unprotect_dpapi_b64(blob)
            except (OSError, ValueError):
                pass
    return ""


def _parse_http_mcp(response) -> dict | None:
    raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise DidaError("滴答 MCP 响应超过安全上限")
    text = raw.decode("utf-8", errors="strict")
    ctype = (response.headers.get("Content-Type") or "").lower()
    if "text/event-stream" in ctype:
        for event in text.split("\n\n"):
            data = "\n".join(line[5:].strip() for line in event.splitlines() if line.startswith("data:"))
            if data:
                try:
                    return json.loads(data)
                except ValueError:
                    continue
        raise DidaError("滴答 MCP 未返回有效事件流")
    try:
        return json.loads(text) if text.strip() else None
    except ValueError as exc:
        raise DidaError("滴答 MCP 返回格式无效") from exc


def _extract_tool_data(result: dict):
    if result.get("isError"):
        raise DidaError("滴答 MCP 工具执行失败")
    data = result.get("structuredContent")
    if data is None:
        blocks = result.get("content") or []
        if len(blocks) != 1 or blocks[0].get("type") != "text":
            raise DidaError("滴答 MCP 返回格式不兼容")
        data = json.loads(blocks[0]["text"])
    return data


def _extract_list(data, keys=("tasks", "projects", "result", "items")):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if data.get("hasMore") or data.get("has_more") or data.get("nextCursor"):
            raise DidaError("滴答任务列表分页未完整返回")
        for k in keys:
            if isinstance(data.get(k), list):
                return data[k]
    raise DidaError("滴答返回列表格式不兼容")


class DidaHttpClient:
    """Direct HTTP MCP client for https://mcp.dida365.com (strictly bounded, proxy-safe)."""

    def __init__(self, token: str, *, opener=None, timeout: int = 20, endpoint: str = ENDPOINT):
        if not isinstance(token, str) or not 20 <= len(token) <= 4096 or any(c.isspace() for c in token):
            raise DidaError("滴答 MCP 令牌格式无效")
        self.token = token
        self.endpoint = endpoint
        self.opener = opener or urllib.request.build_opener(_NoRedirect(), _DidaProxyHandler())
        self.timeout = timeout
        self.seq = 0
        self.session_id = ""
        self.tools: set[str] = set()

    def _post(self, payload: dict, *, notification: bool = False):
        headers = {
            "Authorization": "Bearer " + self.token,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL,
            "User-Agent": "WeChatMemory-Dida/0.3",
        }
        if self.session_id:
            headers["MCP-Session-Id"] = self.session_id
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            resp = self.opener.open(req, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise DidaError("滴答 MCP 认证失败，请检查令牌") from None
            raise DidaError(f"滴答 MCP HTTP 错误: {exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise DidaError(f"滴答 MCP 网络连接失败: {type(exc).__name__}") from None
        sid = resp.headers.get("MCP-Session-Id")
        if sid:
            self.session_id = sid
        if notification:
            return None
        body = _parse_http_mcp(resp)
        if not isinstance(body, dict) or "error" in body or "result" not in body:
            raise DidaError("滴答 MCP 响应异常")
        return body["result"]

    def initialize(self) -> set[str]:
        self.seq += 1
        self._post({
            "jsonrpc": "2.0",
            "id": self.seq,
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL,
                "clientInfo": {"name": "wechat-memory", "version": "0.3.0"},
                "capabilities": {},
            },
        })
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}, notification=True)
        self.seq += 1
        listed = self._post({"jsonrpc": "2.0", "id": self.seq, "method": "tools/list", "params": {}})
        self.tools = {t.get("name") for t in (listed.get("tools") or []) if isinstance(t, dict) and t.get("name")}
        return self.tools

    def call(self, tool_name: str, arguments: dict):
        self.seq += 1
        args = dict(arguments, client_timezone=CLIENT_TZ)
        result = self._post({
            "jsonrpc": "2.0",
            "id": self.seq,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": args},
        })
        return _extract_tool_data(result)

    def list_projects(self) -> list[dict]:
        tool = "get_projects" if "get_projects" in self.tools else "list_projects"
        return _extract_list(self.call(tool, {}))

    def load_tasks(self, project_ids: list[str], now: int | None = None) -> list[dict]:
        if not project_ids:
            raise ValueError("需要至少一个滴答项目 ID")
        ts = int(time.time()) if now is None else int(now)
        end = datetime.fromtimestamp(ts, TZ)
        by_key: dict[tuple, dict] = {}
        for tool, args, completed in (
            ("filter_tasks", {"filter": {"projectIds": project_ids, "status": [0, -1]}}, False),
            (
                "list_completed_tasks_by_date",
                {
                    "search": {
                        "projectIds": project_ids,
                        "startDate": (end - timedelta(days=365)).isoformat(timespec="seconds"),
                        "endDate": end.isoformat(timespec="seconds"),
                    }
                },
                True,
            ),
        ):
            rows = _extract_list(self.call(tool, args))
            for t in rows:
                ident = t.get("id") or t.get("taskId")
                pid = t.get("projectId")
                if not ident or not isinstance(t.get("title"), str) or pid not in project_ids:
                    raise DidaError("任务字段缺失或项目不匹配，停止写入")
                content = str(t.get("content") or "")
                markers = set(MARKER_RE.findall(content))
                by_key[(pid, ident)] = {
                    "id": ident,
                    "projectId": pid,
                    "title": t["title"],
                    "content": content,
                    "dueDate": t.get("dueDate"),
                    "completed": completed,
                    "markers": markers,
                }
        return list(by_key.values())

    def create_task(self, project_id: str, title: str, content: str, *, due_date: str | None = None, tags: list[str] | None = None) -> dict:
        payload: dict = {
            "projectId": project_id,
            "title": title,
            "content": content,
            "tags": tags or [SOURCE_TAG],
        }
        if due_date:
            payload["dueDate"] = due_date
            payload["reminders"] = ["TRIGGER:-PT30M"]
        return self.call("create_task", {"task": payload})

    def update_task_due(self, project_id: str, task_id: str, due_date: str, note: str = "") -> dict:
        payload: dict = {"id": task_id, "projectId": project_id, "dueDate": due_date}
        if note:
            payload["content"] = note
        return self.call("update_task", {"task_id": task_id, "task": payload})


def format_due_iso(deadline: dict | None) -> str | None:
    if not isinstance(deadline, dict):
        return None
    d = deadline.get("date")
    if not isinstance(d, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return None
    t = deadline.get("time") or "23:59"
    if not re.fullmatch(r"\d{2}:\d{2}", t):
        t = "23:59"
    return f"{d}T{t}:00+08:00"


def _date_prefix(value: str | None) -> str:
    if not isinstance(value, str):
        return ""
    part = value.strip()[:10]
    return part if re.fullmatch(r"\d{4}-\d{2}-\d{2}", part) else ""


def match_candidate(
    candidate: dict,
    existing_tasks: list[dict],
    dedup: DedupStore | None = None,
    *,
    now: int | None = None,
    allowed_senders: set[str] | None = None,
) -> dict:
    """Classify a candidate notification against existing Dida365 tasks & local dedup store."""
    chat_id = str(candidate.get("chat_id") or "")
    deadline = candidate.get("deadline") if isinstance(candidate.get("deadline"), dict) else {}
    due_date_str = _date_prefix(deadline.get("date"))
    due_iso = format_due_iso(deadline)
    source_key = candidate.get("source_key") or stable_source_key(
        chat_id, int(candidate.get("local_id") or 0), int(candidate.get("sent") or 0)
    )
    task_key = candidate.get("task_key") or stable_task_key(
        chat_id, str(candidate.get("title") or ""), str(candidate.get("kind") or ""), due_date=due_date_str or None
    )
    action = candidate.get("action", "create")

    # 1. Cancel notices ALWAYS go to manual review (never auto-delete existing tasks!)
    if action == "cancel":
        return {"decision": "manual_review", "reason": "cancel_notice_requires_human", "source_key": source_key, "task_key": task_key}

    # 1b. If this exact message (source_key) was already applied (including prior reschedule), never re-apply
    if dedup is not None:
        seen_source = dedup.is_seen(source_key, None)
        if seen_source:
            if seen_source["status"] == "completed":
                return {"decision": "skip_completed", "reason": "completed_in_local_store", "source_key": source_key, "task_key": task_key}
            return {"decision": "skip_duplicate", "reason": "source_already_processed", "source_key": source_key, "task_key": task_key}

    # 2. Exact marker match against Dida365 tasks
    marker_hits = [t for t in existing_tasks if source_key in t.get("markers", set()) or task_key in t.get("markers", set())]
    if marker_hits:
        if any(t.get("completed") for t in marker_hits):
            if action == "reschedule":
                return {"decision": "manual_review", "reason": "reschedule_hits_completed_task", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}
            return {"decision": "skip_completed", "reason": "completed_in_dida", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}
        if action == "reschedule" and len(marker_hits) == 1 and due_iso:
            return {"decision": "update_due", "reason": "reschedule_matched_marker", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}
        return {"decision": "skip_duplicate", "reason": "matched_marker", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}

    # 3. Persistent local dedup store check by task_key (already scoped with due_date when present)
    if dedup is not None:
        seen = dedup.is_seen(source_key, task_key)
        if seen:
            if seen["status"] == "completed":
                if action == "reschedule":
                    return {"decision": "manual_review", "reason": "reschedule_hits_completed_task", "source_key": source_key, "task_key": task_key}
                return {"decision": "skip_completed", "reason": "completed_in_local_store", "source_key": source_key, "task_key": task_key}
            if action != "reschedule":
                return {"decision": "skip_duplicate", "reason": "seen_in_local_store", "source_key": source_key, "task_key": task_key}

    # 4. Normalized title match against Dida365 tasks
    subj = normalize_task_subject(str(candidate.get("title") or ""), strip_review_prefix=True)
    title_hits = [
        t for t in existing_tasks
        if subj and normalize_task_subject(t.get("title", ""), strip_review_prefix=True) == subj
    ]
    # For recurring tasks with explicit due dates, a completed task from a different due date does not block a new cycle
    if action == "create" and due_date_str:
        title_hits = [
            t for t in title_hits
            if not t.get("completed") or not _date_prefix(t.get("dueDate")) or _date_prefix(t.get("dueDate")) == due_date_str
        ]
    if len(title_hits) == 1:
        hit = title_hits[0]
        if hit.get("completed"):
            if action == "reschedule":
                return {"decision": "manual_review", "reason": "reschedule_hits_completed_task", "source_key": source_key, "task_key": task_key, "task": hit}
            return {"decision": "skip_completed", "reason": "completed_title_match", "source_key": source_key, "task_key": task_key, "task": hit}
        if action == "reschedule" and due_iso:
            return {"decision": "update_due", "reason": "reschedule_matched_title", "source_key": source_key, "task_key": task_key, "task": hit}
        return {"decision": "manual_review", "reason": "possible_duplicate_title", "source_key": source_key, "task_key": task_key, "task": hit}
    if len(title_hits) > 1:
        return {"decision": "manual_review", "reason": "ambiguous_multi_match", "source_key": source_key, "task_key": task_key}

    if candidate.get("status") == "review" or action != "create":
        return {"decision": "manual_review", "reason": f"action_{action}", "source_key": source_key, "task_key": task_key}

    # 5. Auto-create quality gates aligned with review.build_plan (P1-5)
    if not subj or len(subj) < 3:
        return {"decision": "manual_review", "reason": "subject_too_short", "source_key": source_key, "task_key": task_key}
    if not due_iso or not due_date_str:
        return {"decision": "manual_review", "reason": "missing_deadline", "source_key": source_key, "task_key": task_key}
    ts = int(time.time()) if now is None else int(now)
    cutoff = datetime.fromtimestamp(ts, TZ)
    cutoff_date = cutoff.strftime("%Y-%m-%d")
    cutoff_dt = cutoff.strftime("%Y-%m-%d %H:%M")
    clock = deadline.get("time") if isinstance(deadline.get("time"), str) else ""
    if due_date_str < cutoff_date or (clock and f"{due_date_str} {clock}"[:16] < cutoff_dt):
        return {"decision": "manual_review", "reason": "deadline_expired", "source_key": source_key, "task_key": task_key}
    if allowed_senders:
        sender = str(candidate.get("sender") or "").strip()
        if not sender or sender not in allowed_senders:
            return {"decision": "manual_review", "reason": "sender_not_whitelisted", "source_key": source_key, "task_key": task_key}

    return {"decision": "create", "reason": "new_task", "source_key": source_key, "task_key": task_key}


def sync_candidates(
    client: DidaHttpClient | None,
    candidates: list[dict],
    existing_tasks: list[dict],
    project_id: str,
    dedup: DedupStore,
    *,
    dry_run: bool = True,
    now: int | None = None,
    allowed_senders: set[str] | None = None,
) -> dict:
    """Reconcile and optionally write tasks to Dida365 with read-back verification & compensation."""
    if not dry_run and client is None:
        raise DidaError("缺少可写客户端")
    ts = int(time.time()) if now is None else int(now)
    working_tasks = list(existing_tasks)
    batch_source_keys: set[str] = set()
    batch_created_subjects: set[str] = set()
    summary = {
        "mode": "dry_run" if dry_run else "write",
        "created": 0,
        "updated": 0,
        "skipped_completed": 0,
        "skipped_duplicate": 0,
        "manual_review": 0,
        "failed": 0,
        "items": [],
    }
    for cand in candidates:
        plan = match_candidate(cand, working_tasks, dedup, now=ts, allowed_senders=allowed_senders)
        decision = plan["decision"]
        source_key = plan["source_key"]
        task_key = plan["task_key"]
        chat_id = str(cand.get("chat_id") or "")
        due_iso = format_due_iso(cand.get("deadline"))
        subj = normalize_task_subject(str(cand.get("title") or ""), strip_review_prefix=True)

        # In-batch deduplication (P1-9): prevent duplicate creation across groups or duplicate items
        if decision == "create":
            if source_key in batch_source_keys:
                decision = "skip_duplicate"
                plan = dict(plan, decision=decision, reason="duplicate_source_in_batch")
            elif subj and subj in batch_created_subjects:
                decision = "manual_review"
                plan = dict(plan, decision=decision, reason="duplicate_subject_in_batch")
        batch_source_keys.add(source_key)

        if decision == "skip_completed":
            summary["skipped_completed"] += 1
            if not dry_run:
                dedup.record_synced(source_key, task_key, chat_id, status="completed", now=ts)
            summary["items"].append({"decision": decision, "source_key": source_key, "reason": plan["reason"]})
            continue
        if decision == "skip_duplicate":
            summary["skipped_duplicate"] += 1
            summary["items"].append({"decision": decision, "source_key": source_key, "reason": plan["reason"]})
            continue
        if decision == "manual_review":
            summary["manual_review"] += 1
            if not dry_run:
                dedup.enqueue_review(
                    source_key,
                    task_key,
                    chat_id,
                    action=str(cand.get("action") or "review"),
                    title=str(cand.get("title") or ""),
                    due_date=due_iso,
                    reason=str(plan.get("reason") or ""),
                    excerpt=str(cand.get("text") or cand.get("excerpt") or cand.get("title") or ""),
                    now=ts,
                )
                dedup.log_op("review", "queued", chat_id=chat_id, source_key=source_key, detail=plan["reason"], now=ts)
            summary["items"].append({"decision": decision, "source_key": source_key, "reason": plan["reason"]})
            continue

        if dry_run or client is None:
            if decision == "create" and subj:
                batch_created_subjects.add(subj)
            summary["items"].append({"decision": f"preview_{decision}", "source_key": source_key, "due": due_iso})
            continue

        # Live write path (only when explicitly enabled & confirmed)
        claimed = False
        try:
            if decision == "create":
                if not dedup.claim_source(source_key, task_key, chat_id, due_date=due_iso, now=ts):
                    summary["skipped_duplicate"] += 1
                    summary["items"].append({"decision": "skip_duplicate", "source_key": source_key, "reason": "concurrent_claim_exists"})
                    continue
                claimed = True
                content = f"{cand.get('title', '')}\n{SOURCE_MARKER}{source_key}】\n{TASK_KEY_MARKER}{task_key}】"
                created = client.create_task(project_id, str(cand["title"]), content, due_date=due_iso)
                tid = str((created or {}).get("id") or (created or {}).get("taskId") or "")
                # Read-back confirmation
                refreshed = client.load_tasks([project_id], now=ts)
                confirmed = any(t["id"] == tid or source_key in t.get("markers", set()) for t in refreshed)
                if not confirmed:
                    raise DidaError("写入后回读确认未找到新建任务")
                dedup.record_synced(source_key, task_key, chat_id, status="synced", dida_task_id=tid, dida_project_id=project_id, due_date=due_iso, now=ts)
                dedup.log_op("create", "ok", chat_id=chat_id, source_key=source_key, dida_task_id=tid, now=ts)
                if subj:
                    batch_created_subjects.add(subj)
                working_tasks.append({
                    "id": tid,
                    "projectId": project_id,
                    "title": str(cand["title"]),
                    "dueDate": due_iso,
                    "completed": False,
                    "markers": {source_key, task_key},
                })
                summary["created"] += 1
                summary["items"].append({"decision": "created", "source_key": source_key, "task_id": tid})
            elif decision == "update_due" and due_iso:
                target = plan["task"]
                client.update_task_due(target["projectId"], target["id"], due_iso)
                checked = client.load_tasks([target["projectId"]], now=ts)
                if not any(t["id"] == target["id"] and not t.get("completed")
                           and t.get("dueDate") and datetime.fromisoformat(t["dueDate"]) == datetime.fromisoformat(due_iso)
                           for t in checked):
                    raise DidaError("改期未通过回读确认")
                dedup.record_synced(source_key, task_key, chat_id, status="updated", dida_task_id=target["id"], dida_project_id=target["projectId"], due_date=due_iso, now=ts)
                dedup.log_op("update_due", "ok", chat_id=chat_id, source_key=source_key, dida_task_id=target["id"], detail=due_iso, now=ts)
                summary["updated"] += 1
                summary["items"].append({"decision": "updated", "source_key": source_key, "task_id": target["id"]})
        except (DidaError, ValueError) as exc:
            if claimed:
                dedup.release_claim(source_key)
            summary["failed"] += 1
            dedup.enqueue_retry(source_key, chat_id, decision, {"title": cand.get("title"), "due": due_iso, "project_id": project_id}, str(exc), now=ts)
            dedup.log_op(decision, "failed", chat_id=chat_id, source_key=source_key, detail=str(exc), now=ts)
            summary["items"].append({"decision": "failed", "source_key": source_key, "error": str(exc)})

    return summary
