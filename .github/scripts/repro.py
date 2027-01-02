#!/usr/bin/env python3
"""Realistic phone repro: new chat, tool-call turn, Arabic reply, then every
refresh path the remote could take; run again after a dashboard restart."""
import json, sqlite3, sys, urllib.request, urllib.error
sys.path.insert(0, ".")
from rpc_test import Ws, cookie_header

HOST, PORT = "127.0.0.1", 9129
cookies = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "turn"
sid_file = "sid.txt"
cookie = cookie_header(cookies)

def rest(path):
    req = urllib.request.Request("http://%s:%d%s" % (HOST, PORT, path),
                                 headers={"Cookie": cookie})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:
            return e.code, {}

FAILURES = []
def show(name, rows, extra=""):
    if not rows:
        FAILURES.append(name)
    texts = [(r.get("role"), (r.get("text") or r.get("content") or "")[:40]
              if isinstance(r.get("text") or r.get("content"), str) else type(r.get("content")).__name__)
             for r in rows]
    print("%s count=%d %s rows=%s" % (name, len(rows), extra, texts), flush=True)

ws = Ws(cookie)
if mode == "turn":
    made = ws.call("session.create", {"source": "gui", "model": "mock-model",
                                      "provider": "custom", "yolo": True})
    sid = made["session_id"]
    open(sid_file, "w").write(sid)
    print("SID", sid, "create messages:", len(made.get("messages") or []),
          "count:", made.get("message_count"), flush=True)
    ws.call("prompt.submit", {"session_id": sid,
                              "text": "هلو سويلي شخصيه رول بلي نشوف قدراتك خليها بسيطه",
                              "submission_id": "repro-1"})
    ws.wait_event("message.complete", timeout=180)
    print("TURN-DONE", flush=True)
    ws.call("prompt.submit", {"session_id": sid, "text": "جيد جيد اي مقترحات بعد",
                              "submission_id": "repro-2"})
    ws.wait_event("message.complete", timeout=180)
    print("TURN2-DONE", flush=True)
else:
    sid = open(sid_file).read().strip()
    print("SID", sid, flush=True)

# RPC refresh paths
try:
    h = ws.call("session.history", {"session_id": sid})
    show("rpc-history", h.get("messages") or [], "count=%s" % h.get("count"))
except Exception as e:
    print("rpc-history ERROR", e, flush=True)
for order in ("latest", "oldest"):
    try:
        p = ws.call("session.transcript", {"session_id": sid, "order": order, "limit": 100})
        show("rpc-transcript-" + order, p.get("rows") or [],
             "total=%s reset=%s next=%s" % (p.get("total"), p.get("reset"), p.get("next_cursor")))
    except Exception as e:
        print("rpc-transcript-" + order, "ERROR", e, flush=True)
for label, params in (
        ("cursor-empty", {"session_id": sid, "order": "latest", "limit": 100, "cursor": ""}),
        ("cursor-null", {"session_id": sid, "order": "latest", "limit": 100, "cursor": None}),
        ("limit-1000", {"session_id": sid, "order": "latest", "limit": 1000}),
        ("limit-0", {"session_id": sid, "order": "latest", "limit": 0}),
        ("profile-default", {"session_id": sid, "order": "latest", "limit": 100, "profile": "default"}),
        ("inline-images", {"session_id": sid, "order": "latest", "limit": 100, "inline_images": True}),
        ("history-profile", None),
):
    try:
        if params is None:
            p = ws.call("session.history", {"session_id": sid, "profile": "default"})
            show("rpc-" + label, p.get("messages") or [], "count=%s" % p.get("count"))
        else:
            p = ws.call("session.transcript", params)
            show("rpc-transcript-" + label, p.get("rows") or [],
                 "total=%s reset=%s" % (p.get("total"), p.get("reset")))
    except Exception as e:
        print("rpc-transcript-" + label, "ERROR", e, flush=True)
for label, params in (("defer", {"defer_history": True, "omit_messages": True}),
                      ("omit", {"omit_messages": True})):
    try:
        snap = ws.call("session.resume", dict(params, session_id=sid))
        info = snap.get("info") or {}
        print("rpc-resume-" + label, "rows=", len(snap.get("messages") or []),
              "display=", snap.get("display_messages"),
              "count=%s omitted=%s hydrating=%s revision=%s generation=%s info_revision=%s" % (
                  snap.get("message_count"), snap.get("messages_omitted"),
                  snap.get("hydrating"), snap.get("revision"),
                  snap.get("execution_generation"), info.get("revision")), flush=True)
        # An empty display list reads as a final empty chat (last row
        # index -1); deferred/omitted must be null, hydrating named,
        # and a revision of 0 reads as "no revision" to the remote.
        if snap.get("display_messages") == []:
            FAILURES.append("resume-" + label + "-empty-display")
        if label == "defer" and snap.get("hydrating") is not True:
            FAILURES.append("resume-defer-not-hydrating")
        if not snap.get("revision") or not snap.get("execution_generation"):
            FAILURES.append("resume-" + label + "-no-revision")
        if not info.get("revision"):
            FAILURES.append("resume-" + label + "-info-no-revision")
        if not snap.get("message_count"):
            FAILURES.append("resume-" + label + "-zero-count")
    except Exception as e:
        FAILURES.append("resume-" + label)
        print("rpc-resume-" + label, "ERROR", e, flush=True)
