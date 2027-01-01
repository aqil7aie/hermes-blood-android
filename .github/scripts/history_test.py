#!/usr/bin/env python3
"""History refresh must survive close/reopen and restart.

Usage: history_test.py COOKIES_FILE SESSION_ID
The seeded store (chain_test.py) holds a parent segment, a continuation
child whose parent did not end in compression, a compacted row and an
Arabic tool row. Every refresh path the remote can take must return the
whole chat, with row ids and timestamps, and never an empty page for a
chat that has messages.
"""
import json
import sys
import urllib.request

sys.path.insert(0, ".github/scripts")
from rpc_test import Ws, cookie_header

HOST, PORT = "127.0.0.1", 9129
cookies, sid = sys.argv[1], sys.argv[2]
child = sid + "-child"
cookie = cookie_header(cookies)


def rest(path):
    req = urllib.request.Request(
        "http://%s:%d%s" % (HOST, PORT, path), headers={"Cookie": cookie})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def texts(rows):
    return [r.get("text") or r.get("content") or "" for r in rows]


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" " + str(detail)[:300] if detail else ""))
    if not cond:
        raise SystemExit("HISTORY-FAIL " + name)


# REST refresh of the continuation child sees the whole conversation.
for target in (sid, child):
    page = rest("/api/sessions/%s/messages?limit=50" % target)
    got = texts(page.get("messages") or [])
    check("rest-chain-" + target[-5:],
          any("CHAIN-CHILD-TEXT" in t for t in got)
          and any("CHAIN-COMPACTED-TEXT" in t for t in got), got)

# Arabic tool output previewed by chars, not bytes.
page = rest("/api/sessions/%s/messages?limit=50&tool_preview_chars=5" % child)
check("rest-tool-preview", bool(page.get("messages")), page.get("pagination"))

ws = Ws(cookie)

# Resume after restart: rows carry identity and time.
snap = ws.call("session.resume", {"session_id": child})
rows = snap.get("messages") or []
check("resume-rows", len(rows) >= 3, len(rows))
check("resume-row-id", all(r.get("row_id") for r in rows),
      [sorted(r.keys()) for r in rows])
check("resume-timestamp", all(r.get("timestamp") for r in rows))
check("resume-count", snap.get("message_count", 0) >= len(rows),
      snap.get("message_count"))

# Deferred history still reports the true count.
snap = ws.call("session.resume", {"session_id": child, "defer_history": True})
check("defer-count", snap.get("message_count", 0) >= 3, snap.get("message_count"))

history = ws.call("session.history", {"session_id": child})
rows = history.get("messages") or []
got = texts(rows)
check("history-chain",
      any("CHAIN-CHILD-TEXT" in t for t in got)
      and any("CHAIN-COMPACTED-TEXT" in t for t in got), got)
check("history-row-id", all(r.get("row_id") for r in rows))

# A cursor parked at the end restarts the page instead of emptying it.
page = ws.call("session.transcript", {
    "session_id": child, "order": "latest", "limit": 100,
    "cursor": "latest:0:e3b0c44298fc1c14"})
check("transcript-end-cursor",
      bool(page.get("rows")) and page.get("reset") is True, page.get("total"))
page = ws.call("session.transcript", {
    "session_id": child, "order": "latest", "limit": 2})
check("transcript-latest", len(page.get("rows") or []) == 2, page.get("total"))

print("HISTORY-REFRESH-PASS")
