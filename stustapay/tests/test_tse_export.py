# pylint: disable=protected-access,redefined-outer-name,unexpected-keyword-arg,missing-kwoa
import asyncio
import io
import socket
import tarfile
from typing import AsyncGenerator

import asyncpg
import pytest
import uvicorn
from sftkit.database import Connection

from stustapay.core.config import Config
from stustapay.core.schema.till import Till
from stustapay.core.schema.tree import Node
from stustapay.core.schema.tse import NewTse, Tse, TseExportStatus, TseType
from stustapay.core.service.auth import AuthService
from stustapay.core.service.common.error import InvalidArgument, NodeIsReadOnly, NotFound
from stustapay.core.service.tse import TseService, create_tse
from stustapay.tse.diebold_nixdorf_usb.config import DieboldNixdorfUSBTSEConfig
from stustapay.tse.diebold_nixdorf_usb.handler import DieboldNixdorfUSBTSE, ExportError
from stustapay.tse.diebold_nixdorf_usb.simulator import WebsocketInterface
from stustapay.tse.export import TarContentTracker, fail_interrupted_exports, fail_orphaned_exports, run_pending_export
from stustapay.tse.handler import TSESignatureRequest
from stustapay.tse.wrapper import TSEWrapper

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


@pytest.fixture
def tse_service(setup_test_db_pool: asyncpg.Pool, config: Config, auth_service: AuthService) -> TseService:
    return TseService(db_pool=setup_test_db_pool, config=config, auth_service=auth_service)


@pytest.fixture
async def tse(db_connection: Connection, event_node: Node) -> AsyncGenerator[Tse, None]:
    tse = await create_tse(
        conn=db_connection,
        node=event_node,
        new_tse=NewTse(
            name="test-tse-export",
            serial=f"export-serial-{event_node.id}",
            type=TseType.diebold_nixdorf,
            ws_url="ws://localhost:1",
            ws_timeout=1.0,
            password=PASSWORD,
            first_operation=None,
        ),
    )
    await db_connection.execute("update tse set status = 'active' where id = $1", tse.id)
    yield tse
    # keep signature processors started by other tests from connecting to this TSE
    await db_connection.execute("update node set read_only = true where id = $1", event_node.id)


async def _sign(handler: DieboldNixdorfUSBTSE, count: int):
    if "1" not in await handler.get_client_ids():
        await handler.register_client_id("1")
    for i in range(count):
        await handler.sign(TSESignatureRequest(order_id=i, till_id=1, process_type="type", process_data="data"))


async def _export(handler: DieboldNixdorfUSBTSE, offset: int = 0) -> bytes:
    return b"".join([chunk async for chunk in handler.export(offset)])


async def _download(tse_service: TseService, token: str, node: Node, tse: Tse) -> bytes:
    download = await tse_service.get_tse_export_download(token=token, node_id=node.id, tse_id=tse.id)
    content = b"".join([chunk async for chunk in download.content])
    assert len(content) == download.size
    return content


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


