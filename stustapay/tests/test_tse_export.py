# pylint: disable=protected-access,redefined-outer-name,unexpected-keyword-arg,missing-kwoa
import asyncio
import io
import socket
import tarfile
from typing import AsyncGenerator

import pytest
import uvicorn

from stustapay.tse.diebold_nixdorf_usb.config import DieboldNixdorfUSBTSEConfig
from stustapay.tse.diebold_nixdorf_usb.handler import DieboldNixdorfUSBTSE, ExportError
from stustapay.tse.diebold_nixdorf_usb.simulator import WebsocketInterface
from stustapay.tse.export import TarContentTracker
from stustapay.tse.handler import TSESignatureRequest

PASSWORD = "12345"


@pytest.fixture
async def simulator() -> AsyncGenerator[WebsocketInterface, None]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    sim = WebsocketInterface(host="127.0.0.1", port=port, fast=True)
    server = uvicorn.Server(uvicorn.Config(sim.create_app(), host=sim.host, port=sim.port, log_level="warning"))
    server_task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    yield sim
    server.should_exit = True
    await server_task


@pytest.fixture
async def handler(simulator: WebsocketInterface) -> AsyncGenerator[DieboldNixdorfUSBTSE, None]:
    config = DieboldNixdorfUSBTSEConfig(
        serial_number=simulator.tse.serial,
        password=PASSWORD,
        ws_url=f"ws://{simulator.host}:{simulator.port}",
    )
    async with DieboldNixdorfUSBTSE("test-tse", config) as tse_handler:
        assert tse_handler is not None
        yield tse_handler


async def _sign(handler: DieboldNixdorfUSBTSE, count: int):
    if "1" not in await handler.get_client_ids():
        await handler.register_client_id("1")
    for i in range(count):
        await handler.sign(TSESignatureRequest(order_id=i, till_id=1, process_type="type", process_data="data"))


async def _export(handler: DieboldNixdorfUSBTSE, offset: int = 0) -> bytes:
    return b"".join([chunk async for chunk in handler.export(offset)])


def _tar_members(content: bytes) -> list[str]:
    with tarfile.open(fileobj=io.BytesIO(content)) as tar:
        return tar.getnames()


async def test_handler_exports_tar_incrementally(simulator: WebsocketInterface, handler: DieboldNixdorfUSBTSE):
    await _sign(handler, 50)
    full = await _export(handler)
    assert full == simulator.tse.tar_export()
    assert len(_tar_members(full)) == 100

    await _sign(handler, 3)
    offset = len(full) - 1024
    delta = await _export(handler, offset)
    assert full[:offset] + delta == simulator.tse.tar_export()


async def test_handler_survives_unsolicited_events(simulator: WebsocketInterface, handler: DieboldNixdorfUSBTSE):
    original = simulator.tse.parse_input

    def parse_input_with_status_event(msgdata: str) -> str:
        # status events have no PingPong field and are sent at any time
        return '\x02{"Event": "MemoryStatus", "MemoryStatus": "ok"}\x03\n' + original(msgdata)

    async def send(websocket, message: str):
        for part in message.split("\x03\n")[:-1]:
            await websocket.send_text(part + "\x03\n")

    simulator.tse.parse_input = parse_input_with_status_event  # type: ignore[method-assign]
    simulator._send = send  # type: ignore[method-assign]

    await _sign(handler, 1)
    assert not handler.is_stop_set()


async def test_handler_rejects_web_service_without_incremental_export(
    simulator: WebsocketInterface, handler: DieboldNixdorfUSBTSE
):
    await _sign(handler, 1)
    original = simulator.tse.export_events

    def events_ignoring_offset(export_id: int, offset: int) -> list[dict]:
        del offset
        return original(export_id, 0)

    simulator.tse.export_events = events_ignoring_offset  # type: ignore[method-assign]

    with pytest.raises(ExportError, match="1.17"):
        await _export(handler, 512)


@pytest.mark.parametrize("chunk_size", [1, 511, 512, 700, 100_000])
def test_tar_content_tracker(chunk_size: int):
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        # empty blocks within an entry are not the footer
        for i, size in enumerate((0, 1, 512, 3000)):
            entry = tarfile.TarInfo(f"entry-{i}")
            entry.size = size
            tar.addfile(entry, io.BytesIO(bytes(size)))
        content_size = tar.offset
    data = archive.getvalue()

    tracker = TarContentTracker()
    for start in range(0, len(data), chunk_size):
        assert not tracker.is_complete() or start >= content_size + 1024
        tracker.feed(data[start : start + chunk_size])
    assert tracker.is_complete()
    assert tracker.content_size == content_size

    with pytest.raises(RuntimeError, match="after the end"):
        tracker.feed(b"x" * 512)


async def test_requests_tolerate_slow_answers_during_export(
    simulator: WebsocketInterface, handler: DieboldNixdorfUSBTSE
):
    await _sign(handler, 50)
    original_send = simulator._send

    async def slow_send(websocket, message: str):
        if '"PingPong"' in message:
            await asyncio.sleep(0.3)
        await original_send(websocket, message)

    stream = handler.export(0)
    await anext(stream)
    simulator._send = slow_send  # type: ignore[method-assign]
    await handler.request("PingPong", timeout=0.1)
    await stream.aclose()
    with pytest.raises(asyncio.TimeoutError):
        await handler.request("PingPong", timeout=0.1)
