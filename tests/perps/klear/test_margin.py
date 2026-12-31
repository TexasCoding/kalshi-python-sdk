"""Tests for the Klear (SCM) margin endpoints (#400).

Covers the SCM margin surface (including ``*_all`` paginators and paged
obligation-detail routes) on both ``KlearClient`` and ``AsyncKlearClient``.
The clients carry Bearer credentials (see the conftest fixtures), so the Klear
resource base injects the ``Authorization: Bearer`` header on every request —
there is no client-side un-logged-in guard; an invalid token surfaces as a
server 401.

Money-typing invariants under test: every ``*_centicents`` field is a plain
``int``. Where the spec also sends a ``*_fp`` dollar string, that value is a
separate optional ``DollarDecimal`` (``None`` when the key is absent). There
is no aliasing: ``model_dump(by_alias=True)`` keeps both names. The withdraw
POST body wire shape is ``{"amount": "500.00"}`` (plus optional ``mfa_code``).
POST is never retried. The withdrawal POST path is
``/margin/settlement_balance_withdrawal``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, get_args

import httpx
import pytest
import respx
from pydantic import BaseModel, ValidationError

from kalshi.errors import (
    KalshiAuthError,
    KalshiConflictError,
    KalshiError,
    KalshiServerError,
    KalshiValidationError,
)
from kalshi.perps.klear import AsyncKlearClient, KlearClient, KlearConfig
from kalshi.perps.klear.models.margin import (
    AssetClassLiteral,
    CorporateActionPaymentDetail,
    FundingEstimate,
    FundingPaymentDetail,
    GetGuarantyFundBalanceResponse,
    GetSettlementBalanceResponse,
    GetSettlementBalanceWithdrawalResponse,
    GetSettlementEstimateByAssetClassResponse,
    GuarantyFundPoolBalance,
    MarginReport,
    MarketFundingEstimate,
    MarketSettlementEstimate,
    MemberFundingPayment,
    ObligationEntry,
    ObligationReceiveInfo,
    SettlementBalanceHistoryEntry,
    SettlementCollateralBalance,
    SettlementCollateralBalanceDelta,
    SettlementDetail,
    SettlementEstimate,
    WithdrawSettlementBalanceRequest,
)

BASE = "https://demo-api.kalshi.co/klear-api/v1"

ALL_REPORT_TYPES = [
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


# --------------------------------------------------------------------------- #
# Fixtures / builders
# --------------------------------------------------------------------------- #


@pytest.fixture
def auth_klear_client(klear_client: KlearClient) -> KlearClient:
    """A ``KlearClient`` carrying Bearer credentials (from the conftest fixture)."""
    return klear_client


@pytest.fixture
def auth_async_klear_client(async_klear_client: AsyncKlearClient) -> AsyncKlearClient:
    """An ``AsyncKlearClient`` carrying Bearer credentials."""
    return async_klear_client


def _report(report_type: str = "trade_audit") -> dict[str, object]:
    return {
        "report_type": report_type,
        "url": "https://example.com/presigned/report.csv",
        "date": "2026-06-01",
        "created_ts": "2026-06-01T12:00:00Z",
        "is_end_of_day": True,
    }


def _settlement_detail(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "sd1",
        "market_ticker": "BTC-PERP",
        "subtrader_id": "st1",
        "position_quantity_fp": "1.25",
        "pnl_centicents": -200,
        "total_fees_centicents": 100,
        "total_amount_centicents": -300,
    }
    base.update(overrides)
    return base


def _funding_payment(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "fp1",
        "market_ticker": "BTC-PERP",
        "subtrader_id": "st1",
        "funding_time": "2026-06-01T00:00:00Z",
        "position_quantity_fp": "2.00",
        "notional_value_centicents": 100000,
        "funding_amount_centicents": -50,
    }
    base.update(overrides)
    return base


def _corporate_action_payment(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "cap1",
        "type": "cash_dividend",
        "ca_id": "ca-1",
        "market_id": "00000000-0000-0000-0000-000000000001",
        "market_ticker": "AAPL-PERP",
        "asset_class": "Equities",
        "subtrader_id": "st1",
        "position_quantity_fp": "1.25",
        "post_position_quantity_fp": "2.50",
        "payment_amount_centicents": 400,
        "payment_time": "2026-06-01T12:00:00Z",
        "settlement_execution_time": "2026-06-01T16:00:00Z",
        "created_ts": "2026-06-01T16:00:01Z",
    }
    base.update(overrides)
    return base


def _obligation(amount: int = -12345) -> dict[str, object]:
    return {
        "id": "ob1",
        "user_id": "u1",
        "amount_centicents": amount,
        "fees_centicents": 100,
        "maintenance_margin_centicents": 50,
        "pnl_centicents": -200,
        "execution_time": "2026-06-01T00:00:00Z",
        "last_updated_ts": "2026-06-01T01:00:00Z",
        "asset_class": "Crypto",
        "corporate_action_payments": [],
        "receives": [
            {
                "id": "r1",
                "type": "wire",
                "amount_centicents": 5000,
                "external_reference": "EXT-1",
                "created_ts": "2026-06-01T00:30:00Z",
            }
        ],
        "settlement_details": [_settlement_detail()],
        "maintenance_margin_details": [
            {
                "id": "mm1",
                "subtrader_id": "",
                "maintenance_margin_centicents": 50,
                "maintenance_margin_delta_centicents": 10,
            }
        ],
        "funding_payments": [_funding_payment()],
    }


def _estimate() -> dict[str, int]:
    return {
        "variation_margin_centicents": 1000,
        "total_fees_centicents": 200,
        "maintenance_margin_delta_centicents": 30,
        "maintenance_margin_required_centicents": 400,
        "total_amount_centicents": 1630,
    }


def _balance_history_entry() -> dict[str, object]:
    return {
        "balance_delta_centicents": -500,
        "locked_balance_delta_centicents": 500,
        "reason": "withdrawal_initiated",
        "business_transaction_id": "btx-1",
        "created_ts": "2026-06-01T00:00:00Z",
    }


# --------------------------------------------------------------------------- #
# margin_reports
# --------------------------------------------------------------------------- #


class TestMarginReports:
    @respx.mock
    def test_happy_one_per_report_type(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/reports").mock(
            return_value=httpx.Response(
                200, json={"reports": [_report(rt) for rt in ALL_REPORT_TYPES]}
            )
        )
        resp = auth_klear_client.margin.margin_reports(
            start_date="2026-05-01", end_date="2026-06-01"
        )
        assert [r.report_type for r in resp.reports] == ALL_REPORT_TYPES
        first = resp.reports[0]
        assert isinstance(first, MarginReport)
        # date is datetime.date, created_ts is an aware datetime.
        assert first.date.isoformat() == "2026-06-01"
        assert first.created_ts.tzinfo is not None
        params = route.calls.last.request.url.params
        assert params["start_date"] == "2026-05-01"
        assert params["end_date"] == "2026-06-01"
        auth_klear_client.close()

    @respx.mock
    def test_empty_reports_array(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/reports").mock(
            return_value=httpx.Response(200, json={"reports": []})
        )
        resp = auth_klear_client.margin.margin_reports(
            start_date="2026-05-01", end_date="2026-06-01"
        )
        assert resp.reports == []
        auth_klear_client.close()

    @respx.mock
    def test_null_reports_coerced_to_empty(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/reports").mock(
            return_value=httpx.Response(200, json={"reports": None})
        )
        resp = auth_klear_client.margin.margin_reports(
            start_date="2026-05-01", end_date="2026-06-01"
        )
        assert resp.reports == []
        auth_klear_client.close()

    @respx.mock
    def test_rejects_malformed_or_inverted_dates_client_side(
        self, auth_klear_client: KlearClient
    ) -> None:
        # Date-range guard rejects bad/inverted ranges at the SDK boundary,
        # before any HTTP — clearer than an opaque server 400.
        route = respx.get(f"{BASE}/margin/reports").mock(
            return_value=httpx.Response(200, json={"reports": []})
        )
        with pytest.raises(ValueError, match="YYYY-MM-DD"):
            auth_klear_client.margin.margin_reports(start_date="nope", end_date="2026-06-01")
        with pytest.raises(ValueError, match="on or after"):
            auth_klear_client.margin.margin_reports(start_date="2026-06-02", end_date="2026-06-01")
        # #409: fromisoformat is lenient — reject non-canonical forms that would
        # otherwise be forwarded raw to a server expecting strict YYYY-MM-DD.
        with pytest.raises(ValueError, match="canonical YYYY-MM-DD"):
            auth_klear_client.margin.margin_reports(start_date="20260501", end_date="2026-06-01")
        with pytest.raises(ValueError, match="canonical YYYY-MM-DD"):
            auth_klear_client.margin.margin_reports(start_date="2026-05-01", end_date="2026-W22-1")
        assert not route.called
        auth_klear_client.close()

    @respx.mock
    async def test_async_happy(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/reports").mock(
            return_value=httpx.Response(200, json={"reports": [_report()]})
        )
        resp = await auth_async_klear_client.margin.margin_reports(
            start_date="2026-05-01", end_date="2026-06-01"
        )
        assert resp.reports[0].report_type == "trade_audit"
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# active_obligations
# --------------------------------------------------------------------------- #


class TestActiveObligations:
    @respx.mock
    def test_happy_list(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/active_obligations").mock(
            return_value=httpx.Response(
                200,
                json={"obligations": [_obligation(amount=-99999), _obligation(amount=5000)]},
            )
        )
        resp = auth_klear_client.margin.active_obligations()
        assert len(resp.obligations) == 2
        assert all(isinstance(o, ObligationEntry) for o in resp.obligations)
        assert resp.obligations[0].amount_centicents == -99999
        assert isinstance(resp.obligations[0].amount_centicents, int)
        assert not isinstance(resp.obligations[0].amount_centicents, bool)
        assert resp.obligations[0].amount_fp is None
        assert resp.obligations[0].asset_class == "Crypto"
        assert resp.obligations[0].settlement_details[0].position_quantity_fp == Decimal("1.25")
        assert resp.obligations[0].settlement_details[0].pnl_fp is None
        assert resp.obligations[0].funding_payments[0].funding_amount_centicents == -50
        assert resp.obligations[0].funding_payments[0].funding_amount_fp is None
        assert resp.obligations[0].execution_time.tzinfo is not None
        auth_klear_client.close()

    @respx.mock
    def test_401_maps_to_auth_error(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/active_obligations").mock(
            return_value=httpx.Response(401, json={"code": "unauthorized", "message": "no"})
        )
        with pytest.raises(KalshiAuthError):
            auth_klear_client.margin.active_obligations()
        auth_klear_client.close()

    @respx.mock
    def test_null_obligations_coerces_to_empty(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/active_obligations").mock(
            return_value=httpx.Response(200, json={"obligations": None})
        )
        resp = auth_klear_client.margin.active_obligations()
        assert resp.obligations == []
        auth_klear_client.close()

    @respx.mock
    async def test_async_happy(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/active_obligations").mock(
            return_value=httpx.Response(200, json={"obligations": [_obligation()]})
        )
        resp = await auth_async_klear_client.margin.active_obligations()
        assert len(resp.obligations) == 1
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# settlement_estimate_by_asset_class (spec v3.24.0)
# --------------------------------------------------------------------------- #


class TestSettlementEstimateByAssetClass:
    @respx.mock
    def test_happy(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_estimate_by_asset_class").mock(
            return_value=httpx.Response(
                200,
                json={
                    "estimates": {
                        "Crypto": {
                            "next_runtime": "2026-06-02T00:00:00Z",
                            "user_breakdown": _estimate(),
                            "subtrader_breakdowns": {"st1": _estimate()},
                            "prev_settlement_prices": {"BTC-PERP": 5000},
                            "omitted_subtrader_count": 2,
                        }
                    },
                    "settlement_balance_centicents": 123456,
                },
            )
        )
        resp = auth_klear_client.margin.settlement_estimate_by_asset_class()
        assert resp.settlement_balance_centicents == 123456
        assert isinstance(resp.settlement_balance_centicents, int)
        assert resp.settlement_balance_fp is None
        crypto = resp.estimates["Crypto"]
        assert crypto.next_runtime.tzinfo is not None
        assert crypto.user_breakdown is not None
        assert crypto.user_breakdown.total_amount_centicents == 1630
        assert crypto.user_breakdown.total_amount_fp is None
        assert crypto.subtrader_breakdowns is not None
        assert crypto.subtrader_breakdowns["st1"].variation_margin_centicents == 1000
        assert crypto.subtrader_breakdowns["st1"].variation_margin_fp is None
        assert crypto.prev_settlement_prices == {"BTC-PERP": 5000}
        assert crypto.omitted_subtrader_count == 2
        auth_klear_client.close()

    @respx.mock
    def test_optional_breakdowns_omitted(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_estimate_by_asset_class").mock(
            return_value=httpx.Response(
                200,
                json={
                    "estimates": {"Crypto": {"next_runtime": "2026-06-02T00:00:00Z"}},
                    "settlement_balance_centicents": 0,
                },
            )
        )
        resp = auth_klear_client.margin.settlement_estimate_by_asset_class()
        crypto = resp.estimates["Crypto"]
        assert crypto.user_breakdown is None
        assert crypto.subtrader_breakdowns is None
        assert crypto.prev_settlement_prices is None
        assert crypto.omitted_subtrader_count is None
        auth_klear_client.close()

    @respx.mock
    async def test_async_happy(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_estimate_by_asset_class").mock(
            return_value=httpx.Response(
                200,
                json={
                    "estimates": {"Crypto": {"next_runtime": "2026-06-02T00:00:00Z"}},
                    "settlement_balance_centicents": 7,
                },
            )
        )
        resp = await auth_async_klear_client.margin.settlement_estimate_by_asset_class()
        assert resp.settlement_balance_centicents == 7
        await auth_async_klear_client.close()

    def test_session_avg_price_fp_optional(self) -> None:
        from decimal import Decimal

        from kalshi.perps.klear.models.margin import MarketSettlementEstimate

        bare = MarketSettlementEstimate(
            quantity_centicount=1,
            variation_margin_centicents=2,
            notional_value_centicents=3,
        )
        assert bare.session_avg_price_fp is None
        assert bare.variation_margin_fp is None
        assert bare.notional_value_fp is None
        parsed = MarketSettlementEstimate.model_validate(
            {
                "quantity_centicount": 1,
                "variation_margin_centicents": 2,
                "notional_value_centicents": 3,
                "session_avg_price_fp": "123.4500",
            }
        )
        assert parsed.session_avg_price_fp == Decimal("123.4500")


# --------------------------------------------------------------------------- #
# obligation_history / obligation_history_all
# --------------------------------------------------------------------------- #


class TestObligationHistory:
    @respx.mock
    def test_happy_page_with_cursor(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": "2026-06-01T00:00:00Z"}
            )
        )
        page = auth_klear_client.margin.obligation_history(limit=10)
        assert len(page.items) == 1
        assert page.cursor == "2026-06-01T00:00:00Z"
        assert page.has_next is True
        auth_klear_client.close()

    @respx.mock
    def test_all_paginates_two_pages(self, auth_klear_client: KlearClient) -> None:
        responses = [
            httpx.Response(
                200, json={"obligations": [_obligation(), _obligation()], "cursor": "CUR2"}
            ),
            httpx.Response(200, json={"obligations": [_obligation()], "cursor": ""}),
        ]
        route = respx.get(f"{BASE}/margin/obligation_history").mock(side_effect=responses)
        items = list(auth_klear_client.margin.obligation_history_all())
        assert len(items) == 3
        # The cursor from page 1 is forwarded as the page-2 query param.
        assert route.calls[1].request.url.params["cursor"] == "CUR2"
        auth_klear_client.close()

    def test_limit_over_max_raises_before_http(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(ValueError):
            auth_klear_client.margin.obligation_history(limit=101)
        auth_klear_client.close()

    @respx.mock
    def test_cursor_loop_guard(self, auth_klear_client: KlearClient) -> None:
        # Server keeps returning the same cursor -> the paginator loop-guard fires.
        respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": "STUCK"}
            )
        )
        with pytest.raises(KalshiError):
            list(auth_klear_client.margin.obligation_history_all())
        auth_klear_client.close()

    @respx.mock
    async def test_async_all_paginates(self, auth_async_klear_client: AsyncKlearClient) -> None:
        responses = [
            httpx.Response(200, json={"obligations": [_obligation()], "cursor": "C"}),
            httpx.Response(200, json={"obligations": [_obligation()], "cursor": ""}),
        ]
        respx.get(f"{BASE}/margin/obligation_history").mock(side_effect=responses)
        items = [o async for o in auth_async_klear_client.margin.obligation_history_all()]
        assert len(items) == 2
        await auth_async_klear_client.close()

    @respx.mock
    def test_settlement_window_sent_on_wire(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": ""}
            )
        )
        auth_klear_client.margin.obligation_history(
            settlement_start_ts="2026-01-01T00:00:00Z",
            settlement_end_ts="2026-01-31T23:59:59Z",
        )
        params = route.calls[0].request.url.params
        assert params["settlement_start_ts"] == "2026-01-01T00:00:00Z"
        assert params["settlement_end_ts"] == "2026-01-31T23:59:59Z"
        start = datetime(2026, 2, 1, tzinfo=UTC)
        end = datetime(2026, 2, 28, tzinfo=UTC)
        auth_klear_client.margin.obligation_history(
            settlement_start_ts=start, settlement_end_ts=end
        )
        params = route.calls[1].request.url.params
        assert params["settlement_start_ts"] == start.isoformat()
        assert params["settlement_end_ts"] == end.isoformat()
        auth_klear_client.close()

    @respx.mock
    def test_settlement_window_omitted_when_none(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": ""}
            )
        )
        auth_klear_client.margin.obligation_history()
        params = route.calls[0].request.url.params
        assert "settlement_start_ts" not in params
        assert "settlement_end_ts" not in params
        auth_klear_client.close()

    @respx.mock
    def test_all_settlement_window_sent_on_wire(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": ""}
            )
        )
        list(
            auth_klear_client.margin.obligation_history_all(
                settlement_start_ts="2026-01-01T00:00:00Z",
                settlement_end_ts="2026-01-31T23:59:59Z",
            )
        )
        params = route.calls[0].request.url.params
        assert params["settlement_start_ts"] == "2026-01-01T00:00:00Z"
        assert params["settlement_end_ts"] == "2026-01-31T23:59:59Z"
        list(auth_klear_client.margin.obligation_history_all())
        params = route.calls[1].request.url.params
        assert "settlement_start_ts" not in params
        assert "settlement_end_ts" not in params
        auth_klear_client.close()

    @respx.mock
    async def test_async_settlement_window_sent_on_wire(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        route = respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": ""}
            )
        )
        await auth_async_klear_client.margin.obligation_history(
            settlement_start_ts="2026-01-01T00:00:00Z",
            settlement_end_ts="2026-01-31T23:59:59Z",
        )
        params = route.calls[0].request.url.params
        assert params["settlement_start_ts"] == "2026-01-01T00:00:00Z"
        assert params["settlement_end_ts"] == "2026-01-31T23:59:59Z"
        await auth_async_klear_client.margin.obligation_history()
        params = route.calls[1].request.url.params
        assert "settlement_start_ts" not in params
        assert "settlement_end_ts" not in params
        await auth_async_klear_client.close()

    @respx.mock
    async def test_async_all_settlement_window_sent_on_wire(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        route = respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(
                200, json={"obligations": [_obligation()], "cursor": ""}
            )
        )
        items = [
            o
            async for o in auth_async_klear_client.margin.obligation_history_all(
                settlement_start_ts="2026-01-01T00:00:00Z",
                settlement_end_ts="2026-01-31T23:59:59Z",
            )
        ]
        assert len(items) == 1
        params = route.calls[0].request.url.params
        assert params["settlement_start_ts"] == "2026-01-01T00:00:00Z"
        assert params["settlement_end_ts"] == "2026-01-31T23:59:59Z"
        items = [o async for o in auth_async_klear_client.margin.obligation_history_all()]
        assert len(items) == 1
        params = route.calls[1].request.url.params
        assert "settlement_start_ts" not in params
        assert "settlement_end_ts" not in params
        await auth_async_klear_client.close()

    @respx.mock
    def test_settlement_window_server_4xx_raises(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "bad window"})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.obligation_history(
                settlement_start_ts="2026-01-01T00:00:00Z"
            )
        auth_klear_client.close()

    @respx.mock
    async def test_async_settlement_window_server_4xx_raises(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        respx.get(f"{BASE}/margin/obligation_history").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "bad window"})
        )
        with pytest.raises(KalshiValidationError):
            await auth_async_klear_client.margin.obligation_history(
                settlement_end_ts="2026-01-31T23:59:59Z"
            )
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# obligation detail pages (settlement / MM / funding)
# --------------------------------------------------------------------------- #


class TestObligationDetailPages:
    @respx.mock
    def test_settlement_details_page(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/settlement_details").mock(
            return_value=httpx.Response(
                200,
                json={
                    "settlement_details": [_settlement_detail()],
                    "cursor": "c1",
                },
            )
        )
        page = auth_klear_client.margin.settlement_details("ob1", limit=10)
        assert len(page.items) == 1
        assert page.items[0].position_quantity_fp == Decimal("1.25")
        assert page.cursor == "c1"
        auth_klear_client.close()

    @respx.mock
    def test_settlement_details_all_paginates(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/settlement_details").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "settlement_details": [_settlement_detail(id="sd1")],
                        "cursor": "c1",
                    },
                ),
                httpx.Response(
                    200,
                    json={
                        "settlement_details": [_settlement_detail(id="sd2")],
                    },
                ),
            ]
        )
        items = list(auth_klear_client.margin.settlement_details_all("ob1"))
        assert [i.id for i in items] == ["sd1", "sd2"]
        auth_klear_client.close()

    @respx.mock
    def test_maintenance_margin_details_page(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/maintenance_margin_details").mock(
            return_value=httpx.Response(
                200,
                json={
                    "maintenance_margin_details": [
                        {
                            "id": "mm1",
                            "subtrader_id": "st1",
                            "maintenance_margin_centicents": 50,
                            "maintenance_margin_delta_centicents": 10,
                        }
                    ]
                },
            )
        )
        page = auth_klear_client.margin.maintenance_margin_details("ob1")
        assert len(page.items) == 1
        assert page.items[0].maintenance_margin_centicents == 50
        auth_klear_client.close()

    @respx.mock
    def test_funding_payments_page(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/funding_payments").mock(
            return_value=httpx.Response(
                200,
                json={"funding_payments": [_funding_payment()]},
            )
        )
        page = auth_klear_client.margin.funding_payments("ob1")
        assert len(page.items) == 1
        assert page.items[0].funding_amount_centicents == -50
        assert page.items[0].position_quantity_fp == Decimal("2.00")
        auth_klear_client.close()

    @respx.mock
    def test_detail_limit_over_max_raises_before_http(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(ValueError):
            auth_klear_client.margin.settlement_details("ob1", limit=1001)
        auth_klear_client.close()

    @respx.mock
    async def test_async_funding_payments(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/funding_payments").mock(
            return_value=httpx.Response(
                200,
                json={"funding_payments": [_funding_payment(id="fp-async")]},
            )
        )
        page = await auth_async_klear_client.margin.funding_payments("ob1")
        assert page.items[0].id == "fp-async"
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# corporate_action_payments
# --------------------------------------------------------------------------- #


class TestCorporateActionPayments:
    @respx.mock
    def test_page_parses_payment(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/obligations/ob1/corporate_action_payments").mock(
            return_value=httpx.Response(
                200,
                json={
                    "corporate_action_payments": [
                        _corporate_action_payment(
                            pre_split_price_centicents=68000,
                            post_split_price_centicents=34000,
                        )
                    ],
                    "cursor": "c1",
                },
            )
        )
        page = auth_klear_client.margin.corporate_action_payments("ob1", limit=10, cursor="prev")
        row = page.items[0]
        assert row.asset_class == "Equities"
        assert row.position_quantity_fp == Decimal("1.25")
        assert row.post_position_quantity_fp == Decimal("2.50")
        assert row.payment_amount_centicents == 400
        assert isinstance(row.payment_amount_centicents, int)
        assert not isinstance(row.payment_amount_centicents, bool)
        assert row.payment_amount_fp is None
        assert row.pre_split_price_centicents == 68000
        assert row.post_split_price_centicents == 34000
        assert row.payment_time is not None
        assert row.payment_time.tzinfo is not None
        assert page.cursor == "c1"
        params = route.calls[0].request.url.params
        assert params["limit"] == "10"
        assert params["cursor"] == "prev"
        auth_klear_client.close()

    @respx.mock
    def test_limit_over_max_raises_before_http(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/obligations/ob1/corporate_action_payments").mock(
            return_value=httpx.Response(200, json={"corporate_action_payments": []})
        )
        with pytest.raises(ValueError):
            auth_klear_client.margin.corporate_action_payments("ob1", limit=1001)
        assert not route.called
        auth_klear_client.close()

    def test_rejects_unknown_asset_class_and_missing_payments(self) -> None:
        from kalshi.perps.klear.models.margin import CorporateActionPaymentDetail

        with pytest.raises(ValidationError):
            CorporateActionPaymentDetail.model_validate(
                _corporate_action_payment(asset_class="Bonds")
            )
        payload = _obligation()
        del payload["corporate_action_payments"]
        with pytest.raises(ValidationError):
            ObligationEntry.model_validate(payload)

    @respx.mock
    def test_null_payment_time_and_paginator(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/corporate_action_payments").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "corporate_action_payments": [
                            _corporate_action_payment(payment_time=None, type="split")
                        ],
                        "cursor": "c1",
                    },
                ),
                httpx.Response(200, json={"corporate_action_payments": []}),
            ]
        )
        rows = list(auth_klear_client.margin.corporate_action_payments_all("ob1"))
        assert len(rows) == 1
        assert rows[0].payment_time is None
        assert rows[0].type == "split"
        assert rows[0].exchange_ts is None
        assert rows[0].pre_split_price_centicents is None
        auth_klear_client.close()

    def test_obligation_new_asset_classes_and_truncated_flag(self) -> None:
        bare = ObligationEntry.model_validate(_obligation())
        assert bare.corporate_action_payments == []
        assert bare.corporate_action_payments_truncated is None
        nulled = _obligation() | {"corporate_action_payments": None}
        assert ObligationEntry.model_validate(nulled).corporate_action_payments == []
        for asset_class in ("Crypto", "Equities", "Metals", "Indices", "Energy", "FX"):
            parsed = ObligationEntry.model_validate(
                _obligation()
                | {
                    "asset_class": asset_class,
                    "corporate_action_payments": [_corporate_action_payment(payment_time=None)],
                    "corporate_action_payments_truncated": True,
                }
            )
            assert parsed.asset_class == asset_class
            assert parsed.corporate_action_payments_truncated is True
            assert parsed.corporate_action_payments[0].payment_time is None
        with pytest.raises(ValidationError):
            ObligationEntry.model_validate(_obligation() | {"asset_class": "Bonds"})

    @respx.mock
    async def test_async_page(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/obligations/ob1/corporate_action_payments").mock(
            return_value=httpx.Response(
                200,
                json={"corporate_action_payments": [_corporate_action_payment(id="cap-async")]},
            )
        )
        page = await auth_async_klear_client.margin.corporate_action_payments("ob1")
        assert page.items[0].id == "cap-async"
        assert page.items[0].payment_amount_centicents == 400
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# settlement_balance
# --------------------------------------------------------------------------- #


class TestSettlementBalance:
    @respx.mock
    def test_happy(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "u1",
                    "balance_available_centicents": 1_000_000,
                    "locked_balance_centicents": 250_000,
                },
            )
        )
        resp = auth_klear_client.margin.settlement_balance()
        assert resp.balance_available_centicents == 1_000_000
        assert isinstance(resp.balance_available_centicents, int)
        assert not isinstance(resp.balance_available_centicents, bool)
        assert resp.balance_available_fp is None
        assert resp.locked_balance_centicents == 250_000
        assert isinstance(resp.locked_balance_centicents, int)
        assert resp.locked_balance_fp is None
        auth_klear_client.close()

    @respx.mock
    def test_locked_balance_absent(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance").mock(
            return_value=httpx.Response(
                200, json={"user_id": "u1", "balance_available_centicents": 5}
            )
        )
        resp = auth_klear_client.margin.settlement_balance()
        assert resp.locked_balance_centicents is None
        auth_klear_client.close()

    @respx.mock
    def test_403_maps_to_auth_error(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance").mock(
            return_value=httpx.Response(403, json={"code": "forbidden", "message": "no"})
        )
        with pytest.raises(KalshiAuthError):
            auth_klear_client.margin.settlement_balance()
        auth_klear_client.close()

    @respx.mock
    async def test_async_happy(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance").mock(
            return_value=httpx.Response(
                200, json={"user_id": "u1", "balance_available_centicents": 9}
            )
        )
        resp = await auth_async_klear_client.margin.settlement_balance()
        assert resp.balance_available_centicents == 9
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# guaranty_fund_balance
# --------------------------------------------------------------------------- #


class TestGuarantyFundBalance:
    @respx.mock
    def test_happy(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/guaranty_fund_balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "u1",
                    "amount_centicents": 123_456,
                    "updated_ts": "2026-06-01T00:00:00Z",
                },
            )
        )
        resp = auth_klear_client.margin.guaranty_fund_balance()
        assert resp.amount_centicents == 123_456
        assert isinstance(resp.amount_centicents, int)
        assert resp.updated_ts.tzinfo is not None
        assert resp.pools is None
        auth_klear_client.close()

    @respx.mock
    def test_zero_balance(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/guaranty_fund_balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "u1",
                    "amount_centicents": 0,
                    "updated_ts": "2026-06-01T00:00:00Z",
                },
            )
        )
        resp = auth_klear_client.margin.guaranty_fund_balance()
        assert resp.amount_centicents == 0
        auth_klear_client.close()

    @respx.mock
    async def test_async_happy(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/guaranty_fund_balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "user_id": "u1",
                    "amount_centicents": 1,
                    "updated_ts": "2026-06-01T00:00:00Z",
                },
            )
        )
        resp = await auth_async_klear_client.margin.guaranty_fund_balance()
        assert resp.amount_centicents == 1
        assert resp.pools is None
        await auth_async_klear_client.close()


class TestGuarantyFundPoolBalance:
    def _funded_pool(self) -> dict[str, object]:
        return {
            "instrument_type": "future",
            "amount_centicents": 80_000,
            "updated_ts": "2026-06-01T00:00:00Z",
        }

    def _unfunded_pool(self) -> dict[str, object]:
        return {
            "instrument_type": "swap",
            "amount_centicents": 0,
            "updated_ts": None,
        }

    def test_populated_pools(self) -> None:
        resp = GetGuarantyFundBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "amount_centicents": 80_000,
                "updated_ts": "2026-06-01T00:00:00Z",
                "pools": [self._funded_pool(), self._unfunded_pool()],
            }
        )
        assert resp.pools is not None
        assert len(resp.pools) == 2
        future, swap = resp.pools
        assert isinstance(future, GuarantyFundPoolBalance)
        assert future.instrument_type == "future"
        assert future.amount_centicents == 80_000
        assert future.updated_ts is not None
        assert future.updated_ts.tzinfo is not None
        assert swap.instrument_type == "swap"
        assert swap.amount_centicents == 0
        assert swap.updated_ts is None

    def test_unfunded_pool_null_updated_ts(self) -> None:
        pool = GuarantyFundPoolBalance.model_validate(self._unfunded_pool())
        assert pool.instrument_type == "swap"
        assert pool.amount_centicents == 0
        assert pool.updated_ts is None

    def test_omitted_pools_is_none(self) -> None:
        resp = GetGuarantyFundBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "amount_centicents": 0,
                "updated_ts": "2026-06-01T00:00:00Z",
            }
        )
        assert resp.pools is None

    def test_invalid_instrument_type_raises(self) -> None:
        with pytest.raises(ValidationError):
            GuarantyFundPoolBalance.model_validate(
                {
                    "instrument_type": "option",
                    "amount_centicents": 1,
                    "updated_ts": "2026-06-01T00:00:00Z",
                }
            )


# --------------------------------------------------------------------------- #
# settlement_balance_history / _all
# --------------------------------------------------------------------------- #


class TestSettlementBalanceHistory:
    @respx.mock
    def test_happy_page(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": "C1"}
            )
        )
        page = auth_klear_client.margin.settlement_balance_history(limit=100)
        assert len(page.items) == 1
        assert isinstance(page.items[0], SettlementBalanceHistoryEntry)
        assert page.items[0].balance_delta_centicents == -500
        assert isinstance(page.items[0].balance_delta_centicents, int)
        assert not isinstance(page.items[0].balance_delta_centicents, bool)
        assert page.items[0].balance_delta_fp is None
        assert page.items[0].locked_balance_delta_fp is None
        assert page.cursor == "C1"
        auth_klear_client.close()

    @respx.mock
    def test_all_paginates(self, auth_klear_client: KlearClient) -> None:
        responses = [
            httpx.Response(200, json={"entries": [_balance_history_entry()], "cursor": "NEXT"}),
            httpx.Response(200, json={"entries": [_balance_history_entry()], "cursor": ""}),
        ]
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(side_effect=responses)
        items = list(auth_klear_client.margin.settlement_balance_history_all())
        assert len(items) == 2
        assert route.calls[1].request.url.params["cursor"] == "NEXT"
        auth_klear_client.close()

    def test_limit_over_max_raises_before_http(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(ValueError):
            auth_klear_client.margin.settlement_balance_history(limit=501)
        auth_klear_client.close()

    @respx.mock
    def test_empty_entries(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(200, json={"entries": [], "cursor": ""})
        )
        page = auth_klear_client.margin.settlement_balance_history()
        assert page.items == []
        assert page.has_next is False
        auth_klear_client.close()

    @respx.mock
    async def test_async_all_paginates(self, auth_async_klear_client: AsyncKlearClient) -> None:
        responses = [
            httpx.Response(200, json={"entries": [_balance_history_entry()], "cursor": "C"}),
            httpx.Response(200, json={"entries": [_balance_history_entry()], "cursor": ""}),
        ]
        respx.get(f"{BASE}/margin/settlement_balance_history").mock(side_effect=responses)
        items = [e async for e in auth_async_klear_client.margin.settlement_balance_history_all()]
        assert len(items) == 2
        await auth_async_klear_client.close()

    @respx.mock
    def test_creation_window_sent_on_wire(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": ""}
            )
        )
        auth_klear_client.margin.settlement_balance_history(
            start_ts="2026-01-01T00:00:00Z",
            end_ts="2026-01-31T23:59:59Z",
        )
        params = route.calls[0].request.url.params
        assert params["start_ts"] == "2026-01-01T00:00:00Z"
        assert params["end_ts"] == "2026-01-31T23:59:59Z"
        start = datetime(2026, 2, 1, tzinfo=UTC)
        end = datetime(2026, 2, 28, tzinfo=UTC)
        auth_klear_client.margin.settlement_balance_history(start_ts=start, end_ts=end)
        params = route.calls[1].request.url.params
        assert params["start_ts"] == start.isoformat()
        assert params["end_ts"] == end.isoformat()
        auth_klear_client.close()

    @respx.mock
    def test_creation_window_omitted_when_none(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": ""}
            )
        )
        auth_klear_client.margin.settlement_balance_history()
        params = route.calls[0].request.url.params
        assert "start_ts" not in params
        assert "end_ts" not in params
        auth_klear_client.close()

    @respx.mock
    def test_all_creation_window_sent_on_wire(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": ""}
            )
        )
        list(
            auth_klear_client.margin.settlement_balance_history_all(
                start_ts="2026-01-01T00:00:00Z",
                end_ts="2026-01-31T23:59:59Z",
            )
        )
        params = route.calls[0].request.url.params
        assert params["start_ts"] == "2026-01-01T00:00:00Z"
        assert params["end_ts"] == "2026-01-31T23:59:59Z"
        list(auth_klear_client.margin.settlement_balance_history_all())
        params = route.calls[1].request.url.params
        assert "start_ts" not in params
        assert "end_ts" not in params
        auth_klear_client.close()

    @respx.mock
    async def test_async_creation_window_sent_on_wire(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": ""}
            )
        )
        await auth_async_klear_client.margin.settlement_balance_history(
            start_ts="2026-01-01T00:00:00Z",
            end_ts="2026-01-31T23:59:59Z",
        )
        params = route.calls[0].request.url.params
        assert params["start_ts"] == "2026-01-01T00:00:00Z"
        assert params["end_ts"] == "2026-01-31T23:59:59Z"
        await auth_async_klear_client.margin.settlement_balance_history()
        params = route.calls[1].request.url.params
        assert "start_ts" not in params
        assert "end_ts" not in params
        await auth_async_klear_client.close()

    @respx.mock
    async def test_async_all_creation_window_sent_on_wire(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(
                200, json={"entries": [_balance_history_entry()], "cursor": ""}
            )
        )
        items = [
            e
            async for e in auth_async_klear_client.margin.settlement_balance_history_all(
                start_ts="2026-01-01T00:00:00Z",
                end_ts="2026-01-31T23:59:59Z",
            )
        ]
        assert len(items) == 1
        params = route.calls[0].request.url.params
        assert params["start_ts"] == "2026-01-01T00:00:00Z"
        assert params["end_ts"] == "2026-01-31T23:59:59Z"
        items = [
            e async for e in auth_async_klear_client.margin.settlement_balance_history_all()
        ]
        assert len(items) == 1
        params = route.calls[1].request.url.params
        assert "start_ts" not in params
        assert "end_ts" not in params
        await auth_async_klear_client.close()

    @respx.mock
    def test_creation_window_server_4xx_raises(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "bad window"})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.settlement_balance_history(start_ts="2026-01-01T00:00:00Z")
        auth_klear_client.close()

    @respx.mock
    async def test_async_creation_window_server_4xx_raises(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_history").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "bad window"})
        )
        with pytest.raises(KalshiValidationError):
            await auth_async_klear_client.margin.settlement_balance_history(
                end_ts="2026-01-31T23:59:59Z"
            )
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# withdraw_settlement_balance
# --------------------------------------------------------------------------- #


class TestWithdrawSettlementBalance:
    @respx.mock
    def test_happy_wire_shape(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(200, json={"id": "wd-1"})
        )
        resp = auth_klear_client.margin.withdraw_settlement_balance(amount="500.00")
        assert resp.id == "wd-1"
        # Body is exactly {"amount": "500.00"} — DollarDecimal dollar-string,
        # by_alias, NOT centicents.
        body = json.loads(route.calls.last.request.content)
        assert body == {"amount": "500.00"}
        auth_klear_client.close()

    @respx.mock
    def test_mfa_code_serialized_when_set(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(200, json={"id": "wd-mfa"})
        )
        resp = auth_klear_client.margin.withdraw_settlement_balance(
            amount="500.00", mfa_code="123456"
        )
        assert resp.id == "wd-mfa"
        body = json.loads(route.calls.last.request.content)
        assert body == {"amount": "500.00", "mfa_code": "123456"}
        auth_klear_client.close()

    def test_forbid_extra_field(self) -> None:
        with pytest.raises(ValidationError):
            WithdrawSettlementBalanceRequest(amount="5", bogus=1)  # type: ignore[call-arg]

    @respx.mock
    def test_rejects_non_positive_amount_client_side(self, auth_klear_client: KlearClient) -> None:
        # Security: a non-positive withdrawal must be rejected at construction,
        # BEFORE any HTTP reaches the real-money endpoint (mirrors OrderPrice).
        route = respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(200, json={"id": "should-not-happen"})
        )
        for bad in ("0.00", "-500.00"):
            with pytest.raises(ValidationError):
                auth_klear_client.margin.withdraw_settlement_balance(amount=bad)
        assert not route.called  # no request was ever issued
        auth_klear_client.close()

    @respx.mock
    def test_server_400_on_valid_amount_maps(self, auth_klear_client: KlearClient) -> None:
        # A positive amount the server rejects (e.g. insufficient funds) maps cleanly.
        respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "insufficient funds"})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.withdraw_settlement_balance(amount="500.00")
        auth_klear_client.close()

    @respx.mock
    def test_post_not_retried(self) -> None:
        route = respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(503, json={"code": "x", "message": "down"})
        )
        client = KlearClient(
            admin_user_id="test-admin",
            access_token="test-token",
            config=KlearConfig.demo(max_retries=3),
        )
        with pytest.raises(KalshiServerError):
            client.margin.withdraw_settlement_balance(amount="100.00")
        # POST is never retried even on a retryable 503.
        assert route.call_count == 1
        client.close()

    @respx.mock
    async def test_async_happy_wire_shape(self, auth_async_klear_client: AsyncKlearClient) -> None:
        route = respx.post(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(200, json={"id": "wd-2"})
        )
        resp = await auth_async_klear_client.margin.withdraw_settlement_balance(amount="12.34")
        assert resp.id == "wd-2"
        body = json.loads(route.calls.last.request.content)
        assert body == {"amount": "12.34"}
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# settlement_balance_withdrawal
# --------------------------------------------------------------------------- #


class TestSettlementBalanceWithdrawal:
    @pytest.mark.parametrize("status", ["pending", "processing", "processed", "failed"])
    @respx.mock
    def test_happy_per_status(self, auth_klear_client: KlearClient, status: str) -> None:
        route = respx.get(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(
                200,
                json={
                    "id": "wd-1",
                    "amount": "500.00",
                    "status": status,
                    "created_ts": "2026-06-01T00:00:00Z",
                },
            )
        )
        resp = auth_klear_client.margin.settlement_balance_withdrawal(id="wd-1")
        assert isinstance(resp, GetSettlementBalanceWithdrawalResponse)
        # amount is a DollarDecimal (dollar string -> Decimal), NOT centicents.
        assert resp.amount == Decimal("500.00")
        assert isinstance(resp.amount, Decimal)
        assert resp.status == status
        assert route.calls.last.request.url.params["id"] == "wd-1"
        auth_klear_client.close()

    @respx.mock
    def test_400_missing_id(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(400, json={"code": "bad", "message": "missing id"})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.settlement_balance_withdrawal(id="missing")
        auth_klear_client.close()

    @respx.mock
    async def test_async_failed_status(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_balance_withdrawal").mock(
            return_value=httpx.Response(
                200,
                json={
                    "id": "wd-9",
                    "amount": "10.00",
                    "status": "failed",
                    "created_ts": "2026-06-01T00:00:00Z",
                },
            )
        )
        resp = await auth_async_klear_client.margin.settlement_balance_withdrawal(id="wd-9")
        assert resp.status == "failed"
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# Subtrader groups
# --------------------------------------------------------------------------- #


class TestSubtraderGroups:
    @respx.mock
    def test_list_subtrader_groups(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/fcm/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200,
                json={
                    "groups": [
                        {
                            "group_id": "11111111-1111-1111-1111-111111111111",
                            "member_subtrader_ids": ["st-a", "st-b"],
                        }
                    ]
                },
            )
        )
        resp = auth_klear_client.margin.list_subtrader_groups()
        assert len(resp.groups) == 1
        assert resp.groups[0].group_id == "11111111-1111-1111-1111-111111111111"
        assert resp.groups[0].member_subtrader_ids == ["st-a", "st-b"]
        assert resp.groups[0].name is None
        auth_klear_client.close()

    @respx.mock
    def test_create_subtrader_group(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/fcm/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        resp = auth_klear_client.margin.create_subtrader_group(subtrader_ids=["st-a", "st-b"])
        assert resp.group_id == "22222222-2222-2222-2222-222222222222"
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-a", "st-b"]}
        # Bearer injected
        assert "Authorization" in route.calls[0].request.headers
        auth_klear_client.close()

    @respx.mock
    def test_create_sends_name_when_set(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/fcm/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        auth_klear_client.margin.create_subtrader_group(
            subtrader_ids=["st-a", "st-b"], name="desk"
        )
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-a", "st-b"],
            "name": "desk",
        }
        auth_klear_client.close()

    @respx.mock
    def test_update_subtrader_group(self, auth_klear_client: KlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/fcm/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        auth_klear_client.margin.update_subtrader_group(gid, subtrader_ids=["st-c"])
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-c"]}
        auth_klear_client.close()

    @respx.mock
    def test_update_sends_name_when_set(self, auth_klear_client: KlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/fcm/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        auth_klear_client.margin.update_subtrader_group(
            gid, subtrader_ids=["st-c"], name="desk"
        )
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-c"],
            "name": "desk",
        }
        auth_klear_client.close()

    @respx.mock
    def test_delete_subtrader_group(self, auth_klear_client: KlearClient) -> None:
        gid = "44444444-4444-4444-4444-444444444444"
        route = respx.delete(f"{BASE}/fcm/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        auth_klear_client.margin.delete_subtrader_group(gid)
        assert route.called
        auth_klear_client.close()

    def test_create_requires_args(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(TypeError, match="create_subtrader_group"):
            auth_klear_client.margin.create_subtrader_group()
        auth_klear_client.close()

    def test_create_request_rejects_empty_list(self) -> None:
        from kalshi.perps.klear.models.margin import CreateMarginSubtraderGroupRequest

        with pytest.raises(ValidationError):
            CreateMarginSubtraderGroupRequest(subtrader_ids=[])

    def test_name_max_length(self) -> None:
        from kalshi.perps.klear.models.margin import (
            CreateMarginSubtraderGroupRequest,
            UpdateMarginSubtraderGroupRequest,
        )

        CreateMarginSubtraderGroupRequest(subtrader_ids=["st-a"], name="x" * 128)
        with pytest.raises(ValidationError):
            CreateMarginSubtraderGroupRequest(subtrader_ids=["st-a"], name="x" * 129)
        with pytest.raises(ValidationError):
            UpdateMarginSubtraderGroupRequest(subtrader_ids=["st-a"], name="x" * 129)

    def test_unknown_field_rejected(self) -> None:
        from kalshi.perps.klear.models.margin import (
            CreateMarginSubtraderGroupRequest,
            UpdateMarginSubtraderGroupRequest,
        )

        with pytest.raises(ValidationError):
            CreateMarginSubtraderGroupRequest(subtrader_ids=["st-a"], extra="nope")  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            UpdateMarginSubtraderGroupRequest(subtrader_ids=["st-a"], extra="nope")  # type: ignore[call-arg]

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_create_with_name(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        route = respx.post(f"{BASE}/fcm/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        await auth_async_klear_client.margin.create_subtrader_group(
            subtrader_ids=["st-a"], name="desk"
        )
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-a"],
            "name": "desk",
        }
        await auth_async_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_update_omits_name(
        self, auth_async_klear_client: AsyncKlearClient
    ) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/fcm/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        await auth_async_klear_client.margin.update_subtrader_group(
            gid, subtrader_ids=["st-c"]
        )
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-c"]}
        await auth_async_klear_client.close()


class TestSelfClearingSubtraderGroups:
    @respx.mock
    def test_list(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200,
                json={
                    "groups": [
                        {
                            "group_id": "11111111-1111-1111-1111-111111111111",
                            "member_subtrader_ids": ["st-a", "st-b"],
                            "name": "desk",
                        },
                        {
                            "group_id": "55555555-5555-5555-5555-555555555555",
                            "member_subtrader_ids": ["st-c"],
                        },
                    ]
                },
            )
        )
        resp = auth_klear_client.margin.list_self_clearing_subtrader_groups()
        assert len(resp.groups) == 2
        assert resp.groups[0].name == "desk"
        assert resp.groups[1].name is None
        auth_klear_client.close()

    @respx.mock
    def test_create_with_name(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        resp = auth_klear_client.margin.create_self_clearing_subtrader_group(
            subtrader_ids=["st-a", "st-b"], name="desk"
        )
        assert resp.group_id == "22222222-2222-2222-2222-222222222222"
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-a", "st-b"],
            "name": "desk",
        }
        auth_klear_client.close()

    @respx.mock
    def test_create_omits_name_when_unset(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        auth_klear_client.margin.create_self_clearing_subtrader_group(
            subtrader_ids=["st-a", "st-b"]
        )
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-a", "st-b"]}
        auth_klear_client.close()

    @respx.mock
    def test_create_409(self, auth_klear_client: KlearClient) -> None:
        respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(409, json={"error": {"code": "duplicate"}})
        )
        with pytest.raises(KalshiConflictError):
            auth_klear_client.margin.create_self_clearing_subtrader_group(
                subtrader_ids=["st-a"], name="desk"
            )
        auth_klear_client.close()

    def test_create_requires_subtrader_ids(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(TypeError, match="create_self_clearing_subtrader_group"):
            auth_klear_client.margin.create_self_clearing_subtrader_group()
        auth_klear_client.close()

    def test_create_request_plus_kwargs_raises(self, auth_klear_client: KlearClient) -> None:
        from kalshi.perps.klear.models.margin import CreateMarginSubtraderGroupRequest

        with pytest.raises(TypeError, match=r"Pass either `request=\.\.\.` or"):
            auth_klear_client.margin.create_self_clearing_subtrader_group(
                request=CreateMarginSubtraderGroupRequest(subtrader_ids=["st-a"]),
                subtrader_ids=["st-a"],
            )
        auth_klear_client.close()

    @respx.mock
    def test_update(self, auth_klear_client: KlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        result = auth_klear_client.margin.update_self_clearing_subtrader_group(
            gid, subtrader_ids=["st-c"], name="desk"
        )
        assert result is None
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-c"],
            "name": "desk",
        }
        auth_klear_client.close()

    @respx.mock
    def test_update_omits_name_when_unset(self, auth_klear_client: KlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        auth_klear_client.margin.update_self_clearing_subtrader_group(
            gid, subtrader_ids=["st-c"]
        )
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-c"]}
        auth_klear_client.close()

    @respx.mock
    def test_update_409(self, auth_klear_client: KlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        respx.put(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(409, json={"error": {"code": "duplicate"}})
        )
        with pytest.raises(KalshiConflictError):
            auth_klear_client.margin.update_self_clearing_subtrader_group(
                gid, subtrader_ids=["st-c"], name="desk"
            )
        auth_klear_client.close()

    def test_update_requires_subtrader_ids(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(TypeError, match="update_self_clearing_subtrader_group"):
            auth_klear_client.margin.update_self_clearing_subtrader_group("gid")
        auth_klear_client.close()

    def test_update_request_plus_kwargs_raises(self, auth_klear_client: KlearClient) -> None:
        from kalshi.perps.klear.models.margin import UpdateMarginSubtraderGroupRequest

        with pytest.raises(TypeError, match=r"Pass either `request=\.\.\.` or"):
            auth_klear_client.margin.update_self_clearing_subtrader_group(
                "gid",
                request=UpdateMarginSubtraderGroupRequest(subtrader_ids=["st-a"]),
                name="desk",
            )
        auth_klear_client.close()

    @respx.mock
    def test_delete_returns_none(self, auth_klear_client: KlearClient) -> None:
        gid = "44444444-4444-4444-4444-444444444444"
        route = respx.delete(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        result = auth_klear_client.margin.delete_self_clearing_subtrader_group(gid)
        assert result is None
        assert route.called
        auth_klear_client.close()

    @respx.mock
    def test_create_not_retried_on_503(self) -> None:
        route = respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(503, json={"code": "x", "message": "down"})
        )
        client = KlearClient(
            admin_user_id="test-admin",
            access_token="test-token",
            config=KlearConfig.demo(max_retries=3),
        )
        with pytest.raises(KalshiServerError):
            client.margin.create_self_clearing_subtrader_group(subtrader_ids=["st-a"])
        assert route.call_count == 1
        client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_list(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(200, json={"groups": []})
        )
        resp = await auth_async_klear_client.margin.list_self_clearing_subtrader_groups()
        assert resp.groups == []
        await auth_async_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_create(self, auth_async_klear_client: AsyncKlearClient) -> None:
        route = respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(
                200, json={"group_id": "22222222-2222-2222-2222-222222222222"}
            )
        )
        resp = await auth_async_klear_client.margin.create_self_clearing_subtrader_group(
            subtrader_ids=["st-a"], name="desk"
        )
        assert resp.group_id == "22222222-2222-2222-2222-222222222222"
        assert json.loads(route.calls[0].request.content) == {
            "subtrader_ids": ["st-a"],
            "name": "desk",
        }
        await auth_async_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_update(self, auth_async_klear_client: AsyncKlearClient) -> None:
        gid = "33333333-3333-3333-3333-333333333333"
        route = respx.put(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        result = await auth_async_klear_client.margin.update_self_clearing_subtrader_group(
            gid, subtrader_ids=["st-c"]
        )
        assert result is None
        assert json.loads(route.calls[0].request.content) == {"subtrader_ids": ["st-c"]}
        await auth_async_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_delete(self, auth_async_klear_client: AsyncKlearClient) -> None:
        gid = "44444444-4444-4444-4444-444444444444"
        route = respx.delete(f"{BASE}/margin/subtrader_groups/{gid}").mock(
            return_value=httpx.Response(200, json={})
        )
        result = await auth_async_klear_client.margin.delete_self_clearing_subtrader_group(gid)
        assert result is None
        assert route.called
        await auth_async_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_create_409(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.post(f"{BASE}/margin/subtrader_groups").mock(
            return_value=httpx.Response(409, json={"error": {"code": "duplicate"}})
        )
        with pytest.raises(KalshiConflictError):
            await auth_async_klear_client.margin.create_self_clearing_subtrader_group(
                subtrader_ids=["st-a"], name="desk"
            )
        await auth_async_klear_client.close()


class TestSettlementPrices:
    @respx.mock
    def test_happy(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/settlement_prices").mock(
            return_value=httpx.Response(200, json={"settlement_prices": {"BTC-PERP": 650000000}})
        )
        resp = auth_klear_client.margin.settlement_prices(
            asset_class="Crypto",
            settlement_time="2026-08-28T16:00:00Z",
        )
        assert resp.settlement_prices["BTC-PERP"] == 650000000
        q = dict(route.calls[0].request.url.params)
        assert q["asset_class"] == "Crypto"
        assert q["settlement_time"] == "2026-08-28T16:00:00Z"
        auth_klear_client.close()

    @respx.mock
    def test_empty_map(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_prices").mock(
            return_value=httpx.Response(200, json={"settlement_prices": {}})
        )
        resp = auth_klear_client.margin.settlement_prices(
            asset_class="Crypto", settlement_time="2026-08-28T16:00:00Z"
        )
        assert resp.settlement_prices == {}
        auth_klear_client.close()

    @respx.mock
    def test_400_maps(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/settlement_prices").mock(
            return_value=httpx.Response(400, json={"error": {"code": "bad_time"}})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.settlement_prices(asset_class="Crypto", settlement_time="nope")
        auth_klear_client.close()


class TestEstimateMaintenanceMargin:
    @respx.mock
    def test_kwargs(self, auth_klear_client: KlearClient) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        route = respx.post(f"{BASE}/margin/estimate_maintenance_margin").mock(
            return_value=httpx.Response(200, json={"maintenance_margin_fp": "1234.5600"})
        )
        pos = EstimatePortfolioMaintenanceMarginPosition(
            market_ticker="BTC-PERP",
            quantity=2,
            price=Decimal("6.8000"),
        )
        resp = auth_klear_client.margin.estimate_maintenance_margin(
            asset_class="Crypto", positions=[pos]
        )
        assert resp.maintenance_margin_fp == Decimal("1234.5600")
        body = json.loads(route.calls[0].request.content)
        assert body["asset_class"] == "Crypto"
        assert body["positions"][0]["quantity"] == 2
        assert "quantity_fp" not in body["positions"][0]
        assert body["positions"][0]["price"] == "6.8000"
        auth_klear_client.close()

    @respx.mock
    def test_quantity_fp_only(self, auth_klear_client: KlearClient) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        route = respx.post(f"{BASE}/margin/estimate_maintenance_margin").mock(
            return_value=httpx.Response(200, json={"maintenance_margin_fp": "1234.5600"})
        )
        pos = EstimatePortfolioMaintenanceMarginPosition(
            market_ticker="BTC-PERP",
            quantity_fp=Decimal("0.25"),
            price=Decimal("6.8000"),
        )
        auth_klear_client.margin.estimate_maintenance_margin(
            asset_class="Crypto", positions=[pos]
        )
        body = json.loads(route.calls[0].request.content)
        assert "quantity" not in body["positions"][0]
        assert body["positions"][0]["quantity_fp"] == "0.25"
        assert body["positions"][0]["price"] == "6.8000"
        auth_klear_client.close()

    def test_neither_quantity_raises(self) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        with pytest.raises(ValidationError):
            EstimatePortfolioMaintenanceMarginPosition(
                market_ticker="BTC-PERP", price=Decimal("1.00")
            )

    def test_rejects_zero_quantity_fp(self) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        with pytest.raises(ValidationError):
            EstimatePortfolioMaintenanceMarginPosition(
                market_ticker="BTC-PERP", quantity_fp="0", price=Decimal("1.00")
            )

    def test_rejects_zero_quantity(self) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        with pytest.raises(ValidationError):
            EstimatePortfolioMaintenanceMarginPosition(
                market_ticker="BTC-PERP", quantity=0, price=Decimal("1.00")
            )

    def test_rejects_nonpositive_price(self) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        with pytest.raises(ValidationError):
            EstimatePortfolioMaintenanceMarginPosition(
                market_ticker="BTC-PERP", quantity=1, price=Decimal("0")
            )

    def test_requires_args(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(TypeError, match="estimate_maintenance_margin"):
            auth_klear_client.margin.estimate_maintenance_margin()
        auth_klear_client.close()

    def test_accepts_expanded_asset_class(self) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
            EstimatePortfolioMaintenanceMarginRequest,
        )

        position = EstimatePortfolioMaintenanceMarginPosition(
            market_ticker="CL-PERP",
            quantity=1,
            price=Decimal("70.0000"),
        )
        request = EstimatePortfolioMaintenanceMarginRequest(
            asset_class="Energy",
            positions=[position],
        )
        assert request.asset_class == "Energy"
        fx = EstimatePortfolioMaintenanceMarginRequest(asset_class="FX", positions=[position])
        assert fx.asset_class == "FX"
        with pytest.raises(ValidationError):
            EstimatePortfolioMaintenanceMarginRequest(asset_class="Bonds", positions=[position])

    @respx.mock
    @pytest.mark.asyncio
    async def test_async(self, auth_async_klear_client: AsyncKlearClient) -> None:
        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        respx.post(f"{BASE}/margin/estimate_maintenance_margin").mock(
            return_value=httpx.Response(200, json={})
        )
        resp = await auth_async_klear_client.margin.estimate_maintenance_margin(
            asset_class="Crypto",
            positions=[
                EstimatePortfolioMaintenanceMarginPosition(
                    market_ticker="BTC-PERP",
                    quantity=-1,
                    price=Decimal("6.8000"),
                )
            ],
        )
        assert resp.maintenance_margin_fp is None
        await auth_async_klear_client.close()


class TestMarginReportMonthlyStatement:
    def test_parses_monthly_statement(self) -> None:
        report = MarginReport.model_validate(_report(report_type="monthly_statement"))
        assert report.report_type == "monthly_statement"


class TestMarginReportSnapshotTs:
    def test_parses_optional_snapshot_ts(self) -> None:
        report = MarginReport.model_validate(
            {
                **_report(),
                "snapshot_ts": "2026-06-01T12:00:00Z",
            }
        )
        assert report.snapshot_ts is not None
        assert report.is_end_of_day is True

    def test_omitted_snapshot_ts(self) -> None:
        report = MarginReport.model_validate(_report())
        assert report.snapshot_ts is None


class TestMemberFundingPayments:
    @respx.mock
    def test_happy(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/funding_payments").mock(
            return_value=httpx.Response(
                200,
                json={
                    "payments": [
                        {
                            "id": "p1",
                            "market_ticker": "BTC-PERP",
                            "subtrader_id": "user_desk1",
                            "funding_time": "2026-09-01T16:00:00Z",
                            "position_quantity_fp": "1.25",
                            "notional_value_centicents": 10000,
                            "funding_amount_centicents": -50,
                            "settlement_execution_time": "2026-09-01T16:05:00Z",
                        }
                    ]
                },
            )
        )
        page = auth_klear_client.margin.member_funding_payments(funding_time="2026-09-01T16:00:00Z")
        assert len(page.items) == 1
        assert page.items[0].market_ticker == "BTC-PERP"
        assert page.items[0].settlement_execution_time is not None
        assert dict(route.calls[0].request.url.params)["funding_time"] == ("2026-09-01T16:00:00Z")
        auth_klear_client.close()

    @respx.mock
    def test_400_maps(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/funding_payments").mock(
            return_value=httpx.Response(400, json={"error": {"code": "bad_time"}})
        )
        with pytest.raises(KalshiValidationError):
            auth_klear_client.margin.member_funding_payments(funding_time="nope")
        auth_klear_client.close()


class TestFcmApiKeys:
    @respx.mock
    def test_list(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/fcm/margin/api_keys").mock(
            return_value=httpx.Response(
                200,
                json={
                    "api_keys": [
                        {
                            "api_key_id": "k-1",
                            "name": "desk",
                            "fcm_subtrader_id": "user_desk1",
                        }
                    ]
                },
            )
        )
        resp = auth_klear_client.margin.list_fcm_api_keys(fcm_subtrader_id="user_desk1")
        assert resp.api_keys[0].api_key_id == "k-1"
        assert dict(route.calls[0].request.url.params) == {"fcm_subtrader_id": "user_desk1"}
        auth_klear_client.close()

    @respx.mock
    def test_create(self, auth_klear_client: KlearClient) -> None:
        route = respx.post(f"{BASE}/fcm/margin/api_keys").mock(
            return_value=httpx.Response(201, json={"api_key_id": "k-new"})
        )
        resp = auth_klear_client.margin.create_fcm_api_key(
            name="desk", public_key="-----BEGIN PUBLIC KEY-----", fcm_subtrader_id="user_desk1"
        )
        assert resp.api_key_id == "k-new"
        body = json.loads(route.calls[0].request.content)
        assert body["fcm_subtrader_id"] == "user_desk1"
        auth_klear_client.close()

    def test_create_requires_args(self, auth_klear_client: KlearClient) -> None:
        with pytest.raises(TypeError, match="create_fcm_api_key"):
            auth_klear_client.margin.create_fcm_api_key()
        auth_klear_client.close()

    @respx.mock
    def test_generate(self, auth_klear_client: KlearClient) -> None:
        respx.post(f"{BASE}/fcm/margin/api_keys/generate").mock(
            return_value=httpx.Response(
                201,
                json={"api_key_id": "k-gen", "private_key": "-----BEGIN PRIVATE KEY-----"},
            )
        )
        resp = auth_klear_client.margin.generate_fcm_api_key(
            name="desk", fcm_subtrader_id="user_desk1"
        )
        assert resp.api_key_id == "k-gen"
        assert resp.private_key.get_secret_value().startswith("-----BEGIN")
        auth_klear_client.close()

    @respx.mock
    def test_delete(self, auth_klear_client: KlearClient) -> None:
        route = respx.delete(f"{BASE}/fcm/margin/api_keys/k-1").mock(
            return_value=httpx.Response(204)
        )
        auth_klear_client.margin.delete_fcm_api_key("k-1")
        assert route.called
        auth_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_list(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/fcm/margin/api_keys").mock(
            return_value=httpx.Response(200, json={"api_keys": []})
        )
        resp = await auth_async_klear_client.margin.list_fcm_api_keys()
        assert resp.api_keys == []
        await auth_async_klear_client.close()


class TestEstimateOptionalFields:
    @respx.mock
    def test_sends_date_and_clearing_type(self, auth_klear_client: KlearClient) -> None:
        import datetime

        from kalshi.perps.klear.models.margin import (
            EstimatePortfolioMaintenanceMarginPosition,
        )

        route = respx.post(f"{BASE}/margin/estimate_maintenance_margin").mock(
            return_value=httpx.Response(
                200,
                json={
                    "maintenance_margin_fp": "10.0000",
                    "base_margin_fp": "8.0000",
                    "hvar_fp": "7.0000",
                    "apc_fp": "8.0000",
                    "funding_addon_fp": "1.0000",
                    "liquidation_addon_fp": "1.0000",
                },
            )
        )
        resp = auth_klear_client.margin.estimate_maintenance_margin(
            asset_class="Crypto",
            positions=[
                EstimatePortfolioMaintenanceMarginPosition(
                    market_ticker="BTC-PERP", quantity=1, price=Decimal("6.8000")
                )
            ],
            date=datetime.date(2026, 9, 1),
            clearing_type="FCM",
        )
        body = json.loads(route.calls[0].request.content)
        assert body["date"] == "2026-09-01"
        assert body["clearing_type"] == "FCM"
        assert resp.base_margin_fp == Decimal("8.0000")
        auth_klear_client.close()


class TestMaintenanceMarginMetadata:
    @respx.mock
    def test_forwards_query_and_parses(self, auth_klear_client: KlearClient) -> None:
        import datetime

        route = respx.get(f"{BASE}/margin/estimate_maintenance_margin/metadata").mock(
            return_value=httpx.Response(
                200,
                json={
                    "asset_class": "Crypto",
                    "base_tail_percentile": 0.01,
                    "funding_tail_percentile": 0.05,
                    "matrices": {"hvar": {"market_tickers": ["BTC-PERP"], "returns": [[-0.1]]}},
                    "liquidation_configs": [
                        {
                            "market_ticker": "BTC-PERP",
                            "market_impact_volatility": 0.2,
                            "market_impact_coefficient": 0.3,
                            "market_impact_exponent": 0.5,
                            "market_impact_forecasted_volume": 1.0,
                            "spread_rate": 0.01,
                        }
                    ],
                    "subgroups": [["BTC-PERP"]],
                },
            )
        )
        resp = auth_klear_client.margin.estimate_maintenance_margin_metadata(
            asset_class="Crypto", date=datetime.date(2026, 9, 20)
        )
        assert dict(route.calls[0].request.url.params) == {
            "asset_class": "Crypto",
            "date": "2026-09-20",
        }
        assert resp.asset_class == "Crypto"
        assert resp.matrices.hvar is not None
        assert resp.matrices.hvar.market_tickers == ["BTC-PERP"]
        auth_klear_client.close()


class TestFundingEstimateAndSchedule:
    @respx.mock
    def test_funding_estimate_by_asset_class(self, auth_klear_client: KlearClient) -> None:
        respx.get(f"{BASE}/margin/funding_estimate_by_asset_class").mock(
            return_value=httpx.Response(
                200,
                json={
                    "estimates": {
                        "Crypto": {
                            "user_breakdown": {"funding_amount_centicents": 100},
                            "omitted_subtrader_count": 0,
                            "omitted_group_count": 0,
                            "next_funding_time": "2026-09-20T12:00:00Z",
                        }
                    }
                },
            )
        )
        resp = auth_klear_client.margin.funding_estimate_by_asset_class()
        assert resp.estimates["Crypto"].user_breakdown.funding_amount_centicents == 100
        assert isinstance(resp.estimates["Crypto"].user_breakdown.funding_amount_centicents, int)
        assert resp.estimates["Crypto"].user_breakdown.funding_amount_fp is None
        auth_klear_client.close()

    @respx.mock
    def test_funding_schedule(self, auth_klear_client: KlearClient) -> None:
        route = respx.get(f"{BASE}/margin/funding_schedule").mock(
            return_value=httpx.Response(200, json={"schedule": "0 */8 * * *"})
        )
        resp = auth_klear_client.margin.funding_schedule(asset_class="Crypto")
        assert resp.schedule == "0 */8 * * *"
        assert dict(route.calls[0].request.url.params)["asset_class"] == "Crypto"
        auth_klear_client.close()

    @respx.mock
    @pytest.mark.asyncio
    async def test_async_funding_schedule(self, auth_async_klear_client: AsyncKlearClient) -> None:
        respx.get(f"{BASE}/margin/funding_schedule").mock(
            return_value=httpx.Response(200, json={"schedule": "0 */8 * * *"})
        )
        resp = await auth_async_klear_client.margin.funding_schedule(asset_class="Crypto")
        assert resp.schedule == "0 */8 * * *"
        await auth_async_klear_client.close()


# --------------------------------------------------------------------------- #
# Additive optional *_fp dollar fields (no aliasing)
# --------------------------------------------------------------------------- #


def _receive_info_payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "r1",
        "type": "wire",
        "external_reference": "EXT-1",
        "created_ts": "2026-06-01T00:30:00Z",
    }
    base.update(overrides)
    return base


def _json_dump(model: object) -> dict[str, object]:
    """``by_alias`` serialization. With no aliases this still emits every name."""
    dumped = model.model_dump(by_alias=True, mode="json")  # type: ignore[attr-defined]
    assert isinstance(dumped, dict)
    return dumped


class TestAdditiveFpFields:
    """``*_centicents`` stays a plain ``int``. Each ``*_fp`` wire field is separate.

    A payload that sends only the old centicents name parses with ``*_fp is None``.
    A payload that sends both parses both. ``model_dump(by_alias=True)`` keeps
    both names. An ``*_fp`` key alone does not fill the centicents attribute.
    """

    def test_obligation_receive_info_centicents_only_and_both(self) -> None:
        old = ObligationReceiveInfo.model_validate(
            _receive_info_payload(amount_centicents=12345)
        )
        assert old.amount_centicents == 12345
        assert isinstance(old.amount_centicents, int)
        assert not isinstance(old.amount_centicents, bool)
        assert old.amount_fp is None
        old_dump = _json_dump(old)
        assert old_dump["amount_centicents"] == 12345
        assert old_dump["amount_fp"] is None

        both = ObligationReceiveInfo.model_validate(
            _receive_info_payload(amount_centicents=12345, amount_fp="1.234500")
        )
        assert both.amount_centicents == 12345
        assert isinstance(both.amount_centicents, int)
        assert both.amount_fp == Decimal("1.2345")
        dumped = _json_dump(both)
        assert dumped["amount_centicents"] == 12345
        assert dumped["amount_fp"] == "1.234500"

    def test_construct_by_python_name(self) -> None:
        info = ObligationReceiveInfo.model_validate(
            _receive_info_payload(amount_centicents=12345, amount_fp="1.234500")
        )
        by_name = ObligationReceiveInfo(
            id=info.id,
            type=info.type,
            amount_centicents=info.amount_centicents,
            amount_fp=info.amount_fp,
            external_reference=info.external_reference,
            created_ts=info.created_ts,
        )
        assert by_name.amount_centicents == 12345
        assert by_name.amount_fp == Decimal("1.2345")
        dumped = _json_dump(by_name)
        assert dumped["amount_centicents"] == 12345
        assert dumped["amount_fp"] == "1.234500"

    def test_fp_alone_does_not_fill_centicents(self) -> None:
        with pytest.raises(ValidationError):
            ObligationReceiveInfo.model_validate(_receive_info_payload(amount_fp="1.234500"))

    def test_settlement_detail_centicents_only_and_both(self) -> None:
        old = SettlementDetail.model_validate(_settlement_detail())
        assert old.pnl_centicents == -200
        assert isinstance(old.pnl_centicents, int)
        assert old.pnl_fp is None
        assert old.total_amount_centicents == -300
        assert old.total_amount_fp is None
        assert old.total_fees_centicents == 100

        both = SettlementDetail.model_validate(
            _settlement_detail(pnl_fp="-0.020000", total_amount_fp="-0.030000")
        )
        assert both.pnl_centicents == -200
        assert both.pnl_fp == Decimal("-0.02")
        assert both.total_amount_centicents == -300
        assert both.total_amount_fp == Decimal("-0.03")
        dumped = _json_dump(both)
        assert dumped["pnl_centicents"] == -200
        assert dumped["pnl_fp"] == "-0.020000"
        assert dumped["total_amount_centicents"] == -300
        assert dumped["total_amount_fp"] == "-0.030000"
        assert dumped["total_fees_centicents"] == 100

    def test_funding_payment_detail_centicents_only_and_both(self) -> None:
        old = FundingPaymentDetail.model_validate(_funding_payment())
        assert old.notional_value_centicents == 100000
        assert isinstance(old.notional_value_centicents, int)
        assert old.notional_value_fp is None
        assert old.funding_amount_centicents == -50
        assert old.funding_amount_fp is None

        both = FundingPaymentDetail.model_validate(
            _funding_payment(notional_value_fp="10.000000", funding_amount_fp="-0.005000")
        )
        assert both.notional_value_centicents == 100000
        assert both.notional_value_fp == Decimal("10")
        assert both.funding_amount_centicents == -50
        assert both.funding_amount_fp == Decimal("-0.005")
        dumped = _json_dump(both)
        assert dumped["notional_value_centicents"] == 100000
        assert dumped["notional_value_fp"] == "10.000000"
        assert dumped["funding_amount_centicents"] == -50
        assert dumped["funding_amount_fp"] == "-0.005000"

    def test_corporate_action_payment_centicents_only_and_both(self) -> None:
        old = CorporateActionPaymentDetail.model_validate(_corporate_action_payment())
        assert old.payment_amount_centicents == 400
        assert isinstance(old.payment_amount_centicents, int)
        assert old.payment_amount_fp is None
        assert old.withholding_fp is None
        assert old.withholding_rate_bps is None
        assert old.withholding_reason is None

        both = CorporateActionPaymentDetail.model_validate(
            _corporate_action_payment(payment_amount_fp="0.040000")
        )
        assert both.payment_amount_centicents == 400
        assert both.payment_amount_fp == Decimal("0.04")
        dumped = _json_dump(both)
        assert dumped["payment_amount_centicents"] == 400
        assert dumped["payment_amount_fp"] == "0.040000"

    def test_corporate_action_payment_withholding_fields(self) -> None:
        parsed = CorporateActionPaymentDetail.model_validate(
            _corporate_action_payment(
                withholding_fp="0.004000",
                withholding_rate_bps=100,
                withholding_reason="US withholding",
            )
        )
        assert parsed.withholding_fp == Decimal("0.004")
        assert parsed.withholding_rate_bps == 100
        assert parsed.withholding_reason == "US withholding"

    def test_obligation_entry_centicents_only_and_both(self) -> None:
        old = ObligationEntry.model_validate(_obligation())
        assert old.amount_centicents == -12345
        assert isinstance(old.amount_centicents, int)
        assert old.amount_fp is None
        assert old.pnl_centicents == -200
        assert old.pnl_fp is None
        assert old.obligation_type is None

        both = ObligationEntry.model_validate(
            _obligation(amount=12345) | {"amount_fp": "1.234500", "pnl_fp": "-0.020000"}
        )
        assert both.amount_centicents == 12345
        assert both.amount_fp == Decimal("1.2345")
        assert both.pnl_centicents == -200
        assert both.pnl_fp == Decimal("-0.02")
        dumped = _json_dump(both)
        assert dumped["amount_centicents"] == 12345
        assert dumped["amount_fp"] == "1.234500"
        assert dumped["pnl_centicents"] == -200
        assert dumped["pnl_fp"] == "-0.020000"

    def test_obligation_entry_obligation_type(self) -> None:
        parsed = ObligationEntry.model_validate(
            _obligation() | {"obligation_type": "settlement"}
        )
        assert parsed.obligation_type == "settlement"

    def test_market_settlement_estimate_centicents_only_and_both(self) -> None:
        centicents = {
            "quantity_centicount": 1,
            "variation_margin_centicents": 1000,
            "notional_value_centicents": 2000,
        }
        old = MarketSettlementEstimate.model_validate(centicents)
        assert old.variation_margin_centicents == 1000
        assert isinstance(old.variation_margin_centicents, int)
        assert old.variation_margin_fp is None
        assert old.notional_value_centicents == 2000
        assert old.notional_value_fp is None

        both = MarketSettlementEstimate.model_validate(
            centicents | {"variation_margin_fp": "0.100000", "notional_value_fp": "0.200000"}
        )
        assert both.variation_margin_centicents == 1000
        assert both.variation_margin_fp == Decimal("0.1")
        assert both.notional_value_centicents == 2000
        assert both.notional_value_fp == Decimal("0.2")
        dumped = _json_dump(both)
        assert dumped["variation_margin_centicents"] == 1000
        assert dumped["variation_margin_fp"] == "0.100000"
        assert dumped["notional_value_centicents"] == 2000
        assert dumped["notional_value_fp"] == "0.200000"

    def test_settlement_estimate_centicents_only_and_both(self) -> None:
        old = SettlementEstimate.model_validate(_estimate())
        assert old.total_amount_centicents == 1630
        assert isinstance(old.total_amount_centicents, int)
        assert old.total_amount_fp is None
        assert old.variation_margin_centicents == 1000
        assert old.variation_margin_fp is None
        # Fees and maintenance margin have no *_fp counterpart.
        assert old.total_fees_centicents == 200
        assert isinstance(old.total_fees_centicents, int)

        both = SettlementEstimate.model_validate(
            _estimate() | {"variation_margin_fp": "0.100000", "total_amount_fp": "0.163000"}
        )
        assert both.variation_margin_centicents == 1000
        assert both.variation_margin_fp == Decimal("0.1")
        assert both.total_amount_centicents == 1630
        assert both.total_amount_fp == Decimal("0.163")
        dumped = _json_dump(both)
        assert dumped["variation_margin_centicents"] == 1000
        assert dumped["variation_margin_fp"] == "0.100000"
        assert dumped["total_amount_centicents"] == 1630
        assert dumped["total_amount_fp"] == "0.163000"
        assert dumped["total_fees_centicents"] == 200

    def test_settlement_estimate_by_asset_class_centicents_only_and_both(self) -> None:
        old = GetSettlementEstimateByAssetClassResponse.model_validate(
            {"estimates": {}, "settlement_balance_centicents": 50}
        )
        assert old.settlement_balance_centicents == 50
        assert isinstance(old.settlement_balance_centicents, int)
        assert old.settlement_balance_fp is None

        both = GetSettlementEstimateByAssetClassResponse.model_validate(
            {
                "estimates": {},
                "settlement_balance_centicents": 50,
                "settlement_balance_fp": "0.005000",
            }
        )
        assert both.settlement_balance_centicents == 50
        assert both.settlement_balance_fp == Decimal("0.005")
        dumped = _json_dump(both)
        assert dumped["settlement_balance_centicents"] == 50
        assert dumped["settlement_balance_fp"] == "0.005000"

    def test_settlement_balance_centicents_only_and_both(self) -> None:
        old = GetSettlementBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "balance_available_centicents": 1_000_000,
                "locked_balance_centicents": 250_000,
            }
        )
        assert old.balance_available_centicents == 1_000_000
        assert isinstance(old.balance_available_centicents, int)
        assert old.balance_available_fp is None
        assert old.locked_balance_centicents == 250_000
        assert old.locked_balance_fp is None

        both = GetSettlementBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "balance_available_centicents": 1_000_000,
                "balance_available_fp": "100.000000",
                "locked_balance_centicents": 250_000,
                "locked_balance_fp": "25.000000",
            }
        )
        assert both.balance_available_centicents == 1_000_000
        assert both.balance_available_fp == Decimal("100")
        assert both.locked_balance_centicents == 250_000
        assert both.locked_balance_fp == Decimal("25")
        dumped = _json_dump(both)
        assert dumped["balance_available_centicents"] == 1_000_000
        assert dumped["balance_available_fp"] == "100.000000"
        assert dumped["locked_balance_centicents"] == 250_000
        assert dumped["locked_balance_fp"] == "25.000000"

    def test_settlement_balance_history_centicents_only_and_both(self) -> None:
        old = SettlementBalanceHistoryEntry.model_validate(_balance_history_entry())
        assert old.balance_delta_centicents == -500
        assert isinstance(old.balance_delta_centicents, int)
        assert old.balance_delta_fp is None
        assert old.locked_balance_delta_centicents == 500
        assert old.locked_balance_delta_fp is None

        both = SettlementBalanceHistoryEntry.model_validate(
            _balance_history_entry()
            | {"balance_delta_fp": "-0.050000", "locked_balance_delta_fp": "0.050000"}
        )
        assert both.balance_delta_centicents == -500
        assert both.balance_delta_fp == Decimal("-0.05")
        assert both.locked_balance_delta_centicents == 500
        assert both.locked_balance_delta_fp == Decimal("0.05")
        dumped = _json_dump(both)
        assert dumped["balance_delta_centicents"] == -500
        assert dumped["balance_delta_fp"] == "-0.050000"
        assert dumped["locked_balance_delta_centicents"] == 500
        assert dumped["locked_balance_delta_fp"] == "0.050000"

    def test_market_funding_estimate_centicents_only_and_both(self) -> None:
        old = MarketFundingEstimate.model_validate(
            {"quantity_centicount": 1, "funding_amount_centicents": -50}
        )
        assert old.funding_amount_centicents == -50
        assert isinstance(old.funding_amount_centicents, int)
        assert old.funding_amount_fp is None

        both = MarketFundingEstimate.model_validate(
            {
                "quantity_centicount": 1,
                "funding_amount_centicents": -50,
                "funding_amount_fp": "-0.005000",
            }
        )
        assert both.funding_amount_centicents == -50
        assert both.funding_amount_fp == Decimal("-0.005")
        dumped = _json_dump(both)
        assert dumped["funding_amount_centicents"] == -50
        assert dumped["funding_amount_fp"] == "-0.005000"

    def test_funding_estimate_centicents_only_and_both(self) -> None:
        old = FundingEstimate.model_validate({"funding_amount_centicents": 100})
        assert old.funding_amount_centicents == 100
        assert isinstance(old.funding_amount_centicents, int)
        assert old.funding_amount_fp is None

        both = FundingEstimate.model_validate(
            {"funding_amount_centicents": 100, "funding_amount_fp": "0.010000"}
        )
        assert both.funding_amount_centicents == 100
        assert both.funding_amount_fp == Decimal("0.01")
        dumped = _json_dump(both)
        assert dumped["funding_amount_centicents"] == 100
        assert dumped["funding_amount_fp"] == "0.010000"

    def test_member_funding_payment_inherits_separate_fp_fields(self) -> None:
        centicents = {
            "id": "p1",
            "market_ticker": "BTC-PERP",
            "subtrader_id": "user_desk1",
            "funding_time": "2026-09-01T16:00:00Z",
            "position_quantity_fp": "1.25",
            "notional_value_centicents": 10000,
            "funding_amount_centicents": -50,
            "settlement_execution_time": "2026-09-01T16:05:00Z",
        }
        old = MemberFundingPayment.model_validate(centicents)
        assert old.funding_amount_centicents == -50
        assert isinstance(old.funding_amount_centicents, int)
        assert old.funding_amount_fp is None
        assert old.notional_value_fp is None

        both = MemberFundingPayment.model_validate(
            centicents | {"notional_value_fp": "1.000000", "funding_amount_fp": "-0.005000"}
        )
        assert both.notional_value_centicents == 10000
        assert both.notional_value_fp == Decimal("1")
        assert both.funding_amount_centicents == -50
        assert both.funding_amount_fp == Decimal("-0.005")
        dumped = _json_dump(both)
        assert dumped["notional_value_centicents"] == 10000
        assert dumped["notional_value_fp"] == "1.000000"
        assert dumped["funding_amount_centicents"] == -50
        assert dumped["funding_amount_fp"] == "-0.005000"


# --------------------------------------------------------------------------- #
# Swaps settlement-balance fields, history instrument_type, AssetClass FX
# --------------------------------------------------------------------------- #


class TestSwapsSettlementBalanceAndInstrumentType:
    """New Klear settlement-balance swaps fields and history instrument_type."""

    def test_estimate_parses_swaps_fields(self) -> None:
        parsed = GetSettlementEstimateByAssetClassResponse.model_validate(
            {
                "estimates": {},
                "settlement_balance_centicents": 50,
                "settlement_balance_fp": "0.005000",
                "swaps_settlement_balance_centicents": 12_500,
                "swaps_settlement_balance_fp": "1.250000",
            }
        )
        assert parsed.swaps_settlement_balance_centicents == 12_500
        assert isinstance(parsed.swaps_settlement_balance_centicents, int)
        assert parsed.swaps_settlement_balance_fp == Decimal("1.25")
        dumped = _json_dump(parsed)
        assert dumped["swaps_settlement_balance_centicents"] == 12_500
        assert dumped["swaps_settlement_balance_fp"] == "1.250000"

    def test_balance_parses_swaps_fields(self) -> None:
        parsed = GetSettlementBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "balance_available_centicents": 1_000_000,
                "balance_available_fp": "100.000000",
                "locked_balance_centicents": 250_000,
                "locked_balance_fp": "25.000000",
                "swaps_balance_available_centicents": 80_000,
                "swaps_balance_available_fp": "8.000000",
                "swaps_locked_balance_centicents": 5_000,
                "swaps_locked_balance_fp": "0.500000",
            }
        )
        assert parsed.swaps_balance_available_centicents == 80_000
        assert isinstance(parsed.swaps_balance_available_centicents, int)
        assert parsed.swaps_balance_available_fp == Decimal("8")
        assert parsed.swaps_locked_balance_centicents == 5_000
        assert parsed.swaps_locked_balance_fp == Decimal("0.5")
        dumped = _json_dump(parsed)
        assert dumped["swaps_balance_available_centicents"] == 80_000
        assert dumped["swaps_balance_available_fp"] == "8.000000"
        assert dumped["swaps_locked_balance_centicents"] == 5_000
        assert dumped["swaps_locked_balance_fp"] == "0.500000"

    def test_history_instrument_type_future_and_swap(self) -> None:
        future = SettlementBalanceHistoryEntry.model_validate(
            _balance_history_entry() | {"instrument_type": "future"}
        )
        assert future.instrument_type == "future"
        swap = SettlementBalanceHistoryEntry.model_validate(
            _balance_history_entry() | {"instrument_type": "swap"}
        )
        assert swap.instrument_type == "swap"

    def test_non_numeric_swaps_centicents_raises(self) -> None:
        with pytest.raises(ValidationError):
            GetSettlementEstimateByAssetClassResponse.model_validate(
                {
                    "estimates": {},
                    "settlement_balance_centicents": 50,
                    "swaps_settlement_balance_centicents": "not-a-number",
                }
            )
        with pytest.raises(ValidationError):
            GetSettlementBalanceResponse.model_validate(
                {
                    "user_id": "u1",
                    "balance_available_centicents": 1,
                    "swaps_balance_available_centicents": "abc",
                }
            )
        with pytest.raises(ValidationError):
            GetSettlementBalanceResponse.model_validate(
                {
                    "user_id": "u1",
                    "balance_available_centicents": 1,
                    "swaps_locked_balance_centicents": "nope",
                }
            )

    def test_invalid_instrument_type_raises(self) -> None:
        with pytest.raises(ValidationError):
            SettlementBalanceHistoryEntry.model_validate(
                _balance_history_entry() | {"instrument_type": "option"}
            )

    def test_invalid_asset_class_still_rejected(self) -> None:
        with pytest.raises(ValidationError):
            ObligationEntry.model_validate(_obligation() | {"asset_class": "Bonds"})

    def test_older_payloads_omit_new_fields(self) -> None:
        estimate = GetSettlementEstimateByAssetClassResponse.model_validate(
            {"estimates": {}, "settlement_balance_centicents": 50}
        )
        assert estimate.swaps_settlement_balance_centicents is None
        assert estimate.swaps_settlement_balance_fp is None

        balance = GetSettlementBalanceResponse.model_validate(
            {"user_id": "u1", "balance_available_centicents": 1_000_000}
        )
        assert balance.locked_balance_centicents is None
        assert balance.locked_balance_fp is None
        assert balance.swaps_balance_available_centicents is None
        assert balance.swaps_balance_available_fp is None
        assert balance.swaps_locked_balance_centicents is None
        assert balance.swaps_locked_balance_fp is None

        history = SettlementBalanceHistoryEntry.model_validate(_balance_history_entry())
        assert history.instrument_type is None

    def test_fx_accepted_on_asset_class(self) -> None:
        assert "FX" in get_args(AssetClassLiteral)
        parsed = ObligationEntry.model_validate(_obligation() | {"asset_class": "FX"})
        assert parsed.asset_class == "FX"


# --------------------------------------------------------------------------- #
# Settlement collateral maps
# --------------------------------------------------------------------------- #


def _collateral_entry() -> dict[str, str]:
    return {"balance_available_fp": "100.000000", "locked_balance_fp": "25.000000"}


def _collateral_delta_entry() -> dict[str, str]:
    return {"balance_delta_fp": "-0.050000", "locked_balance_delta_fp": "0.050000"}


class TestSettlementCollateralBalances:
    def test_balance_parses_collateral_map(self) -> None:
        parsed = GetSettlementBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "balance_available_centicents": 1_000_000,
                "collateral_balances": {
                    "USD": _collateral_entry(),
                    "BTC": {
                        "balance_available_fp": "1.250000",
                        "locked_balance_fp": "0.000000",
                    },
                },
            }
        )
        assert parsed.collateral_balances is not None
        usd = parsed.collateral_balances["USD"]
        assert isinstance(usd, SettlementCollateralBalance)
        assert usd.balance_available_fp == Decimal("100")
        assert usd.locked_balance_fp == Decimal("25")
        assert parsed.collateral_balances["BTC"].balance_available_fp == Decimal("1.25")

    def test_estimate_parses_collateral_map(self) -> None:
        parsed = GetSettlementEstimateByAssetClassResponse.model_validate(
            {
                "estimates": {},
                "settlement_balance_centicents": 50,
                "collateral_balances": {"USD": _collateral_entry()},
            }
        )
        assert parsed.collateral_balances is not None
        assert parsed.collateral_balances["USD"].locked_balance_fp == Decimal("25")

    def test_history_parses_collateral_deltas(self) -> None:
        parsed = SettlementBalanceHistoryEntry.model_validate(
            _balance_history_entry()
            | {"collateral_balance_deltas": {"USD": _collateral_delta_entry()}}
        )
        assert parsed.collateral_balance_deltas is not None
        delta = parsed.collateral_balance_deltas["USD"]
        assert isinstance(delta, SettlementCollateralBalanceDelta)
        assert delta.balance_delta_fp == Decimal("-0.05")
        assert delta.locked_balance_delta_fp == Decimal("0.05")

    def test_older_payloads_omit_collateral_maps(self) -> None:
        balance = GetSettlementBalanceResponse.model_validate(
            {"user_id": "u1", "balance_available_centicents": 1_000_000}
        )
        assert balance.collateral_balances is None
        estimate = GetSettlementEstimateByAssetClassResponse.model_validate(
            {"estimates": {}, "settlement_balance_centicents": 50}
        )
        assert estimate.collateral_balances is None
        history = SettlementBalanceHistoryEntry.model_validate(_balance_history_entry())
        assert history.collateral_balance_deltas is None

    def test_empty_collateral_maps_preserved(self) -> None:
        balance = GetSettlementBalanceResponse.model_validate(
            {
                "user_id": "u1",
                "balance_available_centicents": 1,
                "collateral_balances": {},
            }
        )
        assert balance.collateral_balances == {}
        estimate = GetSettlementEstimateByAssetClassResponse.model_validate(
            {
                "estimates": {},
                "settlement_balance_centicents": 50,
                "collateral_balances": {},
            }
        )
        assert estimate.collateral_balances == {}
        history = SettlementBalanceHistoryEntry.model_validate(
            _balance_history_entry() | {"collateral_balance_deltas": {}}
        )
        assert history.collateral_balance_deltas == {}

    def test_missing_nested_required_fields_raise(self) -> None:
        with pytest.raises(ValidationError):
            SettlementCollateralBalance.model_validate({"balance_available_fp": "1.0"})
        with pytest.raises(ValidationError):
            SettlementCollateralBalanceDelta.model_validate(
                {"locked_balance_delta_fp": "1.0"}
            )
        with pytest.raises(ValidationError):
            GetSettlementBalanceResponse.model_validate(
                {
                    "user_id": "u1",
                    "balance_available_centicents": 1,
                    "collateral_balances": {"USD": {}},
                }
            )

    def test_invalid_collateral_entry_raises(self) -> None:
        with pytest.raises(ValidationError):
            GetSettlementBalanceResponse.model_validate(
                {
                    "user_id": "u1",
                    "balance_available_centicents": 1,
                    "collateral_balances": {"USD": "not-an-object"},
                }
            )
        with pytest.raises(ValidationError):
            SettlementBalanceHistoryEntry.model_validate(
                _balance_history_entry()
                | {"collateral_balance_deltas": {"USD": "not-an-object"}}
            )


def _swaps_collateral_cases() -> list[tuple[type[BaseModel], dict[str, Any], str, dict[str, str]]]:
    return [
        (
            GetSettlementBalanceResponse,
            {"user_id": "u1", "balance_available_centicents": 100},
            "swaps_collateral_balances",
            _collateral_entry(),
        ),
        (
            GetSettlementEstimateByAssetClassResponse,
            {"estimates": {}, "settlement_balance_centicents": 50},
            "swaps_collateral_balances",
            _collateral_entry(),
        ),
        (
            SettlementBalanceHistoryEntry,
            _balance_history_entry(),
            "swaps_collateral_balance_deltas",
            _collateral_delta_entry(),
        ),
    ]


class TestSwapsSettlementCollateral:
    @pytest.mark.parametrize("case", range(3))
    def test_parses_swaps_collateral(self, case: int) -> None:
        model, base, field, entry = _swaps_collateral_cases()[case]
        other = (
            "collateral_balance_deltas"
            if field == "swaps_collateral_balance_deltas"
            else "collateral_balances"
        )
        parsed = model.model_validate(base | {field: {"USD": entry}, other: {}})
        values = getattr(parsed, field)
        assert set(values) == {"USD"}
        for key, value in entry.items():
            assert getattr(values["USD"], key) == Decimal(value)
            assert isinstance(getattr(values["USD"], key), Decimal)
        assert getattr(parsed, other) == {}

    @pytest.mark.parametrize("case", range(3))
    @pytest.mark.parametrize(
        "invalid",
        ["not-a-map", {"USD": "not-an-object"}, {"USD": {}}],
    )
    def test_invalid_swaps_collateral_raises(self, case: int, invalid: Any) -> None:
        model, base, field, _ = _swaps_collateral_cases()[case]
        with pytest.raises(ValidationError):
            model.model_validate(base | {field: invalid})

    @pytest.mark.parametrize("case", range(3))
    def test_legacy_and_empty_swaps_collateral(self, case: int) -> None:
        model, base, field, _ = _swaps_collateral_cases()[case]
        assert getattr(model.model_validate(base), field) is None
        assert getattr(model.model_validate(base | {field: {}}), field) == {}
