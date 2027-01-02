"""Perps GET routing to the dedicated read host."""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
import respx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from kalshi._base_client import AsyncTransport, SyncTransport
from kalshi.auth import KalshiAuth
from kalshi.client import KalshiClient
from kalshi.config import KalshiConfig
from kalshi.errors import KalshiError
from kalshi.perps import AsyncPerpsClient, PerpsClient, PerpsConfig
from kalshi.perps.config import (
    PERPS_DEMO_BASE_URL,
    PERPS_DEMO_READ_BASE_URL,
    PERPS_DEMO_WS_URL,
    PERPS_PRODUCTION_BASE_URL,
    PERPS_PRODUCTION_READ_BASE_URL,
    PERPS_PRODUCTION_WS_URL,
)
from kalshi.testing import RecordingTransport, ReplayTransport
from kalshi.testing._fixtures import fixture_filename

TRADE_DEMO = PERPS_DEMO_BASE_URL
READ_DEMO = PERPS_DEMO_READ_BASE_URL
TRADE_PROD = PERPS_PRODUCTION_BASE_URL
READ_PROD = PERPS_PRODUCTION_READ_BASE_URL

_MOVED = {
    "error": {
        "code": "read_endpoint_moved",
        "message": "Use https://external-api-read.demo.kalshi.co with the same request path.",
    }
}


def _fast(**kwargs: object) -> dict[str, object]:
    out: dict[str, object] = {
        "timeout": 5.0,
        "max_retries": 2,
        "retry_base_delay": 0.01,
        "retry_max_delay": 0.1,
    }
    out.update(kwargs)
    return out


def _verify_get_signature(
    request: httpx.Request, rsa_private_key: rsa.RSAPrivateKey, path: str
) -> None:
    ts = request.headers["KALSHI-ACCESS-TIMESTAMP"]
    sig = base64.b64decode(request.headers["KALSHI-ACCESS-SIGNATURE"])
    rsa_private_key.public_key().verify(
        sig,
        f"{ts}GET{path}".encode(),
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.DIGEST_LENGTH,
        ),
        hashes.SHA256(),
    )


@pytest.fixture
def demo_config() -> PerpsConfig:
    return PerpsConfig.demo(**_fast())


@pytest.fixture
def sync_demo(test_auth: KalshiAuth, demo_config: PerpsConfig) -> Iterator[SyncTransport]:
    t = SyncTransport(test_auth, demo_config, read_base_url=demo_config.read_base_url)
    try:
        yield t
    finally:
        t.close()


class TestReadBaseUrlProperty:
    def test_production_factory(self) -> None:
        assert PerpsConfig.production().read_base_url == PERPS_PRODUCTION_READ_BASE_URL

    def test_demo_factory(self) -> None:
        assert PerpsConfig.demo().read_base_url == PERPS_DEMO_READ_BASE_URL

    def test_default_is_production_read(self) -> None:
        assert PerpsConfig().read_base_url == PERPS_PRODUCTION_READ_BASE_URL

    def test_trailing_slash_still_maps(self) -> None:
        c = PerpsConfig(base_url=PERPS_DEMO_BASE_URL + "/", ws_base_url=PERPS_DEMO_WS_URL)
        assert c.read_base_url == PERPS_DEMO_READ_BASE_URL

    def test_explicit_port_is_none(self) -> None:
        c = PerpsConfig(
            base_url="https://external-api.kalshi.com:443/trade-api/v2",
            ws_base_url=PERPS_PRODUCTION_WS_URL,
        )
        assert c.read_base_url is None

    def test_allow_unknown_host_is_none(self) -> None:
        c = PerpsConfig(
            base_url="https://perps-proxy.example.com/trade-api/v2",
            ws_base_url=PERPS_PRODUCTION_WS_URL,
            allow_unknown_host=True,
        )
        assert c.read_base_url is None

    def test_localhost_is_none(self) -> None:
        c = PerpsConfig(
            base_url="http://localhost/trade-api/v2",
            ws_base_url="ws://localhost/trade-api/ws/v2/margin",
        )
        assert c.read_base_url is None


