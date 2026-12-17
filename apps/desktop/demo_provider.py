"""Synthetic stdio fixture. No account, network, or filesystem access."""
import json
import sys
import time

mode = sys.argv[1] if len(sys.argv) > 1 else "demo"
for line in sys.stdin.buffer:
    req = json.loads(line)
    method = req["method"]
    if method == "initialize":
        result = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}}
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        result = {"tools": [] if mode == "missing" else [{"name": "wechat_get_messages"}]}
    elif method == "tools/call":
        if mode == "slow":
            time.sleep(20)
        args = req["params"]["arguments"]
        assert req["params"]["name"] == "wechat_get_messages"
        assert not args["include_media"] and not args["transcribe_voice"]
        assert args["chat"] == "demo@chatroom"
        start = 301 - args["offset"]
        rows = [{"local_id": i, "timestamp": 1800000000 + i,
                 "text": "周五提交实验报告" if i == 1 else "收到"}
                for i in range(max(1, start-299), start+1)]
        page = dict(chat_id=args["chat"], messages=rows, has_more=start > 300,
                    next_offset=300, total_matched=302 if mode == "drift" and start == 1 else 301)
        result = {"content": [{"type": "text", "text": json.dumps({"data": page})}]}
    else:
        raise ValueError
    rid = -1 if mode == "wrong" else req["id"]
    print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result}), flush=True)
