"""Local status only. Never report message bodies or identifiers to the cloud."""
from collections import Counter
from local_client import ProviderError


def check_groups(client, groups, start, end, tasks):
    if not isinstance(groups, (list, tuple)) or not groups or len(groups) != len(set(groups)):
        raise ValueError("请选择不重复的群")
    result = []
    for chat in groups:
        if client.closed:
            result.append({"status": "unavailable"})
            continue
        try:
            counts = dict(messages=0, image=0, file=0, voice=0, transcribed=0)
            candidates = client.reconcile(chat, start, end, tasks, counts=counts)
        except PermissionError:
            result.append({"status": "denied"})
        except ProviderError:
            result.append({"status": "unavailable"})
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
            result.append({"status": "read_error"})
        else:
            reasons = Counter(x["reviewReason"] for x in candidates if x["status"] == "review")
            result.append({"status": "ok", "candidates": len(candidates),
                           "counts": counts, "matched": sum(bool(x.get("matches")) for x in candidates),
                           "review": sum(reasons.values()), "reviewReasons": dict(reasons)})
    good = sum(r["status"] == "ok" for r in result)
    status = "ok" if good == len(result) else "partial" if good else "failed"
    return {"status": status, "groups": result, "exit_code": {"ok": 0, "partial": 2, "failed": 1}[status]}
