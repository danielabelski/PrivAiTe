import subprocess
import sys

import pytest

from privaite.config.schema import AdaptiveConfig
from privaite.pii import learner_process
from privaite.pii.learner_process import LearnerProcess

STUB = """
import argparse, os, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from filelock import FileLock
from privaite.pii.learning_queue import DiskLearningQueue
p = argparse.ArgumentParser()
for name in ("--config", "--database", "--key-file", "--port"):
    p.add_argument(name)
p.add_argument("--exit-with-parent", action="store_true")
a = p.parse_args()
if a.config == "broken":
    sys.exit(3)
queue = DiskLearningQueue.checked_path(Path(a.database), Path(a.key_file))
lock = FileLock(str(queue) + ".lock", timeout=0)
lock.acquire()
queue.touch()
Path(a.database).touch()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
    def log_message(self, *args):
        pass
server = HTTPServer(("127.0.0.1", int(a.port)), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.read(0, 1)
"""


@pytest.fixture
def adaptive(monkeypatch, tmp_path):
    stub = tmp_path / "stub.py"
    stub.write_text(STUB, encoding="utf-8")
    real = subprocess.Popen

    def popen(command, **kwargs):
        assert command[1:3] == ["-m", "privaite.pii.learning_service"]
        return real([sys.executable, str(stub), *command[3:]], **kwargs)

    monkeypatch.setattr(learner_process.subprocess, "Popen", popen)
    state = tmp_path / "new" / "state"
    return AdaptiveConfig(database=str(state / "s.db"), key_file=str(state / "s.key"))


def test_the_learner_runs_only_while_the_proxy_does(adaptive):
    with LearnerProcess("config.yaml", adaptive) as learner:
        process = learner._process
        assert process is not None and process.poll() is None
    assert process.poll() == 0


def test_a_second_proxy_shares_the_running_learner(adaptive):
    with LearnerProcess("config.yaml", adaptive):
        with LearnerProcess("config.yaml", adaptive) as second:
            assert second._process is None


def test_a_learner_that_cannot_start_stops_the_server(adaptive):
    with pytest.raises(RuntimeError, match="did not start"):
        LearnerProcess("broken", adaptive).start()
