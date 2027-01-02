"""Perps FCM (futures commission merchant) models."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from kalshi.perps.models.orders import InstrumentTypeLiteral
from kalshi.types import DollarDecimal, FixedPointCount, OrderPrice

FCMAssetClassLiteral = Literal[
    "Crypto",
    "Equities",
    "Metals",
    "FX",
    "Energy",
    "Indices",
    "Rates",
    "Compute",
    "GPU",
]
"""Asset-class scope for an FCM initial-margin cap."""


class CreateMarginFCMSubtraderRequest(BaseModel):
    """Body for POST /margin/fcm/subtraders.

    ``subtrader_suffix`` is the client-chosen suffix; the server composes the
    full id as ``{user_id}_{subtrader_suffix}``. Spec pattern: 1-16 lowercase
    alphanumeric characters.

    ``require_category_cap`` is required. When true, ordinary orders need an
    explicit asset-class initial-margin cap; subtrader-wide and market caps
    do not satisfy this. Dedicated liquidation remains allowed. Set at create
    time and cannot be changed afterward.
    """

    subtrader_suffix: str = Field(min_length=1, max_length=16, pattern=r"^[a-z0-9]{1,16}$")
    require_category_cap: bool

    model_config = {"extra": "forbid"}


class CreateMarginFCMSubtraderResponse(BaseModel):
    """Response from POST /margin/fcm/subtraders."""

    subtrader_id: str

    model_config = {"extra": "allow"}


class FCMSubtraderRiskControls(BaseModel):
    """One initial-margin cap for an FCM subtrader.

    A missing ``market_ticker`` means the cap applies across all markets.
    ``current_im`` is the initial margin currently attributable to the cap's
    scope (spec-required).
    """

    subtrader_id: str
    im_cap: DollarDecimal
    current_im: DollarDecimal
    market_ticker: str | None = None
    asset_class: FCMAssetClassLiteral | None = None

    model_config = {"extra": "allow"}


class FCMSubtraderNotionalRiskLimit(BaseModel):
    """One admin-set notional value risk limit for an FCM subtrader.

    A missing ``market_ticker`` is the whole-subtrader (all-markets) limit.
    Dollar fields are fixed-point US dollar strings (``FixedPointDollars``).
    """

    subtrader_id: str
    notional_value_risk_limit: DollarDecimal
    current_notional: DollarDecimal
    market_ticker: str | None = None

    model_config = {"extra": "allow"}


class GetFCMSubtraderRiskControlsResponse(BaseModel):
    """Response from GET /margin/fcm/subtraders/risk_controls."""

    risk_controls: list[FCMSubtraderRiskControls]
    notional_limits: list[FCMSubtraderNotionalRiskLimit]

    model_config = {"extra": "allow"}


class UpdateFCMSubtraderRiskControlsRequest(BaseModel):
    """Body for PUT /margin/fcm/subtraders/risk_controls.

    ``im_cap`` is a non-negative fixed-point dollar amount (max 4 decimals).
    """

    subtrader_id: str
    im_cap: OrderPrice
    market_ticker: str | None = None
    asset_class: FCMAssetClassLiteral | None = None

    model_config = {"extra": "forbid"}


class UpdateFCMNotionalRiskLimitRequest(BaseModel):
    """Body for PUT /margin/fcm/notional_risk_limit.

    ``notional_value_risk_limit`` is a non-negative fixed-point dollar amount
    (max 4 decimals). The exchange enforces the smaller of this member-set
    value and the Kalshi-set account limit.
    """

    notional_value_risk_limit: OrderPrice

    model_config = {"extra": "forbid"}


class UpdateFCMIMCapRequest(BaseModel):
    """Body for PUT /margin/fcm/im_cap.

    ``im_cap`` is a non-negative fixed-point dollar amount (max 4 decimals).
    Zero is allowed and freezes new risk.
    """

    im_cap: OrderPrice

    model_config = {"extra": "forbid"}


class GetFCMIMCapResponse(BaseModel):
    """Response from GET /margin/fcm/im_cap.

    Wire names are ``im_cap`` and ``current_im`` (no ``_dollars`` suffix).
    Both are absent when unset or unavailable.
    """

    im_cap: DollarDecimal | None = None
    current_im: DollarDecimal | None = None

    model_config = {"extra": "allow"}


FCMPositionTransferSideLiteral = Literal["long", "short"]
"""Side of a position being moved. Spec inline enum on
``CreateMarginFCMPositionTransferRequest.side``.
"""


class CreateMarginFCMPositionTransferRequest(BaseModel):
    """Body for POST /margin/fcm/positions/transfers.

    Moves a perps position in one market from a source FCM subtrader into a
    subtrader under the FCM's error account. Supply ``ticker`` or
    ``market_id`` (ticker wins if both). ``count`` is a FixedPointCount
    string; markets with ``fractional_trading_enabled`` accept 0.01
    increments, otherwise whole contracts. ``price`` is a FixedPointDollars
    transfer price per contract (greater than zero). ``client_transfer_id``
    is a required UUID idempotency key per source subtrader.
    ``instrument_type`` is ``future`` (default) or ``swap``; omit so
    exclude_none drops the key.
    """

    source_subtrader_id: str
    target_subtrader_id: str
    side: FCMPositionTransferSideLiteral
    count: FixedPointCount = Field(gt=0)
    price: OrderPrice = Field(gt=0)
    client_transfer_id: UUID
    ticker: str | None = None
    market_id: str | None = None
    instrument_type: InstrumentTypeLiteral | None = None

    model_config = {"extra": "forbid"}


class CreateMarginFCMPositionTransferResponse(BaseModel):
    """Response from POST /margin/fcm/positions/transfers."""

    position_transfer_id: str

    model_config = {"extra": "allow"}
