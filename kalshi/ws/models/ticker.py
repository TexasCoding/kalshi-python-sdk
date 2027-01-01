"""Ticker channel message models."""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, AwareDatetime, BaseModel, Field

from kalshi.types import DollarDecimal, FixedPointCount


class TickerPayload(BaseModel):
    """Payload for ticker messages (public channel).

    Wire format per AsyncAPI spec: ``yes_bid_dollars`` / ``yes_ask_dollars`` are
    dollar-decimal strings; ``ts`` is an integer Unix timestamp (seconds);
    ``ts_ms`` is Unix milliseconds; ``time`` is RFC3339 with microsecond
    precision. ``_fp`` fields are fixed-point count strings.
    """

    market_ticker: str
    market_id: str
    yes_bid: DollarDecimal = Field(
        validation_alias=AliasChoices("yes_bid_dollars", "yes_bid"),
    )
    yes_ask: DollarDecimal = Field(
        validation_alias=AliasChoices("yes_ask_dollars", "yes_ask"),
    )
    no_bid: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("no_bid_dollars", "no_bid"),
    )
    no_ask: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("no_ask_dollars", "no_ask"),
    )
    volume: FixedPointCount = Field(
        validation_alias=AliasChoices("volume_fp", "volume"),
    )
    open_interest: FixedPointCount = Field(
        validation_alias=AliasChoices("open_interest_fp", "open_interest"),
    )
    dollar_volume: DollarDecimal
    dollar_open_interest: DollarDecimal
    yes_bid_size: FixedPointCount = Field(
        validation_alias=AliasChoices("yes_bid_size_fp", "yes_bid_size"),
    )
    yes_ask_size: FixedPointCount = Field(
        validation_alias=AliasChoices("yes_ask_size_fp", "yes_ask_size"),
    )
    last_trade_size: FixedPointCount = Field(
        validation_alias=AliasChoices("last_trade_size_fp", "last_trade_size"),
    )
    ts: int
    # v0.14+ backfill (#162). ts (integer seconds) stays for compat and is
    # still deprecated upstream. ts_ms is Unix milliseconds. Do NOT auto-convert.
    price: DollarDecimal = Field(
        validation_alias=AliasChoices("price_dollars", "price"),
    )
    ts_ms: int
    # RFC3339 with microsecond precision. Spec-required; kept optional
    # (None when absent) so older messages still parse. See EXCLUSIONS.
    time: AwareDatetime | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class TickerMessage(BaseModel):
    """Ticker update message. NO required seq."""

    type: Literal["ticker"] = "ticker"
    sid: int
    seq: int | None = None
    msg: TickerPayload
    model_config = {"extra": "allow", "populate_by_name": True}
