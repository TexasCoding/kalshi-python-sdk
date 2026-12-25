"""Margin auction channel message models.

``auction`` reports the indicative opening price of a market in a pre-open
session that accepts crossing orders, and the result of its opening auction.

``indicative_opening_price`` is sent when the price or quantity at which the
resting orders would trade if the auction ran now changes. A ``count`` of
``"0.00"`` with no price means there is no indicative opening price.
``auction`` is sent once when an opening auction trades: every order it fills
trades at ``price``, and ``count`` is the total quantity traded. Auction
trades are not sent on ``trade``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from kalshi.types import DollarDecimal, FixedPointCount


class MarginIndicativeOpeningPricePayload(BaseModel):
    """Payload for ``indicative_opening_price`` (``marginIndicativeOpeningPricePayload.msg``).

    ``indicative_opening_price`` is omitted when there is no indicative
    opening price. ``count`` is ``"0.00"`` in that case. ``ts_ms`` is
    epoch milliseconds.
    """

    market_ticker: str
    # Omitted when there is no indicative opening price.
    indicative_opening_price: DollarDecimal | None = None
    count: FixedPointCount
    ts_ms: int
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginIndicativeOpeningPriceMessage(BaseModel):
    """Indicative opening price while a market is in pre-open.

    ``seq`` is optional so frames that omit it still parse; ``sending_ts_ms``
    is an optional epoch-millisecond send time.
    """

    type: Literal["indicative_opening_price"] = "indicative_opening_price"
    sid: int
    seq: int | None = None
    msg: MarginIndicativeOpeningPricePayload
    sending_ts_ms: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginAuctionPayload(BaseModel):
    """Payload for ``auction`` (``marginAuctionPayload.msg``).

    ``price`` is the dollar price at which every order filled by the auction
    traded. ``count`` is the total quantity traded. ``ts_ms`` is epoch
    milliseconds.
    """

    market_ticker: str
    price: DollarDecimal
    count: FixedPointCount
    ts_ms: int
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginAuctionMessage(BaseModel):
    """Opening auction result. ``seq`` is optional so frames that omit it still parse."""

    type: Literal["auction"] = "auction"
    sid: int
    seq: int | None = None
    msg: MarginAuctionPayload
    sending_ts_ms: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}
