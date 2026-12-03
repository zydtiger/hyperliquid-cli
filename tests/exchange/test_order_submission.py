"""
Test cases for HyperliquidClient order submission functionality.

This module provides comprehensive tests for market order submission,
limit order submission, and other order creation operations.
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from unittest.mock import Mock, call, patch

import pytest

from exchange.hyperliquid_client import HyperliquidClient
from models.config import Config
from models.order import (
    LimitOrder,
    MarketOrder,
    OrderResult,
    OrderSide,
    OrderStatus,
    OrderTif,
    OrderTrigger,
    TriggerType,
)


class TestHyperliquidClientSubmitMarketOrder:
    """Test cases for the submit_market_order method."""

    def test_submit_market_order_buy_success(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        sample_market_buy_order: MarketOrder,
        market_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful market buy order submission with resting status."""
        # Re-create client with config that has slippage
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        # Mock the market_open method
        client.connection.exchange.market_open.return_value = market_success_response_resting

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(sample_market_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=123456789,
            status=OrderStatus.OPEN,
            message="Market order is resting on the book",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.market_open.assert_called_once_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            px=None,
            slippage=0.01,
        )

    def test_submit_market_order_buy_filled_success(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        sample_market_buy_order: MarketOrder,
        market_success_response_filled: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful market buy order submission with filled status."""
        # Re-create client with config that has slippage
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        # Mock the market_open method
        client.connection.exchange.market_open.return_value = market_success_response_filled

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(sample_market_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=221679167225,
            status=OrderStatus.FILLED,
            message="Market order filled 0.003 at 3593.5",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.market_open.assert_called_once_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            px=None,
            slippage=0.01,
        )

    def test_submit_market_order_error_response(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        sample_market_buy_order: MarketOrder,
        order_error_response: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test market order submission with error status."""
        # Re-create client with config that has slippage
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        # Mock the market_open method to return error status
        client.connection.exchange.market_open.return_value = order_error_response

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(sample_market_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Market order failed",
            error="Insufficient balance",
        )
        assert result == expected_result

    def test_submit_market_order_sell_success(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        sample_market_sell_order: MarketOrder,
        market_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful market sell order submission with resting status."""
        # Re-create client with config that has slippage
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        # Mock the market_open method
        client.connection.exchange.market_open.return_value = market_success_response_resting

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(sample_market_sell_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=123456789,
            status=OrderStatus.OPEN,
            message="Market order is resting on the book",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.market_open.assert_called_once_with(
            name="BTC",
            is_buy=False,
            sz=0.05,
            px=None,
            slippage=0.01,
        )

    def test_submit_market_order_api_error(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        sample_market_buy_order: MarketOrder,
        order_error_response: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test market order submission when API returns error status."""
        # Re-create client with config that has slippage
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        # Mock the market_open method to return error
        client.connection.exchange.market_open.return_value = order_error_response

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(sample_market_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Market order failed",
            error="Insufficient balance",
        )
        assert result == expected_result

    def test_submit_market_order_resolves_spot_symbol(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        market_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test market order submission resolves spot pair symbols to raw ids."""
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        client.connection.info.spot_meta.return_value = {
            "universe": [{"tokens": [441, 360], "name": "@441", "index": 441, "isCanonical": True}],
            "tokens": [{}] * 442,
        }
        client.connection.info.spot_meta.return_value["tokens"][360] = {
            "name": "USDC",
            "szDecimals": 6,
            "weiDecimals": 6,
            "index": 360,
        }
        client.connection.info.spot_meta.return_value["tokens"][441] = {
            "name": "UBTC",
            "szDecimals": 5,
            "weiDecimals": 8,
            "index": 441,
        }
        client.connection.exchange.market_open.return_value = market_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(
            MarketOrder(
                coin="UBTC/USDC",
                side=OrderSide.BUY,
                quantity=Decimal("0.01"),
                reduce_only=False,
            )
        )

        assert result == OrderResult(
            success=True,
            order_id=123456789,
            status=OrderStatus.OPEN,
            message="Market order is resting on the book",
        )
        client.connection.exchange.market_open.assert_called_once_with(
            name="@441",
            is_buy=True,
            sz=0.01,
            px=None,
            slippage=0.01,
        )

    def test_submit_market_order_with_stop_trigger_uses_trigger_order(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        market_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger market stop order submission uses exchange.order."""
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        order = MarketOrder(
            coin="ETH",
            side=OrderSide.SELL,
            quantity=Decimal("0.02"),
            reduce_only=True,
            trigger=OrderTrigger(
                trigger_type=TriggerType.STOP,
                trigger_price=Decimal("1000"),
            ),
        )

        client.connection.exchange._slippage_price.return_value = 995.5
        client.connection.exchange.order.return_value = market_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(order)

        assert result == OrderResult(
            success=True,
            order_id=123456789,
            status=OrderStatus.OPEN,
            message="Market order is resting on the book",
        )
        client.connection.exchange.market_open.assert_not_called()
        client.connection.exchange.market_close.assert_not_called()
        client.connection.exchange._slippage_price.assert_called_once_with(
            "ETH",
            False,
            0.01,
            1000.0,
        )
        client.connection.exchange.order.assert_called_once_with(
            name="ETH",
            is_buy=False,
            sz=0.02,
            limit_px=995.5,
            order_type={
                "trigger": {
                    "triggerPx": 1000.0,
                    "isMarket": True,
                    "tpsl": "sl",
                }
            },
            reduce_only=True,
        )

    def test_submit_market_order_with_take_trigger_error_response(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        order_error_response: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger market take order error handling."""
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        order = MarketOrder(
            coin="BTC",
            side=OrderSide.BUY,
            quantity=Decimal("0.05"),
            reduce_only=False,
            trigger=OrderTrigger(
                trigger_type=TriggerType.TAKE,
                trigger_price=Decimal("101000"),
            ),
        )

        client.connection.exchange._slippage_price.return_value = 101500.0
        client.connection.exchange.order.return_value = order_error_response
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(order)

        assert result == OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Market order failed",
            error="Insufficient balance",
        )
        client.connection.exchange.order.assert_called_once()

    def test_submit_market_order_trigger_without_statuses_returns_fallback(
        self,
        client: HyperliquidClient,
        mock_config_with_slippage: Config,
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger market order malformed response fallback."""
        with patch(
            "exchange.hyperliquid_client.HyperliquidConnection",
            return_value=client.connection,
        ):
            client = HyperliquidClient(mock_config_with_slippage)

        order = MarketOrder(
            coin="ETH",
            side=OrderSide.BUY,
            quantity=Decimal("0.01"),
            reduce_only=False,
            trigger=OrderTrigger(
                trigger_type=TriggerType.STOP,
                trigger_price=Decimal("2500"),
            ),
        )

        client.connection.exchange._slippage_price.return_value = 2525.0
        client.connection.exchange.order.return_value = {"status": "ok", "response": {"data": {}}}
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_market_order(order)

        assert result == OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Market order submission failed - no status returned",
            error="Unknown response structure",
        )


@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_spot_trigger_slippage_uses_normalized_coin_and_trigger_price(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    side: OrderSide,
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    mock_connection.info.spot_meta.return_value = {
        "tokens": [{"name": "UBTC"}, {"name": "USDC"}],
        "universe": [{"name": "@441", "tokens": [0, 1]}],
    }
    exchange = mock_connection.exchange
    exchange._slippage_price.return_value = 202 if side == OrderSide.BUY else 198
    exchange.order.return_value = {
        "status": "ok",
        "response": {"data": {"statuses": ["waitingForTrigger"]}},
    }
    result = client.submit_market_order(
        MarketOrder(
            coin="UBTC/USDC",
            side=side,
            quantity=Decimal("0.01"),
            trigger=OrderTrigger(trigger_type=TriggerType.STOP, trigger_price=Decimal("200")),
        )
    )
    assert result.success
    exchange._slippage_price.assert_called_once_with("@441", side == OrderSide.BUY, 0.01, 200.0)
    assert exchange.order.call_args.kwargs["name"] == "@441"
    assert exchange.order.call_args.kwargs["limit_px"] == exchange._slippage_price.return_value


@pytest.fixture
def bracket_children() -> list[tuple[str, MarketOrder]]:
    return [
        (
            label,
            MarketOrder(
                coin="ETH",
                side=OrderSide.SELL,
                quantity=Decimal("0.1"),
                reduce_only=True,
                trigger=OrderTrigger(trigger_type=kind, trigger_price=Decimal(price)),
            ),
        )
        for label, kind, price in [
            ("TP", TriggerType.TAKE, "3100"),
            ("SL", TriggerType.STOP, "2900"),
        ]
    ]


@pytest.mark.parametrize("market", [False, True], ids=["limit", "market"])
def test_submit_bracket_order(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    sample_limit_buy_order: LimitOrder,
    sample_market_buy_order: MarketOrder,
    bracket_children: list[tuple[str, MarketOrder]],
    market: bool,
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    exchange = mock_connection.exchange
    if market:
        statuses = [
            {"filled": {"oid": 1, "totalSz": "0.1", "avgPx": "3000"}},
            {"resting": {"oid": 2}},
            "waitingForTrigger",
        ]
        exchange._slippage_price.side_effect = [3030, 3069, 2871]
    else:
        statuses = [{"resting": {"oid": 1}}, "waitingForFill", "waitingForFill"]
        exchange._slippage_price.side_effect = [3069, 2871]
    exchange.bulk_orders.return_value = {
        "status": "ok",
        "response": {"data": {"statuses": statuses}},
    }

    result = client.submit_bracket_order(
        sample_market_buy_order if market else sample_limit_buy_order, bracket_children
    )
    expected_slippage_calls = [call("ETH", False, 0.01, 3100.0), call("ETH", False, 0.01, 2900.0)]
    if market:
        expected_slippage_calls.insert(0, call("ETH", True, 0.01, None))
    assert exchange._slippage_price.call_args_list == expected_slippage_calls
    exchange.bulk_orders.assert_called_once_with(
        [
            {
                "coin": "ETH",
                "is_buy": True,
                "sz": 0.1,
                "limit_px": 3030 if market else 3000,
                "order_type": {"limit": {"tif": "Ioc" if market else "Gtc"}},
                "reduce_only": False,
            },
            {
                "coin": "ETH",
                "is_buy": False,
                "sz": 0.1,
                "limit_px": 3069,
                "order_type": {"trigger": {"triggerPx": 3100.0, "isMarket": True, "tpsl": "tp"}},
                "reduce_only": True,
            },
            {
                "coin": "ETH",
                "is_buy": False,
                "sz": 0.1,
                "limit_px": 2871,
                "order_type": {"trigger": {"triggerPx": 2900.0, "isMarket": True, "tpsl": "sl"}},
                "reduce_only": True,
            },
        ],
        grouping="normalTpsl",
    )
    exchange.order.assert_not_called()
    exchange.market_open.assert_not_called()
    assert result.primary.success and result.primary.order_id == 1
    assert result.primary.status == (OrderStatus.FILLED if market else OrderStatus.OPEN)
    assert [item.label for item in result.trigger_results] == ["TP", "SL"]
    assert all(
        item.result.success and item.result.status == OrderStatus.OPEN
        for item in result.trigger_results
    )
    assert [item.result.order_id for item in result.trigger_results] == (
        [2, None] if market else [None, None]
    )
    if market:
        assert result.trigger_results[1].result.message == "SL is waiting for trigger"
    else:
        assert all(
            item.result.message == f"{item.label} is waiting for primary order fill"
            for item in result.trigger_results
        )


@pytest.mark.parametrize(
    ("response", "message", "error"),
    [
        (
            {"status": "err", "response": "invalid group"},
            "Limit order submission failed",
            "invalid group",
        ),
        (
            {"status": "ok", "response": {"data": {"statuses": []}}},
            "Limit order submission failed - no status returned",
            "Unknown response structure",
        ),
        (
            {"status": "ok", "response": {"data": {"statuses": None}}},
            "Limit order submission failed - no status returned",
            "Unknown response structure",
        ),
        (
            {"status": "ok", "response": {"data": {"statuses": [{"error": "margin"}]}}},
            "Limit order failed",
            "margin",
        ),
        (TimeoutError("timeout"), "Limit order submission failed", "timeout"),
    ],
)
def test_rejected_bracket_returns_only_primary(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    sample_limit_buy_order: LimitOrder,
    bracket_children: list[tuple[str, MarketOrder]],
    response: dict[str, Any] | Exception,
    message: str,
    error: str,
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    exchange = mock_connection.exchange
    exchange._slippage_price.return_value = 3100
    if isinstance(response, Exception):
        exchange.bulk_orders.side_effect = response
    else:
        exchange.bulk_orders.return_value = response
    result = client.submit_bracket_order(sample_limit_buy_order, bracket_children)
    exchange.bulk_orders.assert_called_once()
    assert result.primary == OrderResult(
        success=False, status=OrderStatus.REJECTED, message=message, error=error
    )
    assert result.trigger_results == []


def test_bracket_preserves_unknown_and_missing_child_statuses(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    sample_limit_buy_order: LimitOrder,
    bracket_children: list[tuple[str, MarketOrder]],
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    mock_connection.exchange._slippage_price.return_value = 3100
    mock_connection.exchange.bulk_orders.return_value = {
        "status": "ok",
        "response": {"data": {"statuses": [{"resting": {"oid": 7}}, "unexpected"]}},
    }
    result = client.submit_bracket_order(sample_limit_buy_order, bracket_children)
    assert result.primary.order_id == 7
    assert [
        (item.label, item.result.status, item.result.error) for item in result.trigger_results
    ] == [
        ("TP", OrderStatus.REJECTED, "Unknown response structure"),
        ("SL", OrderStatus.REJECTED, "Missing status in bulk order response"),
    ]


class TestHyperliquidClientSubmitLimitOrder:
    """Test cases for the submit_limit_order method."""

    def test_submit_limit_order_buy_success(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful limit buy order submission with resting status."""
        # Mock the order method
        client.connection.exchange.order.return_value = limit_success_response_resting

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=987654321,
            status=OrderStatus.OPEN,
            message="Limit order is resting on the book",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.order.assert_called_once_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            limit_px=3000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_resting_success(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful limit order submission with resting status."""
        # Mock the order method
        client.connection.exchange.order.return_value = limit_success_response_resting

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=987654321,
            status=OrderStatus.OPEN,
            message="Limit order is resting on the book",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.order.assert_called_once_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            limit_px=3000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_error_response(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        order_error_response: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test limit order submission with error status."""
        # Mock the order method to return error status
        client.connection.exchange.order.return_value = order_error_response

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Limit order failed",
            error="Insufficient balance",
        )
        assert result == expected_result

    def test_submit_limit_order_sell_success(
        self,
        client: HyperliquidClient,
        sample_limit_sell_order: LimitOrder,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful limit sell order submission with resting status."""
        # Mock the order method
        client.connection.exchange.order.return_value = limit_success_response_resting

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_sell_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=987654321,
            status=OrderStatus.OPEN,
            message="Limit order is resting on the book",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.order.assert_called_once_with(
            name="BTC",
            is_buy=False,
            sz=0.05,
            limit_px=50000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_buy_filled_success(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        limit_success_response_filled: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful limit buy order submission with filled status."""
        # Mock the order method
        client.connection.exchange.order.return_value = limit_success_response_filled

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=987654322,
            status=OrderStatus.FILLED,
            message="Limit order filled 0.05 at 51000.0",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.order.assert_called_once_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            limit_px=3000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_sell_filled_success(
        self,
        client: HyperliquidClient,
        sample_limit_sell_order: LimitOrder,
        limit_success_response_filled: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful limit sell order submission with filled status."""
        # Mock the order method
        client.connection.exchange.order.return_value = limit_success_response_filled

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_sell_order)

        # Verify result
        expected_result = OrderResult(
            success=True,
            order_id=987654322,
            status=OrderStatus.FILLED,
            message="Limit order filled 0.05 at 51000.0",
        )
        assert result == expected_result

        # Verify the correct method was called with correct parameters
        client.connection.exchange.order.assert_called_once_with(
            name="BTC",
            is_buy=False,
            sz=0.05,
            limit_px=50000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_different_tif_values(
        self,
        client: HyperliquidClient,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test limit order submission with different TIF values."""
        # Test GTC
        order_gtc = LimitOrder(
            coin="ETH",
            side=OrderSide.BUY,
            quantity=Decimal("0.1"),
            price=Decimal("3000.0"),
            time_in_force=OrderTif.GTC,
        )

        client.connection.exchange.order.return_value = limit_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(order_gtc)
        assert result.success is True
        client.connection.exchange.order.assert_called_with(
            name="ETH",
            is_buy=True,
            sz=0.1,
            limit_px=3000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

        # Reset mock
        client.connection.exchange.order.reset_mock()

    def test_submit_limit_order_api_error(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        order_error_response: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test limit order submission when API returns error status."""
        # Mock the order method to return error
        client.connection.exchange.order.return_value = order_error_response

        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(sample_limit_buy_order)

        # Verify result
        expected_result = OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Limit order failed",
            error="Insufficient balance",
        )
        assert result == expected_result

    def test_submit_limit_order_side_parameter_mapping(
        self,
        client: HyperliquidClient,
        sample_limit_buy_order: LimitOrder,
        sample_limit_sell_order: LimitOrder,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test that order side is correctly mapped to is_buy parameter."""
        # Test BUY side
        buy_order = sample_limit_buy_order

        client.connection.exchange.order.return_value = limit_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        client.submit_limit_order(buy_order)

        # Verify BUY side maps to is_buy=True
        _args, kwargs = client.connection.exchange.order.call_args
        assert kwargs["is_buy"] is True

        # Reset mock
        client.connection.exchange.order.reset_mock()

        # Test SELL side
        sell_order = sample_limit_sell_order

        client.submit_limit_order(sell_order)

        # Verify SELL side maps to is_buy=False
        _args, kwargs = client.connection.exchange.order.call_args
        assert kwargs["is_buy"] is False

    def test_submit_limit_order_resolves_spot_symbol(
        self,
        client: HyperliquidClient,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test limit order submission resolves spot pair symbols to raw ids."""
        client.connection.info.spot_meta.return_value = {
            "universe": [{"tokens": [441, 360], "name": "@441", "index": 441, "isCanonical": True}],
            "tokens": [{}] * 442,
        }
        client.connection.info.spot_meta.return_value["tokens"][360] = {
            "name": "USDC",
            "szDecimals": 6,
            "weiDecimals": 6,
            "index": 360,
        }
        client.connection.info.spot_meta.return_value["tokens"][441] = {
            "name": "UBTC",
            "szDecimals": 5,
            "weiDecimals": 8,
            "index": 441,
        }
        client.connection.exchange.order.return_value = limit_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(
            LimitOrder(
                coin="UBTC/USDC",
                side=OrderSide.BUY,
                quantity=Decimal("0.01"),
                price=Decimal("95000.0"),
                reduce_only=False,
                time_in_force=OrderTif.GTC,
            )
        )

        assert result == OrderResult(
            success=True,
            order_id=987654321,
            status=OrderStatus.OPEN,
            message="Limit order is resting on the book",
        )
        client.connection.exchange.order.assert_called_once_with(
            name="@441",
            is_buy=True,
            sz=0.01,
            limit_px=95000.0,
            order_type={"limit": {"tif": "Gtc"}},
            reduce_only=False,
        )

    def test_submit_limit_order_with_stop_trigger_uses_trigger_payload(
        self,
        client: HyperliquidClient,
        limit_success_response_resting: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger limit stop order uses trigger order_type and ignores TIF."""
        order = LimitOrder(
            coin="ETH",
            side=OrderSide.SELL,
            quantity=Decimal("0.02"),
            price=Decimal("800"),
            reduce_only=True,
            time_in_force=OrderTif.ALO,
            trigger=OrderTrigger(
                trigger_type=TriggerType.STOP,
                trigger_price=Decimal("1000"),
            ),
        )

        client.connection.exchange.order.return_value = limit_success_response_resting
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(order)

        assert result == OrderResult(
            success=True,
            order_id=987654321,
            status=OrderStatus.OPEN,
            message="Limit order is resting on the book",
        )
        client.connection.exchange.order.assert_called_once_with(
            name="ETH",
            is_buy=False,
            sz=0.02,
            limit_px=800.0,
            order_type={
                "trigger": {
                    "triggerPx": 1000.0,
                    "isMarket": False,
                    "tpsl": "sl",
                }
            },
            reduce_only=True,
        )

    def test_submit_limit_order_with_take_trigger_filled_success(
        self,
        client: HyperliquidClient,
        limit_success_response_filled: dict[str, Any],
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger limit take order filled response."""
        order = LimitOrder(
            coin="ETH",
            side=OrderSide.BUY,
            quantity=Decimal("0.1"),
            price=Decimal("3000"),
            reduce_only=False,
            time_in_force=OrderTif.IOC,
            trigger=OrderTrigger(
                trigger_type=TriggerType.TAKE,
                trigger_price=Decimal("3500"),
            ),
        )

        client.connection.exchange.order.return_value = limit_success_response_filled
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(order)

        assert result == OrderResult(
            success=True,
            order_id=987654322,
            status=OrderStatus.FILLED,
            message="Limit order filled 0.05 at 51000.0",
        )
        _args, kwargs = client.connection.exchange.order.call_args
        assert kwargs["order_type"] == {
            "trigger": {
                "triggerPx": 3500.0,
                "isMarket": False,
                "tpsl": "tp",
            }
        }

    def test_submit_limit_order_trigger_without_statuses_returns_fallback(
        self,
        client: HyperliquidClient,
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger limit order malformed response fallback."""
        order = LimitOrder(
            coin="ETH",
            side=OrderSide.BUY,
            quantity=Decimal("0.1"),
            price=Decimal("3000"),
            reduce_only=False,
            time_in_force=OrderTif.GTC,
            trigger=OrderTrigger(
                trigger_type=TriggerType.STOP,
                trigger_price=Decimal("2500"),
            ),
        )

        client.connection.exchange.order.return_value = {"status": "ok", "response": {"data": {}}}
        client.connection.retry_operation.side_effect = mock_retry_operation  # type: ignore[attr-defined]

        result = client.submit_limit_order(order)

        assert result == OrderResult(
            success=False,
            order_id=None,
            status=OrderStatus.REJECTED,
            message="Limit order submission failed - no status returned",
            error="Unknown response structure",
        )
