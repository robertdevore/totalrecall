#!/usr/bin/env python3
"""Integration check for lock-protected, merge-safe state writes."""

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


class _ConcurrencyHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallStateConcurrencyHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		data = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only == "/health":
			self._json(200, {"ok": True})
			return

		if path_only == "/external/v1/meetings":
			query = parse_qs(urlparse(self.path).query)
			since = query.get("created_after", [""])[0]
			if since == "2026-06-01":
				self._json(
					200,
					{"meetings": [{"id": "rec_lock_1", "title": "Concurrent A", "created_at": "2026-06-01"}]},
				)
				return
			if since == "2026-06-02":
				self._json(
					200,
					{"meetings": [{"id": "rec_lock_2", "title": "Concurrent B", "created_at": "2026-06-02"}]},
				)
				return

			self._json(200, {"meetings": []})
			return

		if path_only == "/external/v1/recordings/rec_lock_1/transcript":
			self._json(200, {"text": "Transcript A"})
			return
		if path_only == "/external/v1/recordings/rec_lock_2/transcript":
			self._json(200, {"text": "Transcript B"})
			return

		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only != "/notes":
			self._json(404, {"error": "not found"})
			return

		length = int(self.headers.get("Content-Length", "0"))
		body = self.rfile.read(length) if length > 0 else b"{}"
		note_id = "note_unknown"
		try:
			payload = json.loads(body.decode("utf-8"))
			content = str(payload.get("content", ""))
			if "Concurrent A" in content:
				note_id = "note_a"
			elif "Concurrent B" in content:
				note_id = "note_b"
		except Exception:
			pass

		self._json(201, {"note": {"id": note_id}})


class ConcurrencyServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ConcurrencyHandler)
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_config(config_path: Path, state_path: Path, port: int) -> None:
	config_path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-fathom-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
			],
		)
		+ "\n",
		encoding="utf-8",
	)


def build_cmd(kujo_bin: str, config_path: Path, since: str) -> list[str]:
	return [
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
		"--since",
		since,
	]


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-state-concurrency-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port)

		server = ConcurrencyServer(port=port)
		server.start()
		try:
			cmd_a = build_cmd(kujo_bin, config_path, "2026-06-01")
			cmd_b = build_cmd(kujo_bin, config_path, "2026-06-02")

			proc_a = subprocess.Popen(cmd_a, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
			proc_b = subprocess.Popen(cmd_b, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

			stdout_a, stderr_a = proc_a.communicate(timeout=20)
			stdout_b, stderr_b = proc_b.communicate(timeout=20)
		finally:
			server.stop()

		if proc_a.returncode != 0:
			raise AssertionError(f"Concurrent run A failed.\nSTDOUT:\n{stdout_a}\nSTDERR:\n{stderr_a}")
		if proc_b.returncode != 0:
			raise AssertionError(f"Concurrent run B failed.\nSTDOUT:\n{stdout_b}\nSTDERR:\n{stderr_b}")
		if "Imported: 1" not in stdout_a:
			raise AssertionError(f"Concurrent run A did not import expected artifact.\nSTDOUT:\n{stdout_a}\nSTDERR:\n{stderr_a}")
		if "Imported: 1" not in stdout_b:
			raise AssertionError(f"Concurrent run B did not import expected artifact.\nSTDOUT:\n{stdout_b}\nSTDERR:\n{stderr_b}")

		if not state_path.exists():
			raise AssertionError("State file was not written.")

		state = json.loads(state_path.read_text(encoding="utf-8"))
		imports = state.get("imports", {})
		if "fathom:rec_lock_1" not in imports:
			raise AssertionError(f"Missing rec_lock_1 in merged state: {imports}")
		if "fathom:rec_lock_2" not in imports:
			raise AssertionError(f"Missing rec_lock_2 in merged state: {imports}")

		print("[PASS] concurrent state write merge scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
