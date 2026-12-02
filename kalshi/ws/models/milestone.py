"""Milestone updated message model (market_lifecycle_v2 channel)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class MilestoneUpdatedPayload(BaseModel):
    """Payload for ``milestone_updated`` messages (market_lifecycle_v2 channel).

    Emitted when a public field on an existing milestone changes. ``milestone``
    is the complete public milestone object from ``GET /milestones/{milestone_id}``.
    """

    milestone_id: str
    last_updated_ts_us: int
    milestone: dict[str, Any]

    model_config = {"extra": "allow", "populate_by_name": True}


class MilestoneUpdatedMessage(BaseModel):
    """``milestone_updated`` message delivered on the market_lifecycle_v2 channel.

    Rides the same channel as :class:`MarketLifecycleMessage`; subscribers to
    ``subscribe_market_lifecycle`` receive this message type as well.
    """

    type: Literal["milestone_updated"] = "milestone_updated"
    sid: int
    seq: int | None = None
    msg: MilestoneUpdatedPayload
    model_config = {"extra": "allow", "populate_by_name": True}
