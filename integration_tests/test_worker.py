import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from celery import Celery


@pytest.mark.parametrize("pool", ["solo", "prefork"])
def test_worker_resolves_and_finalizes_resources(pool: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = os.environ["CELERY_TEST_REDIS_URL"]
    events = tmp_path / "events.txt"
    monkeypatch.setenv("CELERY_TEST_EVENTS", str(events))
    queue = f"di-{uuid.uuid4().hex}"

    with (tmp_path / "worker.log").open("w+") as log:
        process = subprocess.Popen(  # noqa: S603
            [
                sys.executable,
                "-m",
                "celery",
                "-A",
                "integration_tests.worker_app:app",
                "worker",
                f"--pool={pool}",
                "--concurrency=1",
                f"--queues={queue}",
                "--loglevel=WARNING",
                "--without-gossip",
                "--without-mingle",
                "--without-heartbeat",
            ],
            stdout=log,
            stderr=log,
        )
        client = Celery("integration-client", broker=url, backend=url)
        try:
            first = client.send_task("integration.work", args=["first"], queue=queue).get(timeout=30)
            failed = client.send_task("integration.work", args=["fail"], queue=queue)
            with pytest.raises(ValueError, match="task failure"):
                failed.get(timeout=15)
            second = client.send_task("integration.work", args=["second"], queue=queue).get(timeout=15)
        finally:
            client.close()
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            log.seek(0)

    assert process.returncode == 0
    assert first[0] == second[0]
    assert first[1] != second[1]
    recorded = [line.split() for line in events.read_text().splitlines()]
    created = sorted(value for event, value in recorded if event == "created")
    closed = sorted(value for event, value in recorded if event == "closed")
    expected_tasks = 3
    assert len(created) == expected_tasks
    assert len(set(created)) == expected_tasks
    assert created == closed
    assert recorded[-1] == ["root_closed", first[0]]
