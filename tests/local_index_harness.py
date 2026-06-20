#!/usr/bin/env python3
"""End-to-end check for writing provider artifacts into the local-index destination."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KUJO_BIN = Path.home() / "2026" / "Kujolang" / "kujo-repos" / "kujo" / "target" / "release" / "kujo"


def find_free_port() -> int:
	with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
		sock.bind(("127.0.0.1", 0))
		return int(sock.getsockname()[1])


class _IndexHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallLocalIndexHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		body = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/external/v1/meetings":
			self._json(200, {"meetings": [{"id": "rec_index_1", "title": "Index Meeting", "created_at": "2026-06-01"}]})
			return
		if path_only == "/external/v1/recordings/rec_index_1/transcript":
			self._json(200, {"text": "Indexed transcript content"})
			return
		self._json(404, {"error": "not found"})


class IndexServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _IndexHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-local-index-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		index_dir = tmp_path / "index"
		state_path = tmp_path / "state.json"
		port = find_free_port()
		config_path.write_text(
			"\n".join(
				[
					"FATHOM_API_KEY=test-key",
					"TOTALRECALL_DESTINATION=local-index",
					f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
					f"TOTALRECALL_LOCAL_INDEX_DIR={index_dir}",
					f"TOTALRECALL_STATE_PATH={state_path}",
				]
			)
			+ "\n",
			encoding="utf-8",
		)

		server = IndexServer(port)
		server.start()
		try:
			cmd = [
				kujo_bin,
				"run",
				str(REPO_ROOT / "src/main.kujo"),
				"--",
				"fathom",
				"pull",
				"--config",
				str(config_path),
				"--limit",
				"1",
				"--output",
				"json",
			]
			result = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
		finally:
			server.stop()

		if result.returncode != 0:
			raise AssertionError(f"Local index scenario failed.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
		payload = json.loads(result.stdout)
		if int(payload.get("counts", {}).get("imported", -1)) != 1:
			raise AssertionError(f"Expected imported=1 for local index payload: {payload}")

		json_files = list(index_dir.glob("*.json"))
		if len(json_files) != 1:
			raise AssertionError(f"Expected one JSON index file, found {json_files}")
		index_doc = json.loads(json_files[0].read_text(encoding="utf-8"))
		if index_doc.get("source_id") != "rec_index_1":
			raise AssertionError(f"Unexpected local index document: {index_doc}")
		if "Indexed transcript content" not in str(index_doc.get("body", "")):
			raise AssertionError(f"Expected transcript content in local index document: {index_doc}")
		provenance = index_doc.get("provenance", {})
		if provenance.get("destination") != "local-index":
			raise AssertionError(f"Expected local-index provenance: {index_doc}")
		if not str(provenance.get("run_id", "")).startswith("run_"):
			raise AssertionError(f"Expected run_id provenance: {index_doc}")
		if provenance.get("totalrecall_version") != "0.1.0":
			raise AssertionError(f"Expected version provenance: {index_doc}")

		print("[PASS] provider -> local-index scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
