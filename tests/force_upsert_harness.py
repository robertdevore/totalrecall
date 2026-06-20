#!/usr/bin/env python3
"""Integration check for --force update-in-place behavior."""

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


class _UpsertHandler(BaseHTTPRequestHandler):
	server_version = "TotalRecallUpsertHarness/1.0"

	def log_message(self, _format: str, *_args: object) -> None:
		return

	def _json(self, status_code: int, payload: dict) -> None:
		data = json.dumps(payload).encode("utf-8")
		self.send_response(status_code)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(data)))
		self.end_headers()
		self.wfile.write(data)

	def _record(self, key: str) -> int:
		state = self.server.state  # type: ignore[attr-defined]
		counts = state["counts"]
		counts[key] = counts.get(key, 0) + 1
		return int(counts[key])

	def do_GET(self) -> None:
		path_only = self.path.split("?", 1)[0]
		_ = self._record(path_only)

		if path_only == "/health":
			self._json(200, {"ok": True})
			return

		if path_only == "/external/v1/meetings":
			self._json(
				200,
				{
					"meetings": [
						{
							"id": "rec_upsert_1",
							"title": "Upsert Harness Meeting",
							"created_at": "2026-06-01",
						}
					]
				},
			)
			return

		if path_only == "/external/v1/recordings/rec_upsert_1/transcript":
			self._json(200, {"text": "Transcript body"})
			return

		self._json(404, {"error": "not found"})

	def do_POST(self) -> None:
		path_only = self.path.split("?", 1)[0]
		_ = self._record(path_only)
		length = int(self.headers.get("Content-Length", "0"))
		_ = self.rfile.read(length) if length > 0 else b""

		if path_only == "/notes":
			state = self.server.state  # type: ignore[attr-defined]
			note_id = "note_existing"
			if state.get("recreate_mode") is True:
				note_id = "note_recreated"
			self._json(201, {"note": {"id": note_id}})
			return

		self._json(404, {"error": "not found"})

	def do_PUT(self) -> None:
		path_only = self.path.split("?", 1)[0]
		_ = self._record(path_only)
		length = int(self.headers.get("Content-Length", "0"))
		_ = self.rfile.read(length) if length > 0 else b""

		if path_only == "/notes/note_existing":
			self._json(200, {"note": {"id": "note_existing"}})
			return

		self._json(404, {"error": "not found"})


class UpsertServer:
	def __init__(self, port: int, recreate_mode: bool = False):
		self._server = ThreadingHTTPServer(("127.0.0.1", port), _UpsertHandler)
		self._server.state = {"counts": {}, "recreate_mode": recreate_mode}  # type: ignore[attr-defined]
		self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

	def start(self) -> None:
		self._thread.start()

	def stop(self) -> None:
		self._server.shutdown()
		self._server.server_close()
		self._thread.join(timeout=2.0)

	@property
	def counts(self) -> dict:
		return dict(self._server.state["counts"])  # type: ignore[attr-defined]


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


def run_totalrecall(config_path: Path, kujo_bin: str, force: bool) -> subprocess.CompletedProcess[str]:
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
	]
	if force:
		cmd.append("--force")
	return subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)


def assert_contains(text: str, needle: str, context: str) -> None:
	if needle not in text:
		raise AssertionError(f"Expected '{needle}' in {context}.\nOutput:\n{text}")


def main() -> int:
	kujo_bin = os.environ.get("KUJO_BIN", str(DEFAULT_KUJO_BIN))
	if not Path(kujo_bin).exists():
		print(f"[FAIL] Kujo runtime not found: {kujo_bin}")
		return 1

	with tempfile.TemporaryDirectory(prefix="totalrecall-upsert-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port)

		server = UpsertServer(port=port)
		server.start()
		try:
			first = run_totalrecall(config_path, kujo_bin, force=False)
			second = run_totalrecall(config_path, kujo_bin, force=True)
		finally:
			server.stop()

		if first.returncode != 0:
			raise AssertionError(f"Initial import run failed.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		if second.returncode != 0:
			raise AssertionError(f"Forced upsert run failed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")

		assert_contains(first.stdout, "Imported: 1", "initial import output")
		assert_contains(second.stdout, "Updated in place: 1", "forced upsert output")

		counts = server.counts
		if int(counts.get("/notes", 0)) != 1:
			raise AssertionError(f"Expected exactly one POST /notes call across both runs. Counts={counts}")
		if int(counts.get("/notes/note_existing", 0)) != 1:
			raise AssertionError(f"Expected exactly one PUT /notes/note_existing call on force run. Counts={counts}")

	with tempfile.TemporaryDirectory(prefix="totalrecall-upsert-recreate-") as tmp:
		tmp_path = Path(tmp)
		config_path = tmp_path / ".totalrecall.local"
		state_path = tmp_path / "state.json"
		port = find_free_port()

		write_config(config_path, state_path, port)

		server = UpsertServer(port=port, recreate_mode=True)
		server.start()
		try:
			first = run_totalrecall(config_path, kujo_bin, force=False)
			state = json.loads(state_path.read_text(encoding="utf-8"))
			state["imports"]["fathom:rec_upsert_1"]["note_id"] = "note_missing"
			state_path.write_text(json.dumps(state), encoding="utf-8")
			second = run_totalrecall(config_path, kujo_bin, force=True)
		finally:
			server.stop()

		if first.returncode != 0:
			raise AssertionError(f"Initial recreate import run failed.\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}")
		if second.returncode != 0:
			raise AssertionError(f"Recreate force run failed.\nSTDOUT:\n{second.stdout}\nSTDERR:\n{second.stderr}")

		assert_contains(second.stdout, "Imported: 1", "forced recreate output")
		assert_contains(second.stdout, "Updated in place: 0", "forced recreate output")

		updated_state = json.loads(state_path.read_text(encoding="utf-8"))
		note_id = updated_state["imports"]["fathom:rec_upsert_1"]["note_id"]
		if note_id != "note_recreated":
			raise AssertionError(f"Expected recreated note ID to be persisted. State={updated_state}")

		counts = server.counts
		if int(counts.get("/notes/note_missing", 0)) != 1:
			raise AssertionError(f"Expected one failed PUT against stale note id. Counts={counts}")
		if int(counts.get("/notes", 0)) != 2:
			raise AssertionError(f"Expected two POST /notes calls across initial + recreate runs. Counts={counts}")

		print("[PASS] --force update-in-place and stale-reference recreate scenarios")
		return 0


if __name__ == "__main__":
	raise SystemExit(main())
