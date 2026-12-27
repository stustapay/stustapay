# pylint: disable=redefined-outer-name
import asyncio
import contextlib

import pytest

from stustapay.bon import generator
from stustapay.bon.generator import GeneratorWorker
from stustapay.core.config import Config


async def test_bon_generator_runs_bon_healthcheck_alongside_hook(config: Config, monkeypatch: pytest.MonkeyPatch):
    healthcheck_started = asyncio.Event()
    service_names: list[str] = []

    async def fake_run_healthcheck(db, service_name: str):
        del db
        service_names.append(service_name)
        healthcheck_started.set()
        # like the real healthcheck, keep looping until cancelled
        await asyncio.Event().wait()

    monkeypatch.setattr(generator, "run_healthcheck", fake_run_healthcheck)

    worker = GeneratorWorker(config=config)
    task = asyncio.create_task(worker.run())
    try:
        await asyncio.wait_for(healthcheck_started.wait(), timeout=10)
        assert service_names == ["bon"]
        assert not task.done(), "worker must keep running while the hook and healthcheck run"
    finally:
        task.cancel()
        # bounded, so a worker that swallows the cancellation fails the test instead of hanging it
        with contextlib.suppress(asyncio.CancelledError, asyncio.TimeoutError):
            await asyncio.wait_for(task, timeout=10)


async def test_bon_generator_propagates_healthcheck_failure(config: Config, monkeypatch: pytest.MonkeyPatch):
    async def failing_healthcheck(db, service_name: str):
        del db, service_name
        raise RuntimeError("healthcheck broke")

    monkeypatch.setattr(generator, "run_healthcheck", failing_healthcheck)

    worker = GeneratorWorker(config=config)
    with pytest.raises(ExceptionGroup) as exc_info:
        await asyncio.wait_for(worker.run(), timeout=10)
    assert any(isinstance(e, RuntimeError) and str(e) == "healthcheck broke" for e in exc_info.value.exceptions)
