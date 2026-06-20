#!/usr/bin/env python3
"""Deterministic integration checks for Fathom pagination/cursor behavior."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _PaginationHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallPaginationHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		data = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def _record(self, path: str) -> int:
		state = self.server.state  # type: ignore[attr-defined]
		counts = state["counts"]
		counts[path] = counts.get(path, 0) + 1
		return int(counts[path])

	def do_GET(self) -> None:
		state = self.server.state  # type: ignore[attr-defined]
		path_only = self.path.split("?", 1)[0]
		_ = self._record(path_only)

		if path_only == "/external/v1/meetings":
			parsed = urlparse(self.path)
			query = parse_qs(parsed.query)
			state["meeting_queries"].append({k: list(v) for k, v in query.items()})

			cursor = query.get("cursor", [""])[0]
			if cursor == "":
				self._json(
					200,
					{
						"meetings": [
							{"id": "rec_page_1", "title": "Page 1 - A", "created_at": "2026-06-01"},
							{"id": "rec_page_2", "title": "Page 1 - B", "created_at": "2026-06-01"},
						],
						"next_cursor": "cursor_page_2",
					},
				)
				return

			if cursor == "cursor_page_2":
				self._json(
					200,
					{
						"meetings": [
							{"id": "rec_page_3", "title": "Page 2 - C", "created_at": "2026-06-01"},
							{"id": "rec_page_4", "title": "Page 2 - D", "created_at": "2026-06-01"},
						],
						"next_cursor": "",
					},
				)
				return

			self._json(400, {"error": f"unexpected cursor: {cursor}"})
			return

		if path_only.startswith("/external/v1/recordings/") and path_only.endswith("/transcript"):
			recording_id = path_only.split("/")[-2]
			self._json(200, {"text": f"Transcript for {recording_id}"})
			return

		self._json(404, {"error": "not found"})


class PaginationServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _PaginationHandler)
		self._server.state = {  # type: ignore[attr-defined]
			"counts": {},
			"meeting_queries": [],
		}
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def state(self) -> dict:
		return dict(self._server.state)  # type: ignore[attr-defined]


def write_config(config_path: Path, port: int, state_path: Path) -> None:
	config_path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-fathom-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				"STRATA_API_BASE_URL=http://127.0.0.1:3999",
				f"TOTALRECALL_STATE_PATH={state_path}",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def run_totalrecall(config_path: Path, kujo_bin: str) -> subprocess.CompletedProcess[str]:
	cmd = [
		kujo_bin,
		"run",
		str(REPO_ROOT / "src/main.kujo"),
		"--",
		"fathom",
		"pull",
		"--config",
		str(config_path),
		"--dry-run",
		"--limit",
		"3",
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def assert_contains(text: str, needle: str, context: str) -> None:
	if needle not in text:
		raise AssertionError(f"Expected '{needle}' in {context}.\nOutput:\n{text}")


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-pagination-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, port, state_path)
		server = PaginationServer(port=port)
		server.start()
		try:
			result = run_totalrecall(config_path, kujo_bin)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"Pagination scenario failed with exit code {result.returncode}.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

		assert_contains(result.stdout, "Would import:", "pagination scenario output")

		state = server.state
		queries = list(state.get("meeting_queries", []))
		if len(queries) != 2:
			raise AssertionError(f"Expected 2 paginated /meetings requests, got {len(queries)}. Queries={queries}")

		first_limit = queries[0].get("limit", [""])[0]
		second_limit = queries[1].get("limit", [""])[0]
		second_cursor = queries[1].get("cursor", [""])[0]

		if first_limit != "3":
			raise AssertionError(f"Expected first page limit=3, got {first_limit}. Queries={queries}")
		if second_limit != "1":
			raise AssertionError(f"Expected second page limit=1 (remaining), got {second_limit}. Queries={queries}")
		if second_cursor != "cursor_page_2":
			raise AssertionError(f"Expected second page cursor=cursor_page_2, got {second_cursor}. Queries={queries}")

		print("[PASS] Fathom pagination cursor scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
