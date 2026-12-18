"""A tiny stand-in for an OpenAI-compatible server, so the real HTTP code path is exercised in tests.

It never talks to a real model: each test decides what the "model" replies. Nothing here proves that a
real model follows the citation rules, only that the app handles whatever comes back."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def chat(content) -> dict:
    return {"id": "fake", "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}]}


def review_ids(prompt: str) -> list[int]:
    return [int(i) for i in re.findall(r'<review id="(\d+)">', prompt)]


class FakeLLM:
    def __init__(self):
        self.requests: list[dict] = []
        self.headers: list[dict] = []
        self.reply = lambda body: (200, chat("Sound is praised [#1]."))
        self.delay = 0.0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append(body)
                fake.headers.append(dict(self.headers))
                time.sleep(fake.delay)
                status, payload = fake.reply(body)
                raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def prompt(self, n: int = -1) -> str:
        return self.requests[n]["messages"][1]["content"]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
