"""Multivariate event collection models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel

from kalshi.models.markets import Market
from kalshi.types import NullableList

# Side constants (use str, not StrEnum, for forward-compat)
SIDE_YES = "yes"
SIDE_NO = "no"

MultivariateCollectionStatusLiteral = Literal["unopened", "open", "closed"]
"""Multivariate collection status filter.

Spec: GetMultivariateEventCollections.status query enum.
"""


class AssociatedEvent(BaseModel):
    """An event associated with a multivariate collection."""

    ticker: str
    is_yes_only: bool
    size_max: int | None = None
    size_min: int | None = None
    active_quoters: NullableList[str]

    model_config = {"extra": "allow"}


class MultivariateEventCollection(BaseModel):
    """A multivariate event collection (combo contract template).

    ``is_ordered`` is a legacy field. Always false.
    """

    collection_ticker: str
    series_ticker: str
    title: str
    description: str
    open_date: AwareDatetime
    close_date: AwareDatetime
    associated_events: NullableList[AssociatedEvent]
    # Deprecated fields — still returned by API
    associated_event_tickers: NullableList[str]
    is_single_market_per_event: bool
    is_all_yes: bool
    # Legacy field. Always false.
    is_ordered: bool
    # Active fields
    size_min: int
    size_max: int
    functional_description: str
    # Spec-required. Used for new markets created in this collection;
    # existing markets may differ — use Market.price_level_structure /
    # Market.price_ranges for a minted market's current pricing.
    # price_ranges is list[PriceRange] on the wire — kept as list[dict]
    # here to match Market.price_ranges (no nested model yet).
    price_level_structure: str
    price_ranges: NullableList[dict[str, Any]]
    # Optional: exchange shard inherited from the collection's series.
    exchange_index: int | None = None
    # Combo-only. Omitted when the collection's rule cannot be read — do
    # not treat a missing value as standard.
    allowed_leg_misses: int | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class TickerPair(BaseModel):
    """A market+event ticker pair with side, used in create/lookup request bodies.

    Note: ``extra="allow"`` is intentional — the spec's ``TickerPair`` schema
    has no ``additionalProperties: false``, and some multivariate responses
    echo back extra provider-specific keys. Because ``extra`` does not
    inherit, request models that embed ``list[TickerPair]`` cannot rely on
    their own ``extra="forbid"`` to reject phantom keys inside items. See
    v0.9 TODO on nested-model drift coverage.
    """

    market_ticker: str
    event_ticker: str
    side: str

    model_config = {"extra": "allow"}


class CreateMarketInMultivariateEventCollectionRequest(BaseModel):
    """Parameters for ``POST /multivariate_event_collections/{collection_ticker}``.

    Matches spec ``components.schemas.CreateMarketInMultivariateEventCollectionRequest``.
    Required: ``selected_markets``. Optional: ``with_market_payload``.

    Carve-out: ``extra="forbid"`` on this model rejects unknown top-level
    keys but NOT unknown keys inside each ``TickerPair`` in
    ``selected_markets`` — ``TickerPair`` itself is ``extra="allow"`` (see
    its docstring for why). Phantom keys nested inside a ``TickerPair``
    currently pass through to the wire. Tracked as a v0.9 follow-up.

    See ``kalshi.resources.multivariate.MultivariateCollectionsResource.create_market``
    — v0.8.0 builds this model internally; method signature unchanged.
    """

    selected_markets: list[TickerPair]
    with_market_payload: bool | None = None

    model_config = {"extra": "forbid"}


class CreateMarketResponse(BaseModel):
    """Response from creating a market in a multivariate collection."""

    event_ticker: str
    market_ticker: str
    market: Market | None = None

    model_config = {"extra": "allow"}
