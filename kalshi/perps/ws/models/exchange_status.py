"""Margin exchange-status channel message models.

Track ``trading_active`` and ``exchange_active`` separately by
``instrument_type`` (``"future"`` or ``"swap"``). Trading messages carry
``trading_active``; exchange status messages carry ``exchange_active``.
Trading is open for an instrument type only while both flags are true for
that instrument type. Per-market halts and trading hours ride
``market_lifecycle_v2``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class MarginExchangeStatusPayload(BaseModel):
    """Payload for ``exchange_status`` (``marginExchangeStatusPayload.msg``).

    ``ts_ms`` is required. ``exchange_active`` and ``trading_active`` are
    optional; a given message typically carries one of them.

    ``instrument_type`` is ``"future"`` or ``"swap"``. Spec-required; kept
    optional (None when absent) so older messages still parse. See
    PERPS_EXCLUSIONS.
    """

    exchange_active: bool | None = None
    trading_active: bool | None = None
    ts_ms: int
    instrument_type: Literal["future", "swap"] | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class MarginExchangeStatusMessage(BaseModel):
    """Trading or exchange status change for an instrument type. ``seq`` is required."""

    type: Literal["exchange_status"] = "exchange_status"
    sid: int
    seq: int
    msg: MarginExchangeStatusPayload
    sending_ts_ms: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}
