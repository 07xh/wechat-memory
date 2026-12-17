"""Local-only summary projection. This module never sends a request."""
import json

from snapshot_run import run


def receipt(report):
    groups = report["groups"]
    if isinstance(groups, dict):
        groups = list(groups.values())
    if not isinstance(groups, list) or not 1 <= len(groups) <= 100:
        raise ValueError("invalid group count")
    fields = dict(groups=len(groups), failed=0, cached=0, candidates=0, review=0)
    for item in groups:
        status = item["status"]
        if status in ("missing", "invalid", "denied", "state_error", "read_error", "unavailable"):
            fields["failed"] += 1
        elif status in ("ok", "cached"):
            count, review = item["candidates"], item["review"]
            if type(count) is not int or type(review) is not int or not 0 <= review <= count <= 30000:
                raise ValueError("invalid counts")
            fields["cached"] += int(status == "cached")
            fields["candidates"] += count
            fields["review"] += review
        else:
            raise ValueError("invalid status")
    failed = fields["failed"]
    code = 0 if not failed else 1 if failed == len(groups) else 2
    if report["exit_code"] != code or report["status"] != ("ok", "failed", "partial")[code]:
        raise ValueError("inconsistent result")
    return dict(op="audit_summary", **fields)


if __name__ == "__main__":
    import argparse
    import sqlite3
    import sys
    parser = argparse.ArgumentParser(description="离线生成对账统计，不联网")
    parser.add_argument("directory")
    args = parser.parse_args()
    try:
        report = run(args.directory)
        print(json.dumps(receipt(report)))
    except (KeyError, TypeError, ValueError, sqlite3.Error, OSError, RecursionError):
        sys.exit("无法生成对账统计")
    sys.exit(report["exit_code"])
