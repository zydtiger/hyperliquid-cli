"""
Order submission operations for HyperliquidClient.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hyperliquid.utils.signing import OrderRequest
from hyperliquid.utils.signing import OrderType as ExchangeOrderType

from models.order import (
    BracketOrderResult,
    LimitOrder,
    MarketOrder,
    OrderResult,
    OrderSide,
    OrderStatus,
)

from .order_parsing import (
    build_trigger_order_type,
    convert_tif_value,
    parse_bracket_order_results,
    parse_order_submission_result,
)

if TYPE_CHECKING:
    from .hyperliquid_client import HyperliquidClient


def _get_trigger_market_limit_px(
    client: HyperliquidClient, order: MarketOrder, *, coin: str | None = None
) -> float:
    resolved_coin = coin if coin is not None else client._normalize_order_coin(order.coin)
    slippage = float(client.config.trading.default_slippage)
    px = float(order.trigger.trigger_price) if order.trigger is not None else None
    return float(
        client.connection.exchange._slippage_price(
            resolved_coin,
            order.side == OrderSide.BUY,
            slippage,
            px,
        )
    )


def _build_order_request(
    client: HyperliquidClient, order: LimitOrder | MarketOrder
) -> OrderRequest:
    coin = client._normalize_order_coin(order.coin)
    order_type: ExchangeOrderType
    if isinstance(order, LimitOrder):
        limit_px = float(order.price)
        order_type = (
            build_trigger_order_type(order.trigger, is_market=False)
            if order.trigger is not None
            else {"limit": {"tif": convert_tif_value(order.time_in_force)}}
        )
    else:
        limit_px = _get_trigger_market_limit_px(client, order, coin=coin)
        order_type = (
            build_trigger_order_type(order.trigger, is_market=True)
            if order.trigger is not None
            else {"limit": {"tif": "Ioc"}}
        )
    return OrderRequest(
        coin=coin,
        is_buy=order.side == OrderSide.BUY,
        sz=float(order.quantity),
        limit_px=limit_px,
        order_type=order_type,
        reduce_only=order.reduce_only,
    )


def _submit_order_request(
    client: HyperliquidClient, order: LimitOrder | MarketOrder, label: str
) -> OrderResult:
    request = _build_order_request(client, order)
    response = client.connection.exchange.order(
        name=request["coin"],
        is_buy=request["is_buy"],
        sz=request["sz"],
        limit_px=request["limit_px"],
        order_type=request["order_type"],
        reduce_only=request["reduce_only"],
    )
    return parse_order_submission_result(response, label)


def submit_market_order(client: HyperliquidClient, order: MarketOrder) -> OrderResult:
    """Submit a market order to the exchange."""
    exchange = client.connection.exchange

    def _submit_market_order() -> OrderResult:
        try:
            if order.trigger is not None:
                return _submit_order_request(client, order, "Market order")

            coin = client._normalize_order_coin(order.coin)
            slippage = float(client.config.trading.default_slippage)
            if order.reduce_only:
                result = exchange.market_close(
                    coin=coin,
                    sz=float(order.quantity),
                    px=None,
                    slippage=slippage,
                )
            else:
                result = exchange.market_open(
                    name=coin,
                    is_buy=(order.side.value == "buy"),
                    sz=float(order.quantity),
                    px=None,
                    slippage=slippage,
                )

            return parse_order_submission_result(result, "Market order")
        except Exception as e:
            return OrderResult(
                success=False,
                status=OrderStatus.REJECTED,
                message="Market order submission failed",
                error=str(e),
            )

    return client.connection.retry_operation(_submit_market_order)


def submit_limit_order(client: HyperliquidClient, order: LimitOrder) -> OrderResult:
    """Submit a limit order to the exchange."""

    def _submit_limit_order() -> OrderResult:
        try:
            return _submit_order_request(client, order, "Limit order")
        except Exception as e:
            return OrderResult(
                success=False,
                status=OrderStatus.REJECTED,
                message="Limit order submission failed",
                error=str(e),
            )

    return client.connection.retry_operation(_submit_limit_order)


def submit_bracket_order(
    client: HyperliquidClient,
    primary_order: MarketOrder | LimitOrder,
    trigger_orders: list[tuple[str, MarketOrder]],
) -> BracketOrderResult:
    """Submit the primary and its attached exits in one normalTpsl group."""
    primary_label = "Limit order" if isinstance(primary_order, LimitOrder) else "Market order"

    def _submit() -> BracketOrderResult:
        try:
            requests = [_build_order_request(client, primary_order)]
            requests.extend(_build_order_request(client, child) for _, child in trigger_orders)
            result = client.connection.exchange.bulk_orders(requests, grouping="normalTpsl")
            return parse_bracket_order_results(
                result, primary_label, [label for label, _ in trigger_orders]
            )
        except Exception as exc:
            # A lost acknowledgement must not cause a second submission.
            return BracketOrderResult(
                primary=OrderResult(
                    success=False,
                    status=OrderStatus.REJECTED,
                    message=f"{primary_label} submission failed",
                    error=str(exc),
                ),
                trigger_results=[],
            )

    return client.connection.retry_operation(_submit)
