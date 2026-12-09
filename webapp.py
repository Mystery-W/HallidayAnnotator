"""Serve the local IFG workbench from a checkout or an extracted distribution."""
from __future__ import annotations

import argparse
import json
import logging
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from urllib.error import URLError

from halliday import annotate, __version__
from halliday.common import catalogue
from halliday.appraisal_systems import network

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "workbench"
LOG = logging.getLogger("ifg.web")
MODEL_LOCK = threading.Lock()
# Allow only semantic settings. A browser request cannot select a model or file path.
OPTIONS = {"systems", "statuses", "cohesion_window", "speaker_labels", "pronunciations",
           "process_lexicon", "token_rules", "register", "lexical_relations", "prosody",
           "review", "source_sha256", "appraisal_lexicon", "appraisal_window","appraisal_systems","appraisal_review"}
EXAMPLES = {"courtyard": "samples/courtyard.txt", "hearing": "examples/32_review_of_the_decision.txt",
            "archive": "examples/34_lens_archive.txt","appraisal_projection":"samples/appraisal_projection.txt"}


class Workbench(BaseHTTPRequestHandler):
    """Serve fixed assets and analyze a request in memory. Never log the input discourse."""

    def send_data(self, data: bytes, content_type: str, status: int = 200) -> None:
        """Return a length-delimited response with UTF-8 or opaque binary contents."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def reply(self, data: object, status: int = 200) -> None:
        """Serialize Unicode JSON, preserving character offsets used by the engine."""
        self.send_data(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(),
                       "application/json; charset=utf-8", status)

    def local_request(self) -> bool:
        """Reject requests for an unrelated hostname or from another website."""
        host = self.headers.get("Host", "")
        port = self.server.server_port
        return (host in {f"127.0.0.1:{port}", f"localhost:{port}"} and
                self.headers.get("Origin") in {None, f"http://{host}"})

    def do_GET(self) -> None:
        """Supply the page, its scripts, and read-only example and catalogue resources."""
        if not self.local_request():
            return self.reply({"error":"请使用本机地址打开应用。"}, 403)
        path = urlsplit(self.path).path
        if path == "/api/setup":
            examples = {k:(ROOT/v).read_text(encoding="utf-8-sig") for k,v in EXAMPLES.items()}
            lesson = json.loads((ASSETS/"apology.json").read_text(encoding="utf-8"))
            return self.reply({"software_version":__version__, "catalogue":catalogue(), "examples":{"apology":lesson["text"], "inversion":"Under no circumstances should we destroy our souls which are hot.", **examples},
                               "lesson":lesson, "appraisal_network":network()})
        files = {"/":("index.html","text/html"), "/app.js":("app.js","text/javascript"),
                 "/english.js":("english.js","text/javascript"), "/locale.js":("locale.js","text/javascript"),
                 "/style.css":("style.css","text/css"), "/reference":("reference.html","text/html"),
                 "/framework":("framework.html","text/html"), "/framework-rows.js":("framework-rows.js","text/javascript")}
        if path not in files:
            return self.reply({"error":"页面不存在。"}, 404)
        name, mime = files[path]
        self.send_data((ASSETS/name).read_bytes(), mime+"; charset=utf-8")

    def do_POST(self) -> None:
        """Run one analysis through the original Python engine with the submitted options."""
        if not self.local_request():
            return self.reply({"error":"请使用本机地址打开应用。"}, 403)
        if self.path != "/api/analyze":
            return self.reply({"error":"未知接口。"}, 404)
        if self.headers.get_content_type() != "application/json":
            return self.reply({"error":"分析请求需要 JSON。"}, 415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                raise ValueError("缺少请求正文。")
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict):
                raise ValueError("分析请求需要一个对象。")
            source, options = request.get("text"), request.get("config", {})
            if not isinstance(source,str) or not source.strip():
                raise ValueError("请输入英语句子或语篇。")
            if not isinstance(options, dict) or set(options) - OPTIONS:
                raise ValueError("配置包含未知参数，请检查 JSON 字段。")
            with MODEL_LOCK:
                result = annotate(source, options)
        except (ValueError, TypeError, KeyError) as exc:
            return self.reply({"error":str(exc)}, 400)
        except Exception:
            LOG.exception("Analysis failed")
            return self.reply({"error":"本地分析失败，请查看启动窗口中的错误记录。"}, 500)
        self.reply(result)


def main() -> None:
    """Launch on localhost. Optional browser opening also works after copying the package."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.open and args.port:
        url = f"http://127.0.0.1:{args.port}/"
        try:
            with urlopen(url+"api/setup", timeout=2) as response:
                metadata = json.load(response)
                existing = isinstance(metadata,dict) and "F-001" in metadata.get("catalogue",{}) and "apology" in metadata.get("examples",{})
        except (URLError, ValueError, OSError):
            existing = False
        if existing:
            if metadata.get("software_version") != __version__:
                parser.exit(1, f"An older Halliday workbench is using port {args.port}. Stop it or run webapp.py --port {args.port+1} --open.\n")
            webbrowser.open(url)
            return
    with ThreadingHTTPServer(("127.0.0.1",args.port), Workbench) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Halliday workbench: {url}", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

