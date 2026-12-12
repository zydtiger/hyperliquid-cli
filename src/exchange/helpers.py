"""
Pure helper functions for Hyperliquid symbol resolution, fills, and margin calculations.
"""

from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any

from models.api import LeverageType
from models.order import OrderFill, OrderHistoryEntry, OrderStatus

SPOT_PAIR_TOKEN_COUNT = 2


def decimal_value(value: Any) -> Decimal:
    """Convert optional API numeric values to Decimal."""
    if value in (None, ""):
        return Decimal("0")
    return Decimal(str(value))


def optional_decimal(value: Any) -> Decimal | None:
    """Convert optional API numeric values to Decimal or None."""
    if value in (None, ""):
        return None
    return Decimal(str(value))


def perp_open_interest_value(mark_price: Decimal, open_interest: Any) -> Decimal:
    """Convert perp open interest from base units into USD notional."""
    return mark_price * decimal_value(open_interest)


def fee_to_usdc(fee: Decimal, fee_token: str, coin: str, price: Decimal) -> Decimal:
    """Convert a fee to USDC when the exchange reports it in base units."""
    if fee_token.upper() == "USDC":
        return fee

    base_coin = coin.split("/", maxsplit=1)[0].upper()
    if fee_token.upper() == base_coin:
        return fee * price

    return fee


def build_spot_symbol_map(spot_meta: Mapping[str, Any]) -> dict[str, str]:
    """Build a map from raw Hyperliquid spot ids to display symbols."""
    symbol_map: dict[str, str] = {}
    tokens = spot_meta.get("tokens", [])

    for spot_info in spot_meta.get("universe", []):
        raw_symbol = str(spot_info.get("name", ""))
        token_indexes = spot_info.get("tokens", [])
        if not raw_symbol or len(token_indexes) != SPOT_PAIR_TOKEN_COUNT:
            continue

        try:
            base_info = tokens[token_indexes[0]]
            quote_info = tokens[token_indexes[1]]
        except (IndexError, TypeError):
            continue

        base = str(base_info.get("name", ""))
        quote = str(quote_info.get("name", ""))
        if base and quote:
            symbol_map[raw_symbol] = f"{base}/{quote}"

    return symbol_map


def resolve_spot_symbol(coin: str, spot_symbol_map: Mapping[str, str]) -> str:
    """Resolve a raw Hyperliquid spot coin id like @142 to BTC/USDC."""
    return spot_symbol_map.get(coin, coin)


def normalize_spot_order_symbol(coin: str, spot_symbol_map: Mapping[str, str]) -> str:
    """Resolve a user-facing spot pair symbol like BTC/USDC to the raw spot id."""
    if coin.startswith("@"):
        return coin

    normalized_coin = coin.upper()
    for raw_symbol, display_symbol in spot_symbol_map.items():
        if display_symbol.upper() == normalized_coin:
            return raw_symbol

    return coin


def aggregate_fills_by_order(fills: list[dict[str, Any]]) -> dict[int, OrderHistoryEntry]:
    """Build each order's totals and execution trace from the same fills."""
    grouped: dict[int, list[OrderFill]] = {}
    symbols: dict[int, str] = {}
    directions: dict[int, str] = {}
    for fill in fills:
        if fill.get("oid") is None:
            continue
        oid = int(fill["oid"])
        coin = str(fill.get("coin", ""))
        symbols[oid] = symbols.get(oid) or coin
        directions[oid] = directions.get(oid) or str(fill.get("dir", ""))
        price = decimal_value(fill.get("px"))
        fee = decimal_value(fill.get("fee"))
        token = str(fill.get("feeToken", "USDC"))
        grouped.setdefault(oid, []).append(
            OrderFill(
                time=int(fill.get("time", 0)),
                tid=fill.get("tid"),
                hash=fill.get("hash"),
                crossed=fill.get("crossed"),
                price=price,
                size=decimal_value(fill.get("sz")),
                fee=fee,
                fee_token=token,
                fee_usdc=fee_to_usdc(fee, token, coin, price),
                gross_closed_pnl=decimal_value(fill.get("closedPnl")),
            )
        )

    rows = {}
    for oid, executions in grouped.items():
        executions.sort(key=lambda f: f.time)
        size = sum((f.size for f in executions), Decimal(0))
        notional = sum((f.price * f.size for f in executions), Decimal(0))
        fee_usdc = sum((f.fee_usdc for f in executions), Decimal(0))
        gross = sum((f.gross_closed_pnl for f in executions), Decimal(0))
        rows[oid] = OrderHistoryEntry(
            time=executions[-1].time,
            coin=symbols[oid],
            direction=directions[oid],
            price=notional / size if size > 0 else Decimal(0),
            size=size,
            notional=notional,
            fee=sum((f.fee for f in executions), Decimal(0)),
            fee_usdc=fee_usdc,
            fee_token=executions[0].fee_token,
            gross_closed_pnl=gross,
            closed_pnl=gross - fee_usdc,
            order_id=oid,
            status=OrderStatus.FILLED,
            fills=executions,
        )
    return rows


def build_order_history_entries(
    historical_orders: list[dict[str, Any]],
    fills_by_order: dict[int, OrderHistoryEntry],
    limit: int,
    resolve_coin: Callable[[str], str],
) -> list[OrderHistoryEntry]:
    """Apply exchange completion times and symbols to matched orders."""
    rows = []
    for entry in historical_orders:
        order = entry["order"]
        summary = fills_by_order.get(int(order["oid"]))
        if summary is None:
            continue
        summary.time = int(entry.get("statusTimestamp") or summary.time)
        summary.coin = resolve_coin(str(order.get("coin") or summary.coin))
        summary.direction = summary.direction or str(order.get("side", ""))
        rows.append(summary)
        if len(rows) >= limit:
            break
    return rows


def calculate_removable_margin(
    position_value: Decimal,
    leverage: int,
    margin_used: Decimal,
    leverage_type: LeverageType,
) -> Decimal | None:
    """Estimate removable isolated margin from current position requirements."""
    if leverage_type != LeverageType.ISOLATED:
        return None

    removable_margin = margin_used - (position_value / Decimal(leverage))
    return max(removable_margin, Decimal("0"))
