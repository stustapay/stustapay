# pylint: disable=redefined-outer-name
import asyncio
import contextlib

import pytest

from stustapay.core.config import Config
from stustapay.tse import signature_processor
from stustapay.tse.signature_processor import SignatureProcessor


async def test_signature_processor_runs_tses_healthcheck_alongside_hook(
    config: Config, monkeypatch: pytest.MonkeyPatch
):
    healthcheck_started = asyncio.Event()
    service_names: list[str] = []

    async def fake_run_healthcheck(db, service_name: str):
        del db
        service_names.append(service_name)
        healthcheck_started.set()
        # like the real healthcheck, keep looping until cancelled
        await asyncio.Event().wait()

    monkeypatch.setattr(signature_processor, "run_healthcheck", fake_run_healthcheck)

    processor = SignatureProcessor(config=config)
    task = asyncio.create_task(processor.run())
    try:
        await asyncio.wait_for(healthcheck_started.wait(), timeout=10)
        assert service_names == ["tses"]
        assert not task.done(), "processor must keep running while the hook and healthcheck run"
    finally:
        task.cancel()
        # bounded, so a processor that swallows the cancellation fails the test instead of hanging it
        with contextlib.suppress(asyncio.CancelledError, asyncio.TimeoutError):
            await asyncio.wait_for(task, timeout=10)


async def test_signature_processor_propagates_healthcheck_failure(config: Config, monkeypatch: pytest.MonkeyPatch):
    async def failing_healthcheck(db, service_name: str):
        del db, service_name
        raise RuntimeError("healthcheck broke")

    monkeypatch.setattr(signature_processor, "run_healthcheck", failing_healthcheck)

    processor = SignatureProcessor(config=config)
    with pytest.raises(ExceptionGroup) as exc_info:
        await asyncio.wait_for(processor.run(), timeout=10)
    assert any(isinstance(e, RuntimeError) and str(e) == "healthcheck broke" for e in exc_info.value.exceptions)
