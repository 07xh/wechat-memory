"""Pure decisions based on a task snapshot and read-only dedup lookups."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import time

from dedup_store import DedupStore, stable_source_key, stable_task_key
from task_subject import normalize_task_subject

TZ = timezone(timedelta(hours=8))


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
    raw = value.strip()
    if not raw:
        return ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw
    # Normalize compact offsets like +0000 / -0500 and trailing Z for ISO-8601 parsing
    iso = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    m = re.search(r"([+-])(\d{2})(\d{2})$", iso)
    if m:
        iso = f"{iso[:m.start()]}{m.group(1)}{m.group(2)}:{m.group(3)}"
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            dt = dt.astimezone(TZ)
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        part = raw[:10]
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

    # 1b. If this exact message (source_key) was already applied (including prior reschedule), never re-apply
    if dedup is not None:
        seen_source = dedup.is_seen(source_key, None)
        if seen_source:
            if seen_source["status"] in ("in_progress", "uncertain"):
                # An interrupted POST may already have succeeded. Never replay blindly.
                hits = [t for t in existing_tasks if source_key in t.get("markers", ())]
                ts = int(time.time()) if now is None else int(now)
                if len(hits) == 1 and (
                        (seen_source.get("dida_task_id") and seen_source["dida_task_id"] != hits[0].get("id"))
                        or (seen_source.get("dida_project_id") and seen_source["dida_project_id"] != hits[0].get("projectId"))):
                    return dict(decision="manual_review", reason="readback_identity_conflict",
                                source_key=source_key, task_key=task_key)
                if len(hits) == 1:
                    return dict(decision="recovered", reason="confirmed_by_marker", task=hits[0],
                                source_key=source_key, task_key=task_key)
                fresh = seen_source["status"] == "in_progress" and 0 <= ts - seen_source["updated_at"] < 900
                return dict(decision="pending" if fresh else "manual_review",
                            reason="claim_pending" if fresh else "unconfirmed_write",
                            source_key=source_key, task_key=task_key)
            if seen_source["status"] == "completed":
                return {"decision": "skip_completed", "reason": "completed_in_local_store", "source_key": source_key, "task_key": task_key}
            return {"decision": "skip_duplicate", "reason": "source_already_processed", "source_key": source_key, "task_key": task_key}

    # 1. Cancel notices ALWAYS go to manual review (never auto-delete existing tasks!)
    if action == "cancel":
        return {"decision": "manual_review", "reason": "cancel_notice_requires_human", "source_key": source_key, "task_key": task_key}

    if action != "create" or candidate.get("status") == "review" or candidate.get("manualReview"):
        return dict(decision="manual_review", reason=candidate.get("reviewReason") or f"action_{action}",
                    source_key=source_key, task_key=task_key)
    if allowed_senders is not None and str(candidate.get("sender") or "").strip() not in allowed_senders:
        return dict(decision="manual_review", reason="sender_not_whitelisted",
                    source_key=source_key, task_key=task_key)

    # 2. Exact marker match against Dida365 tasks
    marker_hits = [t for t in existing_tasks if source_key in t.get("markers", set()) or task_key in t.get("markers", set())]
    if marker_hits:
        if any(t.get("completed") for t in marker_hits):
            return {"decision": "skip_completed", "reason": "completed_in_dida", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}
        return {"decision": "skip_duplicate", "reason": "matched_marker", "source_key": source_key, "task_key": task_key, "task": marker_hits[0]}

    # 3. Persistent local dedup store check by task_key (already scoped with due_date when present)
    if dedup is not None:
        seen = dedup.is_seen(source_key, task_key)
        if seen:
            if seen["status"] == "completed":
                return {"decision": "skip_completed", "reason": "completed_in_local_store", "source_key": source_key, "task_key": task_key}
            if seen["status"] in ("uncertain", "in_progress"):
                return dict(decision="manual_review", reason="related_write_unconfirmed",
                            source_key=source_key, task_key=task_key)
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
            return {"decision": "skip_completed", "reason": "completed_title_match", "source_key": source_key, "task_key": task_key, "task": hit}
        return {"decision": "manual_review", "reason": "possible_duplicate_title", "source_key": source_key, "task_key": task_key, "task": hit}
    if len(title_hits) > 1:
        return {"decision": "manual_review", "reason": "ambiguous_multi_match", "source_key": source_key, "task_key": task_key}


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
    return {"decision": "create", "reason": "new_task", "source_key": source_key, "task_key": task_key}
