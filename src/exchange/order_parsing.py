"""
Order parsing and formatting helpers for Hyperliquid exchange responses.
"""

from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any, cast

from hyperliquid.utils.signing import OrderType as ExchangeOrderType
from hyperliquid.utils.signing import Tif

from models.order import (
    BracketOrderResult,
    OrderChild,
    OrderInfo,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderTif,
    OrderTrigger,
    OrderType,
    TriggerOrderResultItem,
    TriggerType,
)


def convert_tif_value(tif: OrderTif) -> Tif:
    """Convert internal OrderTif enum to Hyperliquid SDK TIF string."""
    if tif == OrderTif.GTC:
        return "Gtc"
    if tif == OrderTif.IOC:
        return "Ioc"
    return "Alo"


def convert_trigger_type(trigger_type: TriggerType) -> str:
    """Convert TriggerType enum to Hyperliquid SDK tpsl string."""
    if trigger_type == TriggerType.STOP:
        return "sl"
    return "tp"


def build_trigger_order_type(
    trigger: OrderTrigger,
    *,
    is_market: bool,
) -> ExchangeOrderType:
    """Build a Hyperliquid SDK trigger order type payload."""
    return cast(
        ExchangeOrderType,
        {
            "trigger": {
                "triggerPx": float(trigger.trigger_price),
                "isMarket": is_market,
                "tpsl": convert_trigger_type(trigger.trigger_type),
            }
        },
    )


def parse_order_status(status_str: str) -> OrderStatus:
    """Map an exchange order status string to OrderStatus."""
    normalized = status_str.lower()
    if normalized in ("open", "order"):
        return OrderStatus.OPEN
    if normalized.endswith(("canceled", "cancelled")) or normalized == "scheduledcancel":
        return OrderStatus.CANCELLED
    if normalized.endswith("rejected") or normalized == "failed":
        return OrderStatus.REJECTED
    try:
        return OrderStatus(normalized)
    except ValueError:
        return OrderStatus.UNKNOWN


def parse_order_tif(tif_value: Any) -> OrderTif | None:
    """Parse an optional exchange TIF string into OrderTif."""
    if not tif_value or not isinstance(tif_value, str):
        return None
    try:
        return OrderTif(tif_value.upper())
    except ValueError:
        return None


def parse_trigger_type(  # noqa: PLR0911
    trigger_condition: str | None,
    side: OrderSide,
) -> TriggerType | None:
    """Infer TriggerType from a Hyperliquid triggerCondition string and order side."""
    if not trigger_condition:
        return None

    normalized = trigger_condition.strip().lower()
    if normalized in {"n/a", "na"}:
        return None
    if "tp" in normalized or "take" in normalized:
        return TriggerType.TAKE
    if "sl" in normalized or "stop" in normalized:
        return TriggerType.STOP
    if "above" in normalized:
        return TriggerType.STOP if side == OrderSide.BUY else TriggerType.TAKE
    if "below" in normalized:
        return TriggerType.TAKE if side == OrderSide.BUY else TriggerType.STOP
    return None


def extract_order_trigger(order_data: Mapping[str, Any]) -> OrderTrigger | None:
    """Extract optional OrderTrigger metadata from an exchange order payload."""
    if not order_data.get("isTrigger"):
        return None

    trigger_px = order_data.get("triggerPx")
    if trigger_px in (None, "0", "0.0"):
        return None

    trigger_type = parse_trigger_type(
        order_data.get("triggerCondition"),
        OrderSide.BUY if order_data.get("side") == "B" else OrderSide.SELL,
    )
    if trigger_type is None:
        return None

    return OrderTrigger(
        trigger_price=Decimal(str(trigger_px)),
        trigger_type=trigger_type,
    )


def parse_open_orders(
    rows: list[dict[str, Any]], resolve_coin: Callable[[str], str]
) -> list[OrderInfo]:
    """Preserve flat order rows and link only explicitly nested child IDs."""
    orders = [
        parse_order_info(row, status=OrderStatus.OPEN, resolve_coin=resolve_coin) for row in rows
    ]
    by_id = {order.order_id: order for order in orders}
    for parent in orders:
        for child in parent.children:
            if child.order_id is not None and child.order_id in by_id:
                by_id[child.order_id].parent_order_id = parent.order_id
    return orders


