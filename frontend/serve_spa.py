from __future__ import annotations

import argparse
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse


class SPASimpleHTTPRequestHandler(SimpleHTTPRequestHandler):
    """Static file server with SPA fallback to index.html."""

    def translate_path(self, path: str) -> str:
        # Keep parent behavior for normal path translation.
        translated = super().translate_path(path)
        request_path = urlparse(path).path
        decoded = unquote(request_path).lstrip("/")
        absolute = Path(self.directory, decoded).resolve()

        # Serve file directly when it exists.
        if absolute.exists():
            return str(absolute)

        # Route fallback for client-side router paths (e.g. /dashboard).
        return str(Path(self.directory, "index.html"))

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        # Keep console less noisy; uncomment for debugging if needed.
        pass

    def end_headers(self) -> None:
        # Prevent stale frontend bundles from being reused after rebuilds.
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve built SPA with route fallback")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5173)
    parser.add_argument(
        "--dir",
        default=str(Path(__file__).resolve().parent / "dist"),
        help="Directory to serve (defaults to frontend/dist)",
    )
    args = parser.parse_args()

    serve_dir = Path(args.dir).resolve()
    if not serve_dir.exists():
        raise SystemExit(f"Directory not found: {serve_dir}")

    handler = lambda *h_args, **h_kwargs: SPASimpleHTTPRequestHandler(  # noqa: E731
        *h_args, directory=str(serve_dir), **h_kwargs
    )

    httpd = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Serving SPA from {serve_dir} on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
