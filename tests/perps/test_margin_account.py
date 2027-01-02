"""Tests for the perps margin-account resource (#394).

Covers ``balance`` / ``risk`` / ``notional_risk_limit`` / ``fee_tiers`` sync and
async: happy path (asserting Decimal typing on money fields), error mapping,
edge cases (nullable fields, empty maps/arrays, signed positions), the
auth-required guard (raises before any HTTP), and the no-retry-not-applicable
GET-retry behaviour. Models/resources are imported from the concrete module
paths (package ``__init__`` exports are wired during integration).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import httpx
import pytest
import respx
from pydantic import ValidationError

from kalshi.errors import (
    AuthRequiredError,
    KalshiAuthError,
    KalshiServerError,
    KalshiValidationError,
)
from kalshi.perps import AsyncPerpsClient, PerpsClient, PerpsConfig
from kalshi.perps.models.margin_account import (
    MarginCorporateAction,
    MarginCorporateActionCashTerms,
    MarginCorporateActionSplitTerms,
    MarginRiskPosition,
    MarginSubaccountBalance,
)

READ_BASE = "https://external-api-read.demo.kalshi.co/trade-api/v2"


# ── balance ───────────────────────────────────────────────────────────────────


class TestBalance:
    @respx.mock
    def test_happy_multi_subaccount(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "subaccount_balances": [
                        {
                            "subaccount": 0,
                            "position_value": "1500.0000",
                            "account_equity": "2000.5000",
                            "maintenance_margin": "300.0000",
                            "initial_margin": "600.0000",
                            "resting_orders_margin": "0.0000",
                            "available_balance": "0.0000",
                        },
                        {
                            "subaccount": 1,
                            "position_value": "250.2500",
                            "account_equity": "0.0000",
                            "maintenance_margin": "50.0000",
                            "initial_margin": "0.0000",
                            "resting_orders_margin": "0.0000",
                            "available_balance": "0.0000",
                        },
                    ],
                    "settled_funds": "3210.7500",
                },
            )
        )
        resp = perps_client.margin.balance()
        assert route.called
        assert len(resp.subaccount_balances) == 2
        first = resp.subaccount_balances[0]
        assert first.subaccount == 0
        assert first.position_value == Decimal("1500.0000")
        assert isinstance(first.position_value, Decimal)
        assert isinstance(first.account_equity, Decimal)
        assert resp.settled_funds == Decimal("3210.7500")
        assert isinstance(resp.settled_funds, Decimal)

    @respx.mock
    def test_flag_omitted_by_default(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200, json={"subaccount_balances": [], "settled_funds": "0.0000"}
            )
        )
        perps_client.margin.balance()
        # Param absent unless caller opts in.
        assert "compute_available_balance" not in route.calls.last.request.url.params

    @respx.mock
    def test_omitted_settled_funds_parses_as_none(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(200, json={"subaccount_balances": []})
        )
        resp = perps_client.margin.balance()
        assert resp.settled_funds is None

    @respx.mock
    def test_null_subaccount_balances_tolerated(self, perps_client: PerpsClient) -> None:
        # #407: NullableList coerces a server-returned null array to [].
        respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200, json={"subaccount_balances": None, "settled_funds": "0.0000"}
            )
        )
        assert perps_client.margin.balance().subaccount_balances == []

    @respx.mock
    def test_flag_true_sends_query_param(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200, json={"subaccount_balances": [], "settled_funds": "0.0000"}
            )
        )
        perps_client.margin.balance(compute_available_balance=True)
        assert route.calls.last.request.url.params["compute_available_balance"] == "true"

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200, json={"subaccount_balances": [], "settled_funds": "0.0000"}
            )
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.balance()
        assert not route.called
        client.close()

    @respx.mock
    def test_server_401_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(401, json={"error": {"code": "unauthorized"}})
        )
        with pytest.raises(Exception):  # noqa: B017 — mapped SDK auth error
            perps_client.margin.balance()

    @respx.mock
    def test_server_403_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(403, json={"error": {"code": "forbidden"}})
        )
        with pytest.raises(Exception):  # noqa: B017 — mapped SDK forbidden error
            perps_client.margin.balance()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200,
                json={
                    "subaccount_balances": [
                        {
                            "subaccount": 0,
                            "position_value": "1.0000",
                            "account_equity": "2.0000",
                            "maintenance_margin": "0.0000",
                            "initial_margin": "0.0000",
                            "resting_orders_margin": "0.0000",
                            "available_balance": "0.0000",
                        }
                    ],
                    "settled_funds": "5.0000",
                },
            )
        )
        resp = await async_perps_client.margin.balance()
        assert resp.subaccount_balances[0].account_equity == Decimal("2.0000")
        await async_perps_client.close()

    @respx.mock
    async def test_async_unauth_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/balance").mock(
            return_value=httpx.Response(
                200, json={"subaccount_balances": [], "settled_funds": "0.0000"}
            )
        )
        client = AsyncPerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            await client.margin.balance()
        assert not route.called
        await client.close()


# ── risk ──────────────────────────────────────────────────────────────────────


class TestRisk:
    @respx.mock
    def test_happy_signed_position_and_nullables(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/risk").mock(
            return_value=httpx.Response(
                200,
                json={
                    "account_leverage": 2.5,
                    "total_position_notional": "10000.0000",
                    "total_maintenance_margin": "4000.0000",
                    "positions": [
                        {
                            "subaccount": 0,
                            "market_ticker": "BTC-PERP",
                            "position": "-150.00",
                            "mark_price": "0.5600",
                            "position_notional": "84.0000",
                            "maintenance_margin_required": "33.6000",
                            "position_leverage": 2.5,
                            "estimated_liquidation_price": "0.4200",
                            "is_portfolio": False,
                        },
                        {
                            "subaccount": 1,
                            "market_ticker": "ETH-PERP",
                            "position": "10.00",
                            "mark_price": "0.3000",
                            "position_notional": "3.0000",
                            "maintenance_margin_required": None,
                            "position_leverage": None,
                            "estimated_liquidation_price": None,
                            "is_portfolio": True,
                        },
                    ],
                },
            )
        )
        resp = perps_client.margin.risk()
        assert resp.account_leverage == Decimal("2.5")
        assert isinstance(resp.account_leverage, Decimal)
        assert isinstance(resp.positions[0].position_leverage, Decimal)
        assert resp.total_position_notional == Decimal("10000.0000")
        assert isinstance(resp.total_maintenance_margin, Decimal)
        first = resp.positions[0]
        # Signed position round-trips as a negative Decimal.
        assert first.position == Decimal("-150.00")
        assert isinstance(first.position, Decimal)
        assert first.mark_price == Decimal("0.5600")
        assert first.estimated_liquidation_price == Decimal("0.4200")
        second = resp.positions[1]
        assert second.maintenance_margin_required is None
        assert second.position_leverage is None
        assert second.estimated_liquidation_price is None

    @respx.mock
    def test_edge_null_leverage_empty_positions(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/risk").mock(
            return_value=httpx.Response(
                200,
                json={
                    "account_leverage": None,
                    "total_position_notional": "0.0000",
                    "total_maintenance_margin": "0.0000",
                    "positions": [],
                },
            )
        )
        resp = perps_client.margin.risk()
        assert resp.account_leverage is None
        assert resp.positions == []

    @respx.mock
    def test_null_positions_array_tolerated(self, perps_client: PerpsClient) -> None:
        # #407: Kalshi may send JSON null for a spec-required array; NullableList
        # coerces it to [] rather than raising ValidationError.
        respx.get(f"{READ_BASE}/margin/risk").mock(
            return_value=httpx.Response(
                200,
                json={
                    "total_position_notional": "0.0000",
                    "total_maintenance_margin": "0.0000",
                    "positions": None,
                },
            )
        )
        assert perps_client.margin.risk().positions == []

    @respx.mock
    def test_server_error_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/risk").mock(return_value=httpx.Response(500))
        with pytest.raises(KalshiServerError):
            perps_client.margin.risk()

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/risk").mock(
            return_value=httpx.Response(
                200,
                json={
                    "total_position_notional": "0.0000",
                    "total_maintenance_margin": "0.0000",
                    "positions": [],
                },
            )
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.risk()
        assert not route.called
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/risk").mock(
            return_value=httpx.Response(
                200,
                json={
                    "account_leverage": 1.0,
                    "total_position_notional": "1.0000",
                    "total_maintenance_margin": "1.0000",
                    "positions": [],
                },
            )
        )
        resp = await async_perps_client.margin.risk()
        assert resp.total_position_notional == Decimal("1.0000")
        await async_perps_client.close()


# ── notional_risk_limit ───────────────────────────────────────────────────────


class TestNotionalRiskLimit:
    @respx.mock
    def test_happy(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/notional_risk_limit").mock(
            return_value=httpx.Response(
                200,
                json={
                    "default_notional_value_risk_limit": "5000.0000",
                    "notional_value_risk_limits_by_market_ticker": {
                        "market-abc-123": "7500.0000",
                        "market-xyz-789": "1000.0000",
                    },
                    "total_current_usage": "1250.0000",
                    "current_usage_by_market_ticker": {"market-abc-123": "1250.0000"},
                    "member_notional_value_risk_limit": "4000.0000",
                    "effective_account_notional_value_risk_limit": "4000.0000",
                },
            )
        )
        resp = perps_client.margin.notional_risk_limit()
        assert route.called
        assert resp.default_notional_value_risk_limit == Decimal("5000.0000")
        assert isinstance(resp.default_notional_value_risk_limit, Decimal)
        overrides = resp.notional_value_risk_limits_by_market_ticker
        assert overrides["market-abc-123"] == Decimal("7500.0000")
        assert isinstance(overrides["market-xyz-789"], Decimal)
        assert resp.total_current_usage == Decimal("1250.0000")
        assert resp.current_usage_by_market_ticker["market-abc-123"] == Decimal("1250.0000")
        assert resp.member_notional_value_risk_limit == Decimal("4000.0000")
        assert resp.effective_account_notional_value_risk_limit == Decimal("4000.0000")

    @respx.mock
    def test_edge_empty_override_map(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/notional_risk_limit").mock(
            return_value=httpx.Response(
                200,
                json={
                    "default_notional_value_risk_limit": "5000.0000",
                    "notional_value_risk_limits_by_market_ticker": {},
                    "total_current_usage": "0.0000",
                    "current_usage_by_market_ticker": {},
                },
            )
        )
        resp = perps_client.margin.notional_risk_limit()
        assert resp.notional_value_risk_limits_by_market_ticker == {}
        assert resp.current_usage_by_market_ticker == {}
        assert resp.member_notional_value_risk_limit is None
        assert resp.effective_account_notional_value_risk_limit is None

    @respx.mock
    def test_server_401_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/notional_risk_limit").mock(
            return_value=httpx.Response(401, json={"error": {"code": "unauthorized"}})
        )
        with pytest.raises(Exception):  # noqa: B017 — mapped SDK auth error
            perps_client.margin.notional_risk_limit()

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/notional_risk_limit").mock(
            return_value=httpx.Response(
                200,
                json={
                    "default_notional_value_risk_limit": "0.0000",
                    "notional_value_risk_limits_by_market_ticker": {},
                    "total_current_usage": "0.0000",
                    "current_usage_by_market_ticker": {},
                },
            )
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.notional_risk_limit()
        assert not route.called
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/notional_risk_limit").mock(
            return_value=httpx.Response(
                200,
                json={
                    "default_notional_value_risk_limit": "5000.0000",
                    "notional_value_risk_limits_by_market_ticker": {"m-1": "1.0000"},
                    "total_current_usage": "1.0000",
                    "current_usage_by_market_ticker": {"m-1": "1.0000"},
                },
            )
        )
        resp = await async_perps_client.margin.notional_risk_limit()
        assert resp.notional_value_risk_limits_by_market_ticker["m-1"] == Decimal("1.0000")
        await async_perps_client.close()


# ── fee_tiers ─────────────────────────────────────────────────────────────────


class TestFeeTiers:
    @respx.mock
    def test_happy(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(
                200,
                json={
                    "maker_fee_rates": {"BTC-PERP": 0.0005, "ETH-PERP": 0.0007},
                    "taker_fee_rates": {"BTC-PERP": 0.0012, "ETH-PERP": 0.0015},
                },
            )
        )
        resp = perps_client.margin.fee_tiers()
        assert resp.maker_fee_rates["BTC-PERP"] == Decimal("0.0005")
        assert isinstance(resp.maker_fee_rates["BTC-PERP"], Decimal)
        assert resp.taker_fee_rates["ETH-PERP"] == Decimal("0.0015")
        assert isinstance(resp.taker_fee_rates["ETH-PERP"], Decimal)

    @respx.mock
    def test_edge_empty_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(
                200, json={"maker_fee_rates": {}, "taker_fee_rates": {}}
            )
        )
        resp = perps_client.margin.fee_tiers()
        assert resp.maker_fee_rates == {}
        assert resp.taker_fee_rates == {}

    @respx.mock
    def test_server_401_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(401, json={"error": {"code": "unauthorized"}})
        )
        with pytest.raises(Exception):  # noqa: B017 — mapped SDK auth error
            perps_client.margin.fee_tiers()

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(200, json={"maker_fee_rates": {}, "taker_fee_rates": {}})
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.fee_tiers()
        assert not route.called
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(
                200,
                json={"maker_fee_rates": {"X": 0.001}, "taker_fee_rates": {"X": 0.002}},
            )
        )
        resp = await async_perps_client.margin.fee_tiers()
        assert resp.taker_fee_rates["X"] == Decimal("0.002")
        await async_perps_client.close()


class TestFeeTierRates:
    @respx.mock
    def test_happy(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tier_rates").mock(
            return_value=httpx.Response(
                200,
                json={
                    "fee_tier_rates": [
                        {
                            "fee_schedule": "fcm",
                            "tier": 0,
                            "maker_fee_rate": 0.0005,
                            "taker_fee_rate": 0.0012,
                        }
                    ]
                },
            )
        )
        resp = perps_client.margin.fee_tier_rates()
        assert len(resp.fee_tier_rates) == 1
        row = resp.fee_tier_rates[0]
        assert row.fee_schedule == "fcm"
        assert row.tier == 0
        assert row.maker_fee_rate == Decimal("0.0005")
        assert isinstance(row.taker_fee_rate, Decimal)

    @respx.mock
    def test_empty(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tier_rates").mock(
            return_value=httpx.Response(200, json={"fee_tier_rates": []})
        )
        assert perps_client.margin.fee_tier_rates().fee_tier_rates == []

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/fee_tier_rates").mock(
            return_value=httpx.Response(200, json={"fee_tier_rates": []})
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.fee_tier_rates()
        assert not route.called
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tier_rates").mock(
            return_value=httpx.Response(
                200,
                json={
                    "fee_tier_rates": [
                        {
                            "fee_schedule": "kalshi_prime",
                            "tier": 1,
                            "maker_fee_rate": 0.0001,
                            "taker_fee_rate": 0.0002,
                        }
                    ]
                },
            )
        )
        resp = await async_perps_client.margin.fee_tier_rates()
        assert resp.fee_tier_rates[0].fee_schedule == "kalshi_prime"
        await async_perps_client.close()


class TestApiLimits:
    """GET /account/limits/perps — reuses kalshi.models.account.AccountApiLimits."""

    @respx.mock
    def test_happy(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/account/limits/perps").mock(
            return_value=httpx.Response(
                200,
                json={
                    "usage_tier": "standard",
                    "read": {"bucket_capacity": 200, "refill_rate": 100},
                    "write": {"bucket_capacity": 20, "refill_rate": 10},
                    "grants": [
                        {
                            "exchange_instance": "margined",
                            "level": "prime",
                            "source": "manual",
                        }
                    ],
                },
            )
        )
        resp = perps_client.margin.api_limits()
        assert resp.usage_tier == "standard"
        assert resp.read.bucket_capacity == 200
        assert resp.grants[0].exchange_instance == "margined"
        assert resp.grants[0].expires_ts is None

    @respx.mock
    def test_null_grants_coerced(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/account/limits/perps").mock(
            return_value=httpx.Response(
                200,
                json={
                    "usage_tier": "standard",
                    "read": {"bucket_capacity": 200, "refill_rate": 100},
                    "write": {"bucket_capacity": 20, "refill_rate": 10},
                    "grants": None,
                },
            )
        )
        assert perps_client.margin.api_limits().grants == []

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/account/limits/perps").mock(
            return_value=httpx.Response(200, json={})
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.api_limits()
        assert not route.called
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/account/limits/perps").mock(
            return_value=httpx.Response(
                200,
                json={
                    "usage_tier": "elevated",
                    "read": {"bucket_capacity": 1000, "refill_rate": 500},
                    "write": {"bucket_capacity": 100, "refill_rate": 50},
                    "grants": [],
                },
            )
        )
        resp = await async_perps_client.margin.api_limits()
        assert resp.usage_tier == "elevated"
        assert resp.grants == []
        await async_perps_client.close()


# ── corporate_actions ─────────────────────────────────────────────────────────


def _cash_notice() -> dict[str, object]:
    return {
        "id": "ca-1",
        "market_id": "11111111-1111-1111-1111-111111111111",
        "market_ticker": "AAPL-PERP",
        "type": "cash_dividend",
        "status": "scheduled",
        "updated_ts": "2026-10-01T12:00:00Z",
        "execution_time": "2026-10-15T00:00:00Z",
        "cash": {
            "cash_per_share": "0.2500",
            "cash_per_contract": "25.0000",
            "ex_date": "2026-10-14",
        },
    }


class TestCorporateActions:
    @respx.mock
    def test_happy_cash_dividend(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": [_cash_notice()]})
        )
        resp = perps_client.margin.corporate_actions()
        assert route.called
        assert len(resp.corporate_actions) == 1
        action = resp.corporate_actions[0]
        assert action.id == "ca-1"
        assert action.market_ticker == "AAPL-PERP"
        assert action.type == "cash_dividend"
        assert action.status == "scheduled"
        assert isinstance(action.updated_ts, datetime)
        assert action.updated_ts.tzinfo is not None
        assert isinstance(action.execution_time, datetime)
        assert action.cash is not None
        assert action.cash.cash_per_share == Decimal("0.2500")
        assert isinstance(action.cash.cash_per_share, Decimal)
        assert action.cash.cash_per_contract == Decimal("25.0000")
        assert action.cash.ex_date == date(2026, 10, 14)
        assert action.split is None
        assert action.final_settlement is None
        assert action.ticker_change is None
        assert "ticker" not in route.calls.last.request.url.params
        assert "market_id" not in route.calls.last.request.url.params

    @respx.mock
    def test_filters_sent_as_query_params(self, perps_client: PerpsClient) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": []})
        )
        perps_client.margin.corporate_actions(
            ticker="AAPL-PERP",
            market_id="11111111-1111-1111-1111-111111111111",
        )
        params = route.calls.last.request.url.params
        assert params["ticker"] == "AAPL-PERP"
        assert params["market_id"] == "11111111-1111-1111-1111-111111111111"

    @respx.mock
    def test_empty_list(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": []})
        )
        assert perps_client.margin.corporate_actions().corporate_actions == []

    @respx.mock
    def test_cancelled_notice_without_terms(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(
                200,
                json={
                    "corporate_actions": [
                        {
                            "id": "ca-cancel",
                            "market_id": "22222222-2222-2222-2222-222222222222",
                            "market_ticker": "MSFT-PERP",
                            "type": "stock_split",
                            "status": "cancelled",
                            "updated_ts": "2026-10-02T08:00:00Z",
                        }
                    ]
                },
            )
        )
        action = perps_client.margin.corporate_actions().corporate_actions[0]
        assert action.status == "cancelled"
        assert action.execution_time is None
        assert action.cash is None
        assert action.split is None
        assert action.final_settlement is None
        assert action.ticker_change is None

    @respx.mock
    def test_split_final_settlement_and_ticker_change(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(
                200,
                json={
                    "corporate_actions": [
                        {
                            "id": "ca-split",
                            "market_id": "33333333-3333-3333-3333-333333333333",
                            "market_ticker": "NVDA-PERP",
                            "type": "stock_split",
                            "status": "applied",
                            "updated_ts": "2026-10-03T00:00:00Z",
                            "execution_time": "2026-10-03T00:00:00Z",
                            "split": {
                                "ratio_old": "1",
                                "ratio_new": "4",
                                "ex_date": "2026-10-03",
                            },
                        },
                        {
                            "id": "ca-fs",
                            "market_id": "44444444-4444-4444-4444-444444444444",
                            "market_ticker": "XYZ-PERP",
                            "type": "final_settlement",
                            "status": "lapsed",
                            "updated_ts": "2026-10-04T00:00:00Z",
                            "execution_time": "2026-10-04T00:00:00Z",
                            "final_settlement": {
                                "reason": "delisting",
                                "settlement_price_per_share": "12.5000",
                                "settlement_price_per_contract": "1250.0000",
                            },
                        },
                        {
                            "id": "ca-tc",
                            "market_id": "55555555-5555-5555-5555-555555555555",
                            "market_ticker": "NEW-PERP",
                            "type": "ticker_change",
                            "status": "scheduled",
                            "updated_ts": "2026-10-05T00:00:00Z",
                            "execution_time": "2026-10-06T00:00:00Z",
                            "ticker_change": {
                                "old_ticker": "OLD-PERP",
                                "new_ticker": "NEW-PERP",
                            },
                        },
                    ]
                },
            )
        )
        actions = perps_client.margin.corporate_actions().corporate_actions
        assert actions[0].split is not None
        assert actions[0].split.ratio_old == "1"
        assert actions[0].split.ratio_new == "4"
        assert actions[0].split.ex_date == date(2026, 10, 3)
        fs = actions[1].final_settlement
        assert fs is not None
        assert fs.reason == "delisting"
        assert fs.settlement_price_per_share == Decimal("12.5000")
        assert isinstance(fs.settlement_price_per_contract, Decimal)
        tc = actions[2].ticker_change
        assert tc is not None
        assert tc.old_ticker == "OLD-PERP"
        assert tc.new_ticker == "NEW-PERP"

    @respx.mock
    def test_null_array_coerced_to_empty(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": None})
        )
        assert perps_client.margin.corporate_actions().corporate_actions == []

    @respx.mock
    def test_missing_required_key_raises(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={})
        )
        with pytest.raises(ValidationError):
            perps_client.margin.corporate_actions()

    @respx.mock
    def test_error_400_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(400, json={"error": {"code": "bad_request"}})
        )
        with pytest.raises(KalshiValidationError):
            perps_client.margin.corporate_actions()

    @respx.mock
    def test_error_500_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(500)
        )
        with pytest.raises(KalshiServerError):
            perps_client.margin.corporate_actions()

    @respx.mock
    def test_unauthenticated_does_not_raise(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": []})
        )
        client = PerpsClient(config=PerpsConfig.demo())
        resp = client.margin.corporate_actions()
        assert route.called
        assert resp.corporate_actions == []
        client.close()

    @respx.mock
    async def test_async_happy(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": [_cash_notice()]})
        )
        resp = await async_perps_client.margin.corporate_actions()
        assert resp.corporate_actions[0].cash is not None
        assert resp.corporate_actions[0].cash.cash_per_contract == Decimal("25.0000")
        await async_perps_client.close()

    @respx.mock
    async def test_async_filters_and_cancelled(
        self, async_perps_client: AsyncPerpsClient
    ) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(
                200,
                json={
                    "corporate_actions": [
                        {
                            "id": "ca-async",
                            "market_id": "66666666-6666-6666-6666-666666666666",
                            "market_ticker": "AAPL-PERP",
                            "type": "special_dividend",
                            "status": "cancelled",
                            "updated_ts": "2026-10-07T00:00:00Z",
                        }
                    ]
                },
            )
        )
        resp = await async_perps_client.margin.corporate_actions(ticker="AAPL-PERP")
        assert route.calls.last.request.url.params["ticker"] == "AAPL-PERP"
        assert "market_id" not in route.calls.last.request.url.params
        assert resp.corporate_actions[0].status == "cancelled"
        assert resp.corporate_actions[0].cash is None
        await async_perps_client.close()

    @respx.mock
    async def test_async_error_400(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(400, json={"error": {"code": "bad_request"}})
        )
        with pytest.raises(KalshiValidationError):
            await async_perps_client.margin.corporate_actions()
        await async_perps_client.close()

    @respx.mock
    async def test_async_error_500(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(500)
        )
        with pytest.raises(KalshiServerError):
            await async_perps_client.margin.corporate_actions()
        await async_perps_client.close()


class TestCorporateActionHaltFields:
    def test_cash_terms_parse_halt_fields(self) -> None:
        terms = MarginCorporateActionCashTerms.model_validate(
            {
                "cash_per_share": "0.2500",
                "cash_per_contract": "25.0000",
                "ex_date": "2026-10-14",
                "adjust_mark_price": True,
                "halts_trading": True,
                "halt_time": "2026-10-15T00:00:00Z",
                "reopen_time": "2026-10-15T14:30:00Z",
            }
        )
        assert terms.adjust_mark_price is True
        assert terms.halts_trading is True
        assert isinstance(terms.halt_time, datetime)
        assert terms.halt_time.tzinfo is not None
        assert isinstance(terms.reopen_time, datetime)
        assert terms.reopen_time.tzinfo is not None

    def test_older_cash_payload_omits_halt_fields(self) -> None:
        terms = MarginCorporateActionCashTerms.model_validate(
            {
                "cash_per_share": "0.2500",
                "cash_per_contract": "25.0000",
                "ex_date": "2026-10-14",
            }
        )
        assert terms.adjust_mark_price is None
        assert terms.halts_trading is None
        assert terms.halt_time is None
        assert terms.reopen_time is None

    def test_false_halts_trading_preserved(self) -> None:
        cash = MarginCorporateActionCashTerms.model_validate(
            {"adjust_mark_price": False, "halts_trading": False}
        )
        assert cash.adjust_mark_price is False
        assert cash.halts_trading is False
        split = MarginCorporateActionSplitTerms.model_validate({"halts_trading": False})
        assert split.halts_trading is False

    def test_split_terms_parse_halt_fields(self) -> None:
        terms = MarginCorporateActionSplitTerms.model_validate(
            {
                "ratio_old": "1",
                "ratio_new": "4",
                "ex_date": "2026-10-03",
                "halts_trading": True,
                "halt_time": "2026-10-03T00:00:00Z",
                "reopen_time": "2026-10-03T14:30:00Z",
            }
        )
        assert terms.halts_trading is True
        assert isinstance(terms.halt_time, datetime)
        assert isinstance(terms.reopen_time, datetime)

    def test_legacy_lapsed_still_parses(self) -> None:
        action = MarginCorporateAction.model_validate(
            {
                "id": "ca-lapsed",
                "market_id": "44444444-4444-4444-4444-444444444444",
                "market_ticker": "XYZ-PERP",
                "type": "final_settlement",
                "status": "lapsed",
                "updated_ts": "2026-10-04T00:00:00Z",
                "execution_time": "2026-10-04T00:00:00Z",
                "final_settlement": {"reason": "delisting"},
            }
        )
        assert action.status == "lapsed"

    def test_invalid_adjust_mark_price_raises(self) -> None:
        with pytest.raises(ValidationError):
            MarginCorporateActionCashTerms.model_validate(
                {"adjust_mark_price": "not-a-bool"}
            )

    def test_invalid_halt_time_raises(self) -> None:
        with pytest.raises(ValidationError):
            MarginCorporateActionCashTerms.model_validate(
                {"halt_time": "not-a-datetime"}
            )
        with pytest.raises(ValidationError):
            MarginCorporateActionSplitTerms.model_validate(
                {"reopen_time": "not-a-datetime"}
            )

    def test_invalid_status_raises(self) -> None:
        with pytest.raises(ValidationError):
            MarginCorporateAction.model_validate(
                {
                    "id": "ca-1",
                    "market_id": "11111111-1111-1111-1111-111111111111",
                    "market_ticker": "AAPL-PERP",
                    "type": "cash_dividend",
                    "status": "expired",
                    "updated_ts": "2026-10-01T12:00:00Z",
                }
            )

    @respx.mock
    def test_resource_parses_halt_fields(self, perps_client: PerpsClient) -> None:
        notice = _cash_notice()
        cash = notice["cash"]
        assert isinstance(cash, dict)
        cash.update(
            {
                "adjust_mark_price": True,
                "halts_trading": False,
                "halt_time": "2026-10-15T00:00:00Z",
                "reopen_time": "2026-10-15T14:30:00Z",
            }
        )
        respx.get(f"{READ_BASE}/margin/corporate_actions").mock(
            return_value=httpx.Response(200, json={"corporate_actions": [notice]})
        )
        action = perps_client.margin.corporate_actions().corporate_actions[0]
        assert action.cash is not None
        assert action.cash.adjust_mark_price is True
        assert action.cash.halts_trading is False
        assert action.cash.halt_time is not None
        assert action.cash.reopen_time is not None


# ── corporate_action_payment_history ──────────────────────────────────────────


def _payment_entry(**overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "corporate_action_id": "ca-pay-1",
        "type": "cash_dividend",
        "market_ticker": "AAPL-PERP",
        "payment_time": "2026-10-15T00:00:00Z",
        "payment_amount": "12.5000",
        "quantity": "10.00",
        "subaccount_number": 0,
        "subaccount_type": "cross",
        "withholding_amount": "1.2500",
    }
    entry.update(overrides)
    return entry


class TestCorporateActionPaymentHistory:
    @respx.mock
    def test_happy_path_serializes_dates_and_optionals(
        self, perps_client: PerpsClient
    ) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(
                200, json={"payment_history": [_payment_entry()]}
            )
        )
        resp = perps_client.margin.corporate_action_payment_history(
            start_date=date(2026, 10, 1),
            end_date=date(2026, 10, 31),
            ticker="AAPL-PERP",
            subaccount=2,
        )
        assert route.called
        params = route.calls.last.request.url.params
        assert params["start_date"] == "2026-10-01"
        assert params["end_date"] == "2026-10-31"
        assert params["ticker"] == "AAPL-PERP"
        assert params["subaccount"] == "2"
        assert len(resp.payment_history) == 1
        entry = resp.payment_history[0]
        assert entry.corporate_action_id == "ca-pay-1"
        assert entry.type == "cash_dividend"
        assert entry.market_ticker == "AAPL-PERP"
        assert isinstance(entry.payment_time, datetime)
        assert entry.payment_time.tzinfo is not None
        assert entry.payment_amount == Decimal("12.5000")
        assert isinstance(entry.payment_amount, Decimal)
        assert entry.quantity == Decimal("10.00")
        assert isinstance(entry.quantity, Decimal)
        assert entry.subaccount_number == 0
        assert entry.subaccount_type == "cross"
        assert entry.withholding_amount == Decimal("1.2500")

    @respx.mock
    def test_str_dates_and_optional_params_omitted(
        self, perps_client: PerpsClient
    ) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(200, json={"payment_history": []})
        )
        perps_client.margin.corporate_action_payment_history(
            start_date="2026-01-01",
            end_date="2026-01-31",
        )
        params = route.calls.last.request.url.params
        assert params["start_date"] == "2026-01-01"
        assert params["end_date"] == "2026-01-31"
        assert "ticker" not in params
        assert "subaccount" not in params

    @respx.mock
    def test_null_payment_history_coerced_to_empty(
        self, perps_client: PerpsClient
    ) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(200, json={"payment_history": None})
        )
        resp = perps_client.margin.corporate_action_payment_history(
            start_date="2026-01-01",
            end_date="2026-01-31",
        )
        assert resp.payment_history == []

    @respx.mock
    def test_negative_payment_amount_and_null_subaccount(
        self, perps_client: PerpsClient
    ) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(
                200,
                json={
                    "payment_history": [
                        _payment_entry(
                            type="spin_off",
                            payment_amount="-3.2500",
                            quantity="-5.00",
                            subaccount_number=None,
                            subaccount_type="isolated",
                            withholding_amount="0.0000",
                        )
                    ]
                },
            )
        )
        entry = perps_client.margin.corporate_action_payment_history(
            start_date="2026-01-01",
            end_date="2026-01-31",
        ).payment_history[0]
        assert entry.type == "spin_off"
        assert entry.payment_amount == Decimal("-3.2500")
        assert entry.quantity == Decimal("-5.00")
        assert entry.subaccount_number is None
        assert entry.subaccount_type == "isolated"

    def test_start_and_end_date_required(self, perps_client: PerpsClient) -> None:
        with pytest.raises(TypeError):
            perps_client.margin.corporate_action_payment_history()  # type: ignore[call-arg]
        with pytest.raises(TypeError):
            perps_client.margin.corporate_action_payment_history(  # type: ignore[call-arg]
                start_date="2026-01-01"
            )

    @respx.mock
    def test_unauthenticated_raises_before_http(self) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(200, json={"payment_history": []})
        )
        client = PerpsClient(config=PerpsConfig.demo())
        with pytest.raises(AuthRequiredError):
            client.margin.corporate_action_payment_history(
                start_date="2026-01-01",
                end_date="2026-01-31",
            )
        assert not route.called
        client.close()

    @respx.mock
    def test_error_401_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(401, json={"error": {"code": "unauthorized"}})
        )
        with pytest.raises(KalshiAuthError):
            perps_client.margin.corporate_action_payment_history(
                start_date="2026-01-01",
                end_date="2026-01-31",
            )

    @respx.mock
    def test_error_400_maps(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(400, json={"error": {"code": "bad_request"}})
        )
        with pytest.raises(KalshiValidationError):
            perps_client.margin.corporate_action_payment_history(
                start_date="2026-01-01",
                end_date="2026-01-31",
            )

    @respx.mock
    async def test_async_happy_and_optionals_omitted(
        self, async_perps_client: AsyncPerpsClient
    ) -> None:
        route = respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(
                200,
                json={
                    "payment_history": [
                        _payment_entry(type="special_dividend", payment_amount="8.0000")
                    ]
                },
            )
        )
        resp = await async_perps_client.margin.corporate_action_payment_history(
            start_date=date(2026, 2, 1),
            end_date="2026-02-28",
        )
        params = route.calls.last.request.url.params
        assert params["start_date"] == "2026-02-01"
        assert params["end_date"] == "2026-02-28"
        assert "ticker" not in params
        assert "subaccount" not in params
        assert resp.payment_history[0].type == "special_dividend"
        assert resp.payment_history[0].payment_amount == Decimal("8.0000")
        await async_perps_client.close()

    @respx.mock
    async def test_async_error_401(self, async_perps_client: AsyncPerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/corporate_action_payment_history").mock(
            return_value=httpx.Response(401, json={"error": {"code": "unauthorized"}})
        )
        with pytest.raises(KalshiAuthError):
            await async_perps_client.margin.corporate_action_payment_history(
                start_date="2026-01-01",
                end_date="2026-01-31",
            )
        await async_perps_client.close()


# ── base URL / extra-field tolerance ──────────────────────────────────────────


class TestPerpsBaseUrl:
    @respx.mock
    def test_prod_base_url_matched(self, test_auth) -> None:  # type: ignore[no-untyped-def]
        prod_read = "https://external-api-read.kalshi.com/trade-api/v2"
        route = respx.get(f"{prod_read}/margin/fee_tiers").mock(
            return_value=httpx.Response(200, json={"maker_fee_rates": {}, "taker_fee_rates": {}})
        )
        client = PerpsClient(auth=test_auth, config=PerpsConfig.production())
        client.margin.fee_tiers()
        assert route.called
        assert str(route.calls.last.request.url) == f"{prod_read}/margin/fee_tiers"
        client.close()

    @respx.mock
    def test_additive_field_tolerated(self, perps_client: PerpsClient) -> None:
        respx.get(f"{READ_BASE}/margin/fee_tiers").mock(
            return_value=httpx.Response(
                200,
                json={
                    "maker_fee_rates": {},
                    "taker_fee_rates": {},
                    "new_server_field": 1,
                },
            )
        )
        # extra="allow" — additive field doesn't break parsing.
        assert perps_client.margin.fee_tiers().maker_fee_rates == {}


def _balance_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "subaccount": 0,
        "position_value": "1.0000",
        "account_equity": "2.0000",
        "maintenance_margin": "0.1000",
        "initial_margin": "0.2000",
        "resting_orders_margin": "0.0000",
        "available_balance": "1.8000",
    }
    row.update(overrides)
    return row


def _risk_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "subaccount": 0,
        "market_ticker": "BTC-PERP",
        "position": "1.00",
        "mark_price": "0.5600",
        "position_notional": "0.5600",
        "is_portfolio": False,
    }
    row.update(overrides)
    return row


class TestSubaccountType:
    def test_balance_omitted_is_none_and_parses(self) -> None:
        assert MarginSubaccountBalance.model_validate(_balance_row()).subaccount_type is None
        parsed = MarginSubaccountBalance.model_validate(
            _balance_row(subaccount_type="isolated")
        )
        assert parsed.subaccount_type == "isolated"
        swaps = MarginSubaccountBalance.model_validate(_balance_row(subaccount_type="swaps"))
        assert swaps.subaccount_type == "swaps"

    def test_balance_invalid_raises(self) -> None:
        with pytest.raises(ValidationError):
            MarginSubaccountBalance.model_validate(_balance_row(subaccount_type="nope"))

    def test_risk_omitted_is_none_and_parses(self) -> None:
        assert MarginRiskPosition.model_validate(_risk_row()).subaccount_type is None
        parsed = MarginRiskPosition.model_validate(_risk_row(subaccount_type="auto_rebalance"))
        assert parsed.subaccount_type == "auto_rebalance"
        swaps = MarginRiskPosition.model_validate(_risk_row(subaccount_type="swaps"))
        assert swaps.subaccount_type == "swaps"

    def test_risk_invalid_raises(self) -> None:
        with pytest.raises(ValidationError):
            MarginRiskPosition.model_validate(_risk_row(subaccount_type="cross-margin"))
