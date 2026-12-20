"""Read-only command line for locally configured, authorized stdio providers."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

from local_client import LocalClient, ProviderError
from batch import check_groups
from group_queries import members, stats, search_groups
from messages import timeline
from resources import resources
from review import build_plan, write_report
from receipt import receipt

TZ = timezone(timedelta(hours=8))

_REDACTED_ENV_KEYS = frozenset({
    "WECHAT_CLOUD_DEVICE_TOKEN",
    "DIDA365_MCP_TOKEN",
    "DIDA_MCP_TOKEN",
    "TICKTICK_MCP_TOKEN",
    "WECHAT_MEMORY_MCP_TOKEN",
    "ADMIN_API_TOKEN",
    "ADMIN_TOKEN",
    "MCP_API_TOKEN",
    "MCP_TOKEN",
})


def sanitized_env(base=None):
    """Return a copy of the environment with sensitive app tokens removed for child MCP processes."""
    source = os.environ if base is None else base
    return {k: v for k, v in source.items() if k.upper() not in _REDACTED_ENV_KEYS}


def start(cmd):
    if (not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd)
            or not Path(cmd[0]).is_absolute() or Path(cmd[0]).suffix.lower() in (".bat", ".cmd")):
        raise ValueError("请指定绝对可执行路径")
    return subprocess.Popen(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, shell=False, env=sanitized_env())


class TaskReader(LocalClient):
    required = {"filter_tasks", "list_completed_tasks_by_date"}

    def load(self, projects, now):
        if not isinstance(projects, list) or not projects or not all(isinstance(p, str) and p.strip() for p in projects):
            raise ValueError("需要指定项目")
        end = datetime.fromtimestamp(now, TZ)
        by_id = {}
        for name, args in [
            ("filter_tasks", {"filter": {"projectIds": projects, "status": [0, -1]}}),
            ("list_completed_tasks_by_date", {"search": {"projectIds": projects,
                "startDate": (end - timedelta(days=365)).isoformat(timespec="seconds"),
                "endDate": end.isoformat(timespec="seconds")}})]:
            self.deadline = time.monotonic() + self.timeout
            result = self._rpc("tools/call", {"name": name,
                "arguments": dict(args, client_timezone="Asia/Shanghai")})
            if result.get("isError"):
                raise ProviderError("任务读取失败")
            data = result.get("structuredContent")
            if data is None:
                blocks = result["content"]
                if len(blocks) != 1 or blocks[0]["type"] != "text":
                    raise ProviderError("任务返回格式不兼容")
                data = json.loads(blocks[0]["text"])
            if isinstance(data, dict):
                if data.get("hasMore") or data.get("has_more") or data.get("nextCursor"):
                    raise ProviderError("任务列表不完整")
                data = next((data[k] for k in ("tasks", "result", "items") if isinstance(data.get(k), list)), None)
            if not isinstance(data, list):
                raise ProviderError("任务格式不兼容")
            for task in data:
                ident = task.get("id") or task.get("taskId")
                if (not ident or not isinstance(task.get("title"), str)
                        or task.get("projectId") not in projects):
                    raise ProviderError("任务项目或字段不匹配")
                by_id[(task["projectId"], ident, name)] = {
                    "id": (task["projectId"], ident), "title": task["title"],
                    "completed": name == "list_completed_tasks_by_date"}
        return list(by_id.values())


def execute(config, args):
    groups = config["groups"]
    if (not isinstance(groups, dict) or not 1 <= len(groups) <= 100
            or not all(isinstance(v, str) and v.endswith("@chatroom") for v in groups.values())
            or len(set(groups.values())) != len(groups)):
        raise ValueError
    end = int(time.time()) if args.end is None else args.end
    if not 1 <= args.hours <= 168:
        raise ValueError
    begin = end - args.hours * 3600
    if args.command == "search" and (not args.keyword or args.group not in groups):
        raise ValueError
    tasks = []
    dida_http = None
    if args.command in ("audit", "plan", "sync"):
        if config.get("ticktick"):
            with TaskReader(start(config["ticktick"]), set(), 60) as reader:
                tasks = reader.load(config["projects"], end)
        else:
            from dida_client import DidaHttpClient, load_dida_token
            token = load_dida_token(config)
            if not token:
                raise ValueError("未配置滴答服务或令牌")
            dida_http = DidaHttpClient(token)
            dida_http.initialize()
            tasks = dida_http.load_tasks(config["projects"], end)
    with LocalClient(start(config["reader"]), set(groups.values()), 90) as client:
        client.voice = args.voice
        if args.command == "members":
            return members(client, groups[args.group], args.keyword or "", args.offset), 0
        if args.command == "stats":
            return stats(client, groups[args.group], begin, end), 0
        if args.command == "search-groups":
            return search_groups(client, groups, begin, end, args.keyword or "", args.offset)
        if args.command == "messages":
            return timeline(client, groups[args.group], begin, end, args.offset), 0
        if args.command in ("resources", "file", "ocr", "transcribe", "zip-list"):
            return resources(client, groups[args.group], begin, end, args.command,
                             args.item, config.get("attachmentRoot"), args.offset), 0
        if args.command == "search":
            return {"results": client.lookup(groups[args.group], begin, end, args.keyword)}, 0
        if args.command == "plan":
            batches = {alias: client.reconcile(chat, begin, end, tasks)
                       for alias, chat in groups.items()}
            return build_plan(batches, tasks, end), 0
        if args.command == "sync":
            from dedup_store import DedupStore
            from dida_client import sync_candidates
            dedup_path = Path(config.get("dedupDb") or (Path.home() / ".wechat-memory" / "dedup.sqlite"))
            dedup = DedupStore(dedup_path)
            write_live = bool(getattr(args, "write", False) and config.get("confirmProductionWrite") is True)
            if write_live and dida_http is None:
                raise ValueError("当前连接只支持对账")
            all_candidates = []
            owners = []
            group_reports = []
            for alias, chat in groups.items():
                try:
                    cands = client.reconcile(chat, begin, end, tasks)
                    owners.extend([len(group_reports)] * len(cands))
                    all_candidates.extend(cands)
                    group_reports.append({
                        "status": "ok",
                        "candidates": len(cands),
                        "review": 0, "reviewReasons": {},
                    })
                except (ProviderError, ValueError, KeyError, OSError):
                    group_reports.append({"status": "unavailable"})
            raw_senders = config.get("allowedSenders")
            if raw_senders is not None and (not isinstance(raw_senders, list) or
                    any(not isinstance(s, str) or not s.strip() for s in raw_senders)):
                raise ValueError("发送人名单格式错误")
            allowed_senders = (
                {str(s).strip() for s in raw_senders if isinstance(s, str) and s.strip()}
                if isinstance(raw_senders, list) else None
            )
            recovered = dedup.reconcile_markers(tasks, set(groups.values()), config["projects"][0],
                                                 int(time.time())) if write_live else 0
            sync_result = sync_candidates(
                dida_http if write_live else None,
                all_candidates,
                tasks,
                config["projects"][0],
                dedup,
                dry_run=not write_live,
                now=int(time.time()),
                allowed_senders=allowed_senders or None,
            )
            sync_result["recovered"] = recovered
            if len(owners) != len(sync_result["items"]):
                raise ValueError("同步结果不完整")
            for idx, item in zip(owners, sync_result["items"]):
                if item["decision"] == "manual_review":
                    group_reports[idx]["review"] += 1
                    reasons = group_reports[idx]["reviewReasons"]
                    reason = item.get("reason") or "manual_review"
                    reasons[reason] = reasons.get(reason, 0) + 1
                if item["decision"] == "failed":
                    group_reports[idx]["status"] = "write_error"
            failed_groups = sum(1 for g in group_reports if g["status"] != "ok")
            code = 1 if failed_groups == len(group_reports) else 2 if (failed_groups or sync_result["failed"]) else 0
            return {"mode": "sync", "sync": sync_result, "groups": group_reports}, code
        report = check_groups(client, list(groups.values()), begin, end, tasks)
        return {"mode": args.command, "summary": receipt(report), "groups": report["groups"]}, report["exit_code"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["members", "stats", "search-groups", "messages", "search", "preview", "audit", "plan", "sync", "resources", "file", "ocr", "transcribe", "zip-list"])
    parser.add_argument("config", type=Path)
    parser.add_argument("--group")
    parser.add_argument("--keyword")
    parser.add_argument("--end", type=int)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--item")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--voice", action="store_true")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    if args.html and args.command != "plan":
        parser.error("--html 仅用于 plan")
    try:
        output, code = execute(json.loads(args.config.read_text(encoding="utf-8-sig")), args)
        if args.html:
            write_report(output, args.html)
            output = output["counts"]
        print(json.dumps(output, ensure_ascii=False))
    except FileExistsError:
        sys.exit("报告已存在，请更换文件名")
    except (OSError, ValueError, KeyError, AttributeError, TypeError, ProviderError,
            OverflowError, RecursionError, subprocess.SubprocessError):
        sys.exit("读取失败，请检查本地服务、授权范围、时间窗口和工具兼容性")
    sys.exit(code)
