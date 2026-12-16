"""Margin market lifecycle channel message models.

``market_lifecycle_v2`` reports deactivation, pre-open, and activation of
every margin market. The channel sends nothing when a market is finally
settled. ``market_ticker`` filters are not supported. ``seq`` is required on
the envelope; ``sending_ts_ms`` is an optional epoch-millisecond send time.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from kalshi.perps.ws.models._common import MarginMarketLifecycleEventType


class MarginMarketLifecyclePreOpen(BaseModel):
    """Pre-open session on a ``market_lifecycle_v2`` frame (``marginMarketPreOpen``).

    Present while ``is_pre_open`` is true and omitted otherwise.
    ``start_ts_ms`` / ``end_ts_ms`` are Unix epoch **milliseconds**.
    """

    start_ts_ms: int
    end_ts_ms: int
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginMarketLifecycleV2Payload(BaseModel):
    """Payload for ``market_lifecycle_v2`` (``marginMarketLifecycleV2Payload.msg``).

    ``market_ticker``, ``event_type`` (``activated`` / ``deactivated``), and
    ``is_deactivated`` (true when trading is paused because the market is
    halted, outside its trading hours, waiting for its first open, or past
    its close time) are required. Spec marks ``is_pre_open`` required; the
    SDK keeps it optional so older frames still parse. ``pre_open`` is
    present while ``is_pre_open`` is true.
    """

    market_ticker: str
    event_type: MarginMarketLifecycleEventType
    is_deactivated: bool
    # Spec marks is_pre_open required. Kept optional (None when the
    # key is absent) so fixtures and payloads from before the field
    # still validate. See PERPS_EXCLUSIONS.
    is_pre_open: bool | None = None
    pre_open: MarginMarketLifecyclePreOpen | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginMarketLifecycleV2Message(BaseModel):
    """Market deactivation, pre-open, or activation. ``seq`` is required; not gap-tracked."""

    type: Literal["market_lifecycle_v2"] = "market_lifecycle_v2"
    sid: int
    seq: int
    msg: MarginMarketLifecycleV2Payload
    sending_ts_ms: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}
