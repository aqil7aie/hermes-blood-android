import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        print(self.command, self.path, flush=True)
    def do_GET(self):
        # Mock Nous portal + connector gateway for the connectors screen.
        if self.path.startswith("/api/v1/connectors/catalog"):
            payload = {"connectors": [{"slug": "mock-app", "name": "Mock App",
                        "description": "A mock connector", "category": "test",
                        "logoUrl": None}]}
        elif self.path.startswith("/api/v1/connectors/accounts"):
            payload = {"accounts": []}
        elif self.path.startswith("/v1/connectors"):
            payload = {"items": [{"connector": "mock-app", "enabled": True,
                        "connected": False, "connectionStatus": None,
                        "statusReason": None, "disabledTools": []}],
                       "nextCursor": ""}
        else:
            payload = {"data": [{"id": "mock-model", "object": "model"},
                                {"id": "Dolphin-X1-DeepSeek-V4.1-Flash-Beta", "object": "model"}]}
        b = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        print(body[:1000].decode("utf-8", "replace"), flush=True)
        # Simulate Dolphin/dphn: reasoning on (or a generic medium effort)
        # is refused as malformed; thinking disabled is accepted.
        try:
            req = json.loads(body)
        except Exception:
            req = {}
        thinking = (req.get("thinking") or {}).get("type")
        if thinking == "enabled" or req.get("reasoning_effort") in ("medium", "low", "minimal"):
            b = json.dumps({"error": {"message": "backend returned HTTP 400", "type": "malformed"}}).encode()
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        print("DOLPHIN-ACCEPT thinking=%s effort=%s" % (thinking, req.get("reasoning_effort")), flush=True)
        if b'"stream":true' in body or b'"stream": true' in body:
            chunks = [
                {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "mock-model",
                 "choices": [{"index": 0, "delta": {"role": "assistant", "content": "MOCK-OK"}, "finish_reason": None}]},
                {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "mock-model",
                 "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}},
            ]
            data = "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
            b = data.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        else:
            b = json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": "mock-model",
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": "MOCK-OK"}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

HTTPServer(("127.0.0.1", 8799), H).serve_forever()
