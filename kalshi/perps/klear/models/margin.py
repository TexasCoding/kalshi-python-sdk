"""Klear (SCM) margin models — settlement obligations, estimates, balances (#400).

Response and request models for the Self-Clearing-Member margin endpoints on
the Klear API (``klear-api/v1``): margin reports, active obligations,
obligation history + paged detail rows, settlement estimates by asset class,
settlement-buffer balance + history, guaranty-fund balance, settlement-balance
withdrawal (initiate + status-by-id), and FCM subtrader groups.

**Money typing — read carefully.** Unlike the perps prediction/REST framing
(``FixedPointDollars`` / ``FixedPointCount`` strings), many monetary fields on
the Klear margin schemas are an **integer ``int64`` in _centicents_** (the spec
states ``1 USD = 10,000 centicents``), serialized as a JSON number with a
``_centicents`` field-name suffix. Those are **plain ``int``** — they are NOT
:data:`DollarDecimal` / :data:`FixedPointCount`. This mirrors the integer-cents
precedent in ``kalshi/models/portfolio.py`` (``Balance.balance``,
``Deposit.amount_cents``). Where the spec also publishes a ``*_fp`` counterpart
(the same amount as a fixed-point dollar string, 6 decimal places), the SDK
exposes it as a separate optional :data:`DollarDecimal` attribute with the same
``*_fp`` name; the ``*_centicents`` integer attributes are unchanged.
Fixed-point **count** strings appear on
:attr:`SettlementDetail.position_quantity_fp`,
:attr:`FundingPaymentDetail.position_quantity_fp`,
:attr:`CorporateActionPaymentDetail.position_quantity_fp` /
:attr:`CorporateActionPaymentDetail.post_position_quantity_fp`, and the
native-unit collateral quantities on
:class:`SettlementCollateralBalance` /
:class:`SettlementCollateralBalanceDelta` (6 decimal places, before
valuation or haircuts, including USD). The fixed-point
**dollar-string** fields that were never centicents are
:attr:`WithdrawSettlementBalanceRequest.amount`,
:attr:`GetSettlementBalanceWithdrawalResponse.amount`, and
:attr:`MarketSettlementEstimate.session_avg_price_fp` (e.g. ``"500.00"``);
those also use :data:`DollarDecimal`.

**Timestamps.** Every REST timestamp is RFC3339 (``format: date-time``) and uses
:class:`pydantic.AwareDatetime`; the single ``format: date`` field
(:attr:`MarginReport.date`) uses :class:`datetime.date`.

Response models use ``model_config = {"extra": "allow"}`` (forward-compat with
additive spec drift, matching the prediction-API portfolio models). The one
request model — :class:`WithdrawSettlementBalanceRequest` — uses
``extra="forbid"`` so a typo'd body field fails at construction.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, SecretStr, model_validator

from kalshi.types import DollarDecimal, FixedPointCount, NullableList


def _require_positive_withdrawal(value: Decimal) -> Decimal:
    """Reject a non-positive settlement-withdrawal amount at construction.

    ``WithdrawSettlementBalanceRequest`` is the single real-money write in the
    Klear surface and the spec requires the amount to be positive. ``DollarDecimal``
    alone only rejects non-finite values (negatives/zero are legitimate on
    response-side balance/PnL fields), so this boundary guard mirrors the
    ``OrderPrice`` non-negative check used on the prediction-API order requests —
    a typo'd sign or zero fails here instead of shipping to the withdrawal endpoint.
    """
    if value <= 0:
        raise ValueError(
            f"withdrawal amount must be positive (got {value}); "
            "a non-positive amount must never reach the settlement-withdrawal endpoint."
        )
    return value


WithdrawalAmount = Annotated[DollarDecimal, AfterValidator(_require_positive_withdrawal)]
"""A request-side withdrawal amount: a positive fixed-point dollar value."""


# Spec ``MarginReport.report_type`` enum — surfaced as a Literal alias (mirrors
# the ``PaymentStatusLiteral`` style in kalshi/models/portfolio.py).
MarginReportTypeLiteral = Literal[
    "trade_audit",
    "trade_audit_fp",
    "position_transfer_audit",
    "position_transfer_audit_fp",
    "position_snapshot",
    "position_snapshot_fp",
    "market_price_snapshot",
    "funding_periods",
    "funding_periods_fp",
    "settlement_periods",
    "settlement_periods_fp",
    "corporate_action_payments",
    "corporate_action_payments_fp",
    "maintenance_margin",
    "maintenance_margin_aggregate",
    "cash_balance_daily",
    "cash_balance_daily_fp",
    "cash_activity_daily",
    "cash_activity_daily_fp",
    "daily_financial_summary",
    "daily_financial_summary_fp",
    "interest_on_collateral_monthly",
    "interest_on_collateral_monthly_fp",
    "daily_statement",
    "monthly_statement",
]
"""Spec ``MarginReport.report_type`` — the kind of margin report."""

# Spec ``GuarantyFundPoolBalance.instrument_type`` enum.
GuarantyFundInstrumentTypeLiteral = Literal["future", "swap"]
"""Spec ``GuarantyFundPoolBalance.instrument_type`` — futures vs swaps pool."""

# Spec ``GetSettlementBalanceWithdrawalResponse.status`` enum.
WithdrawalStatusLiteral = Literal["pending", "processing", "processed", "failed"]
"""Spec withdrawal ``status`` — lifecycle of an async settlement-balance withdrawal."""

# Spec ``AssetClass`` enum. Named alias mirrors the other *Literal aliases;
# shared by ObligationEntry.asset_class, corporate-action payments, and the
# settlement / funding estimates keyed by asset class.
AssetClassLiteral = Literal["Crypto", "Equities", "Metals", "Indices", "Energy", "FX"]
"""Spec ``AssetClass`` — Crypto, Equities, Metals, Indices, Energy, FX."""


class MarginReport(BaseModel):
    """Spec ``MarginReport`` — one downloadable margin report.

    ``url`` is a presigned download URL — treat it as sensitive and keep it out
    of logs.
    """

    report_type: MarginReportTypeLiteral
    url: str
    date: datetime.date
    created_ts: AwareDatetime
    is_end_of_day: bool
    snapshot_ts: AwareDatetime | None = None

    model_config = {"extra": "allow"}

    def __repr__(self) -> str:
        # The presigned `url` grants download access — redact it from repr/logs.
        return (
            f"MarginReport(report_type={self.report_type!r}, date={self.date!r}, "
            f"created_ts={self.created_ts!r}, is_end_of_day={self.is_end_of_day!r}, "
            f"url=<redacted>)"
        )

    __str__ = __repr__


class GetMarginReportsResponse(BaseModel):
    """Spec ``GetMarginReportsResponse`` — flat array of reports (not paginated)."""

    reports: NullableList[MarginReport]

    model_config = {"extra": "allow"}


class ObligationReceiveInfo(BaseModel):
    """Spec ``ObligationReceiveInfo`` — a receivable line within an obligation."""

    id: str
    type: str
    amount_centicents: int
    amount_fp: DollarDecimal | None = None
    external_reference: str
    created_ts: AwareDatetime

    model_config = {"extra": "allow", "populate_by_name": True}


class SettlementDetail(BaseModel):
    """Spec ``SettlementDetail`` — per-market, per-subtrader settlement breakdown."""

    id: str
    market_ticker: str
    subtrader_id: str
    position_quantity_fp: FixedPointCount
    pnl_centicents: int
    pnl_fp: DollarDecimal | None = None
    total_fees_centicents: int
    total_amount_centicents: int
    total_amount_fp: DollarDecimal | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class MaintenanceMarginDetail(BaseModel):
    """Spec ``MaintenanceMarginDetail`` — per-subtrader requirement after settlement.

    ``maintenance_margin_centicents`` is the requirement after this settlement
    (0 when the subtrader goes flat). ``maintenance_margin_delta_centicents``
    is the previous settlement's requirement minus this one (positive means
    margin released to the clearing member). ``subtrader_id`` may be an empty
    string when not populated. ``margin_group_id`` is set when the subtrader
    is part of a subtrader group.
    """

    id: str
    subtrader_id: str
    maintenance_margin_centicents: int
    maintenance_margin_delta_centicents: int
    margin_group_id: str | None = None

    model_config = {"extra": "allow"}


class FundingPaymentDetail(BaseModel):
    """Spec ``FundingPaymentDetail`` — per-market funding payment within an obligation.

    ``position_quantity_fp`` is a fixed-point contract count string (e.g. ``"1.25"``).
    ``notional_value_centicents`` / ``funding_amount_centicents`` are
    :data:`DollarDecimal` (wire ``*_fp`` or legacy ``*_centicents``).
    """

    id: str
    market_ticker: str
    subtrader_id: str
    funding_time: AwareDatetime
    position_quantity_fp: FixedPointCount
    notional_value_centicents: int
    notional_value_fp: DollarDecimal | None = None
    funding_amount_centicents: int
    funding_amount_fp: DollarDecimal | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class CorporateActionPaymentDetail(BaseModel):
    """Spec ``CorporateActionPaymentDetail`` — cash or split already in settlement PnL.

    These rows explain amounts included in the obligation's settlement PnL.
    They are not additional amounts to add to the obligation total.

    ``position_quantity_fp`` / ``post_position_quantity_fp`` are fixed-point
    contract counts. ``payment_amount_centicents`` is :data:`DollarDecimal`.
    ``payment_time`` is a required key that is ``null`` for splits (no
    scheduled cash time).
    ``pre_split_price_centicents`` / ``post_split_price_centicents`` /
    ``exchange_ts`` are omitted when they do not apply.
    """

    id: str
    type: str
    ca_id: str
    market_id: str
    market_ticker: str
    asset_class: AssetClassLiteral
    subtrader_id: str
    position_quantity_fp: FixedPointCount
    post_position_quantity_fp: FixedPointCount
    payment_amount_centicents: int
    payment_amount_fp: DollarDecimal | None = None
    # Required key; null for splits.
    payment_time: AwareDatetime | None
    settlement_execution_time: AwareDatetime
    created_ts: AwareDatetime
    pre_split_price_centicents: int | None = None
    post_split_price_centicents: int | None = None
    exchange_ts: AwareDatetime | None = None
    withholding_fp: DollarDecimal | None = None
    withholding_rate_bps: int | None = None
    withholding_reason: str | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class ObligationEntry(BaseModel):
    """Spec ``ObligationEntry`` — a settlement obligation (flattened ``allOf``).

    The spec models ``ObligationEntry`` as ``allOf: [ObligationInfo, {inline}]``;
    the SDK **flattens** ``ObligationInfo`` and the inline object into this one
    model (the spec only ever returns the composed shape, never bare
    ``ObligationInfo``). ``amount_centicents`` is the net settlement amount:
    negative means the SCM pays Kalshi Klear, positive means Kalshi Klear pays
    the SCM. Fields with a ``*_fp`` wire counterpart are :data:`DollarDecimal`;
    remaining ``_centicents`` fields are plain ``int``.

    Inline detail arrays are capped at 1000 rows; when truncated the matching
    ``*_truncated`` flag is set and the full set is available via the paged
    ``/margin/obligations/{obligation_id}/...`` endpoints.
    """

    # From ObligationInfo.
    id: str
    user_id: str
    amount_centicents: int
    amount_fp: DollarDecimal | None = None
    fees_centicents: int
    # Change settled this cycle (sum of detail deltas), not the requirement.
    # Positive = released to the clearing member.
    maintenance_margin_centicents: int
    pnl_centicents: int
    pnl_fp: DollarDecimal | None = None
    execution_time: AwareDatetime
    last_updated_ts: AwareDatetime
    # Spec (perps SCM) added a required ``asset_class`` on ``ObligationInfo``.
    asset_class: AssetClassLiteral
    obligation_type: str | None = None
    # From the inline allOf object.
    receives: NullableList[ObligationReceiveInfo]
    settlement_details: NullableList[SettlementDetail]
    maintenance_margin_details: NullableList[MaintenanceMarginDetail]
    funding_payments: NullableList[FundingPaymentDetail]
    corporate_action_payments: NullableList[CorporateActionPaymentDetail]
    settlement_details_truncated: bool | None = None
    maintenance_margin_details_truncated: bool | None = None
    funding_payments_truncated: bool | None = None
    corporate_action_payments_truncated: bool | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class GetObligationHistoryResponse(BaseModel):
    """Spec ``GetObligationHistoryResponse`` — cursor-paginated obligation page.

    Each settlement cycle produces at most one obligation per asset class, and
    none when nothing settles. ``cursor`` is an RFC3339 date-time string;
    absent on the last page. The resource consumes this via the generic
    ``Page[ObligationEntry]`` envelope.
    """

    obligations: NullableList[ObligationEntry]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


class GetObligationSettlementDetailsResponse(BaseModel):
    """Spec ``GetObligationSettlementDetailsResponse`` — paged settlement details."""

    settlement_details: NullableList[SettlementDetail]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


class GetObligationMaintenanceMarginDetailsResponse(BaseModel):
    """Spec ``GetObligationMaintenanceMarginDetailsResponse`` — paged MM details."""

    maintenance_margin_details: NullableList[MaintenanceMarginDetail]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


class GetObligationFundingPaymentsResponse(BaseModel):
    """Spec ``GetObligationFundingPaymentsResponse`` — paged funding payments."""

    funding_payments: NullableList[FundingPaymentDetail]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


class GetObligationCorporateActionPaymentsResponse(BaseModel):
    """Spec ``GetObligationCorporateActionPaymentsResponse`` — paged corporate actions."""

    corporate_action_payments: NullableList[CorporateActionPaymentDetail]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


class MarketSettlementEstimate(BaseModel):
    """Spec ``MarketSettlementEstimate`` — per-market settlement breakdown (centi units)."""

    quantity_centicount: int
    variation_margin_centicents: int
    variation_margin_fp: DollarDecimal | None = None
    notional_value_centicents: int
    notional_value_fp: DollarDecimal | None = None
    # Optional fixed-point dollar string; omitted when position quantity is zero.
    session_avg_price_fp: DollarDecimal | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class SettlementEstimate(BaseModel):
    """Spec ``SettlementEstimate`` — estimated next-settlement amounts (centicents)."""

    variation_margin_centicents: int

    variation_margin_fp: DollarDecimal | None = None
    total_fees_centicents: int
    maintenance_margin_delta_centicents: int
    maintenance_margin_required_centicents: int
    total_amount_centicents: int
    total_amount_fp: DollarDecimal | None = None
    # Spec v3.22.0: per-market breakdown map (market ticker -> estimate); optional.
    positions: dict[str, MarketSettlementEstimate] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


# ── Spec sync 3.24.0 additions (perps SCM) ──────────────────────────────────


class GetActiveMarginObligationsResponse(BaseModel):
    """Spec ``GetActiveMarginObligationsResponse`` — all currently-active obligations.

    Backs ``GET /margin/active_obligations`` (the singular
    ``/margin/active_obligation`` endpoint was removed upstream).
    """

    obligations: NullableList[ObligationEntry]

    model_config = {"extra": "allow"}


class AssetClassSettlementEstimate(BaseModel):
    """Spec ``AssetClassSettlementEstimate`` — settlement estimate for one asset class.

    User + per-subtrader breakdowns + previous settlement prices, plus
    ``next_runtime`` (the next settlement-cycle time). Only ``next_runtime`` is
    spec-required; the breakdowns are optional.

    ``omitted_subtrader_count`` is the number of subtraders omitted from
    ``subtrader_breakdowns`` (their amounts remain in ``user_breakdown``).

    ``group_breakdowns`` / ``omitted_group_count`` cover netted subtrader groups.
    """

    next_runtime: AwareDatetime
    user_breakdown: SettlementEstimate | None = None
    subtrader_breakdowns: dict[str, SettlementEstimate] | None = None
    prev_settlement_prices: dict[str, int] | None = None
    omitted_subtrader_count: int | None = None
    group_breakdowns: dict[str, SettlementEstimate] | None = None
    omitted_group_count: int | None = None

    model_config = {"extra": "allow"}


class SettlementCollateralBalance(BaseModel):
    """One instrument's collateral in native units.

    Value type of spec ``SettlementCollateralBalances`` (map keyed by
    instrument ID). Quantities are native units with 6 decimal places,
    before valuation or haircuts, including USD. The USD entry includes
    the cash of its own pool (futures or swaps) shown in the parent
    top-level fields; count it only once.
    Instruments with zero available and locked balances are omitted.
    """

    balance_available_fp: FixedPointCount
    locked_balance_fp: FixedPointCount

    model_config = {"extra": "allow"}


class SettlementCollateralBalanceDelta(BaseModel):
    """One instrument's collateral change in native units.

    Value type of spec ``collateral_balance_deltas`` (map keyed by
    instrument ID). Quantities are native units with 6 decimal places.
    For USD entries the USD deltas match the parent top-level
    cash deltas; count them only once. Non-USD entries have zero
    top-level cash deltas.
    """

    balance_delta_fp: FixedPointCount
    locked_balance_delta_fp: FixedPointCount

    model_config = {"extra": "allow"}


class GetSettlementEstimateByAssetClassResponse(BaseModel):
    """Spec ``GetSettlementEstimateByAssetClassResponse`` — estimates keyed by asset class.

    ``estimates`` is the spec ``additionalProperties`` map (asset class →
    :class:`AssetClassSettlementEstimate`). Backs
    ``GET /margin/settlement_estimate_by_asset_class``.

    ``settlement_balance_*`` is the futures settlement buffer;
    ``swaps_settlement_balance_*`` is the swaps buffer. Spec marks the
    swaps fields and ``collateral_balances`` required; kept optional
    (None when absent) so older payloads still parse. See
    PERPS_EXCLUSIONS. An empty collateral map is preserved as ``{}``,
    distinct from ``None``.
    """

    estimates: dict[str, AssetClassSettlementEstimate]
    settlement_balance_centicents: int
    settlement_balance_fp: DollarDecimal | None = None
    # Spec marks swaps_settlement_balance_* required. Kept optional so
    # payloads from before the fields still validate. See PERPS_EXCLUSIONS.
    swaps_settlement_balance_centicents: int | None = None
    swaps_settlement_balance_fp: DollarDecimal | None = None
    # Spec marks collateral_balances required. Kept optional so older
    # payloads still validate. Empty maps are preserved as empty maps.
    collateral_balances: dict[str, SettlementCollateralBalance] | None = None
    # Spec marks swaps_collateral_balances required. Kept optional so older
    # payloads still validate. Empty maps are preserved as empty maps.
    # See PERPS_EXCLUSIONS.
    swaps_collateral_balances: dict[str, SettlementCollateralBalance] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class GetSettlementBalanceResponse(BaseModel):
    """Spec ``GetSettlementBalanceResponse`` — settlement-buffer balance.

    ``balance_available_*`` / ``locked_balance_*`` are the futures pool;
    ``swaps_balance_available_*`` / ``swaps_locked_balance_*`` are the
    swaps pool. Spec marks the swaps fields, ``locked_balance_*``, and
    ``collateral_balances`` required; kept optional (None when absent)
    so older payloads still parse. See PERPS_EXCLUSIONS. An empty
    collateral map is preserved as ``{}``, distinct from ``None``.
    """

    user_id: str
    balance_available_centicents: int
    balance_available_fp: DollarDecimal | None = None
    # Spec now marks locked_balance_* required. Kept optional as before
    # so older payloads still validate. See PERPS_EXCLUSIONS.
    locked_balance_centicents: int | None = None
    locked_balance_fp: DollarDecimal | None = None
    # Spec marks swaps_* required. Kept optional so payloads from before
    # the fields still validate. See PERPS_EXCLUSIONS.
    swaps_balance_available_centicents: int | None = None
    swaps_balance_available_fp: DollarDecimal | None = None
    swaps_locked_balance_centicents: int | None = None
    swaps_locked_balance_fp: DollarDecimal | None = None
    # Spec marks collateral_balances required. Kept optional so older
    # payloads still validate. Empty maps are preserved as empty maps.
    collateral_balances: dict[str, SettlementCollateralBalance] | None = None
    # Spec marks swaps_collateral_balances required. Kept optional so older
    # payloads still validate. Empty maps are preserved as empty maps.
    # See PERPS_EXCLUSIONS.
    swaps_collateral_balances: dict[str, SettlementCollateralBalance] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class GuarantyFundPoolBalance(BaseModel):
    """Spec ``GuarantyFundPoolBalance`` — contribution held in one pool.

    ``updated_ts`` is required and nullable: ``null`` for a pool you have
    not funded.
    """

    instrument_type: GuarantyFundInstrumentTypeLiteral
    amount_centicents: int
    # Spec marks updated_ts required + nullable: true. Null for a pool
    # you have not funded.
    updated_ts: AwareDatetime | None

    model_config = {"extra": "allow", "populate_by_name": True}


class GetGuarantyFundBalanceResponse(BaseModel):
    """Spec ``GetGuarantyFundBalanceResponse`` — guaranty-fund contribution balance.

    ``amount_centicents`` is zero when no contribution has been made yet.
    Spec marks ``pools`` required; kept optional (None when absent) so
    older payloads still parse. See PERPS_EXCLUSIONS.
    """

    user_id: str
    amount_centicents: int
    updated_ts: AwareDatetime
    # Spec marks pools required. Kept optional so payloads from before
    # the field still validate. See PERPS_EXCLUSIONS.
    pools: list[GuarantyFundPoolBalance] | None = None

    model_config = {"extra": "allow"}


class WithdrawSettlementBalanceRequest(BaseModel):
    """Spec ``WithdrawSettlementBalanceRequest`` — initiate a settlement withdrawal.

    The only request body in this surface. ``amount`` is a fixed-point **dollar
    string** (``"500.00"``), NOT centicents — wire name equals the Python name, so
    no ``serialization_alias`` is needed. It is validated **positive at construction**
    (this is the single real-money write; a negative/zero amount must never reach
    the endpoint). ``mfa_code`` is optional in the SDK (the spec marks it
    required) so existing callers stay valid; omit it and the key is not sent.
    Uses ``extra="forbid"`` so a typo'd field fails at construction;
    serializes via ``model.model_dump(exclude_none=True, by_alias=True, mode="json")``
    to ``{"amount": "500.00"}``.
    """

    amount: WithdrawalAmount
    mfa_code: str | None = None

    model_config = {"extra": "forbid"}


class WithdrawSettlementBalanceResponse(BaseModel):
    """Spec ``WithdrawSettlementBalanceResponse`` — id of the async withdrawal."""

    id: str

    model_config = {"extra": "allow"}


class GetSettlementBalanceWithdrawalResponse(BaseModel):
    """Spec ``GetSettlementBalanceWithdrawalResponse`` — withdrawal status by id.

    ``amount`` is a fixed-point **dollar string** (``"500.00"``), NOT centicents.
    """

    id: str
    amount: DollarDecimal
    status: WithdrawalStatusLiteral
    created_ts: AwareDatetime

    model_config = {"extra": "allow"}


class SettlementBalanceHistoryEntry(BaseModel):
    """Spec ``SettlementBalanceHistoryEntry`` — one settlement-balance change.

    ``instrument_type`` is the settlement-balance pool this entry affected
    (``"future"`` or ``"swap"``). Spec-required; kept optional (None when
    absent) so older payloads still parse. See PERPS_EXCLUSIONS.
    ``collateral_balance_deltas`` is spec-required; kept optional so
    older payloads still parse. Swaps return an empty map, which is
    preserved as ``{}``, distinct from ``None``.
    """

    # Spec marks instrument_type required. Kept optional so payloads from
    # before the field still validate. See PERPS_EXCLUSIONS.
    instrument_type: GuarantyFundInstrumentTypeLiteral | None = None
    balance_delta_centicents: int

    balance_delta_fp: DollarDecimal | None = None
    locked_balance_delta_centicents: int
    locked_balance_delta_fp: DollarDecimal | None = None
    reason: str
    business_transaction_id: str
    created_ts: AwareDatetime
    # Spec marks collateral_balance_deltas required. Kept optional so
    # older payloads still validate. Empty maps (swaps) are preserved.
    collateral_balance_deltas: dict[str, SettlementCollateralBalanceDelta] | None = None
    # Spec marks swaps_collateral_balance_deltas required. Kept optional so
    # older payloads still validate. Futures return an empty map, preserved
    # as {} distinct from None. See PERPS_EXCLUSIONS.
    swaps_collateral_balance_deltas: dict[str, SettlementCollateralBalanceDelta] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class GetSettlementBalanceHistoryResponse(BaseModel):
    """Spec ``GetSettlementBalanceHistoryResponse`` — cursor-paginated history page.

    ``cursor`` is an opaque string; absent on the last page. The resource
    consumes this via the generic ``Page[SettlementBalanceHistoryEntry]`` envelope.
    """

    entries: NullableList[SettlementBalanceHistoryEntry]
    cursor: str | None = None

    @property
    def has_next(self) -> bool:
        return bool(self.cursor)

    model_config = {"extra": "allow"}


# ── Spec sync: margin subtrader groups (perps SCM) ──────────────────────────


class MarginSubtraderGroup(BaseModel):
    """Spec ``MarginSubtraderGroup`` — a netted portfolio of subtraders."""

    group_id: str
    member_subtrader_ids: NullableList[str]
    # Spec marks name required; the SDK keeps it optional so older
    # payloads still validate (added 2026-12-16, older payloads omit it).
    # Empty string for a group without a name.
    name: str | None = None

    model_config = {"extra": "allow"}


class GetMarginSubtraderGroupsResponse(BaseModel):
    """Response from GET /fcm/margin/subtrader_groups and GET /margin/subtrader_groups."""

    groups: NullableList[MarginSubtraderGroup]

    model_config = {"extra": "allow"}


class CreateMarginSubtraderGroupRequest(BaseModel):
    """Body for POST /fcm/margin/subtrader_groups and POST /margin/subtrader_groups.

    ``subtrader_ids`` must be non-empty; members must not already belong to
    another group. Grouped subtraders are margined as one netted portfolio.
    Optional ``name``: surrounding spaces are trimmed by the server; a
    non-empty name must be unique among the member's groups (409 Conflict
    on duplicate).
    """

    subtrader_ids: list[str] = Field(min_length=1)
    name: str | None = Field(default=None, max_length=128)

    model_config = {"extra": "forbid"}


class CreateMarginSubtraderGroupResponse(BaseModel):
    """Response from POST /fcm/margin/subtrader_groups and POST /margin/subtrader_groups."""

    group_id: str

    model_config = {"extra": "allow"}


class UpdateMarginSubtraderGroupRequest(BaseModel):
    """Body for PUT /fcm/margin/subtrader_groups/{group_id} and
    PUT /margin/subtrader_groups/{group_id}.

    Full replacement membership list (not a patch). Optional ``name`` is
    also a full replacement: omitting it CLEARS the group's name, so resend
    the current name to keep it. Surrounding spaces are trimmed by the
    server; a non-empty name must be unique among the member's groups
    (409 Conflict on duplicate).
    """

    subtrader_ids: list[str] = Field(min_length=1)
    name: str | None = Field(default=None, max_length=128)

    model_config = {"extra": "forbid"}


class GetSettlementPricesResponse(BaseModel):
    """Response from GET /margin/settlement_prices.

    Values are settlement (mark) prices in **centicents** (1 USD = 10,000).
    """

    settlement_prices: dict[str, int]

    model_config = {"extra": "allow"}


def _require_nonzero_quantity(value: int) -> int:
    if value == 0:
        raise ValueError("quantity must be non-zero")
    return value


def _require_nonzero_quantity_fp(value: Decimal) -> Decimal:
    if value == 0:
        raise ValueError("quantity_fp must be non-zero")
    return value


def _require_positive_price(value: Decimal) -> Decimal:
    if value <= 0:
        raise ValueError(f"price must be positive (got {value})")
    return value


class EstimatePortfolioMaintenanceMarginPosition(BaseModel):
    """One hypothetical position in an estimate-maintenance-margin request.

    Provide ``quantity`` (whole contracts) or ``quantity_fp`` (fixed-point
    string). At least one size field is required.
    """

    market_ticker: str
    quantity: Annotated[int, AfterValidator(_require_nonzero_quantity)] | None = None
    quantity_fp: Annotated[FixedPointCount, AfterValidator(_require_nonzero_quantity_fp)] | None = (
        None
    )
    price: Annotated[DollarDecimal, AfterValidator(_require_positive_price)]

    model_config = {"extra": "forbid"}

    @model_validator(mode="after")
    def _require_size(self) -> EstimatePortfolioMaintenanceMarginPosition:
        if self.quantity is None and self.quantity_fp is None:
            raise ValueError("a position must have a size")
        return self


ClearingTypeLiteral = Literal["FCM", "SelfClearing"]
"""Clearing arrangement whose margin rules to apply on an estimate request."""


class EstimatePortfolioMaintenanceMarginRequest(BaseModel):
    """Body for POST /margin/estimate_maintenance_margin."""

    asset_class: AssetClassLiteral
    positions: list[EstimatePortfolioMaintenanceMarginPosition] = Field(
        min_length=1, max_length=500
    )
    date: datetime.date | None = None
    clearing_type: ClearingTypeLiteral | None = None

    model_config = {"extra": "forbid"}


class EstimatePortfolioMaintenanceMarginResponse(BaseModel):
    """Response from POST /margin/estimate_maintenance_margin."""

    maintenance_margin_fp: DollarDecimal | None = None
    base_margin_fp: DollarDecimal | None = None
    hvar_fp: DollarDecimal | None = None
    apc_fp: DollarDecimal | None = None
    funding_addon_fp: DollarDecimal | None = None
    liquidation_addon_fp: DollarDecimal | None = None

    model_config = {"extra": "allow"}


class CreateMarginFcmApiKeyRequest(BaseModel):
    """Body for POST /fcm/margin/api_keys."""

    name: str
    public_key: str
    fcm_subtrader_id: str

    model_config = {"extra": "forbid"}


class CreateMarginFcmApiKeyResponse(BaseModel):
    """Response from POST /fcm/margin/api_keys."""

    api_key_id: str
    warning: str | None = None

    model_config = {"extra": "allow"}


class GenerateMarginFcmApiKeyRequest(BaseModel):
    """Body for POST /fcm/margin/api_keys/generate."""

    name: str
    fcm_subtrader_id: str

    model_config = {"extra": "forbid"}


class GenerateMarginFcmApiKeyResponse(BaseModel):
    """Response from POST /fcm/margin/api_keys/generate."""

    api_key_id: str
    private_key: SecretStr
    warning: str | None = None

    model_config = {"extra": "allow"}


class MarginFcmApiKey(BaseModel):
    """One FCM-bound margin API key."""

    api_key_id: str
    name: str
    fcm_subtrader_id: str

    model_config = {"extra": "allow"}


class ListMarginFcmApiKeysResponse(BaseModel):
    """Response from GET /fcm/margin/api_keys."""

    api_keys: list[MarginFcmApiKey]

    model_config = {"extra": "allow"}


class MaintenanceMarginMatrix(BaseModel):
    """One scenario-return matrix used in maintenance-margin metadata."""

    market_tickers: list[str]
    returns: list[list[float]]

    model_config = {"extra": "allow"}


class MaintenanceMarginMatrices(BaseModel):
    """HVaR / APC / AUG / funding matrices for an asset class."""

    hvar: MaintenanceMarginMatrix | None = None
    apc: MaintenanceMarginMatrix | None = None
    aug: MaintenanceMarginMatrix | None = None
    funding: MaintenanceMarginMatrix | None = None

    model_config = {"extra": "allow"}


class MaintenanceMarginLiquidationConfig(BaseModel):
    """Liquidation-margin parameters for one market."""

    market_ticker: str
    market_impact_volatility: float
    market_impact_coefficient: float
    market_impact_exponent: float
    market_impact_forecasted_volume: float
    spread_rate: float

    model_config = {"extra": "allow"}


class GetMaintenanceMarginMetadataResponse(BaseModel):
    """Response from GET /margin/estimate_maintenance_margin/metadata."""

    asset_class: AssetClassLiteral
    base_tail_percentile: float
    funding_tail_percentile: float
    matrices: MaintenanceMarginMatrices
    liquidation_configs: list[MaintenanceMarginLiquidationConfig]
    subgroups: list[list[str]]

    model_config = {"extra": "allow"}


class MarketFundingEstimate(BaseModel):
    """Per-market funding estimate on a subtrader or group breakdown."""

    quantity_centicount: int
    funding_amount_centicents: int
    funding_amount_fp: DollarDecimal | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class FundingEstimate(BaseModel):
    """Funding amount plus optional per-market position breakdown."""

    funding_amount_centicents: int

    funding_amount_fp: DollarDecimal | None = None
    positions: dict[str, MarketFundingEstimate] | None = None

    model_config = {"extra": "allow", "populate_by_name": True}


class AssetClassFundingEstimate(BaseModel):
    """Next-funding estimate for one asset class, with optional breakdowns."""

    user_breakdown: FundingEstimate
    omitted_subtrader_count: int
    omitted_group_count: int
    next_funding_time: AwareDatetime
    subtrader_breakdowns: dict[str, FundingEstimate] | None = None
    group_breakdowns: dict[str, FundingEstimate] | None = None

    model_config = {"extra": "allow"}


class GetFundingEstimateByAssetClassResponse(BaseModel):
    """Response from GET /margin/funding_estimate_by_asset_class."""

    estimates: dict[str, AssetClassFundingEstimate]

    model_config = {"extra": "allow"}


class GetMarginFundingScheduleResponse(BaseModel):
    """Response from GET /margin/funding_schedule."""

    schedule: str

    model_config = {"extra": "allow"}


class MemberFundingPayment(FundingPaymentDetail):
    """Spec ``MemberFundingPayment`` — obligation funding row plus settlement time."""

    settlement_execution_time: AwareDatetime


class GetMemberFundingPaymentsResponse(BaseModel):
    """Response from GET /margin/funding_payments."""

    payments: list[MemberFundingPayment]
    cursor: str | None = None

    model_config = {"extra": "allow"}
