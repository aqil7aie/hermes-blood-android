import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        print(self.command, self.path, flush=True)
    def do_GET(self):
        b = json.dumps({"data": [{"id": "mock-model", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        print(body[:1000].decode("utf-8", "replace"), flush=True)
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
