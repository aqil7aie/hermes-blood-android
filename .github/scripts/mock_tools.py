import json
from http.server import BaseHTTPRequestHandler, HTTPServer

ARABIC = ("هذه شخصية بسيطة قريبة، كل شيء فيها فعل لا وصف. " * 40) + "نهاية الرد الطويل."

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        print(self.command, self.path, flush=True)
    def do_GET(self):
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
        try:
            req = json.loads(body)
        except Exception:
            req = {}
        msgs = req.get("messages") or []
        has_tool = any(m.get("role") == "tool" for m in msgs)
        sys_text = " ".join(str(m.get("content") or "") for m in msgs if m.get("role") == "system")
        if "needs_context" in sys_text:
            message = {"role": "assistant",
                       "content": json.dumps({"title": "إنشاء شخصية رول بلاي", "needs_context": False},
                                             ensure_ascii=False)}
            finish = "stop"
            stream = bool(req.get("stream"))
            b = json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": "mock-model",
                            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                            "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}},
                           ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        stream = bool(req.get("stream"))
        if has_tool:
            message = {"role": "assistant", "content": ARABIC}
            finish = "stop"
        else:
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "call_1", "type": "function",
                 "function": {"name": "terminal", "arguments": json.dumps({"command": "echo أداة-أولى-عربية"})}},
                {"id": "call_2", "type": "function",
                 "function": {"name": "terminal", "arguments": json.dumps({"command": "echo أداة-ثانية-عربية"})}},
            ]}
            finish = "tool_calls"
        if stream:
            delta = dict(message)
            chunks = [
                {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "mock-model",
                 "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "mock-model",
                 "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                 "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}},
            ]
            data = "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
            b = data.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        else:
            b = json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": "mock-model",
                            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                            "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70}},
                           ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

HTTPServer(("127.0.0.1", 8799), H).serve_forever()