async def test_synchronization_stores_complete_export(
    simulator: WebsocketInterface,
    handler: DieboldNixdorfUSBTSE,
    setup_test_db_pool: asyncpg.Pool,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    with pytest.raises(NotFound):
        await tse_service.get_tse_export_download(**ids)
    assert not await run_pending_export(setup_test_db_pool, tse.id, handler)

    # large enough to be stored in multiple chunks
    await _sign(handler, 1500)
    state = await tse_service.request_tse_export(**ids)
    assert state.latest_export is not None
    assert state.latest_export.status == TseExportStatus.pending
    assert state.needs_sync
    with pytest.raises(InvalidArgument):
        await tse_service.request_tse_export(**ids)

    assert await run_pending_export(setup_test_db_pool, tse.id, handler)
    state = await tse_service.get_tse_export_state(**ids)
    assert state.latest_export is not None
    assert state.latest_export.status == TseExportStatus.done, state.latest_export.error_message
    assert not state.needs_sync
    assert state.synced_until is not None
    assert state.stored_bytes == len(simulator.tse.tar_export())
    assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()

    # once with new data and once without
    for new_signatures in (5, 0):
        await _sign(handler, new_signatures)
        await tse_service.request_tse_export(**ids)
        await run_pending_export(setup_test_db_pool, tse.id, handler)
        assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()


async def test_failed_synchronization_keeps_stored_export(
    simulator: WebsocketInterface,
    handler: DieboldNixdorfUSBTSE,
    setup_test_db_pool: asyncpg.Pool,
    db_connection: Connection,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    await _sign(handler, 2)
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    stored = simulator.tse.tar_export()

    await _sign(handler, 1500)
    original = simulator.tse.export_events

    def failing_events(export_id: int, offset: int) -> list[dict]:
        events = original(export_id, offset)
        events[-1] = {"Event": "ExportEnd", "ExportID": export_id, "Status": "error", "Desc": "card removed"}
        return events

    simulator.tse.export_events = failing_events  # type: ignore[method-assign]
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)

    state = await tse_service.get_tse_export_state(**ids)
    assert state.latest_export is not None
    assert state.latest_export.status == TseExportStatus.failed
    assert "card removed" in (state.latest_export.error_message or "")
    assert await _download(tse_service, event_admin_token, event_node, tse) == stored
    assert 0 == await db_connection.fetchval(
        "select count(*) from tse_export_chunk where export_id = $1", state.latest_export.id
    )

    # completed exports are immutable
    with pytest.raises(asyncpg.RaiseError):
        await db_connection.execute(
            "delete from tse_export_chunk where export_id in (select id from tse_export where tse_id = $1)", tse.id
        )

    # the next synchronization continues after the last successful one
    simulator.tse.export_events = original  # type: ignore[method-assign]
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()


async def test_interrupted_synchronizations_are_marked_as_failed(
    setup_test_db_pool: asyncpg.Pool,
    db_connection: Connection,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    await tse_service.request_tse_export(**ids)
    await db_connection.execute("update tse_export set status = 'running' where tse_id = $1", tse.id)

    await fail_interrupted_exports(setup_test_db_pool, tse.id)

    state = await tse_service.get_tse_export_state(**ids)
    assert state.latest_export is not None
    assert state.latest_export.status == TseExportStatus.failed


async def test_unsynced_tses_and_archived_events(
    handler: DieboldNixdorfUSBTSE,
    setup_test_db_pool: asyncpg.Pool,
    db_connection: Connection,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    async def unsynced() -> list[int]:
        tses = await tse_service.list_unsynced_tses(token=event_admin_token, node_id=event_node.id)
        return [t.id for t in tses]

    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    assert await unsynced() == [tse.id]

    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    assert await unsynced() == []

    await db_connection.execute("update node set read_only = true where id = $1", event_node.id)
    with pytest.raises(NodeIsReadOnly):
        await tse_service.request_tse_export(**ids)
    # the stored export stays available
    await _download(tse_service, event_admin_token, event_node, tse)


async def test_footer_padding_does_not_corrupt_the_archive(
    simulator: WebsocketInterface,
    handler: DieboldNixdorfUSBTSE,
    setup_test_db_pool: asyncpg.Pool,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}

    def padded_tar_export() -> bytes:
        size = len(simulator.tse.log_messages) + 1024
        return bytes(simulator.tse.log_messages) + bytes(1024 + -size % tarfile.RECORDSIZE)

    simulator.tse.tar_export = padded_tar_export  # type: ignore[method-assign]
    for _ in range(3):
        await _sign(handler, 2)
        await tse_service.request_tse_export(**ids)
        await run_pending_export(setup_test_db_pool, tse.id, handler)
        assert await _download(tse_service, event_admin_token, event_node, tse) == padded_tar_export()


async def test_full_synchronization_replaces_unusable_export(
    simulator: WebsocketInterface,
    handler: DieboldNixdorfUSBTSE,
    setup_test_db_pool: asyncpg.Pool,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    await _sign(handler, 2)
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)

    # the stored offset does not point to the start of an entry anymore
    simulator.tse.log_messages = simulator.tse.log_messages[1024:]
    simulator.tse.add_log_message("other", "1", b"x" * 5000)
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    latest = (await tse_service.get_tse_export_state(**ids)).latest_export
    assert latest is not None and latest.status == TseExportStatus.failed
    assert "does not continue" in (latest.error_message or "")

    simulator.tse.log_messages = bytearray()
    await _sign(handler, 1)
    await tse_service.request_tse_export(**ids, is_full=True)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()

    # later synchronizations continue the new export
    await _sign(handler, 1)
    await tse_service.request_tse_export(**ids)
    await run_pending_export(setup_test_db_pool, tse.id, handler)
    assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()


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


async def test_cancel_and_orphaned_synchronizations(
    setup_test_db_pool: asyncpg.Pool,
    db_connection: Connection,
    tse_service: TseService,
    tse: Tse,
    event_node: Node,
    event_admin_token: str,
):
    ids = {"token": event_admin_token, "node_id": event_node.id, "tse_id": tse.id}
    with pytest.raises(InvalidArgument):
        await tse_service.cancel_tse_export(**ids)

    await tse_service.request_tse_export(**ids)
    assert (await tse_service.cancel_tse_export(**ids)).latest_export is None

    # a pending synchronization survives a restart unless its node has been archived
    await tse_service.request_tse_export(**ids)
    await fail_orphaned_exports(setup_test_db_pool)
    latest = (await tse_service.get_tse_export_state(**ids)).latest_export
    assert latest is not None and latest.status == TseExportStatus.pending
    await db_connection.execute("update node set read_only = true where id = $1", event_node.id)
    await fail_orphaned_exports(setup_test_db_pool)
    latest = (await tse_service.get_tse_export_state(**ids)).latest_export
    assert latest is not None and latest.status == TseExportStatus.failed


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


async def _wait_for(condition):
    async with asyncio.timeout(20):
        while not await condition():
            await asyncio.sleep(0.1)


async def test_wrapper_synchronizes_while_signing(
    simulator: WebsocketInterface,
    setup_test_db_pool: asyncpg.Pool,
    db_connection: Connection,
    tse_service: TseService,
    tse: Tse,
    till: Till,
    event_node: Node,
    event_admin_token: str,
):
    await db_connection.execute(
        "update tse set status = 'new', serial = $2, ws_url = $3 where id = $1",
        tse.id,
        simulator.tse.serial,
        f"ws://{simulator.host}:{simulator.port}",
    )
    await db_connection.execute("update till set tse_id = $1 where id = $2", tse.id, till.id)

    async def book_order() -> int:
        return await db_connection.fetchval(
            """
            insert into ordr (payment_method, order_type, z_nr, till_id, cashier_id)
            values ('cash', 'sale', 1, $1, (select max(id) from usr))
            returning id
            """,
            till.id,
        )

    async def is_signed(order_id: int) -> bool:
        return (
            await db_connection.fetchval("select signature_status from tse_signature where id = $1", order_id) == "done"
        )

    async def state():
        return await tse_service.get_tse_export_state(token=event_admin_token, node_id=event_node.id, tse_id=tse.id)

    async def is_synced() -> bool:
        latest = (await state()).latest_export
        assert latest is not None and latest.status != TseExportStatus.failed, latest
        return latest.status == TseExportStatus.done

    config = DieboldNixdorfUSBTSEConfig(
        serial_number=simulator.tse.serial, password=PASSWORD, ws_url=f"ws://{simulator.host}:{simulator.port}"
    )
    wrapper = TSEWrapper(tse_id=tse.id, factory_function=lambda: DieboldNixdorfUSBTSE("test-tse", config))
    wrapper.start(setup_test_db_pool)
    try:
        first_order = await book_order()
        await _wait_for(lambda: is_signed(first_order))

        await tse_service.request_tse_export(token=event_admin_token, node_id=event_node.id, tse_id=tse.id)
        await _wait_for(is_synced)
        assert not (await state()).needs_sync
        assert await _download(tse_service, event_admin_token, event_node, tse) == simulator.tse.tar_export()

        second_order = await book_order()
        await _wait_for(lambda: is_signed(second_order))
        assert (await state()).needs_sync
        unsynced = await tse_service.list_unsynced_tses(token=event_admin_token, node_id=event_node.id)
        assert [t.id for t in unsynced] == [tse.id]
    finally:
        await wrapper.stop()
