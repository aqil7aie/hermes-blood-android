import json, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Mock of Aqeel's Cloudflare bridge shape: /bot<token>/<method> and /file/bot<token>/<path>
sent = []
updates_served = False

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def reply(self, result):
        b = json.dumps({"ok": True, "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def handle_method(self, method, body):
        global updates_served
        print("TG-CALL", method, json.dumps(body)[:500], flush=True)
        if method == "getMe":
            return self.reply({"id": 424242, "is_bot": True, "first_name": "Blood", "username": "blood_mock_bot", "can_join_groups": True, "can_read_all_group_messages": False, "supports_inline_queries": False})
        if method == "getUpdates":
            if not updates_served:
                updates_served = True
                return self.reply([{"update_id": 1001, "message": {
                    "message_id": 7,
                    "from": {"id": 42, "is_bot": False, "first_name": "Aqeel", "username": "aqeel"},
                    "chat": {"id": 42, "type": "private", "first_name": "Aqeel", "username": "aqeel"},
                    "date": int(time.time()), "text": "مرحبا من تيليجرام عبر الجسر"}}])
            time.sleep(1)
            return self.reply([])
        if method in ("sendMessage", "sendRichMessage", "editMessageText"):
            sent.append(body)
            text = body.get("text") or ""
            print("TG-SENT", text[:300], flush=True)
            return self.reply({"message_id": 99, "from": {"id": 424242, "is_bot": True, "first_name": "Blood", "username": "blood_mock_bot"},
                               "chat": {"id": body.get("chat_id", 42), "type": "private"}, "date": int(time.time()), "text": text})
        if method == "getFile":
            return self.reply({"file_id": "f1", "file_unique_id": "u1", "file_size": 3, "file_path": "documents/file_1.txt"})
        if method == "getChat":
            return self.reply({"id": 42, "type": "private", "first_name": "Aqeel"})
        if method == "getWebhookInfo":
            return self.reply({"url": "", "has_custom_certificate": False, "pending_update_count": 0})
        return self.reply(True)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b""
        try:
            body = json.loads(raw) if raw else {}
        except Exception:
            body = {}
        m = re.match(r"^/bot[^/]+/([A-Za-z]+)$", self.path.split("?")[0])
        if not m:
            print("TG-BADPATH", self.path, flush=True)
            self.send_response(404); self.end_headers(); return
        self.handle_method(m.group(1), body)
    def do_GET(self):
        m = re.match(r"^/bot[^/]+/([A-Za-z]+)$", self.path.split("?")[0])
        if m:
            return self.handle_method(m.group(1), {})
        if self.path.startswith("/file/bot"):
            print("TG-FILE", self.path, flush=True)
            b = b"abc"
            self.send_response(200); self.send_header("Content-Length", "3"); self.end_headers(); self.wfile.write(b); return
        self.send_response(404); self.end_headers()

ThreadingHTTPServer(("127.0.0.1", 8798), H).serve_forever()