try:
    snap = ws.call("session.resume", {"session_id": sid, "display_projection": True})
    show("rpc-resume", snap.get("messages") or [], "count=%s" % snap.get("message_count"))
    show("rpc-resume-display", snap.get("display_messages") or [],
         "count=%s" % snap.get("message_count"))
except Exception as e:
    print("rpc-resume ERROR", e, flush=True)

# The official remote opens a stored conversation with the old wire name.
try:
    snap = ws.call("session.activate", {"session_id": sid, "cols": 80, "display_projection": True})
    rows = snap.get("display_messages") or snap.get("messages") or []
    show("rpc-activate", rows, "count=%s" % snap.get("message_count"))
    if not rows:
        FAILURES.append("activate-empty")
    else:
        print("ACTIVATE-PASS", len(rows), flush=True)
except Exception as e:
    FAILURES.append("activate")
    print("rpc-activate ERROR", e, flush=True)

# REST refresh paths
for q in ("limit=50", "order=latest&limit=50", "order=oldest&limit=50",
          "order=latest&limit=50&tool_preview_chars=200",
          "order=latest&limit=50&omit_tool_outputs=true",
          "before_cursor=", "profile=default&order=latest&limit=50",
          "order=latest&limit=50&include_compacted=true"):
    code, page = rest("/api/sessions/%s/messages?%s" % (sid, q))
    show("rest[" + q + "] HTTP%d" % code, page.get("messages") or [],
         "detail=%s pagination=%s" % (page.get("detail"), page.get("pagination")))

# Lists + bearer-token REST, as the remote client carries them
try:
    lst = ws.call("session.list", {"limit": 50})
    print("rpc-list", json.dumps(lst, ensure_ascii=False)[:800], flush=True)
except Exception as e:
    print("rpc-list ERROR", e, flush=True)
for path in ("/api/profiles/sessions?exclude_pinned=true", "/api/profiles/sessions/sidebar",
             "/api/sessions?limit=50", "/api/profiles"):
    code, page = rest(path)
    print("rest-list", path, "HTTP", code, json.dumps(page, ensure_ascii=False)[:600], flush=True)
try:
    token = json.load(open("login.json")).get("access_token") or ""
except Exception:
    token = ""
if token:
    req = urllib.request.Request(
        "http://%s:%d/api/sessions/%s/messages?order=latest&limit=50" % (HOST, PORT, sid),
        headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            page = json.load(resp)
            show("rest-bearer HTTP%d" % resp.status, page.get("messages") or [])
    except urllib.error.HTTPError as e:
        print("rest-bearer HTTP", e.code, e.read()[:300], flush=True)

# A hidden, foreign-profile-stamped session still answers its history:
# refusing answered 404 with no messages and the remote drew empty.
import os
home0 = os.environ.get("REPRO_HOME", "")
if home0:
    for name in ("state.db", "state.blood.db"):
        path = os.path.join(home0, name)
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            continue
        db = sqlite3.connect(path, timeout=30)
        try:
            db.execute("UPDATE sessions SET hidden=1, profile_name='other' WHERE id=?", (sid,))
            db.commit()
        except Exception as e:
            print("hidden-stamp", name, "ERROR", e, flush=True)
        db.close()
    code, page = rest("/api/sessions/%s/messages?order=latest&limit=50" % sid)
    show("rest-hidden-profile HTTP%d" % code, page.get("messages") or [],
         "detail=%s" % page.get("detail"))
    for name in ("state.db", "state.blood.db"):
        path = os.path.join(home0, name)
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            continue
        db = sqlite3.connect(path, timeout=30)
        try:
            db.execute("UPDATE sessions SET hidden=0, profile_name='default' WHERE id=?", (sid,))
            db.commit()
        except Exception:
            pass
        db.close()

# What the store actually holds
home = os.environ.get("REPRO_HOME", "")
for name in ("state.db", "state.blood.db"):
    path = os.path.join(home, name)
    if not os.path.exists(path):
        print("DB", name, "absent", flush=True)
        continue
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        sess = db.execute("SELECT id,source,profile_name,parent_session_id,message_count,title "
                          "FROM sessions").fetchall()
        msgs = db.execute("SELECT id,session_id,role,active,compacted,display_kind,"
                          "substr(coalesce(message_uid,''),1,8),length(coalesce(content,'')) "
                          "FROM messages ORDER BY id").fetchall()
        print("DB", name, "sessions=", sess, flush=True)
        print("DB", name, "messages=", msgs, flush=True)
    except Exception as e:
        print("DB", name, "ERROR", e, flush=True)
    db.close()
print("REPRO-DONE", mode, "failures=", FAILURES, flush=True)
if not FAILURES:
    print("EXP14-REPRO-PASS", mode, flush=True)
