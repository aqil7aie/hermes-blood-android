#!/usr/bin/env python3
"""Long-conversation gate: 1200 Arabic rows must open deferred (small frame,
true count, hydrating) and page back exactly, never empty/index -1."""
import json, os, sqlite3, sys, time, urllib.request
sys.path.insert(0, ".github/scripts")
from rpc_test import Ws, cookie_header

cookies = sys.argv[1]
home = os.environ.get("REPRO_HOME", "/tmp/reprohome")
sid = "long-history-exp17"
N = 1200
now = time.time()
candidates = []
if os.environ.get("LONG_SEED","1")=="1":
    import glob
    for pat in (os.path.join(home,"state*.db"), "/tmp/**/state*.db",
                os.path.expanduser("~/.hermes/**/state*.db")):
        candidates += glob.glob(pat, recursive=True)
for path in sorted(set(candidates)):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        continue
    db = sqlite3.connect(path, timeout=30)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone():
            continue
        db.execute("DELETE FROM messages WHERE session_id=?", (sid,))
        db.execute("INSERT OR REPLACE INTO sessions(id,source,started_at) VALUES(?,?,?)",
                   (sid, "cli", now))
        rows = []
        for i in range(N):
            role = "tool" if i % 100 == 99 else ("user" if i % 2 == 0 else "assistant")
            rows.append((sid, role, "LONG-%04d " % i + "نص عربي طويل للفحص " * 20,
                         now + i, 1, 0))
        db.executemany(
            "INSERT INTO messages(session_id,role,content,timestamp,active,compacted) "
            "VALUES(?,?,?,?,?,?)", rows)
        db.commit()
        print("seeded", path, N, flush=True)
    finally:
        db.close()

if os.environ.get("LONG_SEED_ONLY")=="1":
    print("LONG-SEED-ONLY"); sys.exit(0)
ws = Ws(cookie_header(cookies))
snap = ws.call("session.activate",
               {"session_id": sid, "cols": 80, "display_projection": True})
frame = len(json.dumps(snap, ensure_ascii=False).encode())
print("activate count=%s display=%s hydrating=%s omitted=%s frame=%d" % (
    snap.get("message_count"),
    None if snap.get("display_messages") is None else len(snap["display_messages"]),
    snap.get("hydrating"), snap.get("messages_omitted"), frame), flush=True)
assert snap.get("message_count") == N, snap.get("message_count")
assert snap.get("display_messages") is None, "long snapshot must defer, not dump"
assert snap.get("hydrating") is True
assert frame < 100000, frame

seen, cursor, pages = set(), None, 0
while True:
    params = {"session_id": sid, "order": "latest", "limit": 100}
    if cursor:
        params["cursor"] = cursor
    page = ws.call("session.transcript", params)
    rows = page.get("rows") or []
    assert rows, "empty transcript page at %d" % pages
    for r in rows:
        text = r.get("text") or ""
        assert text.startswith("LONG-"), text[:60]
        seen.add(text.split()[0])
    pages += 1
    cursor = page.get("next_cursor")
    if not cursor:
        break
    assert pages < 20, "paging does not terminate"
print("transcript pages=%d unique=%d" % (pages, len(seen)), flush=True)
assert len(seen) == N, len(seen)
assert "LONG-0000" in seen and "LONG-1199" in seen

hist = ws.call("session.history", {"session_id": sid})
print("history count=%s rows=%d truncated=%s" % (
    hist.get("count"), len(hist.get("messages") or []), hist.get("truncated")), flush=True)
assert hist.get("count") == N
assert 0 < len(hist.get("messages") or []) <= 500
assert hist.get("truncated") is True
print("LONG-HISTORY-PASS")
