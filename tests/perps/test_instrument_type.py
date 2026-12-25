"""Tests for perps optional ``instrument_type`` (future/swap)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx
from pydantic import ValidationError

from kalshi.perps import AsyncPerpsClient, InstrumentTypeLiteral, PerpsClient
from kalshi.perps.models.fcm import CreateMarginFCMPositionTransferRequest
from kalshi.perps.models.order_groups import CreateOrderGroupRequest, UpdateOrderGroupLimitRequest
from kalshi.perps.models.orders import (
    AmendMarginOrderRequest,
    CreateMarginOrderRequest,
    DecreaseMarginOrderRequest,
)

BASE = "https://external-api.demo.kalshi.co/trade-api/v2"

_CREATE_RESP = {"order_id": "ord-9", "fill_count": "0.00", "remaining_count": "100.00"}
_CANCEL_RESP = {"order_id": "ord-1", "reduced_by": "100.00"}
_DECREASE_RESP = {"order_id": "ord-1", "remaining_count": "90.00"}
_AMEND_RESP = {"order_id": "ord-1"}
_TRANSFER_ID = "6d1f0c5a-2b3e-4f7a-9c8d-0e1f2a3b4c5d"
_SOURCE = "3f2a8c1e-5b7d-4e9a-8c6f-1d2b3a4e5f60_CUST123"
_TARGET = "9b8c7d6e-5f4a-4b3c-9d2e-1f0a9b8c7d6e_ERR1"


def _create_kwargs(**overrides: object) -> dict[str, object]:
    kwargs: dict[str, object] = {
        "ticker": "BTC-PERP",
        "client_order_id": "cid-9",
        "side": "bid",
        "count": "100",
        "price": "0.56",
        "time_in_force": "good_till_canceled",
        "self_trade_prevention_type": "taker_at_cross",
    }
    kwargs.update(overrides)
    return kwargs


def _create_request(**overrides: object) -> CreateMarginOrderRequest:
    return CreateMarginOrderRequest(**_create_kwargs(**overrides))  # type: ignore[arg-type]


def _transfer_kwargs(**overrides: object) -> dict[str, object]:
    kwargs: dict[str, object] = {
        "source_subtrader_id": _SOURCE,
        "target_subtrader_id": _TARGET,
        "ticker": "KXBTCPERP",
        "side": "long",
        "count": "10",
        "price": "63000.00",
        "client_transfer_id": _TRANSFER_ID,
    }
    kwargs.update(overrides)
    return kwargs


def _transfer_request(**overrides: object) -> CreateMarginFCMPositionTransferRequest:
    return CreateMarginFCMPositionTransferRequest(**_transfer_kwargs(**overrides))  # type: ignore[arg-type]


def test_instrument_type_literal_exported() -> None:
    assert InstrumentTypeLiteral is not None
    from kalshi.perps.models import InstrumentTypeLiteral as FromModels

    assert FromModels is InstrumentTypeLiteral


# ── body endpoints ───────────────────────────────────────────────────────────


class TestCreateBody:
    @respx.mock
    def test_kwarg_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders").mock(
            return_value=httpx.Response(201, json=_CREATE_RESP)
        )
        perps_client.orders.create(**_create_kwargs(instrument_type="swap"))  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_request_model_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders").mock(
            return_value=httpx.Response(201, json=_CREATE_RESP)
        )
        perps_client.orders.create(request=_create_request(instrument_type="swap"))
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_explicit_future_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders").mock(
            return_value=httpx.Response(201, json=_CREATE_RESP)
        )
        perps_client.orders.create(**_create_kwargs(instrument_type="future"))  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "future"

    @respx.mock
    def test_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders").mock(
            return_value=httpx.Response(201, json=_CREATE_RESP)
        )
        perps_client.orders.create(**_create_kwargs())  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert "instrument_type" not in body

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValidationError):
            _create_request(instrument_type="option")

    def test_request_plus_kwarg_raises(self, perps_client: PerpsClient) -> None:
        with pytest.raises(TypeError, match="not both"):
            perps_client.orders.create(
                request=_create_request(),
                instrument_type="swap",
            )

    @respx.mock
    async def test_async_kwarg_sends_swap(self, async_perps_client: AsyncPerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders").mock(
            return_value=httpx.Response(201, json=_CREATE_RESP)
        )
        await async_perps_client.orders.create(**_create_kwargs(instrument_type="swap"))  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"
        await async_perps_client.close()


class TestDecreaseBody:
    @respx.mock
    def test_kwarg_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/decrease").mock(
            return_value=httpx.Response(200, json=_DECREASE_RESP)
        )
        perps_client.orders.decrease("ord-1", reduce_by="10", instrument_type="swap")
        body = json.loads(route.calls[0].request.content)
        assert body == {"reduce_by": "10", "instrument_type": "swap"}

    @respx.mock
    def test_request_model_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/decrease").mock(
            return_value=httpx.Response(200, json=_DECREASE_RESP)
        )
        perps_client.orders.decrease(
            "ord-1",
            request=DecreaseMarginOrderRequest(reduce_by="10", instrument_type="swap"),
        )
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/decrease").mock(
            return_value=httpx.Response(200, json=_DECREASE_RESP)
        )
        perps_client.orders.decrease("ord-1", reduce_by="10")
        body = json.loads(route.calls[0].request.content)
        assert "instrument_type" not in body

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValidationError):
            DecreaseMarginOrderRequest(reduce_by="10", instrument_type="option")  # type: ignore[arg-type]

    def test_request_plus_kwarg_raises(self, perps_client: PerpsClient) -> None:
        with pytest.raises(TypeError, match="not both"):
            perps_client.orders.decrease(
                "ord-1",
                request=DecreaseMarginOrderRequest(reduce_by="10"),
                instrument_type="swap",
            )


class TestAmendBody:
    @respx.mock
    def test_kwarg_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/amend").mock(
            return_value=httpx.Response(200, json=_AMEND_RESP)
        )
        perps_client.orders.amend(
            "ord-1",
            ticker="BTC-PERP",
            side="bid",
            count="80",
            instrument_type="swap",
        )
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"
        assert "price" not in body

    @respx.mock
    def test_request_model_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/amend").mock(
            return_value=httpx.Response(200, json=_AMEND_RESP)
        )
        perps_client.orders.amend(
            "ord-1",
            request=AmendMarginOrderRequest(
                ticker="BTC-PERP",
                side="bid",
                count="80",
                instrument_type="swap",
            ),
        )
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_explicit_future_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/amend").mock(
            return_value=httpx.Response(200, json=_AMEND_RESP)
        )
        perps_client.orders.amend(
            "ord-1",
            ticker="BTC-PERP",
            side="bid",
            count="80",
            instrument_type="future",
        )
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "future"

    @respx.mock
    def test_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/orders/ord-1/amend").mock(
            return_value=httpx.Response(200, json=_AMEND_RESP)
        )
        perps_client.orders.amend("ord-1", ticker="BTC-PERP", side="bid", count="80")
        body = json.loads(route.calls[0].request.content)
        assert "instrument_type" not in body

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValidationError):
            AmendMarginOrderRequest(
                ticker="BTC-PERP",
                side="bid",
                count="80",
                instrument_type="option",  # type: ignore[arg-type]
            )

    def test_request_plus_kwarg_raises(self, perps_client: PerpsClient) -> None:
        with pytest.raises(TypeError, match="not both"):
            perps_client.orders.amend(
                "ord-1",
                request=AmendMarginOrderRequest(ticker="BTC-PERP", side="bid", count="80"),
                instrument_type="swap",
            )


class TestTransferPositionBody:
    @respx.mock
    def test_kwarg_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/fcm/positions/transfers").mock(
            return_value=httpx.Response(201, json={"position_transfer_id": "pt-1"})
        )
        perps_client.fcm.transfer_position(**_transfer_kwargs(instrument_type="swap"))  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_request_model_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/fcm/positions/transfers").mock(
            return_value=httpx.Response(201, json={"position_transfer_id": "pt-1"})
        )
        perps_client.fcm.transfer_position(request=_transfer_request(instrument_type="swap"))
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"

    @respx.mock
    def test_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/fcm/positions/transfers").mock(
            return_value=httpx.Response(201, json={"position_transfer_id": "pt-1"})
        )
        perps_client.fcm.transfer_position(**_transfer_kwargs())  # type: ignore[arg-type]
        body = json.loads(route.calls[0].request.content)
        assert "instrument_type" not in body

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValidationError):
            _transfer_request(instrument_type="option")

    def test_request_plus_kwarg_raises(self, perps_client: PerpsClient) -> None:
        with pytest.raises(TypeError, match="not both"):
            perps_client.fcm.transfer_position(
                request=_transfer_request(),
                instrument_type="swap",
            )

    @respx.mock
    async def test_async_kwarg_sends_swap(self, async_perps_client: AsyncPerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/fcm/positions/transfers").mock(
            return_value=httpx.Response(201, json={"position_transfer_id": "pt-1"})
        )
        await async_perps_client.fcm.transfer_position(
            **_transfer_kwargs(instrument_type="swap")  # type: ignore[arg-type]
        )
        body = json.loads(route.calls[0].request.content)
        assert body["instrument_type"] == "swap"
        await async_perps_client.close()


# ── query endpoints ──────────────────────────────────────────────────────────


class TestCancelQuery:
    @respx.mock
    def test_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/orders/ord-1").mock(
            return_value=httpx.Response(200, json=_CANCEL_RESP)
        )
        perps_client.orders.cancel("ord-1", instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"

    @respx.mock
    def test_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/orders/ord-1").mock(
            return_value=httpx.Response(200, json=_CANCEL_RESP)
        )
        perps_client.orders.cancel("ord-1")
        assert "instrument_type" not in dict(route.calls[0].request.url.params)

    @respx.mock
    def test_explicit_future_sent(self, perps_client: PerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/orders/ord-1").mock(
            return_value=httpx.Response(200, json=_CANCEL_RESP)
        )
        perps_client.orders.cancel("ord-1", instrument_type="future")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "future"

    @respx.mock
    async def test_async_sends_swap(self, async_perps_client: AsyncPerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/orders/ord-1").mock(
            return_value=httpx.Response(200, json=_CANCEL_RESP)
        )
        await async_perps_client.orders.cancel("ord-1", instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"
        await async_perps_client.close()


class TestOrderGroupsQuery:
    @respx.mock
    def test_create_sends_swap_as_query_not_body(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/order_groups/create").mock(
            return_value=httpx.Response(201, json={"order_group_id": "og-1", "subaccount": 0})
        )
        perps_client.order_groups.create(contracts_limit=10, instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"
        body = json.loads(route.calls[0].request.content)
        assert "instrument_type" not in body
        assert body == {"contracts_limit": 10}

    @respx.mock
    def test_create_request_plus_query(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/order_groups/create").mock(
            return_value=httpx.Response(201, json={"order_group_id": "og-1", "subaccount": 0})
        )
        perps_client.order_groups.create(
            request=CreateOrderGroupRequest(contracts_limit=10),
            instrument_type="swap",
        )
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"
        assert "instrument_type" not in json.loads(route.calls[0].request.content)

    @respx.mock
    def test_create_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.post(f"{BASE}/margin/order_groups/create").mock(
            return_value=httpx.Response(201, json={"order_group_id": "og-1", "subaccount": 0})
        )
        perps_client.order_groups.create(contracts_limit=10)
        assert "instrument_type" not in dict(route.calls[0].request.url.params)

    @respx.mock
    def test_delete_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/order_groups/og-1").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.delete("og-1", instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"

    @respx.mock
    def test_delete_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.delete(f"{BASE}/margin/order_groups/og-1").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.delete("og-1")
        assert "instrument_type" not in dict(route.calls[0].request.url.params)

    @respx.mock
    def test_reset_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.put(f"{BASE}/margin/order_groups/og-1/reset").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.reset("og-1", instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"

    @respx.mock
    def test_trigger_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.put(f"{BASE}/margin/order_groups/og-1/trigger").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.trigger("og-1", instrument_type="swap")
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"

    @respx.mock
    def test_update_limit_sends_swap(self, perps_client: PerpsClient) -> None:
        route = respx.put(f"{BASE}/margin/order_groups/og-1/limit").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.update_limit(
            "og-1", contracts_limit=25, instrument_type="swap"
        )
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "swap"
        assert "instrument_type" not in json.loads(route.calls[0].request.content)

    @respx.mock
    def test_update_limit_request_plus_query(self, perps_client: PerpsClient) -> None:
        route = respx.put(f"{BASE}/margin/order_groups/og-1/limit").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.update_limit(
            "og-1",
            request=UpdateOrderGroupLimitRequest(contracts_limit=25),
            instrument_type="future",
        )
        assert dict(route.calls[0].request.url.params)["instrument_type"] == "future"

    @respx.mock
    def test_update_limit_omitted_not_sent(self, perps_client: PerpsClient) -> None:
        route = respx.put(f"{BASE}/margin/order_groups/og-1/limit").mock(
            return_value=httpx.Response(200, json={})
        )
        perps_client.order_groups.update_limit("og-1", contracts_limit=25)
        assert "instrument_type" not in dict(route.calls[0].request.url.params)

    @respx.mock
    async def test_async_create_and_delete(self, async_perps_client: AsyncPerpsClient) -> None:
        create = respx.post(f"{BASE}/margin/order_groups/create").mock(
            return_value=httpx.Response(201, json={"order_group_id": "og-a", "subaccount": 0})
        )
        delete = respx.delete(f"{BASE}/margin/order_groups/og-a").mock(
            return_value=httpx.Response(200, json={})
        )
        await async_perps_client.order_groups.create(
            contracts_limit=8, instrument_type="swap"
        )
        await async_perps_client.order_groups.delete("og-a", instrument_type="swap")
        assert dict(create.calls[0].request.url.params)["instrument_type"] == "swap"
        assert dict(delete.calls[0].request.url.params)["instrument_type"] == "swap"
        await async_perps_client.close()
