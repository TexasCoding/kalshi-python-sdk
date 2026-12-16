"""Perps (margin) markets models — markets, orderbook, candlesticks (#390).

Response models for the read-only margin market-data endpoints. Mirrors the
alias style of :mod:`kalshi.models.markets` (short Python field names + accept
both ``_dollars``/``_fp``-suffixed and bare wire names). Margin price fields are
``FixedPointDollars`` → :data:`~kalshi.types.DollarDecimal`; counts are
``FixedPointCount`` → :data:`~kalshi.types.FixedPointCount`.

Note: REST timestamps in this slice (``end_period_ts``) are Unix epoch **seconds**
integers (spec ``type: integer, format: int64``) — kept as bare ``int``, not
``AwareDatetime``.

The orderbook side is ``bids``/``asks`` (margin), **not** the prediction API's
``yes``/``no``; each level is a 2-tuple ``[price_dollars, contract_count_fp]``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AliasChoices, AwareDatetime, BaseModel, Field

from kalshi.types import DollarDecimal, FixedPointCount, MultiplierDecimal, NullableList

MarginMarketStatusLiteral = Literal["inactive", "active", "closed", "finalized"]
"""Status filter for GET /margin/markets and ``MarginMarket.status``.

Spec schema ``MarginMarketStatus`` (``type: string``). Defined here as a
``Literal`` for the query-param signature; the ``StrEnum`` form lives in
:mod:`kalshi.perps.models.common` as :class:`~kalshi.perps.models.common.MarginMarketStatus`.

