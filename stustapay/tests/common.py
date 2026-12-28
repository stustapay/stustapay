from typing import TypeVar

from sftkit.database import Connection

T = TypeVar("T")


def list_equals(l1: list[T], l2: list[T]) -> bool:
    return all(e1 in l2 for e1 in l1) and all(e2 in l1 for e2 in l2)


async def insert_order(conn: Connection, till_id: int, cashier_id: int) -> int:
    """Insert an empty order, for which the database creates a signature request."""
    return await conn.fetchval(
        """
        insert into ordr (item_count, payment_method, order_type, till_id, cashier_id, z_nr)
        values (0, 'tag', 'sale', $1, $2, 1)
        returning id
        """,
        till_id,
        cashier_id,
    )
