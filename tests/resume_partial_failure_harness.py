#!/usr/bin/env python3
"""Integration check for resumable behavior after partial failures."""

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


class _ResumeHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallResumeHarness/1.0"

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
		if path_only == "/health":
			self._json(200, {"ok": True})
			return

		if path_only == "/external/v1/meetings":
			self._json(
				200,
				{
					"meetings": [
						{"id": "rec_resume_1", "title": "Resume A", "created_at": "2026-06-01"},
						{"id": "rec_resume_2", "title": "Resume B", "created_at": "2026-06-01"},
					]
				},
			)
			return

		if path_only == "/external/v1/recordings/rec_resume_1/transcript":
			self._json(200, {"text": "Transcript A"})
			return
		if path_only == "/external/v1/recordings/rec_resume_2/transcript":
			self._json(200, {"text": "Transcript B"})
			return

		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		if path_only != "/notes":
			self._json(404, {"error": "not found"})
			return

		length = int(self.headers.get("Content-Length", "0"))
		raw = self.rfile.read(length) if length > 0 else b"{}"
		payload = json.loads(raw.decode("utf-8"))
		content = str(payload.get("content", ""))
		state = self.server.state  # type: ignore[attr-defined]

		if "Resume A" in content:
			self._json(201, {"note": {"id": "note_resume_a"}})
			return

		if "Resume B" in content:
			attempts = int(state.get("resume_b_attempts", 0)) + 1
			state["resume_b_attempts"] = attempts
			# Fail all retry attempts in run #1 (default max attempts = 3),
			# then succeed on the next run to verify resume behavior.
			if attempts <= 3:
				self._json(503, {"error": "temporary write failure"})
				return
			self._json(201, {"note": {"id": "note_resume_b"}})
			return

		self._json(400, {"error": "unexpected content"})


class ResumeServer:
	def __init__(self, port: int):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _ResumeHandler)
		self._server.state = {"resume_b_attempts": 0}  # type: ignore[attr-defined]
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)


def write_config(path: Path, state_path: Path, port: int) -> None:
	path.write_text(
		"\n".join(
			[
				"FATHOM_API_KEY=test-key",
				f"FATHOM_API_BASE=http://127.0.0.1:{port}/external/v1",
				f"STRATA_API_BASE_URL=http://127.0.0.1:{port}",
				f"TOTALRECALL_STATE_PATH={state_path}",
			]
		)
		+ "\n",
		encoding="utf-8",
	)


def run_totalrecall(kujo_bin: str, config_path: Path) -> subprocess.CompletedProcess[str]:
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
		"2",
	]
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-resume-") as tmp:
		tmp_path = Path(tmp)
		state_path = tmp_path / "state.json"
		config_path = tmp_path / ".totalrecall.local"
		port = find_free_port()

		write_config(config_path, state_path, port)

		server = ResumeServer(port=port)
		server.start()
		try:
			first = run_totalrecall(kujo_bin, config_path)
			second = run_totalrecall(kujo_bin, config_path)
		finally:
			server.stop()

		if first.returncode == 0:
			raise AssertionError(f"First run should fail due partial write error.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		if "Imported: 1" not in first.stdout:
			raise AssertionError(f"First run should import first meeting before failure.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")

		if not state_path.exists():
			raise AssertionError("State file missing after first run; checkpoint resume failed.")

		state = json.loads(state_path.read_text(encoding="utf-8"))
		imports = state.get("imports", {})
		if "fathom:rec_resume_1" not in imports:
			raise AssertionError(f"First run should checkpoint rec_resume_1. State={imports}")

		if second.returncode != 0:
			raise AssertionError(f"Second run should resume and succeed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")
		if "Skipped duplicates: 1" not in second.stdout:
			raise AssertionError(f"Second run should skip already imported rec_resume_1.\nSTDOUT:\n{second.stdout}")
		if "Imported: 1" not in second.stdout:
			raise AssertionError(f"Second run should import rec_resume_2.\nSTDOUT:\n{second.stdout}")

		final_state = json.loads(state_path.read_text(encoding="utf-8"))
		final_imports = final_state.get("imports", {})
		if "fathom:rec_resume_2" not in final_imports:
			raise AssertionError(f"Final state missing resumed rec_resume_2 import. State={final_imports}")

		print("[PASS] resumable partial failure scenario")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
