"""Local status only. Never report message bodies or identifiers to the cloud."""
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
            candidates = client.reconcile(chat, start, end, tasks)
        except PermissionError:
            result.append({"status": "denied"})
        except ProviderError:
            result.append({"status": "unavailable"})
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
            result.append({"status": "read_error"})
        else:
            result.append({"status": "ok", "candidates": len(candidates),
                           "review": sum(x["status"] == "review" for x in candidates)})
    good = sum(r["status"] == "ok" for r in result)
    status = "ok" if good == len(result) else "partial" if good else "failed"
    return {"status": status, "groups": result, "exit_code": {"ok": 0, "partial": 2, "failed": 1}[status]}