The spec renamed ``closed`` to ``finalized``. ``closed`` is kept for
compatibility.
"""


class TickerPrice(BaseModel):
    """Spec ``TickerPrice`` — a reference/mark price point.

    ``price`` is a ``FixedPointDollars`` USD decimal string; ``ts_ms`` is the
    source timestamp in epoch milliseconds (``int``). Used by the three
    ``MarginMarket`` mark-price fields below.
    """

    price: DollarDecimal
    ts_ms: int

    model_config = {"extra": "allow"}


class MarginMarketPreOpen(BaseModel):
    """Spec ``MarginMarketPreOpen`` — a pre-open session window.

    The session the market has entered, or the earliest scheduled one that
    has not yet ended. ``start_ts`` / ``end_ts`` are Unix epoch **seconds**.
    ``reference_width_bps`` / ``top_of_book_width_bps`` are price-band widths
    in basis points; 0 when the asset class or price grid has no such band.
    """

    start_ts: int
    end_ts: int
    reference_width_bps: int
    top_of_book_width_bps: int

    model_config = {"extra": "allow"}


class MarginMarketSchedule(BaseModel):
    """Spec ``MarginMarketSchedule`` — current market trading hours.

    Nested under :class:`MarginMarket.schedule`. The whole object is
    ``nullable: true`` (null for 24/7 markets, except while one is in a
    pre-open session, halted, or waiting for its first open and the
    pre-open data could be read). When present, ``is_open`` is always set
    and the next open/close timestamps are Unix epoch **seconds**
    (``int64``), null while the corresponding phase is active
    (``next_close_ts`` null while closed; ``next_open_ts`` null while open).
    ``is_pre_open`` is whether pre-open order rules apply now.
    ``next_pre_open_ts`` is the Unix-seconds start of the next pre-open
    session (null once started or when none is scheduled). ``pre_open`` is that
    session, or null.
    """

    is_open: bool
    # Spec marks both timestamps required AND nullable — keys always present,
    # values JSON null depending on open/closed phase. Modeled as required-key /
    # nullable-value (no default) so required-drift stays aligned.
    next_close_ts: int | None
    next_open_ts: int | None
    # Spec marks these required; the SDK keeps them optional so older
    # payloads still validate (added 2026-12-16, older payloads omit them).
    is_pre_open: bool | None = None
    next_pre_open_ts: int | None = None
    pre_open: MarginMarketPreOpen | None = None

    model_config = {"extra": "allow"}


class MarginMarket(BaseModel):
    """Spec ``MarginMarket`` — a margin market with trading stats.

    Price fields are ``FixedPointDollars`` strings (e.g. ``"0.5600"``); count
    fields are ``FixedPointCount`` strings. ``contract_size`` is a 6-decimal
    fixed-point dollar-style string (spec ``type: string``). ``_fp``-suffixed
    validation aliases on volume/count fields accept both the bare names the
    spec emits and the forward-compatible ``_fp`` form.
    """

    ticker: str
    title: str
    status: MarginMarketStatusLiteral
    # Spec marks it required; the SDK keeps it optional so older payloads
    # still validate (added 2026-12-06, older payloads omit it). Ticker of
    # the market's underlying (e.g. ``AAPL``, ``BRTI``). Empty when the
    # market has no underlying.
    underlying_ticker: str | None = None
    # Stable market UUID; remains unchanged if the ticker is renamed.
    market_id: str | None = None
    # Omitted for markets without an expiration.
    expiration_ts: AwareDatetime | None = None
    # Size of one contract in the market's underlying units (6 decimal places).
    # Prices are per contract, and track the underlying asset's price x
    # ``underlying_multiplier`` x ``contract_size``.
    contract_size: DollarDecimal
    # Spec marks it required; the SDK keeps it optional so older payloads
    # still validate (added 2026-12-10, older payloads omit it). Size of
    # the contract in the market's filed product specification, in the
    # same units as ``contract_size``, as a 6-decimal fixed-point number.
    reporting_contract_size: DollarDecimal | None = None
    # How many of the underlying asset make up one underlying unit
    # (6-decimal fixed-point string). e.g. ``1000.000000`` when the unit is
    # a thousand of the asset.
    underlying_multiplier: str
    tick_size: DollarDecimal
    fractional_trading_enabled: bool
    # Spec marks it required; the SDK keeps it optional so older payloads
    # and existing constructors still validate (minor release). Minimum
    # order quantity in contracts (FixedPointCount).
    minimum_quantity: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("minimum_quantity_fp", "minimum_quantity"),
    )
    # Spec requires the key; value is null for markets that trade 24/7
    # (``MarginMarketSchedule`` is ``nullable: true``). No default — missing
    # key hard-fails so required-drift stays aligned.
    schedule: MarginMarketSchedule | None
    # Required exchange shard for order-group membership (markets and order
    # groups must share the same exchange_index).
    exchange_index: int
    # Required market version (corporate-action counter). Pass to create() as
    # market_version so the server rejects with 409 if the market changed.
    market_version: int
    # Funding limits configured at market creation. Spec-required JSON
    # numbers (``type: number, format: double``); ``funding_limit_unit``
    # is the unit those numbers are expressed in.
    funding_deadband: MultiplierDecimal = Field(ge=0)
    funding_cap: MultiplierDecimal = Field(ge=0)
    funding_limit_unit: Literal["percentage", "dollar"]
    # How funding averages a second with no premium (no orderbook sample, no
    # index price, or a trading halt), configured at market creation.
    # ``dampen`` counts the second as premium 0; ``exclude`` omits it.
    funding_invalid_premium_handling: Literal["dampen", "exclude"]
    # Spec marks it required; the SDK keeps it optional so older payloads
    # and existing constructors still validate (minor release). Why the
    # market is halted (``"initial_setup"``,
    # ``"corporate_action"``, …). Empty means the market is not halted or
    # the reason has not been observed — do not read empty as proof the
    # market is live.
    halt_sources: list[str] | None = None

    leverage_estimate: MultiplierDecimal | None = None
    # Leverage (1 / margin_rate) keyed by notional position size in dollars
    # ("1000", "10000", ...). Null when margin config or price data is missing.
    leverage_estimates: dict[str, MultiplierDecimal] | None = None
    # Side-specific leverage maps (same notional keys as leverage_estimates).
    long_leverage_estimates: dict[str, MultiplierDecimal] | None = None
    short_leverage_estimates: dict[str, MultiplierDecimal] | None = None
    price: DollarDecimal | None = None
    # ``0.0000`` when there is no bid; check ``bid_size`` before using it.
    bid: DollarDecimal | None = None
    bid_size: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("bid_size_fp", "bid_size"),
    )
    # Placeholder when there is no ask (``922337203685477.5807`` or
    # ``0.0000``); check ``ask_size`` before using it.
    ask: DollarDecimal | None = None
    ask_size: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("ask_size_fp", "ask_size"),
    )
    volume: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("volume_fp", "volume"),
    )
    volume_notional_value: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("volume_notional_value_dollars", "volume_notional_value"),
    )
    volume_24h: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("volume_24h_fp", "volume_24h"),
    )
    taker_long_volume_24h: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("taker_long_volume_24h_fp", "taker_long_volume_24h"),
    )
    taker_short_volume_24h: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("taker_short_volume_24h_fp", "taker_short_volume_24h"),
    )
    volume_24h_notional_value: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "volume_24h_notional_value_dollars", "volume_24h_notional_value"
        ),
    )
    open_interest: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("open_interest_fp", "open_interest"),
    )
    open_interest_notional_value: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "open_interest_notional_value_dollars", "open_interest_notional_value"
        ),
    )
    # Mark-price objects (spec ``$ref: TickerPrice``) — nested {price, ts_ms},
    # NOT bare price strings; absent from the spec ``required`` list, so optional.
    # Running estimate refreshed every few seconds; applied 12:00 PM / 4:00 PM
    # ET marks can differ. See GET /margin/settlement_prices.
    settlement_mark_price: TickerPrice | None = None
    liquidation_mark_price: TickerPrice | None = None
    reference_price: TickerPrice | None = None
    # Omitted when the market has no assigned class. New classes may appear over time.
    asset_class: str | None = None
    # Omitted when the market has no image.
    image_url: str | None = None
    product_metadata: dict[str, object] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class MarginOrderbookLevel(BaseModel):
    """A single margin orderbook price level.

    Parsed from spec ``PriceLevelDollarsCountFp`` — a positional 2-tuple
    ``[price_dollars, contract_count_fp]``. Element 0 is the price in dollars,
    element 1 is the contract quantity (NOT a price).
    """

    price: DollarDecimal
    quantity: FixedPointCount

    model_config = {"extra": "allow"}


class MarginOrderbook(BaseModel):
    """Margin orderbook for a market (spec ``MarginOrderbookCount``).

    ``ticker`` is injected by the resource from the path arg (not on the wire).
    ``bids``/``asks`` tolerate a server-returned null via :data:`NullableList`.
    """

    ticker: str
    bids: NullableList[MarginOrderbookLevel] = []
    asks: NullableList[MarginOrderbookLevel] = []

    model_config = {"extra": "allow"}


class BidAskDistributionHistorical(BaseModel):
    """Spec ``BidAskDistributionHistorical`` — OHLC for quoted bid prices.

    All four fields are required and non-null per spec.
    """

    open: DollarDecimal = Field(
        validation_alias=AliasChoices("open_dollars", "open"),
    )
    high: DollarDecimal = Field(
        validation_alias=AliasChoices("high_dollars", "high"),
    )
    low: DollarDecimal = Field(
        validation_alias=AliasChoices("low_dollars", "low"),
    )
    close: DollarDecimal = Field(
        validation_alias=AliasChoices("close_dollars", "close"),
    )

    model_config = {"extra": "allow", "populate_by_name": True}


class MarginAskDistributionHistorical(BaseModel):
    """Spec ``MarginAskDistributionHistorical`` — OHLC for ask quotes.

    All four fields are required keys and JSON-nullable when the orderbook
    had no asks.
    """

    open: DollarDecimal | None = Field(
        validation_alias=AliasChoices("open_dollars", "open"),
    )
    high: DollarDecimal | None = Field(
        validation_alias=AliasChoices("high_dollars", "high"),
    )
    low: DollarDecimal | None = Field(
        validation_alias=AliasChoices("low_dollars", "low"),
    )
    close: DollarDecimal | None = Field(
        validation_alias=AliasChoices("close_dollars", "close"),
    )

    model_config = {"extra": "allow", "populate_by_name": True}


class PriceDistributionHistorical(BaseModel):
    """Spec ``PriceDistributionHistorical`` — OHLC for executed trade prices.

    Every field is ``nullable: true`` in the spec (values are JSON ``null`` when
    no trades occurred in the period), so all are ``DollarDecimal | None``. This
    margin schema has only these 6 fields — no ``min``/``max`` (those exist only
    on the public ``PriceDistribution``).
    """

    # Spec marks all 6 ``required`` AND ``nullable`` — the keys are present but
    # the values are JSON ``null`` when no trades occurred. Modeled as
    # required-key / nullable-value (no default) so required-drift stays aligned.
    open: DollarDecimal | None = Field(validation_alias=AliasChoices("open_dollars", "open"))
    high: DollarDecimal | None = Field(validation_alias=AliasChoices("high_dollars", "high"))
    low: DollarDecimal | None = Field(validation_alias=AliasChoices("low_dollars", "low"))
    close: DollarDecimal | None = Field(validation_alias=AliasChoices("close_dollars", "close"))
    mean: DollarDecimal | None = Field(validation_alias=AliasChoices("mean_dollars", "mean"))
    previous: DollarDecimal | None = Field(
        validation_alias=AliasChoices("previous_dollars", "previous")
    )

    model_config = {"extra": "allow", "populate_by_name": True}


class MarginMarketCandlestick(BaseModel):
    """Spec ``MarginMarketCandlestick`` — a margin candlestick data point.

    Uses ``bid``/``ask`` (margin) nested OHLC objects instead of the public
    ``yes_bid``/``yes_ask``. ``end_period_ts`` is a Unix-seconds int64.
    """

    end_period_ts: int
    bid: BidAskDistributionHistorical
    ask: MarginAskDistributionHistorical
    price: PriceDistributionHistorical
    volume: FixedPointCount = Field(
        validation_alias=AliasChoices("volume_fp", "volume"),
    )
    # Required (no default): the candlestick spec lists both notional fields under
    # ``required``, they are inherent to a settled historical record, and the perps
    # response-drift test hard-fails if a spec-required field is modeled optional.
    # (Contrast the live ``MarginTickerPayload``, where they are optional.)
    volume_notional_value: DollarDecimal = Field(
        validation_alias=AliasChoices("volume_notional_value_dollars", "volume_notional_value"),
    )
    open_interest: FixedPointCount = Field(
        validation_alias=AliasChoices("open_interest_fp", "open_interest"),
    )
    open_interest_notional_value: DollarDecimal = Field(
        validation_alias=AliasChoices(
            "open_interest_notional_value_dollars", "open_interest_notional_value"
        ),
    )

    model_config = {"extra": "allow", "populate_by_name": True}


class GetMarginMarketsResponse(BaseModel):
    """Spec ``GetMarginMarketsResponse`` — the ``GET /margin/markets`` envelope.

    ``markets`` is spec-required and uses :data:`~kalshi.types.NullableList`: a
    **missing** key raises ``ValidationError`` (surfacing spec drift instead of a
    silent ``[]``), while a ``null`` array coerces to ``[]`` (Kalshi's
    empty-as-null convention). Mirrors the prediction-API list envelopes.
    """

    markets: NullableList[MarginMarket]

    model_config = {"extra": "allow"}


class GetMarginMarketOrderbooksResponse(BaseModel):
    """Spec ``GetMarginMarketOrderbooksResponse`` — bulk-orderbooks envelope.

    ``orderbooks`` is spec-required (NullableList: missing key -> error, null ->
    []). Items stay raw dicts — the resource transforms each via
    ``_orderbook_from_item`` into :class:`MarginOrderbook`.
    """

    orderbooks: NullableList[dict[str, Any]]

    model_config = {"extra": "allow"}


class GetMarginMarketCandlesticksResponse(BaseModel):
    """Spec ``GetMarginMarketCandlesticksResponse`` — the candlesticks envelope.

    Both ``ticker`` and ``candlesticks`` are spec-required. Validating the
    envelope keeps the required ``ticker`` from being silently dropped; the
    ``candlesticks`` array uses :data:`~kalshi.types.NullableList` (missing key
    -> error, ``null`` -> ``[]``).
    """

    ticker: str
    candlesticks: NullableList[MarginMarketCandlestick]

    model_config = {"extra": "allow"}


class MarginHolidayWindow(BaseModel):
    """One Kalshi trading-holiday closure on ``GET /margin/markets/schedules``.

    Spec property ``from`` is a Python keyword, so the field is ``start``.
    Both ``start`` and ``until`` are required; ``reason`` is optional.
    """

    start: AwareDatetime = Field(
        validation_alias=AliasChoices("from", "start"),
        serialization_alias="from",
    )
    until: AwareDatetime
    reason: str | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class MarginTradingCronSchedule(BaseModel):
    """Recurring Kalshi trading hours, including market-specific overrides.

    Empty cron arrays mean continuous trading except for closures in
    ``kalshi_trading_holidays``.
    """

    timezone: Literal["America/New_York"]
    open_crons: NullableList[str]
    close_crons: NullableList[str]

    model_config = {"extra": "allow"}


class MarginMarketScheduleDetails(BaseModel):
    """Recurring Kalshi trading hours and holiday closures for one margin market.

    The schedules endpoint returns a ticker → details map; this is one value.
    """

    kalshi_trading_holidays: list[MarginHolidayWindow]
    kalshi_trading_schedule: MarginTradingCronSchedule | None = None

    model_config = {"extra": "allow"}
