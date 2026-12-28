"""Run the one background learner next to the proxy that feeds it."""

from __future__ import annotations

import json
import logging
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import httpx
from filelock import FileLock, Timeout

from privaite.config.schema import AdaptiveConfig, PIIConfig
from privaite.pii.learning_queue import DiskLearningQueue

logger = logging.getLogger(__name__)

STOP_SECONDS = 8


class LearnerProcess:
    """The learner creates the key, the database and the queue on its first start.

    It is a separate process so that the model never delays a request. It exits
    when its stdin closes, so it cannot outlive a killed proxy. A second proxy on
    the same state uses the learner that already runs and takes over if it stops.
    """

    def __init__(self, config_path: str | Path, adaptive: AdaptiveConfig) -> None:
        assert adaptive.database and adaptive.key_file
        self._config_path = str(config_path)
        self._database = Path(adaptive.database)
        self._key_file = Path(adaptive.key_file)
        self._queue = DiskLearningQueue.checked_path(self._database, self._key_file)
        self._process: subprocess.Popen[bytes] | None = None
        self._port = 0
        self._stop = threading.Event()
        self._watcher = threading.Thread(target=self._watch, daemon=True)

    @classmethod
    def for_policy(cls, pii: PIIConfig) -> LearnerProcess:
        """For a host that builds its policy in code, such as the integrations: the
        learner process reads it from a file next to the database."""
        assert pii.adaptive.database
        path = Path(pii.adaptive.database).with_name("learner-policy.json")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_text(json.dumps({"pii": pii.model_dump(mode="json")}), encoding="utf-8")
        return cls(path, pii.adaptive)

    def _taken(self) -> bool:
        self._queue.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            with FileLock(str(self._queue) + ".lock", timeout=0):
                return False
        except Timeout:
            return True

    def _spawn(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self._port = sock.getsockname()[1]
        # Its own process group: Ctrl+C reaches the proxy first, which then
        # stops the learner instead of racing it.
        group: dict[str, Any] = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if sys.platform == "win32"
            else {"start_new_session": True}
        )
        self._process = subprocess.Popen(
            [
                *(sys.executable, "-m", "privaite.pii.learning_service"),
                *("--config", self._config_path),
                *("--database", str(self._database)),
                *("--key-file", str(self._key_file)),
                *("--port", str(self._port)),
                "--exit-with-parent",
            ],
            stdin=subprocess.PIPE,
            **group,
        )

    def _ready(self) -> bool:
        if self._process is None:
            return self._database.exists() and self._queue.exists()
        try:
            url = f"http://127.0.0.1:{self._port}/ready"
            return httpx.get(url, timeout=2, trust_env=False).status_code == 200
        except httpx.HTTPError:
            return False

    def start(self) -> None:
        if not self._taken():
            self._spawn()
        while not self._ready():
            if self._process is not None and self._process.poll() is not None:
                if not self._taken():
                    raise RuntimeError("The background learner did not start, see its log above")
                self._process = None
            elif self._process is None and not self._taken():
                self._spawn()
            self._stop.wait(0.3)
        self._watcher.start()

    def _watch(self) -> None:
        while not self._stop.wait(5):
            if self._process is not None and self._process.poll() is None:
                continue
            if not self._taken():
                logger.warning("Background learner is not running, starting it")
                self._spawn()

    def stop(self) -> None:
        self._stop.set()
        if self._watcher.is_alive():
            self._watcher.join()
        if self._process is None:
            return
        assert self._process.stdin is not None
        self._process.stdin.close()
        try:
            self._process.wait(STOP_SECONDS)
        except subprocess.TimeoutExpired:
            # Unfinished jobs stay in the encrypted queue for the next start.
            self._process.kill()
            self._process.wait()

    def __enter__(self) -> LearnerProcess:
        try:
            self.start()
        except BaseException:
            self.stop()
            raise
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()
