"""Event finalized message model (market_lifecycle_v2 channel)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class EventFinalizedPayload(BaseModel):
    """Payload for ``event_finalized`` messages (market_lifecycle_v2 channel).

    Emitted once every market in an event has settled. Delivered after the
    ``settled`` message for the event's last market. ``finalized_ts`` is the
    unix-seconds timestamp of that last settlement (equal to that market's
    ``settled_ts``).
    """

    event_ticker: str
    finalized_ts: int

    model_config = {"extra": "allow", "populate_by_name": True}


class EventFinalizedMessage(BaseModel):
    """``event_finalized`` message delivered on the market_lifecycle_v2 channel.

    Rides the same channel as :class:`MarketLifecycleMessage`; subscribers to
    ``subscribe_market_lifecycle`` receive this message type as well.
    """

    type: Literal["event_finalized"] = "event_finalized"
    sid: int
    seq: int | None = None
    sending_ts_ms: int | None = None
    msg: EventFinalizedPayload
    model_config = {"extra": "allow", "populate_by_name": True}
