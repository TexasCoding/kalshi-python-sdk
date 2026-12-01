"""Communications channel message models (RFQ and quote notifications)."""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, AwareDatetime, BaseModel, Field

from kalshi.types import DollarDecimal, FixedPointCount


class RfqCreatedPayload(BaseModel):
    """RFQ created notification payload.

    Wire format per AsyncAPI spec: ``created_ts`` is an RFC3339 date-time
    string; ``target_cost_dollars`` is a dollar string; ``contracts_fp`` is a
    2-decimal fixed-point count string.
    """

    id: str
    creator_id: str
    market_ticker: str
    created_ts: AwareDatetime
    event_ticker: str | None = None
    contracts: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("contracts_fp", "contracts"),
    )
    target_cost: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("target_cost_dollars", "target_cost"),
    )

    # v0.14+ backfill (#162). MVE linkage fields when the RFQ targets a
    # multivariate event collection. Element shape: object with
    # event_ticker/market_ticker/side/yes_settlement_value_dollars.
    mve_collection_ticker: str | None = None
    mve_selected_legs: list[dict[str, object]] | None = None
    # Combo-only. Omitted for non-combo and for combos whose collection no
    # longer exists — do not treat a missing value on a combo as standard.
    allowed_leg_misses: int | None = None
    # Set when this RFQ is a child of an RFQ batch; omitted otherwise.
    rfq_batch_id: str | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class RfqDeletedPayload(BaseModel):
    """RFQ deleted notification payload.

    ``deleted_ts`` is an RFC3339 date-time string per AsyncAPI spec.
    """

    id: str
    creator_id: str
    market_ticker: str
    deleted_ts: AwareDatetime

    # v0.14+ backfill (#162). Same RFQ context as RfqCreatedPayload —
    # surfaced again on delete for clients that subscribed mid-RFQ.
    event_ticker: str | None = None
    contracts: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("contracts_fp", "contracts"),
    )
    target_cost: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("target_cost_dollars", "target_cost"),
    )
    # Set when this RFQ is a child of an RFQ batch; omitted otherwise.
    rfq_batch_id: str | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class QuoteCreatedPayload(BaseModel):
    """Quote created notification payload."""

    quote_id: str
    rfq_id: str
    quote_creator_id: str
    market_ticker: str
    yes_bid: DollarDecimal = Field(
        validation_alias=AliasChoices("yes_bid_dollars", "yes_bid"),
    )
    no_bid: DollarDecimal = Field(
        validation_alias=AliasChoices("no_bid_dollars", "no_bid"),
    )
    created_ts: AwareDatetime

    # v0.14+ backfill (#162). Event linkage + RFQ offer/cost context echoed
    # on the quote so subscribers don't need to look up the parent RFQ.
    event_ticker: str | None = None
    yes_contracts_offered: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("yes_contracts_offered_fp", "yes_contracts_offered"),
    )
    no_contracts_offered: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("no_contracts_offered_fp", "no_contracts_offered"),
    )
    rfq_target_cost: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("rfq_target_cost_dollars", "rfq_target_cost"),
    )
    # AsyncAPI 3.30.0 content: RFQ creator is required on created/accepted.
    rfq_creator_id: str
    subaccount: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class QuoteAcceptedPayload(BaseModel):
    """Quote accepted notification payload."""

    quote_id: str
    rfq_id: str
    quote_creator_id: str
    market_ticker: str
    yes_bid: DollarDecimal = Field(
        validation_alias=AliasChoices("yes_bid_dollars", "yes_bid"),
    )
    no_bid: DollarDecimal = Field(
        validation_alias=AliasChoices("no_bid_dollars", "no_bid"),
    )
    accepted_side: str | None = None
    contracts_accepted: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("contracts_accepted_fp", "contracts_accepted"),
    )

    # v0.14+ backfill (#162). Mirrors QuoteCreatedPayload — same RFQ context
    # echoed on accept.
    event_ticker: str | None = None
    yes_contracts_offered: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("yes_contracts_offered_fp", "yes_contracts_offered"),
    )
    no_contracts_offered: FixedPointCount | None = Field(
        default=None,
        validation_alias=AliasChoices("no_contracts_offered_fp", "no_contracts_offered"),
    )
    rfq_target_cost: DollarDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("rfq_target_cost_dollars", "rfq_target_cost"),
    )
    # AsyncAPI 3.30.0 content: RFQ creator is required on created/accepted.
    rfq_creator_id: str
    subaccount: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class QuoteExecutedPayload(BaseModel):
    """Quote executed notification payload."""

    quote_id: str
    rfq_id: str
    quote_creator_id: str
    rfq_creator_id: str
    order_id: str
    client_order_id: str
    market_ticker: str
    executed_ts: AwareDatetime
    # AsyncAPI content (2026-07-27): own subaccount when the quote used one.
    subaccount: int | None = None
    # Child of an RFQ batch: set when this execution belongs to a batch.
    rfq_batch_id: str | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class RfqBatchCreatedPayload(BaseModel):
    """RFQ-batch created notification payload (``rfqBatchCreatedPayload.msg``).

    ``legs`` and ``rfqs`` keep the wire object shape as dicts (same pattern as
    ``RfqCreatedPayload.mve_selected_legs``). Combo-only ``allowed_leg_misses``
    is omitted when the rule could not be read — do not treat the batch's
    combos as standard then.
    """

    id: str
    creator_id: str
    created_ts: AwareDatetime
    legs: list[dict[str, object]]
    rfqs: list[dict[str, object]]
    allowed_leg_misses: int | None = None
    model_config = {"extra": "allow", "populate_by_name": True}


class CommunicationsMessage(BaseModel):
    """RFQ and quote notifications. Payload varies by sub-type, so msg is a dict.

    Users who want typed parsing can use the individual payload models
    (RfqCreatedPayload, QuoteCreatedPayload, etc.) to validate msg contents.

    RFQ-batch notifications now arrive on this channel. The standalone
    ``batch_communications`` channel was removed from the AsyncAPI spec
    (SDK v22.4.0).
    """

    type: Literal["communications"] = "communications"
    sid: int
    seq: int | None = None
    msg: dict[str, object]
    model_config = {"extra": "allow", "populate_by_name": True}
