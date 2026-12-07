import json
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


UPSTREAM_PATHS = {
    "catalog": "/products",
    "inventory": "/stock",
    "pricing": "/prices",
    "shipping": "/rates",
}


def load_upstream(item):
    service, path = item
    with urlopen(f"http://{service}:8080{path}", timeout=2) as response:
        return service, json.load(response)["data"]


def route(config, path):
    service = config["name"]
    if path == "/health":
        return 200, {"service": service, "status": "ok"}
    if service != "gateway" and path == config["path"]:
        return 200, {"service": service, "data": config["data"]}
    if service == "gateway" and path == "/summary":
        with ThreadPoolExecutor(max_workers=len(UPSTREAM_PATHS)) as executor:
            try:
                upstream_data = dict(executor.map(load_upstream, UPSTREAM_PATHS.items()))
            except (URLError, TimeoutError, ValueError, KeyError) as error:
                return 503, {"error": "upstream unavailable", "detail": type(error).__name__}
        return 200, {"service": service, "data": upstream_data}
    return 404, {"error": "route not found"}


def main():
    config = json.loads(Path(__file__).with_name("service.json").read_text(encoding="utf-8"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, payload = route(config, self.path)
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("0.0.0.0", 8080), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
