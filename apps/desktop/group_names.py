"""Opt-in name directory. Never include a chat ID or message in the upload."""

import hashlib
import json
from pathlib import Path
import re

import cloud_link


def cache_path(path):
    return Path(str(path) + ".names.json")


def fingerprint(groups):
    return hashlib.sha256(json.dumps(groups, sort_keys=True).encode()).hexdigest()


def labels(path, groups):
    try:
        data = json.loads(cache_path(path).read_bytes())
        if data["fingerprint"] == fingerprint(groups):
            return data["names"]
    except (ValueError, OSError, KeyError, TypeError):
        pass
    return {}


def display_names(path, groups):
    names = labels(path, groups)
    values = [names.get(alias) or alias for alias in groups]
    return [
        name if values.count(name) == 1 else f"{name}（{alias}）"
        for alias, name in zip(groups, values)
    ]


def publish(path):
    from connect import LocalClient, start
    from messages import discover

    scope = cloud_link.scope(path)
    key = cloud_link.token(path)
    if not scope or not key or not cloud_link.managed(path):
        raise ValueError("请先绑定本机并启用群查询")
    groups = scope["groups"]
    with LocalClient(start(scope["reader"]), set(groups.values()), 60) as client:
        sessions = dict(discover(client))
    names = {a: sessions.get(chat, "").strip() for a, chat in groups.items()}
    if any(
        not re.fullmatch("[a-zA-Z0-9_-]{1,64}", a)
        or not name
        or name == "未命名群"
        or "@chatroom" in name
        for a, name in names.items()
    ):
        raise ValueError("未找到全部授权群，保留原名称")
    if scope != cloud_link.scope(path):
        raise ValueError("群授权已变更")
    rows = [{"alias": a, "name": name} for a, name in names.items()]
    result = cloud_link._http_json(
        cloud_link.BASE + "/v1/devices/me/group-names", key, {"groups": rows}
    )
    if not result.get("ok") or result["count"] != len(names):
        raise ValueError("群名称同步失败")
    target = cache_path(path)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({"fingerprint": fingerprint(groups), "names": names}),
        encoding="utf8",
    )
    tmp.replace(target)
    return len(names)