def parse_order_info(
    order_data: Mapping[str, Any],
    *,
    status: OrderStatus,
    resolve_coin: Callable[[str], str],
    order_id: int | None = None,
    exchange_status: str | None = None,
    status_timestamp: int | None = None,
) -> OrderInfo:
    """Build an OrderInfo model from a query_order_by_oid or frontendOpenOrders item."""
    resolved_order_id = int(order_id if order_id is not None else order_data["oid"])
    original_quantity = Decimal(str(order_data.get("origSz", order_data.get("sz", "0"))))
    current_quantity = Decimal(str(order_data.get("sz", "0")))
    filled_quantity = original_quantity - current_quantity

    order_type_str = str(order_data.get("orderType", "Limit")).upper()
    order_type = OrderType.LIMIT if "LIMIT" in order_type_str else OrderType.MARKET

    limit_px = order_data.get("limitPx")
    price = (
        Decimal(str(limit_px))
        if order_type == OrderType.LIMIT and limit_px and str(limit_px) != "0"
        else None
    )

    avg_fill_px = order_data.get("averageFillPx")
    average_fill_price = Decimal(str(avg_fill_px)) if avg_fill_px else None

    children = []
    for child in order_data.get("children") or []:
        # orderStatus can repeat the parent's OID on every attached exit.
        child_id = int(child.get("oid") or 0)
        children.append(
            OrderChild(
                order_id=child_id if child_id > 0 and child_id != resolved_order_id else None,
                trigger=extract_order_trigger(child),
            )
        )

    return OrderInfo(
        order_id=resolved_order_id,
        children=children,
        is_position_tpsl=order_data.get("isPositionTpsl"),
        cloid=order_data.get("cloid"),
        exchange_status=exchange_status,
        status_timestamp=status_timestamp,
        coin=resolve_coin(str(order_data.get("coin", ""))),
        side=OrderSide.BUY if order_data.get("side") == "B" else OrderSide.SELL,
        order_type=order_type,
        quantity=original_quantity,
        price=price,
        filled_quantity=filled_quantity,
        remaining_quantity=current_quantity,
        average_fill_price=average_fill_price,
        status=status,
        timestamp=int(order_data.get("timestamp", 0)),
        reduce_only=bool(order_data.get("reduceOnly", False)),
        time_in_force=parse_order_tif(order_data.get("tif")),
        trigger=extract_order_trigger(order_data),
    )


def parse_single_order_status(status: Any, order_label: str) -> OrderResult:
    """Parse the exchange status for one order in a submission."""
    if status in ("waitingForFill", "waitingForTrigger"):
        waiting_for = "primary order fill" if status == "waitingForFill" else "trigger"
        return OrderResult(
            success=True,
            status=OrderStatus.OPEN,
            message=f"{order_label} is waiting for {waiting_for}",
        )
    if isinstance(status, Mapping):
        if "resting" in status:
            return OrderResult(
                success=True,
                order_id=status["resting"]["oid"],
                status=OrderStatus.OPEN,
                message=f"{order_label} is resting on the book",
            )
        if "error" in status:
            return OrderResult(
                success=False,
                status=OrderStatus.REJECTED,
                message=f"{order_label} failed",
                error=status["error"],
            )
        if "filled" in status:
            fill = status["filled"]
            return OrderResult(
                success=True,
                order_id=fill["oid"],
                status=OrderStatus.FILLED,
                message=f"{order_label} filled {fill['totalSz']} at {fill['avgPx']}",
            )

    return OrderResult(
        success=False,
        status=OrderStatus.REJECTED,
        message=f"{order_label} submission failed - no status returned",
        error="Unknown response structure",
    )


def _parse_primary_submission(
    result: Mapping[str, Any], order_label: str
) -> tuple[OrderResult, list[Any]]:
    if result.get("status") != "ok":
        rejected = OrderResult(
            success=False,
            status=OrderStatus.REJECTED,
            message=f"{order_label} submission failed",
            error=str(result.get("response", "Unknown error")),
        )
        return rejected, []
    statuses = result.get("response", {}).get("data", {}).get("statuses") or []
    return parse_single_order_status(statuses[0] if statuses else None, order_label), statuses


def parse_order_submission_result(result: Mapping[str, Any], order_label: str) -> OrderResult:
    """Parse the response to a single-order submission."""
    primary, _ = _parse_primary_submission(result, order_label)
    return primary


def parse_bracket_order_results(
    result: Mapping[str, Any], primary_label: str, child_labels: list[str]
) -> BracketOrderResult:
    """Match each exchange status to its leg in submission order."""
    primary, statuses = _parse_primary_submission(result, primary_label)
    children = []
    if primary.success or len(statuses) > 1:
        for idx, label in enumerate(child_labels, start=1):
            child = (
                parse_single_order_status(statuses[idx], label)
                if idx < len(statuses)
                else OrderResult(
                    success=False,
                    status=OrderStatus.REJECTED,
                    message=f"{label} submission failed - no status returned",
                    error="Missing status in bulk order response",
                )
            )
            children.append(TriggerOrderResultItem(label=label, result=child))
    return BracketOrderResult(primary=primary, trigger_results=children)
