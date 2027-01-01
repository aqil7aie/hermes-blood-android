#!/usr/bin/env python3
import sqlite3, sys, time
sys.path.insert(0, ".github/scripts")
from rpc_test import Ws, cookie_header
cookies, sid = sys.argv[1], sys.argv[2]
db = sqlite3.connect("/tmp/tryhome/state.db")
child = sid + "-child"
now = time.time()
db.execute("INSERT OR REPLACE INTO sessions(id,source,parent_session_id,started_at) VALUES(?,?,?,?)",
           (child, "cli", sid, now))
db.execute("INSERT INTO messages(session_id,role,content,timestamp,active,compacted) VALUES(?,?,?,?,1,0)",
           (child, "user", "CHAIN-CHILD-TEXT", now))
db.execute("INSERT INTO messages(session_id,role,content,timestamp,active,compacted) VALUES(?,?,?,?,0,1)",
           (sid, "assistant", "CHAIN-COMPACTED-TEXT", now - 10))
db.execute("INSERT INTO messages(session_id,role,content,timestamp,active,compacted) VALUES(?,?,?,?,1,0)",
           (child, "bogus-role", "CHAIN-BAD-TEXT", now + 1))
db.execute("INSERT INTO messages(session_id,role,content,timestamp,active,compacted) VALUES(?,?,?,?,1,0)",
           (child, "tool", "CHAIN-TOOL-\u0639\u0631\u0628\u064a-\u0646\u0635-\u0637\u0648\u064a\u0644", now + 2))
db.commit(); db.close()
ws = Ws(cookie_header(cookies))
history = ws.call("session.history", {"session_id": sid})
texts = [r.get("text", "") for r in history.get("messages") or []]
assert any("CHAIN-CHILD-TEXT" in t for t in texts), texts
assert any("CHAIN-COMPACTED-TEXT" in t for t in texts), texts
assert not any("CHAIN-BAD-TEXT" in t for t in texts), texts
print("CHAIN-HISTORY-PASS", len(texts))
