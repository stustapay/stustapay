"""
Synchronizes the TAR export of a TSE into the database.

The stored export grows with every synchronization: only the data added to the TSE since the last
successful one is requested and appended.
"""

import asyncio
import contextlib
import logging
import tarfile

import asyncpg

from stustapay.tse.handler import TSEHandler

LOGGER = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024
# at least two empty blocks terminate a TAR archive
TAR_FOOTER_SIZE = 2 * tarfile.BLOCKSIZE


class TarContentTracker:
    """
    Follows the entries of a TAR archive while it is streamed, to find the position where they end.

    The number of empty blocks after the last entry is not fixed, so this position cannot be derived from the size
    of the archive. Also ensures that the data starts at the boundary of an entry.
    """

    def __init__(self) -> None:
        self.content_size = 0
        self._footer_size = 0
        # bytes of the current entry which are still to be received
        self._entry_remaining = 0
        self._buffer = bytearray()

    def feed(self, data: bytes):
        self._buffer += data
        while True:
            skipped = min(self._entry_remaining, len(self._buffer))
            del self._buffer[:skipped]
            self._entry_remaining -= skipped
            if len(self._buffer) < tarfile.BLOCKSIZE:
                return
            block = bytes(self._buffer[: tarfile.BLOCKSIZE])
            del self._buffer[: tarfile.BLOCKSIZE]
            self._process_block(block)

    def _process_block(self, block: bytes):
        if not any(block):
            self._footer_size += tarfile.BLOCKSIZE
            return
        if self._footer_size > 0:
            raise RuntimeError("the TSE returned data after the end of the TAR archive")
        try:
            entry = tarfile.TarInfo.frombuf(block, tarfile.ENCODING, "surrogateescape")
        except tarfile.HeaderError as e:
            raise RuntimeError(
                "the TSE returned an invalid TAR archive or its data does not continue the stored export"
            ) from e
        self._entry_remaining = -(-entry.size // tarfile.BLOCKSIZE) * tarfile.BLOCKSIZE
        self.content_size += tarfile.BLOCKSIZE + self._entry_remaining

    def is_complete(self) -> bool:
        return self._footer_size >= TAR_FOOTER_SIZE and not self._buffer


async def fail_orphaned_exports(db_pool: asyncpg.Pool):
    """
    Marks synchronizations as failed which nobody will finish: those a previous process was executing and
    those requested for TSEs of archived nodes, which are not connected anymore.
    Must only be called on startup of the process which executes the synchronizations.
    """
    rows = await db_pool.fetch(
        """
        select e.id
        from tse_export e
        join tse t on e.tse_id = t.id
        join node n on t.node_id = n.id
        where e.status = 'running' or (e.status = 'pending' and n.read_only)
        """
    )
    for row in rows:
        await _mark_failed(db_pool, row["id"], "the export was interrupted")


async def fail_interrupted_exports(db_pool: asyncpg.Pool, tse_id: int):
    """
    Marks synchronizations which were left in state 'running' by a previous connection as failed.
    Must only be called by the single process which executes the synchronizations of this TSE.
    """
    rows = await db_pool.fetch("select id from tse_export where tse_id = $1 and status = 'running'", tse_id)
    for row in rows:
        await _mark_failed(db_pool, row["id"], "the export was interrupted")


async def run_pending_export(db_pool: asyncpg.Pool, tse_id: int, handler: TSEHandler) -> bool:
    """
    Executes the requested synchronization of the given TSE, if there is one.
    Returns whether there was one.
    """
    export = await db_pool.fetchrow(
        """
        update tse_export set
            status = 'running',
            started_at = now(),
            start_offset = case
                when is_full then 0
                else (select s.next_offset from tse_sync_state s where s.tse_id = $1)
            end
        where tse_id = $1 and status = 'pending'
        returning id, start_offset
        """,
        tse_id,
    )
    if export is None:
        return False

    try:
        await _store_export(db_pool, export["id"], export["start_offset"], handler)
    except asyncio.CancelledError:
        await _mark_failed(db_pool, export["id"], "the export was interrupted")
        raise
    except Exception as e:
        LOGGER.exception(f"export of TSE {tse_id} failed")
        await _mark_failed(db_pool, export["id"], str(e) or type(e).__name__)
    return True


async def _store_export(db_pool: asyncpg.Pool, export_id: int, start_offset: int, handler: TSEHandler):
    buffer = bytearray()
    tracker = TarContentTracker()
    n_bytes = 0
    seq = 0

    async def flush():
        nonlocal seq
        # connections are only held for single statements, an export can take a long time
        async with db_pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "insert into tse_export_chunk (export_id, seq, data) values ($1, $2, $3)",
                    export_id,
                    seq,
                    bytes(buffer),
                )
                await conn.execute("update tse_export set n_bytes = $2 where id = $1", export_id, n_bytes)
        seq += 1
        buffer.clear()

    async with contextlib.aclosing(handler.export(start_offset)) as stream:
        async for data in stream:
            buffer += data
            n_bytes += len(data)
            tracker.feed(data)
            if len(buffer) >= CHUNK_SIZE:
                await flush()

    if not tracker.is_complete():
        raise RuntimeError("the TSE did not return a complete TAR archive")

    if buffer:
        await flush()
    await db_pool.execute(
        "update tse_export set status = 'done', finished_at = now(), content_end = $2 where id = $1",
        export_id,
        start_offset + tracker.content_size,
    )


async def _mark_failed(db_pool: asyncpg.Pool, export_id: int, error_message: str):
    async with db_pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("delete from tse_export_chunk where export_id = $1", export_id)
            await conn.execute(
                """
                update tse_export set status = 'failed', finished_at = now(), n_bytes = 0, error_message = $2
                where id = $1
                """,
                export_id,
                error_message,
            )
