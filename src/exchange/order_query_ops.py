"""
Order status, open orders, and order history query operations for HyperliquidClient.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from models.api import ExchangeError
from models.order import OrderHistoryEntry, OrderInfo, OrderStatus

from .helpers import (
    aggregate_fills_by_order,
    build_order_history_entries,
)
from .order_parsing import parse_open_orders, parse_order_info, parse_order_status

if TYPE_CHECKING:
    from .hyperliquid_client import HyperliquidClient

FILL_PAGE_SIZE = 2000
TIME_PAGE_SIZE = 500


def get_order_status(client: HyperliquidClient, order_id: int) -> OrderInfo:
    """Get the status and details of an order by its ID."""
    address = client.require_account_address()

    def _get_order_status() -> OrderInfo:
        try:
            result = client.connection.info.query_order_by_oid(address, order_id)
            if not result or not result.get("order"):
                raise ExchangeError(f"Order {order_id} not found")

            order_wrapper = result["order"]
            order_data = order_wrapper["order"]
            status = parse_order_status(str(order_wrapper.get("status", "unknown")))
            return parse_order_info(
                order_data,
                status=status,
                resolve_coin=client._resolve_coin_symbol,
                order_id=order_id,
                exchange_status=order_wrapper.get("status"),
                status_timestamp=order_wrapper.get("statusTimestamp"),
            )
        except Exception as e:
            raise ExchangeError(f"Failed to get order status: {e}") from e

    order = client.connection.retry_operation(_get_order_status)
    needs_child_ids = any(child.order_id is None for child in order.children)
    possible_child = order.trigger is not None and order.reduce_only and not order.is_position_tpsl
    if order.status == OrderStatus.OPEN and (needs_child_ids or possible_child):
        # The order may have closed since orderStatus. Keep its snapshot in that case.
        try:
            active = client.get_open_orders()
        except ExchangeError:
            return order
        for row in active:
            if row.order_id == order_id:
                order.parent_order_id = row.parent_order_id
                if row.children:
                    order.children = row.children
                break
    return order


def get_open_orders(client: HyperliquidClient) -> list[OrderInfo]:
    """Get all open orders using a single frontend_open_orders call."""
    address = client.require_account_address()

    def _get_open_orders() -> list[OrderInfo]:
        try:
            orders_data = client.connection.info.frontend_open_orders(address)
            return parse_open_orders(orders_data, client._resolve_coin_symbol)
        except Exception as e:
            raise ExchangeError(f"Failed to get open orders: {e}") from e

    return client.connection.retry_operation(_get_open_orders)


def _history_fills(
    client: HyperliquidClient, address: str, start_time: int
) -> dict[int, OrderHistoryEntry]:
    """Page on inclusive timestamps without splitting simultaneous executions."""
    fills = []
    while True:
        page = [
            fill
            for fill in client.connection.info.user_fills_by_time(address, start_time)
            if int(fill["time"]) >= start_time
        ]
        times = {int(fill["time"]) for fill in page}
        if len(page) < FILL_PAGE_SIZE and len(times) < TIME_PAGE_SIZE:
            fills.extend(page)
            break
        # Refetch the entire boundary millisecond, which may span pages.
        boundary = max(times)
        if boundary <= start_time:
            raise ExchangeError("Too many fills at one timestamp to paginate safely")
        fills.extend(fill for fill in page if int(fill["time"]) < boundary)
        start_time = boundary

    return aggregate_fills_by_order(
        [{**fill, "coin": client._resolve_coin_symbol(str(fill.get("coin", "")))} for fill in fills]
    )


def get_order_history(
    client: HyperliquidClient,
    limit: int,
    since_ms: int | None = None,
) -> list[OrderHistoryEntry]:
    """Get recent filled-order history, optionally bounded by ``since_ms``."""
    address = client.require_account_address()

    def _get_order_history() -> list[OrderHistoryEntry]:
        try:
            if since_ms is not None:
                summaries = _history_fills(client, address, since_ms)
                return sorted(
                    summaries.values(), key=lambda row: (row.time, row.order_id), reverse=True
                )[:limit]

            historical_orders = sorted(
                client.connection.info.historical_orders(address),
                key=lambda entry: int(entry.get("statusTimestamp") or 0),
                reverse=True,
            )
            filled_entries = [
                entry
                for entry in historical_orders
                if str(entry.get("status", "")).lower() == OrderStatus.FILLED.value
            ]
            if not filled_entries:
                return []

            candidate_count = min(limit, len(filled_entries))
            while candidate_count > 0:
                candidates = filled_entries[:candidate_count]
                start_time = min(
                    int(entry["order"].get("timestamp") or entry.get("statusTimestamp") or 0)
                    for entry in candidates
                )
                rows = build_order_history_entries(
                    candidates,
                    _history_fills(client, address, start_time),
                    limit,
                    resolve_coin=client._resolve_coin_symbol,
                )
                if len(rows) >= limit or candidate_count == len(filled_entries):
                    return rows

                candidate_count = min(
                    len(filled_entries),
                    candidate_count + (limit - len(rows)),
                )

            return []
        except Exception as e:
            raise ExchangeError(f"Failed to get order history: {e}") from e

    return client.connection.retry_operation(_get_order_history)