class TestSyncRouting:
    @respx.mock
    def test_get_goes_to_read_host_writes_stay_on_trading(
        self, sync_demo: SyncTransport
    ) -> None:
        get_route = respx.get(f"{READ_DEMO}/margin/markets").mock(
            return_value=httpx.Response(200, json={"markets": []})
        )
        post_route = respx.post(f"{TRADE_DEMO}/margin/orders").mock(
            return_value=httpx.Response(200, json={})
        )
        put_route = respx.put(f"{TRADE_DEMO}/margin/order_groups/og-1/reset").mock(
            return_value=httpx.Response(200, json={})
        )
        delete_route = respx.delete(f"{TRADE_DEMO}/margin/order_groups/og-1").mock(
            return_value=httpx.Response(200, json={})
        )
        trading_get = respx.get(f"{TRADE_DEMO}/margin/markets").mock(
            return_value=httpx.Response(200, json={"markets": []})
        )
        prod_get = respx.get(f"{READ_PROD}/margin/markets").mock(
            return_value=httpx.Response(200, json={"markets": []})
        )
        prod_post = respx.post(f"{TRADE_PROD}/margin/orders").mock(
            return_value=httpx.Response(200, json={})
        )

        sync_demo.request("GET", "/margin/markets")
        sync_demo.request("POST", "/margin/orders", json={})
        sync_demo.request("PUT", "/margin/order_groups/og-1/reset", json={})
        sync_demo.request("DELETE", "/margin/order_groups/og-1")

        assert get_route.call_count == 1
        assert post_route.call_count == 1
        assert put_route.call_count == 1
        assert delete_route.call_count == 1
        assert not trading_get.called
        assert not prod_get.called
        assert not prod_post.called
        assert get_route.calls.last.request.url.host == "external-api-read.demo.kalshi.co"
        assert post_route.calls.last.request.url.host == "external-api.demo.kalshi.co"

    @respx.mock
    def test_head_patch_options_stay_on_trading(self, sync_demo: SyncTransport) -> None:
        for method, register in (
            ("HEAD", respx.head),
            ("PATCH", respx.patch),
            ("OPTIONS", respx.options),
        ):
            trade = register(f"{TRADE_DEMO}/margin/markets").mock(
                return_value=httpx.Response(200)
            )
            read = register(f"{READ_DEMO}/margin/markets").mock(
                return_value=httpx.Response(200)
            )
            sync_demo.request(method, "/margin/markets")
            assert trade.called, method
            assert not read.called, method

    @respx.mock
    def test_lowercase_get_still_uses_read_host(self, sync_demo: SyncTransport) -> None:
        route = respx.get(f"{READ_DEMO}/margin/markets").mock(
            return_value=httpx.Response(200, json={})
        )
        sync_demo.request("get", "/margin/markets")
        assert route.called

    @respx.mock
    def test_production_get_stays_on_production_hosts(
        self, test_auth: KalshiAuth
    ) -> None:
        cfg = PerpsConfig.production(**_fast())
        t = SyncTransport(test_auth, cfg, read_base_url=cfg.read_base_url)
        try:
            get_route = respx.get(f"{READ_PROD}/margin/markets").mock(
                return_value=httpx.Response(200, json={})
            )
            post_route = respx.post(f"{TRADE_PROD}/margin/orders").mock(
                return_value=httpx.Response(200, json={})
            )
            demo_get = respx.get(f"{READ_DEMO}/margin/markets").mock(
                return_value=httpx.Response(200, json={})
            )
            demo_post = respx.post(f"{TRADE_DEMO}/margin/orders").mock(
                return_value=httpx.Response(200, json={})
            )
            t.request("GET", "/margin/markets")
            t.request("POST", "/margin/orders", json={})
            assert get_route.called
            assert post_route.called
            assert not demo_get.called
            assert not demo_post.called
        finally:
            t.close()

    @respx.mock
    def test_signature_covers_trade_api_path(
        self,
        sync_demo: SyncTransport,
        rsa_private_key: rsa.RSAPrivateKey,
    ) -> None:
        captured: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(request)
            return httpx.Response(200, json={})

        respx.get(f"{READ_DEMO}/margin/markets").mock(side_effect=handler)
        sync_demo.request("GET", "/margin/markets")
        sent = captured[0]
        assert sent.url.host == "external-api-read.demo.kalshi.co"
        assert sent.url.path == "/trade-api/v2/margin/markets"
        _verify_get_signature(sent, rsa_private_key, "/trade-api/v2/margin/markets")

    def test_get_retries_stay_on_read_host(
        self, test_auth: KalshiAuth, demo_config: PerpsConfig, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("kalshi._base_client.time.sleep", lambda _d: None)
        hosts: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            hosts.append(request.url.host or "")
            if len(hosts) == 1:
                return httpx.Response(429, json={"message": "rl"})
            if len(hosts) == 2:
                return httpx.Response(503, json={"message": "unavailable"})
            return httpx.Response(200, json={"ok": True})

        t = SyncTransport(
            test_auth,
            demo_config,
            transport=httpx.MockTransport(handler),
            read_base_url=demo_config.read_base_url,
        )
        try:
            resp = t.request("GET", "/margin/markets")
        finally:
            t.close()
        assert resp.status_code == 200
        assert hosts == [
            "external-api-read.demo.kalshi.co",
            "external-api-read.demo.kalshi.co",
            "external-api-read.demo.kalshi.co",
        ]

    @respx.mock
    def test_410_read_endpoint_moved_is_kalshi_error(
        self, sync_demo: SyncTransport
    ) -> None:
        respx.get(f"{READ_DEMO}/margin/markets").mock(
            return_value=httpx.Response(410, json=_MOVED)
        )
        with pytest.raises(KalshiError) as ei:
            sync_demo.request("GET", "/margin/markets")
        assert ei.value.status_code == 410

    @respx.mock
    def test_3xx_location_is_not_followed(self, sync_demo: SyncTransport) -> None:
        respx.get(f"{READ_DEMO}/margin/markets").mock(
            return_value=httpx.Response(
                302, headers={"Location": "https://evil.example/steal"}
            )
        )
        evil = respx.get("https://evil.example/steal").mock(
            return_value=httpx.Response(200, json={"ok": True})
        )
        with pytest.raises(KalshiError) as ei:
            sync_demo.request("GET", "/margin/markets")
        assert ei.value.status_code == 302
        assert not evil.called


class TestAsyncRouting:
    @respx.mock
    async def test_get_goes_to_read_host_writes_stay_on_trading(
        self, test_auth: KalshiAuth, demo_config: PerpsConfig
    ) -> None:
        t = AsyncTransport(test_auth, demo_config, read_base_url=demo_config.read_base_url)
        try:
            get_route = respx.get(f"{READ_DEMO}/margin/markets").mock(
                return_value=httpx.Response(200, json={})
            )
            post_route = respx.post(f"{TRADE_DEMO}/margin/orders").mock(
                return_value=httpx.Response(200, json={})
            )
            put_route = respx.put(f"{TRADE_DEMO}/margin/order_groups/og-1/reset").mock(
                return_value=httpx.Response(200, json={})
            )
            delete_route = respx.delete(f"{TRADE_DEMO}/margin/order_groups/og-1").mock(
                return_value=httpx.Response(200, json={})
            )
            prod_get = respx.get(f"{READ_PROD}/margin/markets").mock(
                return_value=httpx.Response(200, json={})
            )
            await t.request("GET", "/margin/markets")
            await t.request("POST", "/margin/orders", json={})
            await t.request("PUT", "/margin/order_groups/og-1/reset", json={})
            await t.request("DELETE", "/margin/order_groups/og-1")
            assert get_route.called
            assert post_route.called
            assert put_route.called
            assert delete_route.called
            assert not prod_get.called
        finally:
            await t.close()

    @respx.mock
    async def test_signature_covers_trade_api_path(
        self,
        test_auth: KalshiAuth,
        demo_config: PerpsConfig,
        rsa_private_key: rsa.RSAPrivateKey,
    ) -> None:
        captured: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(request)
            return httpx.Response(200, json={})

        t = AsyncTransport(test_auth, demo_config, read_base_url=demo_config.read_base_url)
        try:
            respx.get(f"{READ_DEMO}/margin/markets").mock(side_effect=handler)
            await t.request("GET", "/margin/markets")
        finally:
            await t.close()
        sent = captured[0]
        assert sent.url.host == "external-api-read.demo.kalshi.co"
        _verify_get_signature(sent, rsa_private_key, "/trade-api/v2/margin/markets")

    async def test_get_retries_stay_on_read_host(
        self, test_auth: KalshiAuth, demo_config: PerpsConfig, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async def _no_sleep(_d: float) -> None:
            return None

        monkeypatch.setattr("kalshi._base_client.asyncio.sleep", _no_sleep)
        hosts: list[str] = []

        class _Stub(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
                hosts.append(request.url.host or "")
                if len(hosts) == 1:
                    return httpx.Response(429, json={"message": "rl"})
                return httpx.Response(200, json={"ok": True})

        t = AsyncTransport(
            test_auth,
            demo_config,
            transport=_Stub(),
            read_base_url=demo_config.read_base_url,
        )
        try:
            resp = await t.request("GET", "/margin/markets")
        finally:
            await t.close()
        assert resp.status_code == 200
        assert hosts == [
            "external-api-read.demo.kalshi.co",
            "external-api-read.demo.kalshi.co",
        ]

    @respx.mock
    async def test_410_read_endpoint_moved_is_kalshi_error(
        self, test_auth: KalshiAuth, demo_config: PerpsConfig
    ) -> None:
        t = AsyncTransport(test_auth, demo_config, read_base_url=demo_config.read_base_url)
        try:
            respx.get(f"{READ_DEMO}/margin/markets").mock(
                return_value=httpx.Response(410, json=_MOVED)
            )
            with pytest.raises(KalshiError) as ei:
                await t.request("GET", "/margin/markets")
            assert ei.value.status_code == 410
        finally:
            await t.close()

    @respx.mock
    async def test_3xx_location_is_not_followed(
        self, test_auth: KalshiAuth, demo_config: PerpsConfig
    ) -> None:
        t = AsyncTransport(test_auth, demo_config, read_base_url=demo_config.read_base_url)
        try:
            respx.get(f"{READ_DEMO}/margin/markets").mock(
                return_value=httpx.Response(
                    302, headers={"Location": "https://evil.example/steal"}
                )
            )
            evil = respx.get("https://evil.example/steal").mock(
                return_value=httpx.Response(200, json={"ok": True})
            )
            with pytest.raises(KalshiError) as ei:
                await t.request("GET", "/margin/markets")
            assert ei.value.status_code == 302
            assert not evil.called
        finally:
            await t.close()


class TestClientWiring:
    @respx.mock
    def test_perps_client_get_and_post(self, test_auth: KalshiAuth) -> None:
        get_route = respx.get(f"{READ_DEMO}/margin/exchange/status").mock(
            return_value=httpx.Response(
                200, json={"exchange_active": True, "trading_active": True}
            )
        )
        post_route = respx.post(f"{TRADE_DEMO}/margin/orders").mock(
            return_value=httpx.Response(
                201,
                json={
                    "order_id": "ord-9",
                    "fill_count": "0.00",
                    "remaining_count": "1.00",
                    "client_order_id": "cid-9",
                },
            )
        )
        with PerpsClient(auth=test_auth, config=PerpsConfig.demo(**_fast())) as client:
            status = client.exchange.status()
            client.orders.create(
                ticker="BTC-PERP",
                client_order_id="cid-9",
                side="bid",
                count="1",
                price="0.56",
                time_in_force="good_till_canceled",
                self_trade_prevention_type="taker_at_cross",
            )
        assert status.exchange_active is True
        assert get_route.called
        assert post_route.called

    @respx.mock
    async def test_async_perps_client_get(self, test_auth: KalshiAuth) -> None:
        route = respx.get(f"{READ_DEMO}/margin/exchange/status").mock(
            return_value=httpx.Response(
                200, json={"exchange_active": True, "trading_active": True}
            )
        )
        async with AsyncPerpsClient(
            auth=test_auth, config=PerpsConfig.demo(**_fast())
        ) as client:
            status = await client.exchange.status()
        assert status.trading_active is True
        assert route.called


class TestCustomBaseUrl:
    @respx.mock
    def test_allow_unknown_host_get_stays(self, test_auth: KalshiAuth) -> None:
        proxy = "https://perps-proxy.example.com/trade-api/v2"
        cfg = PerpsConfig(
            base_url=proxy,
            ws_base_url=PERPS_PRODUCTION_WS_URL,
            allow_unknown_host=True,
            **_fast(max_retries=0),
        )
        assert cfg.read_base_url is None
        route = respx.get(f"{proxy}/margin/markets").mock(
            return_value=httpx.Response(200, json={})
        )
        read = respx.get(f"{READ_PROD}/margin/markets").mock(
            return_value=httpx.Response(200, json={})
        )
        t = SyncTransport(test_auth, cfg, read_base_url=cfg.read_base_url)
        try:
            t.request("GET", "/margin/markets")
        finally:
            t.close()
        assert route.called
        assert not read.called

    @respx.mock
    def test_localhost_get_stays(self, test_auth: KalshiAuth) -> None:
        cfg = PerpsConfig(
            base_url="http://localhost/trade-api/v2",
            ws_base_url="ws://localhost/trade-api/ws/v2/margin",
            **_fast(max_retries=0),
        )
        assert cfg.read_base_url is None
        route = respx.get("http://localhost/trade-api/v2/margin/markets").mock(
            return_value=httpx.Response(200, json={})
        )
        read = respx.get(f"{READ_DEMO}/margin/markets").mock(
            return_value=httpx.Response(200, json={})
        )
        t = SyncTransport(test_auth, cfg, read_base_url=cfg.read_base_url)
        try:
            t.request("GET", "/margin/markets")
        finally:
            t.close()
        assert route.called
        assert not read.called


class TestTransportGuards:
    def test_read_base_url_path_mismatch_raises(self, test_auth: KalshiAuth) -> None:
        cfg = PerpsConfig.demo()
        with pytest.raises(ValueError, match="read_base_url path"):
            SyncTransport(
                test_auth,
                cfg,
                read_base_url="https://external-api-read.demo.kalshi.co/other",
            )

    def test_async_read_base_url_path_mismatch_raises(self, test_auth: KalshiAuth) -> None:
        cfg = PerpsConfig.demo()
        with pytest.raises(ValueError, match="read_base_url path"):
            AsyncTransport(
                test_auth,
                cfg,
                read_base_url="https://external-api-read.demo.kalshi.co/other",
            )


class TestCoreClientUnaffected:
    @respx.mock
    def test_kalshi_client_get_stays_on_prediction_host(self, test_auth: KalshiAuth) -> None:
        pred = respx.get("https://demo-api.kalshi.co/trade-api/v2/exchange/status").mock(
            return_value=httpx.Response(
                200, json={"exchange_active": True, "trading_active": True}
            )
        )
        perps_read = respx.get(f"{READ_DEMO}/exchange/status").mock(
            return_value=httpx.Response(
                200, json={"exchange_active": False, "trading_active": False}
            )
        )
        with KalshiClient(auth=test_auth, config=KalshiConfig.demo()) as client:
            status = client.exchange.status()
        assert status.exchange_active is True
        assert pred.called
        assert not perps_read.called


class TestReplayByPath:
    def test_record_and_replay_get_matches_path(
        self, tmp_path: Path, test_auth: KalshiAuth
    ) -> None:
        body = json.dumps({"exchange_active": True, "trading_active": True}).encode()

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/trade-api/v2/margin/exchange/status"
            return httpx.Response(
                200,
                headers=[("content-type", "application/json")],
                content=body,
            )

        fixtures = tmp_path / "fixtures"
        rec = RecordingTransport(fixtures, real_transport=httpx.MockTransport(handler))
        with PerpsClient(
            auth=test_auth, config=PerpsConfig.demo(**_fast()), transport=rec
        ) as client:
            first = client.exchange.status()
        assert first.exchange_active is True
        expected = fixtures / fixture_filename("GET", "/trade-api/v2/margin/exchange/status")
        assert expected.exists()

        replay = ReplayTransport(fixtures)
        with PerpsClient(
            auth=test_auth, config=PerpsConfig.demo(**_fast()), transport=replay
        ) as client:
            second = client.exchange.status()
        assert second.trading_active is True
