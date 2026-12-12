"""Order Groups models — rolling 15-second contracts-limit groups for linked orders."""

from __future__ import annotations

from pydantic import AliasChoices, AwareDatetime, BaseModel, Field

from kalshi.types import FixedPointCount, NullableList, StrictInt


class OrderGroup(BaseModel):
    """A single order group (list response entry)."""

    id: str
    contracts_limit: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("contracts_limit_fp", "contracts_limit"),
    )
    is_auto_cancel_enabled: bool

    # v3.18.0 backfill (#161). Mirrors exchange_index on Market/Order/Event.
    exchange_index: int | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class GetOrderGroupResponse(BaseModel):
    """Single-group response — omits id (path param), adds member order IDs."""

    is_auto_cancel_enabled: bool
    orders: NullableList[str]
    contracts_limit: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("contracts_limit_fp", "contracts_limit"),
    )

    # v3.18.0 backfill (#161).
    exchange_index: int | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class CreateOrderGroupResponse(BaseModel):
    """Create response — wraps the new group's id."""

    order_group_id: str

    # v3.18.0 backfill (#161). Server echoes the routing context (subaccount +
    # exchange shard) on the create response.
    subaccount: int
    exchange_index: int | None = None

    model_config = {"extra": "allow"}


class CreateOrderGroupRequest(BaseModel):
    """Create body. SDK sends integer form; spec's `contracts_limit_fp` string variant unused."""

    contracts_limit: StrictInt = Field(..., ge=1)
    subaccount: StrictInt | None = Field(default=None, ge=0)
    exchange_index: StrictInt | None = None

    model_config = {"extra": "forbid"}


class UpdateOrderGroupLimitRequest(BaseModel):
    """Update-limit body. No `subaccount` — spec omits SubaccountQuery on /limit."""

    contracts_limit: StrictInt = Field(..., ge=1)

    model_config = {"extra": "forbid"}


class OrderGroupMultiplier(BaseModel):
    """How much one market's fills count toward order group limits."""

    market_ticker: str
    subaccount_number: int
    multiplier: int
    exchange_index: int
    last_updated_ts: AwareDatetime

    model_config = {"extra": "allow"}


class GetOrderGroupMultipliersResponse(BaseModel):
    """List envelope for GET /portfolio/order_group_multipliers."""

    order_group_multipliers: NullableList[OrderGroupMultiplier]

    model_config = {"extra": "allow"}


class UpdateOrderGroupMultiplierRequest(BaseModel):
    """Update-multiplier body. ``subaccount`` is a query param, not a body field."""

    market_ticker: str
    multiplier: StrictInt = Field(..., ge=0, le=10000)

    model_config = {"extra": "forbid"}
