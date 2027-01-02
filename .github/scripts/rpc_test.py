#!/usr/bin/env python3
"""Live RPC check of the three exp6 fixes against a running dashboard.

Usage: rpc_test.py COOKIES_FILE
Prints EXP6-RPC-PASS and exits 0 only when every check holds:
- a submit carrying model_override runs on that model and the session keeps it
- config.set model and session.mutate model (no revision named) both stick
- session.history rows all carry plain text
- connectors catalog/accounts/list answer through the wired Nous gateway
"""
import base64
import json
import os
import socket
import struct
import sys
import time
import urllib.request

HOST, PORT = "127.0.0.1", 9129


def cookie_header(path):
    pairs = []
    for line in open(path):
        if line.startswith("#HttpOnly_"):
            line = line[len("#HttpOnly_"):]
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 7 and not line.startswith("#"):
            pairs.append(parts[5] + "=" + parts[6])
    return "; ".join(pairs)


def mint_ticket(cookie):
    req = urllib.request.Request(
        "http://%s:%d/api/auth/ws-ticket" % (HOST, PORT), data=b"{}",
        headers={"Cookie": cookie, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["ticket"]


class Ws:
    def __init__(self, cookie):
        ticket = mint_ticket(cookie)
        self.sock = socket.create_connection((HOST, PORT), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET /api/ws HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\nCookie: %s\r\n"
            "Sec-WebSocket-Protocol: hermes-gateway-v1, hermes-gateway-ticket.%s\r\n\r\n"
            % (HOST, PORT, key, cookie, ticket)
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("handshake closed: %r" % buf[:200])
            buf += chunk
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        if b" 101" not in head.split(b"\r\n")[0]:
            raise RuntimeError("handshake refused: %r" % head[:300])
        self.next_id = 0
        self.events = []

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("socket closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _frame(self):
        payload = b""
        while True:
            b0, b1 = self._read(2)
            fin, opcode = b0 & 0x80, b0 & 0x0F
            length = b1 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read(8))[0]
            data = self._read(length) if length else b""
            if opcode == 9:  # ping -> pong
                self._send(data, opcode=0xA)
                continue
            if opcode == 8:
                raise RuntimeError("server closed the socket")
            payload += data
            if fin:
                return payload

    def _send(self, data, opcode=1):
        mask = os.urandom(4)
        header = bytes([0x80 | opcode])
        n = len(data)
        if n < 126:
            header += bytes([0x80 | n])
        elif n < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(header + mask + masked)

    def call(self, method, params, timeout=120):
        self.next_id += 1
        rid = self.next_id
        self._send(json.dumps(
            {"jsonrpc": "2.0", "id": rid, "method": method, "params": params}
        ).encode())
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = json.loads(self._frame())
            if msg.get("id") == rid:
                if "error" in msg:
                    raise RuntimeError("%s refused: %s" % (method, msg["error"]))
                return msg.get("result")
            self.events.append(msg)
        raise RuntimeError("%s timed out" % method)

    def wait_event(self, kind, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for i, msg in enumerate(self.events):
                params = msg.get("params") or {}
                if params.get("type") == kind or params.get("event") == kind:
                    return self.events.pop(i)
            msg = json.loads(self._frame())
            params = msg.get("params") or {}
            if params.get("type") == kind or params.get("event") == kind:
                return msg
            self.events.append(msg)
        raise RuntimeError("event %s timed out; saw %s" % (
            kind, [ (m.get("params") or {}).get("type") for m in self.events][-10:]))


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" " + str(detail)[:300] if detail else ""))
    if not cond:
        raise SystemExit("EXP6-RPC-FAIL " + name)


def main():
    ws = Ws(cookie_header(sys.argv[1]))

    made = ws.call("session.create", {
        "source": "gui", "model": "mock-model", "provider": "custom"})
    sid = made["session_id"]
    check("create-model", (made.get("info") or {}).get("model") == "mock-model", made.get("info"))

    ws.call("prompt.submit", {
        "session_id": sid, "text": "say hi", "submission_id": "exp6-1",
        "model_override": {"model": "Dolphin-X1-DeepSeek-V4.1-Flash-Beta",
                           "provider": "custom", "reasoning": "none"}})
    ws.wait_event("message.complete")
    info = ws.call("session.info", {"session_id": sid})
    check("override-sticks",
          info.get("model") == "Dolphin-X1-DeepSeek-V4.1-Flash-Beta", info.get("model"))

    history = ws.call("session.history", {"session_id": sid})
    rows = history.get("messages") or []
    check("history-rows", history.get("count", 0) >= 2 and len(rows) >= 2, history.get("count"))
    check("history-text", all(isinstance(r.get("text") or r.get("content"), str) for r in rows),
          [sorted(r.keys()) for r in rows])
    check("history-no-system", all(r.get("role") != "system" for r in rows))

    set_reply = ws.call("config.set", {
        "session_id": sid, "key": "model", "value": "mock-model", "provider": "custom"})
    check("config-set-model", set_reply.get("value") == "mock-model", set_reply)
    info = ws.call("session.info", {"session_id": sid})
    check("config-set-sticks", info.get("model") == "mock-model", info.get("model"))

    mutated = ws.call("session.mutate", {
        "session_id": sid, "request_id": "exp6-mutate-1", "operation": "model",
        "payload": {"model": "Dolphin-X1-DeepSeek-V4.1-Flash-Beta", "provider": "custom"}})
    check("mutate-model", mutated.get("model") == "Dolphin-X1-DeepSeek-V4.1-Flash-Beta", mutated)
    info = ws.call("session.info", {"session_id": sid})
    check("mutate-sticks",
          info.get("model") == "Dolphin-X1-DeepSeek-V4.1-Flash-Beta", info.get("model"))

    catalog = ws.call("connectors.catalog", {})
    slugs = [c.get("slug") for c in catalog.get("connectors") or []]
    check("connectors-catalog", "mock-app" in slugs, slugs)
    accounts = ws.call("connectors.accounts", {})
    check("connectors-accounts", accounts.get("accounts") == [], accounts)
    listed = ws.call("connectors.list", {"owner": {"type": "account"}})
    check("connectors-list", listed.get("available") is True
          and any(c.get("connector") == "mock-app" for c in listed.get("connectors") or []),
          listed)

    print("SESSION_ID=" + sid)
    print("EXP6-RPC-PASS")


if __name__ == "__main__":
    main()
