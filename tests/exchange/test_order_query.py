"""
Test cases for HyperliquidClient order query functionality.

This module provides comprehensive tests for order status queries
and open orders retrieval operations.
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from unittest.mock import Mock

import pytest

from exchange.hyperliquid_client import HyperliquidClient
from models.api import ExchangeError
from models.order import (
    OrderHistoryEntry,
    OrderInfo,
    OrderSide,
    OrderStatus,
    OrderTif,
    OrderTrigger,
    OrderType,
    TriggerType,
)


class TestHyperliquidClientOrderStatus:
    """Test cases for the get_order_status method."""

    def test_get_order_status_success_limit_order(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful order status retrieval for a limit order."""
        # Mock API response matching actual structure
        api_response = {
            "order": {
                "order": {
                    "coin": "ETH",
                    "side": "B",
                    "limitPx": "3700.0",
                    "sz": "0.002",  # remaining quantity
                    "oid": 220717680685,
                    "timestamp": 1762141573004,
                    "reduceOnly": False,
                    "orderType": "Limit",
                    "origSz": "0.003",  # original quantity
                    "tif": "Gtc",
                },
                "status": "open",
                "statusTimestamp": 1762141573004,
            }
        }

        expected_order = OrderInfo(
            order_id=220717680685,
            coin="ETH",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("0.003"),
            price=Decimal("3700.0"),
            filled_quantity=Decimal("0.001"),  # origSz - sz
            remaining_quantity=Decimal("0.002"),
            average_fill_price=None,
            status=OrderStatus.OPEN,
            exchange_status="open",
            status_timestamp=1762141573004,
            timestamp=1762141573004,
            reduce_only=False,
            time_in_force=OrderTif.GTC,
        )

        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = api_response

        result = client.get_order_status(220717680685)

        assert result == expected_order
        mock_connection.info.query_order_by_oid.assert_called_once_with(
            "0x1234567890123456789012345678901234567890", 220717680685
        )

    def test_get_order_status_success_market_order(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test successful order status retrieval for a market order."""
        api_response = {
            "order": {
                "order": {
                    "coin": "BTC",
                    "side": "S",
                    "sz": "0.0",  # fully filled
                    "oid": 220717680686,
                    "timestamp": 1762141573005,
                    "reduceOnly": False,
                    "orderType": "Market",
                    "origSz": "0.1",
                    "averageFillPx": "42500.5",
                },
                "status": "filled",
                "statusTimestamp": 1762141573006,
            }
        }

        expected_order = OrderInfo(
            order_id=220717680686,
            coin="BTC",
            side=OrderSide.SELL,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.1"),
            price=None,  # Market orders have no limit price
            filled_quantity=Decimal("0.1"),
            remaining_quantity=Decimal("0.0"),
            average_fill_price=Decimal("42500.5"),
            status=OrderStatus.FILLED,
            exchange_status="filled",
            status_timestamp=1762141573006,
            timestamp=1762141573005,
            reduce_only=False,
            time_in_force=None,  # Market orders typically don't have TIF
        )

        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = api_response

        result = client.get_order_status(220717680686)

        assert result == expected_order

    def test_get_order_status_market_order_ignores_exchange_limit_price(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test market orders normalize exchange limit caps to a null price."""
        api_response = {
            "order": {
                "order": {
                    "coin": "ETH",
                    "side": "B",
                    "limitPx": "43000.0",
                    "sz": "0.0",
                    "oid": 220717680689,
                    "timestamp": 1762141573010,
                    "reduceOnly": False,
                    "orderType": "Market",
                    "origSz": "0.2",
                    "averageFillPx": "42500.5",
                    "tif": "Ioc",
                },
                "status": "filled",
                "statusTimestamp": 1762141573011,
            }
        }

        expected_order = OrderInfo(
            order_id=220717680689,
            coin="ETH",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal("0.2"),
            price=None,
            filled_quantity=Decimal("0.2"),
            remaining_quantity=Decimal("0.0"),
            average_fill_price=Decimal("42500.5"),
            status=OrderStatus.FILLED,
            exchange_status="filled",
            status_timestamp=1762141573011,
            timestamp=1762141573010,
            reduce_only=False,
            time_in_force=OrderTif.IOC,
        )

        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = api_response

        result = client.get_order_status(220717680689)

        assert result == expected_order

    def test_get_order_status_partially_filled(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test order status retrieval for a partially filled order."""
        api_response = {
            "order": {
                "order": {
                    "coin": "SOL",
                    "side": "B",
                    "limitPx": "150.0",
                    "sz": "0.5",  # remaining quantity
                    "oid": 220717680687,
                    "timestamp": 1762141573007,
                    "reduceOnly": False,
                    "orderType": "Limit",
                    "origSz": "1.0",  # original quantity
                    "tif": "Ioc",
                    "averageFillPx": "149.8",
                },
                "status": "partially_filled",
                "statusTimestamp": 1762141573008,
            }
        }

        expected_order = OrderInfo(
            order_id=220717680687,
            coin="SOL",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=Decimal("1.0"),
            price=Decimal("150.0"),
            filled_quantity=Decimal("0.5"),
            remaining_quantity=Decimal("0.5"),
            average_fill_price=Decimal("149.8"),
            status=OrderStatus.PARTIALLY_FILLED,
            exchange_status="partially_filled",
            status_timestamp=1762141573008,
            timestamp=1762141573007,
            reduce_only=False,
            time_in_force=OrderTif.IOC,
        )

        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = api_response

        result = client.get_order_status(220717680687)

        assert result == expected_order

    def test_get_order_status_success_trigger_order(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test trigger order status includes trigger type and price."""
        api_response = {
            "order": {
                "order": {
                    "coin": "DOGE",
                    "side": "S",
                    "limitPx": "0.099141",
                    "sz": "30000.0",
                    "oid": 367120653089,
                    "timestamp": 1762141573007,
                    "triggerCondition": "triggeredAbove",
                    "isTrigger": True,
                    "triggerPx": "0.1",
                    "reduceOnly": False,
                    "orderType": "Limit",
                    "origSz": "30000.0",
                },
                "status": "open",
                "statusTimestamp": 1762141573008,
            }
        }

        expected_order = OrderInfo(
            order_id=367120653089,
            coin="DOGE",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=Decimal("30000.0"),
            price=Decimal("0.099141"),
            filled_quantity=Decimal("0.0"),
            remaining_quantity=Decimal("30000.0"),
            average_fill_price=None,
            status=OrderStatus.OPEN,
            exchange_status="open",
            status_timestamp=1762141573008,
            timestamp=1762141573007,
            reduce_only=False,
            time_in_force=None,
            trigger=OrderTrigger(
                trigger_type=TriggerType.TAKE,
                trigger_price=Decimal("0.1"),
            ),
        )

        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = api_response

        result = client.get_order_status(367120653089)

        assert result == expected_order

    def test_get_order_status_not_found(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test order status retrieval when order is not found."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = None

        with pytest.raises(ExchangeError) as exc_info:
            client.get_order_status(999999999)

        assert "Order 999999999 not found" in str(exc_info.value)

    def test_get_order_status_api_error(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test order status retrieval when API returns an error."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.side_effect = Exception("API Error")

        with pytest.raises(ExchangeError) as exc_info:
            client.get_order_status(123456)

        assert "Failed to get order status: API Error" in str(exc_info.value)

    def test_get_order_status_resolves_spot_symbol(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test spot order status returns the human-readable pair symbol."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.query_order_by_oid.return_value = {
            "order": {
                "order": {
                    "coin": "@142",
                    "side": "B",
                    "limitPx": "87000.0",
                    "sz": "0.001",
                    "oid": 220717680699,
                    "timestamp": 1762141573999,
                    "reduceOnly": False,
                    "orderType": "Limit",
                    "origSz": "0.001",
                    "tif": "Gtc",
                },
                "status": "open",
                "statusTimestamp": 1762141574000,
            }
        }
        mock_connection.info.spot_meta.return_value = {
            "universe": [{"tokens": [0, 1], "name": "@142", "index": 142, "isCanonical": True}],
            "tokens": [
                {"name": "BTC", "szDecimals": 5, "weiDecimals": 8, "index": 0},
                {"name": "USDC", "szDecimals": 6, "weiDecimals": 6, "index": 1},
            ],
        }

        result = client.get_order_status(220717680699)

        assert result.coin == "BTC/USDC"
        mock_connection.info.spot_meta.assert_called_once_with()


class TestHyperliquidClientGetOpenOrders:
    """Test cases for the get_open_orders method using single frontend_open_orders call."""

    def test_get_open_orders_success(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_open_orders_response: list[dict[str, Any]],
        expected_open_orders: list[OrderInfo],
    ) -> None:
        """Test successful open orders retrieval with a single frontend_open_orders call."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.frontend_open_orders.return_value = sample_open_orders_response

        result = client.get_open_orders()

        assert len(result) == 3
        assert result == expected_open_orders
        mock_connection.info.frontend_open_orders.assert_called_once_with(
            "0x1234567890123456789012345678901234567890"
        )
        mock_connection.info.query_order_by_oid.assert_not_called()

    def test_get_open_orders_empty(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_open_orders_empty_response: list[dict[str, Any]],
    ) -> None:
        """Test open orders retrieval when no orders are open."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.frontend_open_orders.return_value = sample_open_orders_empty_response

        result = client.get_open_orders()

        assert result == []
        mock_connection.info.frontend_open_orders.assert_called_once_with(
            "0x1234567890123456789012345678901234567890"
        )
        mock_connection.info.query_order_by_oid.assert_not_called()

    def test_get_open_orders_api_error(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test open orders retrieval when API returns an error."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.frontend_open_orders.side_effect = Exception("API Error")

        with pytest.raises(ExchangeError) as exc_info:
            client.get_open_orders()

        assert "Failed to get open orders: API Error" in str(exc_info.value)

    def test_get_open_orders_trigger_and_spot_order(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test frontend_open_orders parses trigger orders and resolves spot symbols."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.frontend_open_orders.return_value = [
            {
                "coin": "@142",
                "side": "A",
                "limitPx": "90000.0",
                "sz": "0.01",
                "oid": 222605232999,
                "timestamp": 1762271506635,
                "origSz": "0.01",
                "reduceOnly": True,
                "orderType": "Take Profit Limit",
                "tif": "Gtc",
                "isTrigger": True,
                "triggerPx": "89500.0",
                "triggerCondition": "Price above 89500",
            }
        ]
        mock_connection.info.spot_meta.return_value = {
            "universe": [{"tokens": [0, 1], "name": "@142", "index": 142}],
            "tokens": [
                {"name": "BTC", "szDecimals": 5},
                {"name": "USDC", "szDecimals": 6},
            ],
        }

        result = client.get_open_orders()

        assert len(result) == 1
        assert result[0].coin == "BTC/USDC"
        assert result[0].side == OrderSide.SELL
        assert result[0].order_type == OrderType.LIMIT
        assert result[0].reduce_only is True
        assert result[0].trigger == OrderTrigger(
            trigger_type=TriggerType.TAKE,
            trigger_price=Decimal("89500.0"),
        )
        mock_connection.info.query_order_by_oid.assert_not_called()


class TestHyperliquidClientGetOrderHistory:
    """Test cases for the get_order_history method."""

    @pytest.mark.parametrize("since_ms", [None, 120])
    def test_individual_fills(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        since_ms: int | None,
    ) -> None:
        mock_connection.retry_operation.side_effect = mock_retry_operation
        info = mock_connection.info
        info.historical_orders.return_value = [
            {
                "status": "filled",
                "statusTimestamp": 200,
                "order": {"coin": "ETH", "side": "B", "oid": 1, "timestamp": 100},
            }
        ]
        fill = {
            "oid": 1,
            "coin": "ETH",
            "dir": "Open Long",
            "px": "10",
            "sz": "2",
            "fee": "0.1",
            "feeToken": "USDC",
            "time": 120,
            "hash": "0xabc",
        }
        info.user_fills_by_time.return_value = [
            {**fill, "tid": 2, "crossed": False},
            {**fill, "tid": 3, "crossed": True},
            {**fill, "tid": 1, "time": 110, "crossed": False},
        ]
        (row,) = client.get_order_history(limit=1, since_ms=since_ms)
        assert info.user_fills_by_time.call_args.args[1] == (since_ms or 100)
        assert row.liquidity == "mixed"
        assert row.fill_count == (3 if since_ms is None else 2)
        assert row.size == row.fill_count * 2
        payload = row.model_dump(mode="json")
        assert payload["liquidity"] == "mixed"
        assert payload["fill_count"] == len(payload["fills"])
        assert [f.tid for f in row.fills] == ([1, 2, 3] if since_ms is None else [2, 3])
        maker, taker = row.fills[-2:]
        assert maker.time == taker.time == 120
        assert maker.hash == taker.hash == "0xabc"
        assert (maker.crossed, maker.liquidity) == (False, "maker")
        assert (taker.crossed, taker.liquidity) == (True, "taker")
        assert maker.price == 10 and maker.size == 2
        assert maker.fee == maker.fee_usdc == Decimal("0.1")
        assert maker.fee_token == fill["feeToken"]

    def test_pagination_keeps_all_boundary_fills_once(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr("exchange.order_query_ops.FILL_PAGE_SIZE", 3)
        mock_connection.retry_operation.side_effect = mock_retry_operation
        query = mock_connection.info.user_fills_by_time
        fill = {"oid": 1, "coin": "ETH", "sz": "1", "px": "10"}
        first, second, third, fourth = [
            {**fill, "time": time, "tid": tid} for tid, time in enumerate([1, 2, 3, 3])
        ]
        query.side_effect = [[third, second, first], [fourth, third]]
        (row,) = client.get_order_history(1, since_ms=1)
        assert query.call_args.args[1] == 3
        assert sorted(f.tid for f in row.fills if f.tid is not None) == [0, 1, 2, 3]
        assert row.notional == 40

    def test_pagination_stops_if_one_timestamp_fills_a_page(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr("exchange.order_query_ops.FILL_PAGE_SIZE", 2)
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.user_fills_by_time.return_value = [{"time": 1}, {"time": 1}]
        with pytest.raises(ExchangeError, match="paginate safely"):
            client.get_order_history(1, since_ms=1)

    @pytest.mark.parametrize(
        ("crossed", "role"), [(False, "maker"), (True, "taker"), (None, "unknown")]
    )
    def test_liquidity(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        crossed: bool | None,
        role: str,
    ) -> None:
        mock_connection.retry_operation.side_effect = mock_retry_operation
        fill: dict[str, Any] = {"oid": 1, "time": 100, "coin": "ETH", "sz": "1", "px": "2"}
        if crossed is not None:
            fill["crossed"] = crossed
        mock_connection.info.user_fills_by_time.return_value = [fill]
        (row,) = client.get_order_history(limit=1, since_ms=100)
        assert row.liquidity == row.fills[0].liquidity == role
        assert row.fills[0].tid is None and row.fills[0].hash is None

    def test_get_order_history_success(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_historical_orders_response: list[dict[str, Any]],
        sample_user_fills_response: list[dict[str, Any]],
        expected_order_history: list[OrderHistoryEntry],
    ) -> None:
        """Test successful filled-order history aggregation."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = sample_historical_orders_response
        mock_connection.info.user_fills_by_time.return_value = sample_user_fills_response

        result = client.get_order_history(10)

        assert result == expected_order_history
        mock_connection.info.historical_orders.assert_called_once_with(
            "0x1234567890123456789012345678901234567890"
        )
        mock_connection.info.user_fills_by_time.assert_called_once()
        call_args = mock_connection.info.user_fills_by_time.call_args[0]
        assert call_args[0] == "0x1234567890123456789012345678901234567890"
        assert call_args[1] == 1762271504000

    def test_get_order_history_applies_limit(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_historical_orders_response: list[dict[str, Any]],
        sample_user_fills_response: list[dict[str, Any]],
        expected_order_history: list[OrderHistoryEntry],
    ) -> None:
        """Test history retrieval applies the requested limit."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = sample_historical_orders_response
        mock_connection.info.user_fills_by_time.return_value = sample_user_fills_response

        result = client.get_order_history(1)

        assert result == [expected_order_history[0]]
        mock_connection.info.user_fills_by_time.assert_called_once_with(
            "0x1234567890123456789012345678901234567890",
            1762271506400,
        )

    def test_get_order_history_expands_until_limit_is_reached(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_historical_orders_response: list[dict[str, Any]],
        sample_user_fills_response: list[dict[str, Any]],
        expected_order_history: list[OrderHistoryEntry],
    ) -> None:
        """Test history retrieval widens the fill query until enough rows are found."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = sample_historical_orders_response

        def fills_for_start_time(_address: str, start_time: int) -> list[dict[str, Any]]:
            if start_time == 1762271505800:
                return sample_user_fills_response[:2]
            if start_time == 1762271504000:
                return sample_user_fills_response
            raise AssertionError(f"Unexpected start_time: {start_time}")

        mock_connection.info.user_fills_by_time.side_effect = fills_for_start_time

        result = client.get_order_history(2)

        assert result == expected_order_history
        assert mock_connection.info.user_fills_by_time.call_args_list[0].args == (
            "0x1234567890123456789012345678901234567890",
            1762271505800,
        )
        assert mock_connection.info.user_fills_by_time.call_args_list[1].args == (
            "0x1234567890123456789012345678901234567890",
            1762271504000,
        )

    def test_get_order_history_empty(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test history retrieval when no filled entries are available."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = []
        mock_connection.info.user_fills_by_time.return_value = []

        result = client.get_order_history(10)

        assert result == []

    def test_get_order_history_historical_orders_error(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test history retrieval when historical_orders fails."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.side_effect = Exception("API Error")

        with pytest.raises(ExchangeError) as exc_info:
            client.get_order_history(10)

        assert "Failed to get order history: API Error" in str(exc_info.value)

    def test_get_order_history_user_fills_error(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_historical_orders_response: list[dict[str, Any]],
    ) -> None:
        """Test history retrieval when user_fills_by_time fails."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = sample_historical_orders_response
        mock_connection.info.user_fills_by_time.side_effect = Exception("Fill API Error")

        with pytest.raises(ExchangeError) as exc_info:
            client.get_order_history(10)

        assert "Failed to get order history: Fill API Error" in str(exc_info.value)

    def test_get_order_history_resolves_spot_symbol_and_fee_conversion(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
    ) -> None:
        """Test spot fills resolve to pair symbols before fee conversion."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.historical_orders.return_value = [
            {
                "status": "filled",
                "statusTimestamp": 1762271507000,
                "order": {"coin": "@142", "side": "B", "oid": 333142, "timestamp": 1762271506800},
            }
        ]
        mock_connection.info.user_fills_by_time.return_value = [
            {
                "oid": 333142,
                "coin": "@142",
                "dir": "Open Long",
                "px": "50000.0",
                "sz": "0.010000",
                "fee": "0.000010",
                "feeToken": "BTC",
                "closedPnl": "0.000000",
                "time": 1762271506900,
            }
        ]
        mock_connection.info.spot_meta.return_value = {
            "universe": [{"tokens": [0, 1], "name": "@142", "index": 142, "isCanonical": True}],
            "tokens": [
                {"name": "BTC", "szDecimals": 5, "weiDecimals": 8, "index": 0},
                {"name": "USDC", "szDecimals": 6, "weiDecimals": 6, "index": 1},
            ],
        }

        result = client.get_order_history(10)

        assert len(result) == 1
        assert result[0].coin == "BTC/USDC"
        assert result[0].fee_usdc == Decimal("0.500000")
        assert result[0].fills[0].fee_usdc == result[0].fee_usdc

    def test_get_order_history_with_since_ms_uses_user_fills_by_time(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_user_fills_response: list[dict[str, Any]],
    ) -> None:
        """Passing since_ms queries user_fills_by_time directly without historical_orders."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.user_fills_by_time.return_value = sample_user_fills_response

        result = client.get_order_history(limit=10, since_ms=1762271505500)

        mock_connection.info.historical_orders.assert_not_called()
        mock_connection.info.user_fills_by_time.assert_called_once_with(
            "0x1234567890123456789012345678901234567890",
            1762271505500,
        )
        assert [row.order_id for row in result] == [333001, 333002]
        assert result[0].coin == "ETH"
        assert result[0].size == Decimal("0.005")
        assert result[0].time == 1762271506600
        assert result[1].coin == "BTC"
        assert result[1].fee_usdc == Decimal("0.500000")

    def test_get_order_history_with_since_ms_applies_limit(
        self,
        client: HyperliquidClient,
        mock_connection: Mock,
        mock_retry_operation: Callable,
        sample_user_fills_response: list[dict[str, Any]],
    ) -> None:
        """Passing since_ms respects the requested limit after newest-first sorting."""
        mock_connection.retry_operation.side_effect = mock_retry_operation
        mock_connection.info.user_fills_by_time.return_value = sample_user_fills_response

        result = client.get_order_history(limit=1, since_ms=1762271504000)

        assert len(result) == 1
        assert result[0].order_id == 333001


def test_bracket_links_use_explicit_ids(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    bracket_orders: list[dict[str, Any]],
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    info = mock_connection.info
    info.frontend_open_orders.return_value = bracket_orders
    rows = client.get_open_orders()
    assert [row.order_id for row in rows] == [12, 20, 30, 11, 10, 21]
    by_id = {row.order_id: row for row in rows}
    assert {oid: row.parent_order_id for oid, row in by_id.items()} == {
        10: None,
        11: 10,
        12: 10,
        20: None,
        21: 20,
        30: None,
    }
    assert [child.order_id for child in by_id[10].children] == [11, 12]
    assert [child.trigger for child in by_id[10].children] == [by_id[11].trigger, by_id[12].trigger]
    assert by_id[30].is_position_tpsl is True
    assert by_id[11].is_position_tpsl is False
    assert by_id[10].cloid == "0x" + "a" * 32
    info.frontend_open_orders.assert_called_once()
    info.query_order_by_oid.assert_not_called()


@pytest.mark.parametrize("oid", [10, 11])
def test_status_resolves_bracket_from_frontend(
    oid: int,
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    bracket_orders: list[dict[str, Any]],
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    info = mock_connection.info
    row = next(row for row in bracket_orders if row["oid"] == oid)
    children = [{**child, "oid": oid} for child in row.get("children", [])]
    info.query_order_by_oid.return_value = {
        "order": {
            "order": {**row, "children": children},
            "status": "open",
            "statusTimestamp": 2,
        }
    }
    info.frontend_open_orders.return_value = bracket_orders
    result = client.get_order_status(oid)
    assert result.status_timestamp == 2
    if oid == 10:
        assert [child.order_id for child in result.children] == [11, 12]
    else:
        assert result.parent_order_id == 10
    info.frontend_open_orders.assert_called_once()


def test_status_no_self_link_when_frontend_unavailable(
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
    bracket_orders: list[dict[str, Any]],
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    info = mock_connection.info
    row = next(row for row in bracket_orders if row["oid"] == 20)
    child = {**row["children"][0], "oid": 20}
    info.query_order_by_oid.return_value = {
        "order": {
            "order": {**row, "children": [child]},
            "status": "open",
        }
    }
    info.frontend_open_orders.side_effect = RuntimeError("offline")
    result = client.get_order_status(20)
    assert result.children[0].order_id is None
    assert result.children[0].trigger == OrderTrigger(
        trigger_type=TriggerType.TAKE, trigger_price=Decimal("120")
    )


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        ("siblingFilledCanceled", "cancelled"),
        ("scheduledCancel", "cancelled"),
        ("reduceOnlyRejected", "rejected"),
        ("triggered", "triggered"),
        ("unexpected", "unknown"),
    ],
)
def test_status_preserves_exchange_reason(
    raw: str,
    normalized: str,
    client: HyperliquidClient,
    mock_connection: Mock,
    mock_retry_operation: Callable,
) -> None:
    mock_connection.retry_operation.side_effect = mock_retry_operation
    info = mock_connection.info
    info.query_order_by_oid.return_value = {
        "order": {
            "order": {"oid": 10, "coin": "ETH", "side": "A", "sz": "1"},
            "status": raw,
            "statusTimestamp": 123,
        }
    }
    result = client.get_order_status(10)
    assert result.status.value == normalized
    assert result.exchange_status == raw
    assert result.status_timestamp == 123
    info.frontend_open_orders.assert_not_called()
