"""Cover market lifecycle channel message models.

``cover_market_lifecycle`` reports lifecycle events for KXRFQ cover markets
(weather and concert cover markets). ``market_lifecycle_v2`` leaves them out.
The inner ``msg`` has the same shape as :class:`MarketLifecyclePayload`.
"""
from __future__ import annotations

from pydantic import BaseModel

from kalshi.ws.models.market_lifecycle import MarketLifecyclePayload


class CoverMarketLifecyclePayload(MarketLifecyclePayload):
    """Inner ``msg`` for ``cover_market_lifecycle`` (same shape as market_lifecycle_v2)."""


class CoverMarketLifecycleMessage(BaseModel):
    """Cover market lifecycle message. Same payload as MarketLifecycleMessage."""

    type: str = "cover_market_lifecycle"
    sid: int
    seq: int | None = None
    msg: CoverMarketLifecyclePayload
    model_config = {"extra": "allow", "populate_by_name": True}
