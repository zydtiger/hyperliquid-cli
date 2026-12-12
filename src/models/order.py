"""
Order-related models and enums for the Hyperliquid CLI.

This module provides enumerations for order time-in-force settings and other
order-related configurations used in the Hyperliquid trading system.
"""

from decimal import Decimal
from enum import Enum, StrEnum

from pydantic import BaseModel, Field, computed_field

# ============================================================================
# ORDER ENUMS
# ============================================================================


class OrderSide(StrEnum):
    """Enumeration of order sides."""

    BUY = "buy"
    SELL = "sell"


class OrderTif(Enum):
    """Order Time-in-Force values for Hyperliquid orders."""

    ALO = "ALO"  # At Limit Order - active until cancelled
    IOC = "IOC"  # Immediate or Cancel - execute immediately or cancel
    GTC = "GTC"  # Good Till Cancelled - active until filled or cancelled


class OrderStatus(StrEnum):
    """Order status enumeration."""

    OPEN = "open"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    PARTIALLY_FILLED = "partially_filled"
    TRIGGERED = "triggered"
    UNKNOWN = "unknown"


class OrderType(StrEnum):
    """Order type enumeration."""

    LIMIT = "limit"
    MARKET = "market"


class TriggerType(StrEnum):
    """Trigger order type enumeration."""

    STOP = "stop"
    TAKE = "take"


class OrderTrigger(BaseModel):
    """Trigger configuration for an order."""

    trigger_price: Decimal = Field(..., gt=0, description="Trigger price")
    trigger_type: TriggerType = Field(..., description="Trigger direction semantics")


# ============================================================================
# ORDER MODELS
# ============================================================================


class MarketOrder(BaseModel):
    """Market order model."""

    coin: str = Field(..., description="Trading pair symbol")
    side: OrderSide = Field(..., description="Order side (buy or sell)")
    quantity: Decimal = Field(..., gt=0, description="Order quantity")
    reduce_only: bool = Field(default=False, description="Whether the order is reduce-only")
    trigger: OrderTrigger | None = Field(default=None, description="Optional trigger configuration")


class LimitOrder(BaseModel):
    """Limit order model."""

    coin: str = Field(..., description="Trading pair symbol")
    side: OrderSide = Field(..., description="Order side (buy or sell)")
    quantity: Decimal = Field(..., gt=0, description="Order quantity")
    price: Decimal = Field(..., gt=0, description="Order price")
    reduce_only: bool = Field(default=False, description="Whether the order is reduce-only")
    time_in_force: OrderTif = Field(default=OrderTif.GTC, description="Order time-in-force policy")
    trigger: OrderTrigger | None = Field(default=None, description="Optional trigger configuration")


class OrderResult(BaseModel):
    """Result of an order submission."""

    success: bool = Field(..., description="Whether the order was successfully submitted")
    order_id: int | None = Field(default=None, description="Order ID if submission was successful")
    status: OrderStatus = Field(..., description="Order status")
    message: str = Field(..., description="Response message from exchange")
    error: str | None = Field(default=None, description="Error message if submission failed")


class TriggerOrderResultItem(BaseModel):
    label: str
    result: OrderResult


class BracketOrderResult(BaseModel):
    primary: OrderResult
    trigger_results: list[TriggerOrderResultItem]


class OrderChild(BaseModel):
    """Attached exit. A missing ID means the exchange did not identify it reliably."""

    order_id: int | None
    trigger: OrderTrigger | None


class OrderInfo(BaseModel):
    """Detailed information about an order."""

    order_id: int = Field(..., description="Order identifier")
    coin: str = Field(..., description="Trading pair symbol")
    side: OrderSide = Field(..., description="Order side (buy or sell)")
    order_type: OrderType = Field(..., description="Order type (limit/market)")
    quantity: Decimal = Field(..., description="Order quantity")
    price: Decimal | None = Field(None, description="Order price (None for market orders)")
    filled_quantity: Decimal = Field(..., description="Quantity already filled")
    remaining_quantity: Decimal = Field(..., description="Quantity remaining to be filled")
    average_fill_price: Decimal | None = Field(None, description="Average fill price")
    status: OrderStatus = Field(..., description="Current order status")
    timestamp: int = Field(..., description="Order creation timestamp")
    reduce_only: bool = Field(..., description="Whether the order is reduce-only")
    time_in_force: OrderTif | None = Field(None, description="Time-in-force policy")
    trigger: OrderTrigger | None = Field(
        None, description="Trigger configuration for conditional orders"
    )
    children: list[OrderChild] = Field(default_factory=list)
    parent_order_id: int | None = None
    is_position_tpsl: bool | None = None
    cloid: str | None = None
    exchange_status: str | None = None
    status_timestamp: int | None = None


class OrderFill(BaseModel):
    """One exchange execution within a history row."""

    time: int
    tid: int | None = None
    hash: str | None = None
    crossed: bool | None = None
    price: Decimal
    size: Decimal
    fee: Decimal
    fee_token: str
    fee_usdc: Decimal
    gross_closed_pnl: Decimal

    @computed_field  # type: ignore[prop-decorator]
    @property
    def liquidity(self) -> str:
        if self.crossed is None:
            return "unknown"
        return "taker" if self.crossed else "maker"


class OrderHistoryEntry(BaseModel):
    """Aggregated filled-order history entry."""

    time: int = Field(..., description="Fill completion timestamp in milliseconds")
    coin: str = Field(..., description="Trading pair symbol")
    direction: str = Field(..., description="Exchange-reported fill direction")
    price: Decimal = Field(..., description="Average fill price")
    size: Decimal = Field(..., description="Filled size")
    notional: Decimal = Field(..., description="Total filled notional")
    fee: Decimal = Field(..., description="Total fee in fee token units")
    fee_usdc: Decimal = Field(..., description="Fee converted to USDC when possible")
    fee_token: str = Field(..., description="Fee token symbol")
    gross_closed_pnl: Decimal = Field(..., description="Closed PnL before fees")
    closed_pnl: Decimal = Field(..., description="Closed PnL after fees")
    order_id: int = Field(..., description="Order identifier")
    status: OrderStatus = Field(..., description="Historical order status")
    fills: list[OrderFill] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def fill_count(self) -> int:
        return len(self.fills)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def liquidity(self) -> str:
        roles = {fill.liquidity for fill in self.fills}
        if {"maker", "taker"} <= roles:
            return "mixed"
        if len(roles) == 1:
            return next(iter(roles))
        return "unknown"


class CancelOrderRequest(BaseModel):
    """Request model for cancel order endpoint."""

    order_id: int | str = Field(
        ..., description="Order ID (int) to cancel, or 'all' to cancel all open orders"
    )


class ModifyOrderRequest(BaseModel):
    """Request model for modify order endpoint."""

    order_id: int = Field(..., description="Order ID to modify")
    price: Decimal | None = Field(None, description="New price (None to keep current price)")
    quantity: Decimal | None = Field(
        None, description="New quantity (None to keep current quantity)"
    )
