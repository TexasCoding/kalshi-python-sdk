# Migration

## v22.x → v23.0.0

Reconciles spec drift (Closes #612). **Breaking** for callers of
`AmendOrderV2Request`, `AmendMarginOrderRequest`, and
`perps.orders.amend(..., price=...)` that omit `price`.

### Request model field changes

- **`AmendOrderV2Request.price`** — required. Send both `price` and
  `count` on every amend, even when one or both stay the same. Send the
  current price to keep it. For an expiry-only amend, send the current
  price and total count.

- **`AmendMarginOrderRequest.price`** and
  **`perps.orders.amend(..., price=...)`** — required, same semantics.

```python
# Before:
# AmendOrderV2Request(
#     ticker="MKT-A",
#     side="bid",
#     count=Decimal("10"),
# )

# After:
AmendOrderV2Request(
    ticker="MKT-A",
    side="bid",
    price=Decimal("0.55"),  # send the current price to keep it
    count=Decimal("10"),
)
```

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v21.1.0 → v22.0.0

Reconciles perps spec drift (Closes #540). **Breaking** for constructors
of `MarginMarket` that omit the new required
`funding_invalid_premium_handling`.

### Response model field changes

- **Perps `MarginMarket.funding_invalid_premium_handling`** — required
  `"dampen"` or `"exclude"`. How funding averages a second with no
  premium (no orderbook sample, no index price, or a trading halt),
  configured at market creation. `dampen` counts that second as a
  premium of 0; `exclude` leaves it out of the average.

Live `markets.list` / `markets.get` callers are unaffected; constructors
and fixtures must pass the new field.

```python
# Before (constructors / test fixtures):
# MarginMarket(
#     ...,
#     funding_deadband=0,
#     funding_cap=1,
#     funding_limit_unit="percentage",
# )

# After:
MarginMarket(
    ...,
    funding_deadband=0,
    funding_cap=1,
    funding_limit_unit="percentage",
    funding_invalid_premium_handling="dampen",
)
```

### Added (non-breaking)

- `perps.markets.bulk_orderbooks(*, tickers)` (sync + async) —
  `GET /margin/markets/orderbooks`. Required `tickers` (1–100),
  comma-joined on the wire. Returns `list[MarginOrderbook]`.

### Klear corporate-action payments (Closes #544)

**Breaking** for constructors and `model_validate` fixtures of
`ObligationEntry` that omit the new required `corporate_action_payments`.

- **`ObligationEntry.corporate_action_payments`** — required
  `list[CorporateActionPaymentDetail]` (may be empty). Cash and split
  corporate-action payments already reflected in settlement PnL. Do not
  add them to the obligation total. Live responses include the array;
  constructors and fixtures must pass it.

```python
# Before (constructors / test fixtures):
# ObligationEntry(
#     ...,
#     funding_payments=[],
# )

# After:
ObligationEntry(
    ...,
    funding_payments=[],
    corporate_action_payments=[],
)
```

`corporate_action_payments_truncated` is optional. Page the full set with
`klear.margin.corporate_action_payments` / `corporate_action_payments_all`
(sync + async) when the flag is set.

`AssetClassLiteral` also accepts `"Equities"`, `"Metals"`, `"Indices"`, and
`"Energy"` (previously `"Crypto"` only). Existing `"Crypto"` callers are
unchanged.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v20.0 → v21.0.0

Reconciles OpenAPI 3.33.0 → 3.34.0 and perps spec drift (Closes #533).
**Breaking** for constructors of `MarginMarket` that omit the new required
funding-limit fields.

### Response model field changes

- **Perps `MarginMarket.funding_deadband`** — required `Decimal` (JSON
  number). Funding deadband configured at market creation, expressed in
  `funding_limit_unit`.
- **Perps `MarginMarket.funding_cap`** — required `Decimal` (JSON number).
  Funding cap configured at market creation, expressed in
  `funding_limit_unit`.
- **Perps `MarginMarket.funding_limit_unit`** — required `"percentage"` or
  `"dollar"`. Unit for the funding limits.

Live `markets.list` / `markets.get` callers are unaffected; constructors
and fixtures must pass the new fields.

```python
# Before (constructors / test fixtures):
# MarginMarket(..., exchange_index=0, market_version=1)

# After:
MarginMarket(
    ...,
    exchange_index=0,
    market_version=1,
    funding_deadband=0,
    funding_cap=1,
    funding_limit_unit="percentage",
)
```

### Added (non-breaking)

- `fcm.create_position_transfer(...)` (sync + async) —
  `POST /fcm/positions/transfers`, plus `CreateFCMPositionTransferRequest` /
  `CreateFCMPositionTransferResponse`.
- Optional `IntraExchangeInstanceTransferRequest.client_transfer_id` and
  `perps.transfers.transfer_instance(..., client_transfer_id=)`.
- Optional `MarginMarket.bid_size` / `ask_size`.
- Perps `portfolio.trades` / `trades_all`: `ticker` is now optional.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v19.0 → v20.0.0

Reconciles perps OpenAPI drift (Closes #531). **Breaking** for
`perps.fcm.create_subtrader(...)` and constructors of
`CreateMarginFCMSubtraderRequest` that omit the new required
`require_category_cap`.

### Request model field changes

- **Perps `CreateMarginFCMSubtraderRequest.require_category_cap`** — required
  `bool`. When true, ordinary orders require an explicit asset-class
  initial-margin cap. Subtrader-wide and market caps do not satisfy this
  requirement. Dedicated liquidation remains allowed. Set at create time and
  cannot be changed afterward. Also required on
  `perps.fcm.create_subtrader(..., require_category_cap=)` (sync + async).

```python
# Before:
# perps.fcm.create_subtrader(subtrader_suffix="desk1")
# CreateMarginFCMSubtraderRequest(subtrader_suffix="desk1")

# After:
perps.fcm.create_subtrader(subtrader_suffix="desk1", require_category_cap=False)
CreateMarginFCMSubtraderRequest(subtrader_suffix="desk1", require_category_cap=False)
```

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v18.0 → v19.0.0

Reconciles upstream OpenAPI **3.32.0** content drift plus matching perps
updates (Closes #529). **Breaking** for constructors of
`MultivariateEventCollection` that omit the new required
`price_level_structure` and `price_ranges`.

### Response model field changes

- **`MultivariateEventCollection.price_level_structure`** — required `str`.
  Price level structure used for new markets created in this collection.
  Existing markets may differ; use the minted `Market`'s
  `price_level_structure` / `price_ranges` for its current pricing.
- **`MultivariateEventCollection.price_ranges`** — required list of
  `{start, end, step}` dicts (empty list allowed; JSON `null` coerces to
  `[]`). Price bands and tick sizes in fixed-point dollars for new markets
  created in this collection. Same wire shape as `Market.price_ranges`.

Live `multivariate_collections.list` / `get` callers are unaffected;
constructors and fixtures must pass the new fields.

```python
# Before (constructors / test fixtures):
# MultivariateEventCollection(..., functional_description="")

# After:
MultivariateEventCollection(
    ...,
    functional_description="",
    price_level_structure="binary",
    price_ranges=[],
)
```

### Added (non-breaking)

- Optional `CreateMarginOrderRequest.market_id` /
  `AmendMarginOrderRequest.market_id` and
  `perps.orders.create(..., market_id=)` /
  `perps.orders.amend(..., market_id=)` (sync + async). Stable exchange
  market UUID; may be supplied with `ticker` (ticker takes precedence when
  both are set). Omit or leave unset so the key is not sent.

## v17.1 → v18.0.0

Reconciles upstream OpenAPI **3.32.0** content drift plus matching perps and
AsyncAPI updates (Closes #527). **Breaking** only for code that constructs
perps `MarginMarket` without `market_version`.

### Response model field changes

- **Perps `MarginMarket.market_version`** — required `int`. Starts at 1 and
  can increase on corporate actions (e.g. a stock split). Pass it as
  `market_version` when creating an order so the server rejects with HTTP
  409 / `market_version_mismatch` if the market changed since you read it.
  Live `markets.list` / `markets.get` callers are unaffected; constructors
  and fixtures must pass the new field.

```python
# Before (constructors / test fixtures):
# MarginMarket(..., exchange_index=0)

# After:
MarginMarket(..., exchange_index=0, market_version=1)
```

### Added (non-breaking)

- Optional `CreateMarginOrderRequest.market_version` and
  `perps.orders.create(..., market_version=)` (sync + async). If set and
  the market's current version differs, the server rejects with HTTP 409 /
  `market_version_mismatch`. Omit or leave unset to skip the check (server
  default 0).

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v17.0 → v17.1.0

Reconciles upstream OpenAPI **3.32.0** (Closes #525). **Non-breaking**
additive APIs.

### Added

- `portfolio.positions` / `positions_all(..., settlement_status=)` on the
  sync and async clients. Values are `"unsettled"`, `"settled"`, and
  `"all"`. This filter was removed in v0.7.0 because it was not in the spec;
  OpenAPI 3.32.0 adds it for real. Omit the kwarg to keep the server default
  (`unsettled`).
- Perps `funding.premium_index(*, ticker, start_ts, end_ts)` (public, no
  auth) plus `MarginPremiumIndexPoint`. `MarginFundingRateEstimate` gains
  optional `premium_index` and `premium_index_ts`.

## v16.0 → v17.0.0

Reconciles upstream OpenAPI **3.31.0** content drift plus matching perps and
AsyncAPI updates (Closes #522). **Breaking** only for code that constructs
`Market` without `settlement_bounds_type`.

### Response model field changes

- **`Market.settlement_bounds_type`** — required `"default"` or `"floor"`.
  `floor` markets may also include optional `settlement_floor` (parsed from
  `settlement_floor_dollars`). Live `markets.list` / `markets.get` callers
  are unaffected; constructors and fixtures must pass the new field.

```python
# Before (constructors / test fixtures):
# Market(...)  # settlement_bounds_type omitted

# After:
Market(..., settlement_bounds_type="default")
# or "floor", optionally with settlement_floor="0.1000"
```

### Added (non-breaking)

- `CreateRFQRequest.obscure_creator_id` and
  `communications.rfqs.create(..., obscure_creator_id=)` — hide the RFQ
  creator ID from other users until successful execution.
- `AmendOrderV2Request.expiration_time` — int64 Unix seconds; omit keeps
  the current expiry, `0` clears it (good-till-canceled).
- Perps `orders.amend(..., expiration_time=)` /
  `AmendMarginOrderRequest.expiration_time` — same semantics.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v15.0 → v16.0.0

Reconciles upstream OpenAPI **3.30.0 → 3.31.0** plus matching perps and
AsyncAPI updates (Closes #519). **Breaking** only for code that constructs
perps `FCMSubtraderRiskControls`, `GetFCMSubtraderRiskControlsResponse`, or
`NotionalRiskLimitResponse` without the new required fields.

### Response model field changes

- **Perps** `FCMSubtraderRiskControls.current_im` — required `Decimal`.
- **Perps** `GetFCMSubtraderRiskControlsResponse.notional_limits` —
  required `list[FCMSubtraderNotionalRiskLimit]`.
- **Perps** `NotionalRiskLimitResponse.total_current_usage` (required
  `Decimal`) and `current_usage_by_market_ticker` (required
  `dict[str, Decimal]`).

```python
# Before (constructors / test fixtures):
# FCMSubtraderRiskControls(subtrader_id="u_desk1", im_cap="100.0000")
# GetFCMSubtraderRiskControlsResponse(risk_controls=[...])
# NotionalRiskLimitResponse(default_notional_value_risk_limit="5000.0000",
#                           notional_value_risk_limits_by_market_ticker={})

# After:
FCMSubtraderRiskControls(subtrader_id="u_desk1", im_cap="100.0000", current_im="42.0000")
GetFCMSubtraderRiskControlsResponse(risk_controls=[...], notional_limits=[])
NotionalRiskLimitResponse(
    default_notional_value_risk_limit="5000.0000",
    notional_value_risk_limits_by_market_ticker={},
    total_current_usage="0",
    current_usage_by_market_ticker={},
)
```

Live `perps.fcm.risk_controls()` / `perps.margin.notional_risk_limit()`
callers are unaffected.

### Added (non-breaking)

- `historical.fills` / `fills_all` / `orders` / `orders_all(..., subaccount=)`
- `markets.list` / `list_all(..., max_updated_ts=)`
- `api_keys.generate(..., key_type=)` (the SDK signer stays RSA-only)
- `fcm.fills()` / `fcm.fills_all()`
- Perps `fcm.update_notional_risk_limit()` / `delete_notional_risk_limit()`

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v14.0 → v15.0.0

Reconciles upstream OpenAPI **3.29.0 → 3.30.0** plus matching perps, Klear,
and AsyncAPI updates (Closes #515, Closes #517). **Breaking** only for code
that constructs `Series`, `GetTargetBalanceAllocationResponse`,
`MarginMarket`, or WS quote created/accepted payloads without the new
required fields.

### Response model field changes

- **`Series.categories`** — required `list[str]`.
- **`GetTargetBalanceAllocationResponse.resting_margin_reservation`** —
  required `"max"` / `"sum"`.
- **Perps** `MarginMarket.underlying_multiplier` — required `str`.
- **WS** `QuoteCreatedPayload.rfq_creator_id` and
  `QuoteAcceptedPayload.rfq_creator_id` — required `str`.

```python
# Before (constructors / test fixtures):
# Series(..., category="Politics")
# GetTargetBalanceAllocationResponse(allocations=[...])
# MarginMarket(..., contract_size="1.000000")
# QuoteCreatedPayload(..., quote_creator_id="u2")

# After:
Series(..., category="Politics", categories=["Politics"])
GetTargetBalanceAllocationResponse(allocations=[...], resting_margin_reservation="sum")
MarginMarket(..., contract_size="1.000000", underlying_multiplier="1")
QuoteCreatedPayload(..., quote_creator_id="u2", rfq_creator_id="u1")
```

Live list / stream callers are unaffected.

### Added (non-breaking)

- `fcm.list_subtraders()` / `create_subtrader()` / blocked-categories /
  event-contract daily cap
- `communications.rfqs.create(..., target_cost_excludes_fees=)`
- `historical.fills(..., min_ts=)` / `orders(..., min_ts=)`
- Klear `estimate_maintenance_margin_metadata` /
  `funding_estimate_by_asset_class` / `funding_schedule`
- Perps WS `update_subscription(..., action="get_snapshot")`

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v13.0 → v14.0.0

Reconciles upstream OpenAPI **3.29.0** content drift plus matching perps,
Klear, and AsyncAPI updates (Closes #510, Closes #511). **Breaking** only
for code that constructs perps WS fill / user-order payloads without
`order_source`.

### Response model field changes

- **Perps WS** `MarginFillPayload.order_source` and
  `MarginUserOrderPayload.order_source` — required `Literal["user", "system"]`.
  Live `subscribe_fill()` / `subscribe_user_orders()` callers are
  unaffected.

```python
# Before (constructors / test fixtures):
# MarginFillPayload(..., post_position="15.00")

# After:
MarginFillPayload(..., post_position="15.00", order_source="user")
```

### Added (non-breaking)

- `live_data.weather_calibrations(city)`
- `api_keys.list(*, fcm_subtrader_id)` and `create`/`generate(fcm_subtrader_id=)`
- `portfolio.set_target_balance_allocation(..., resting_margin_reservation=)`
- `fcm.orders(*, client_order_ids=)` (`subtrader_id` now optional if IDs given)
- `historical.positions(*, subaccount=)`
- Perps `margin.fee_tier_rates()`
- Klear FCM API keys + `member_funding_payments`
- WS `subscribe_cfbenchmarks_value_5hz()`

`Event.available_on_brokers` is now optional (the spec dropped the field).

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v12.0 → v13.0.0

Reconciles upstream OpenAPI **3.28.0 → 3.29.0**, plus matching perps, Klear,
and AsyncAPI updates (Closes #507, Closes #508). **Breaking** only for code
that constructs `Fill`, `MarketPosition`, or `Settlement` without
`exchange_index`.

### Response model field changes

- **`Fill.exchange_index`**, **`MarketPosition.exchange_index`**,
  **`Settlement.exchange_index`** — required `int`. Live
  `orders.fills()` / `portfolio.positions()` / `portfolio.settlements()`
  callers are unaffected.
- **WS** `FillPayload.exchange_index` and `UserOrdersPayload.exchange_index`
  — required `int` (same constructor impact on fixtures).

```python
# Before (constructors / test fixtures):
# Fill(..., outcome_side="yes", book_side="bid")

# After:
Fill(..., outcome_side="yes", book_side="bid", exchange_index=0)
```

### Added (non-breaking)

- `live_data.weather(city, *, from_ts, to, last_sec, detailed)`
- `portfolio.target_balance_allocation()` /
  `set_target_balance_allocation(...)`
- `orders.cancel_all_v2(*, subaccount)`
- Perps exit triggers on `perps.portfolio.*`
- Perps `orders.cancel_all(*, subaccount)`
- Perps FCM `asset_class=` on IM-cap methods
- Klear `settlement_prices()` / `estimate_maintenance_margin()`

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v11.0 → v12.0.0

Reconciles upstream OpenAPI **3.27.0 → 3.28.0**, plus additive perps FCM
risk-control endpoints and a Klear settlement-estimate field (Closes #503).
**Breaking** only for code that constructs `TotalRestingOrderValue` without
the new required breakdown.

### Response model field changes

- **`TotalRestingOrderValue.resting_order_value_breakdown`** — required
  `list[IndexedBalance]`. Live `portfolio.total_resting_order_value()`
  callers are unaffected.

```python
# Before (constructors / test fixtures):
# TotalRestingOrderValue(total_resting_order_value=12345)

# After:
TotalRestingOrderValue(
    total_resting_order_value=12345,
    resting_order_value_breakdown=[],  # or parsed IndexedBalance rows
)
```

Each breakdown row's `.balance` is a `DollarDecimal`, not integer cents —
same type collision as `Balance.balance_breakdown`.

### Added (non-breaking)

- Optional **`exchange_index`** query on `orders.list` / `list_all`,
  `portfolio.positions` / `positions_all`, and `portfolio.fills` /
  `fills_all` (and the deprecated `orders.fills` aliases). Omit for every
  shard.
- **Perps** `fcm.risk_controls()` / `update_risk_controls()` /
  `delete_risk_controls()`.
- **Klear** `MarketSettlementEstimate.session_avg_price_fp` (optional).

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v10.0 → v11.0.0

Reconciles upstream OpenAPI **3.27.0** content, AsyncAPI trade payload fields,
perps `MarginMarket.exchange_index`, and a Klear (SCM) obligation reshape
(Closes #499). **Breaking** for callers of the removed Klear singular endpoints
and for code that constructs a few response models without their new required
fields.

### Removed

- **`klear.margin.active_obligation()`** (sync + async) and
  `GetActiveMarginObligationResponse`. Upstream deleted
  `GET /margin/active_obligation`.
- **`klear.margin.settlement_estimate()`** (sync + async) and
  `GetSettlementEstimateResponse`. Upstream deleted
  `GET /margin/settlement_estimate`.

```python
# Before (gone):
# resp = klear.margin.active_obligation()
# if resp.obligation is not None: ...
# est = klear.margin.settlement_estimate()

# After:
resp = klear.margin.active_obligations()
for ob in resp.obligations:
    ...
est = klear.margin.settlement_estimate_by_asset_class()
```

### Added (non-breaking for most callers)

- **Klear** paged obligation detail rows when inline arrays on
  `ObligationEntry` are truncated (`*_truncated` flags):
  `settlement_details` / `maintenance_margin_details` /
  `funding_payments` (+ `*_all` paginators). Limit max 1000.
- **`ExchangeIndexStatus.description`** (required string).
- **Perps** `MarginMarket.exchange_index` (required int).
- **WS** `TradePayload.is_block_trade` (required bool).

### Response model field changes

- **`SettlementDetail.position_quantity_fp`** — required fixed-point count.
- **`ObligationEntry.funding_payments`** — required list (may be empty);
  optional `*_truncated` flags.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v9.0 → v10.0.0

Reconciles upstream OpenAPI **3.27.0** content (paths still 92; +2 GET
transfer-history ops), AsyncAPI removal of the `multivariate` channel, and
perps `MarginMarket` leverage side maps (Closes #496, #497). **Breaking** for
callers of multivariate lookup (REST + WS).

### Removed

- **`multivariate_collections.lookup_tickers()`** (sync + async) and
  `LookupTickersForMarketInMultivariateEventCollectionRequest` /
  `LookupTickersResponse`. Upstream deleted
  `PUT /multivariate_event_collections/{collection_ticker}/lookup`.
- **WS `subscribe_multivariate()`** and `MultivariateMessage` /
  `MultivariatePayload`. Use RFQs for new multivariate integrations; lifecycle
  remains on `subscribe_multivariate_lifecycle()`.

```python
# No longer available — the upstream REST endpoint and WS channel are gone:
# client.multivariate_collections.lookup_tickers("MVC-1", selected_markets=[...])
# await ws.subscribe_multivariate()

# create_market is still present (deprecated; predates RFQs):
# client.multivariate_collections.create_market(...)
```

### Added (non-breaking)

- **`portfolio.intra_exchange_transfers()`** /
  **`intra_exchange_transfers_all()`** /
  **`get_intra_exchange_transfer(transfer_id)`** — history/detail for
  event↔margined fund moves. Create transfers still via
  `PerpsClient.transfers.transfer_instance()`.
- **`MultivariateEventCollection.exchange_index`** (optional).
- **Perps** `MarginMarket.long_leverage_estimates` /
  `short_leverage_estimates` (optional).

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v8.0 → v9.0.0

Syncs the SDK to core OpenAPI **3.27.0** (and the matching perps / SCM
content) after Kalshi removed subaccount **position** transfers and added
event-keyed live data plus FCM/SCM group surfaces (Closes #492).
**Breaking** for callers of `subaccounts.transfer_position()`.

### Removed

- **`subaccounts.transfer_position()`** (sync + async) and
  `ApplySubaccountPositionTransferRequest` /
  `ApplySubaccountPositionTransferResponse`. Upstream deleted
  `POST /portfolio/subaccounts/positions/transfer` and the matching schemas.

```python
# No longer available — the upstream endpoint 404s:
# client.subaccounts.transfer_position(
#     client_transfer_id=...,
#     from_subaccount=0,
#     to_subaccount=1,
#     market_ticker="...",
#     side="yes",
#     count=1,
#     price=Decimal("0.50"),
# )

# Cash transfers are unchanged:
client.subaccounts.transfer(
    client_transfer_id=...,
    from_subaccount=0,
    to_subaccount=1,
    amount_cents=500,
)
```

### Added (non-breaking)

- **`live_data.get_event(event_ticker, *, range=None)`** → `EventLiveData`
  (`GET /live_data/events/{event_ticker}`).
- **`DecreaseOrderV2Request.market_ticker`** (optional; required when
  `exchange_index=-1`).
- **`Series.exchange_index`** (optional).
- **WS** `MarketLifecyclePayload.exchange_index` (optional).
- **Perps** `fcm.create_subtrader(subtrader_suffix=...)`
  (`POST /margin/fcm/subtraders`).
- **Klear/SCM** subtrader groups: `list_subtrader_groups`,
  `create_subtrader_group`, `update_subtrader_group`,
  `delete_subtrader_group` under `klear.margin`, plus optional
  `group_breakdowns` / `omitted_group_count` on settlement estimates and
  `margin_group_id` on `MaintenanceMarginDetail`.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v7.4 → v8.0.0

Reconciles upstream core OpenAPI / AsyncAPI content under version string
**3.26.0** after Kalshi removed the settlement-advance subaccount surface
(Closes #489, #490). **Breaking** for callers that adopted the v7.4.0
settlement-advance API (methods, request models, and balance fields).

### Removed

- **`subaccounts.lock_settlement_advance()` / `unlock_settlement_advance()`**
  (sync + async) and
  `LockSubaccountForSettlementAdvanceRequest` /
  `LockSubaccountForSettlementAdvanceResponse` /
  `UnlockSubaccountForSettlementAdvanceRequest`.
- **`SubaccountBalance.voluntarily_locked`**, **`settlement_advance`**,
  **`settlement_advance_state`**.

```python
# No longer available — the upstream endpoints 404:
# client.subaccounts.lock_settlement_advance(subaccount_number=1)
# client.subaccounts.unlock_settlement_advance(subaccount_number=1)

resp = client.subaccounts.list_balances()
for bal in resp.subaccount_balances:
    print(bal.subaccount_number, bal.balance, bal.updated_ts)
    # bal.voluntarily_locked / bal.settlement_advance removed
```

### Added (non-breaking)

- Optional **`rfq_creator_id`** / **`subaccount`** on WS
  `QuoteCreatedPayload` / `QuoteAcceptedPayload`, and optional
  **`subaccount`** on `QuoteExecutedPayload`.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v7.3 → v7.4.0

Reconciles upstream core OpenAPI content under version string **3.26.0** for
the settlement-advance subaccount surface (Closes #486). **No breaking
public-API removals.** Response parsing for `list_balances()` now expects the
new required balance fields from the live API.

### Added

- **`subaccounts.lock_settlement_advance()` / `unlock_settlement_advance()`**
  (sync + async) — lock/unlock a subaccount for settlement-advance work.
- **`SubaccountBalance.voluntarily_locked`**, **`settlement_advance`**,
  optional **`settlement_advance_state`**.

```python
lock = client.subaccounts.lock_settlement_advance(subaccount_number=1)
print(lock.settlement_advance_state)

resp = client.subaccounts.list_balances()
for bal in resp.subaccount_balances:
    print(bal.voluntarily_locked, bal.settlement_advance)

client.subaccounts.unlock_settlement_advance(subaccount_number=1)
```

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v7.2 → v7.3.0

Syncs the SDK to core OpenAPI **3.26.0** and closes residual Klear settlement
additive-optional drift (Closes #484). **No breaking changes.**

### Added

- **`historical.positions()` / `positions_all()`** (sync + async) —
  `GET /historical/positions`. Auth required. Returns `PositionsResponse`
  (same shape as `portfolio.positions()`). Filters: `limit`, `cursor`,
  `ticker`, `event_ticker` only — no `count_filter` / `subaccount`.
- **`HistoricalCutoff.market_positions_last_updated_ts`**
  (`AwareDatetime | None`) — archival boundary for historical positions.
- **`omitted_subtrader_count`** (`int | None`) on
  `GetSettlementEstimateResponse` and `AssetClassSettlementEstimate` (Klear).

```python
co = client.historical.cutoff()
if co.market_positions_last_updated_ts is not None:
    for mp in client.historical.positions_all():
        print(mp.ticker, mp.position)
```

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v7.1 → v7.2.0

Reconciles in-place OpenAPI/perps OpenAPI edits under version string **3.25.0**
(no `info.version` bump upstream). **No breaking public-API removals** —
one soft-deprecation and a defensive model relaxation.

### Deprecated: `PerpsClient.orders.list_fcm()` / `list_all_fcm()`

Kalshi removed `GET /margin/fcm/orders` from the perps OpenAPI, so the live
endpoint may 404. The methods (sync + async) are **retained** and emit a
`DeprecationWarning` on each call — same soft-deprecation pattern as
`exchange.announcements()` after 3.24.0. A future major release removes them
once the removal is confirmed permanent.

```python
# Still callable, but warns and may 404:
# perps.orders.list_fcm(subtrader_id="...")
# list(perps.orders.list_all_fcm(subtrader_id="..."))
```

Prediction-API FCM routes (`client.fcm.orders` / `client.fcm.positions` on
`/fcm/*`) are **unchanged**.

### Changed: `SubaccountTransfer` is cash-only on the wire

`GET /portfolio/subaccounts/transfers` no longer returns position-transfer
rows. Upstream dropped `transfer_type` and the position-only fields
(`market_ticker`, `side`, `count`, `price`) from the schema.

- New responses omit those fields; `t.transfer_type` is `None` unless a lagging
  server still sends it.
- Position moves continue via `subaccounts.transfer_position()` (and its
  request/response models) — not via the transfers list.
- The SDK keeps the dropped fields as **optional** so older payloads still
  parse (defensive optional-ization).

```python
page = client.subaccounts.list_transfers()
for t in page:
    # cash row only
    print(t.transfer_id, t.amount_cents, t.from_subaccount, t.to_subaccount)
    # t.transfer_type may be None (no longer required on the wire)
```

### Infra

Claude Code Action workflows (`claude-review` / `@claude`) were removed from
CI; they are not part of the public SDK surface.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v7.0 → v7.1.0

Syncs the SDK to OpenAPI/AsyncAPI spec **3.25.0**. **No breaking changes.**

### Added

- **`MarginMarket.schedule`** (`MarginMarketSchedule | None`, required key) —
  current trading hours for a margin market. `None` means 24/7. Nested fields:
  `is_open`, `next_close_ts`, `next_open_ts` (Unix seconds; nullable by phase).
  If you construct `MarginMarket` instances by hand in tests, pass
  `schedule=None` or a `MarginMarketSchedule(...)`.

### Deferred

- Core OpenAPI lists `POST /portfolio/intra_exchange_instance_transfer`, still
  marked **currently not available**. The core client does not expose it; use
  `PerpsClient.transfers.transfer_instance()` on the margin product
  (Predictions ↔ Perps). Eligible self-clearing members can transfer whole cents between Predictions shard 0 and their USD futures settlement balance.
  Use the primary account on both sides and specify the amount in centicents, in multiples of 100.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v6 → v7.0.0

Syncs the SDK to OpenAPI/AsyncAPI spec **3.24.0**. One breaking change on the
subaccounts surface, one soft-deprecation, three new endpoints, and additive
field/param additions.

### Breaking: position-transfer price is fixed-point dollars, not integer cents

The per-contract price on `subaccounts.transfer_position()` (and the underlying
`ApplySubaccountPositionTransferRequest` / `SubaccountTransfer` models) is renamed
from **`price_cents`** (integer cents, 0–100) to **`price`** (`Decimal`,
fixed-point dollars, 0–1.0). Upstream renamed the wire field `price_cents` →
`price` (`FixedPointDollars`) in 3.24.0.

```python
from decimal import Decimal

# v6 (removed)
# client.subaccounts.transfer_position(
#     client_transfer_id=..., from_subaccount=0, to_subaccount=1,
#     market_ticker="MKT-A", side="yes", count=5, price_cents=55,
# )

# v7 — price is dollars, as a Decimal
client.subaccounts.transfer_position(
    client_transfer_id=...,
    from_subaccount=0,
    to_subaccount=1,
    market_ticker="MKT-A",
    side="yes",
    count=5,
    price=Decimal("0.55"),   # 55¢ cost basis
)
```

The old client-side `0–100` cap is gone. `price` uses `OrderPrice`, which guards
non-negativity and the `$0.0001` tick (matching `CreateOrderRequest`); the upper
bound is the server's to enforce.

### Deprecated: `exchange.announcements()`

Kalshi removed `GET /exchange/announcements` and the `Announcement` schema from
the spec in 3.24.0, so the live endpoint now 404s. `exchange.announcements()`
(sync + async) and the `Announcement` model are **retained** but emit a
`DeprecationWarning` — upstream has transiently dropped endpoints as publishing
glitches before, so the method is kept pending confirmation the removal is
permanent. A future major release removes them.

### Added

- **`communications.quotes.get_for_rfq(rfq_id, quote_id)`** (sync + async) —
  `GET /communications/rfqs/{rfq_id}/quotes/{quote_id}`, the RFQ-scoped get-quote
  (returns `GetQuoteResponse`, the same payload as the flat `quotes.get`).
- **`klear.margin.active_obligations()`** (sync + async) —
  `GET /margin/active_obligations`, all currently-active settlement obligations.
- **`klear.margin.settlement_estimate_by_asset_class()`** (sync + async) —
  `GET /margin/settlement_estimate_by_asset_class`, next-settlement estimates
  keyed by asset class.
- **`SubaccountNettingConfig.exchange_index`** (`int`, required).
- **`portfolio.balance(*, exchange_index=...)`** — optional query param to target
  a specific exchange shard (defaults to 0 server-side).
- **`ObligationEntry.asset_class`** (perps SCM / Klear; `Literal["Crypto"]`).

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v5 → v6.0.0

**Breaking: multivariate lookup-history is gone.** Kalshi removed the
`GET /multivariate_event_collections/{ticker}/lookup` endpoint
(`GetMultivariateEventCollectionLookupHistory`) and the `LookupPoint` schema from
the OpenAPI spec in 3.23.0, so the SDK removed the matching method and model.

### Removed

| Removed (v5)                                        | Replacement |
| --------------------------------------------------- | ----------- |
| `multivariate_collections.lookup_history(...)` (sync + async) | none — the endpoint was deleted upstream |
| `LookupPoint` model (exported from `kalshi` / `kalshi.models`) | none |

Everything else in 6.0.0 is additive and needs no code changes:

- New optional/required response fields on `ApiKey`, `SubaccountTransfer`,
  `MarginPosition`, `MarginRiskPosition`, `MarginOrder`, and the WS
  `market_lifecycle_v2` payload.
- New `subaccounts.transfer_position(...)` method (`POST
  /portfolio/subaccounts/positions/transfer`) for moving open positions between
  subaccounts.
- `subaccounts.create()` gained an optional `exchange_index` argument.

See the [changelog](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list.

## v4 → v5.0.0

**Breaking: the V1 order-write API is gone.** Kalshi removed the V1 order
endpoints from the OpenAPI spec in 3.22.0, so the SDK removed the matching
methods and models. Order writes now go exclusively through the V2
`/portfolio/events/orders` family (the `*_v2` methods, available since 3.18.0).

Read endpoints are unchanged: `orders.get`, `orders.list`, `orders.list_all`,
`orders.queue_positions`, `orders.queue_position`, and `portfolio.fills` all keep
working exactly as before.

### Removed methods → replacement

| Removed (v4)                         | Use instead (v5)                                   |
| ------------------------------------ | -------------------------------------------------- |
| `orders.create(...)`                 | `orders.create_v2(request=CreateOrderV2Request(...))` |
| `orders.cancel(order_id)`            | `orders.cancel_v2(order_id, ...)`                  |
| `orders.amend(order_id, ...)`        | `orders.amend_v2(order_id, request=AmendOrderV2Request(...))` |
| `orders.decrease(order_id, ...)`     | `orders.decrease_v2(order_id, request=DecreaseOrderV2Request(...))` |
| `orders.batch_create(orders=[...])`  | `orders.batch_create_v2(request=BatchCreateOrdersV2Request(orders=[...]))` |
| `orders.batch_cancel(orders=[...])`  | `orders.batch_cancel_v2(request=BatchCancelOrdersV2Request(orders=[...]))` |

The V2 models use a single `price` with a `side` of `"bid"`/`"ask"` (book side),
rather than the V1 `yes_price` / `no_price` + `yes`/`no`:

```python
from decimal import Decimal
from kalshi.models import CreateOrderV2Request

# v4 (removed)
# order = client.orders.create(ticker="MKT-A", side="yes", action="buy", count=1, yes_price="0.56")

# v5
resp = client.orders.create_v2(
    request=CreateOrderV2Request(
        ticker="MKT-A",
        client_order_id="my-idempotency-key",
        side="bid",                      # book side, not yes/no
        count=Decimal("1"),
        price=Decimal("0.56"),
        time_in_force="good_till_canceled",
        self_trade_prevention_type="taker_at_cross",
    )
)
```

### Removed models

These are no longer exported from `kalshi` / `kalshi.models`:
`CreateOrderRequest`, `AmendOrderRequest`, `AmendOrderResponse`,
`DecreaseOrderRequest`, `BatchCreateOrdersRequest`, `BatchCreateOrdersResponse`,
`BatchCreateOrdersResponseEntry`, `BatchCancelOrdersRequest`,
`BatchCancelOrdersResponse`, `BatchCancelOrdersResponseEntry`,
`BatchCancelOrdersRequestOrder`, and the `ActionLiteral` alias. Use the `…V2…`
models instead.

### Other breaking changes

- `communications.quotes.list` / `list_all` (and the `communications.list_quotes`
  / `list_all_quotes` facades) no longer accept `event_ticker` / `market_ticker`
  — those filters were removed from `GET /communications/quotes` upstream.

### New in 5.0.0

- RFQ-scoped quote actions: `communications.quotes.accept_for_rfq`,
  `confirm_for_rfq`, and `delete_for_rfq` (take both `rfq_id` and `quote_id`).
- `cancel_v2(..., market_ticker=...)` and `BatchCancelOrdersV2RequestOrder.market_ticker`
  for `-1` (auto-route) exchange indices.
- `SubaccountBalance.exchange_index`; perps SCM `MarketSettlementEstimate`,
  `SettlementEstimate.positions`, `GetSettlementEstimateResponse.prev_settlement_prices`.

## v3 → v4.0.0

v4.0.0 has **one breaking change** — the Self-Clearing-Member "Klear" API
migrated from cookie-session login to a pre-generated **Bearer token**, because
upstream removed `POST /log_in`. Everything else in v4.0.0 is additive
(`cfbenchmarks_value` WS channel, `AccountResource.upgrade()`,
`AccountApiLimits.grants`, perps `api_limits()`, perps market notional/leverage
fields). The prediction and perps trade-api surfaces are unchanged.

For full BEFORE/AFTER snippets see [v3-to-v4.md](migrations/v3-to-v4.md). Quick
summary of the Klear break:

| Was (v3.x) | Now (v4.0.0) |
|---|---|
| `KlearClient(demo=True)` then `client.login(email=..., password=..., code=...)` | `KlearClient(admin_user_id=..., access_token=..., demo=True)` |
| `KlearClient.from_env()` (URL routing only — no credential env vars) | `KlearClient.from_env()` reads `KALSHI_KLEAR_ADMIN_USER_ID` / `KALSHI_KLEAR_ACCESS_TOKEN` |
| `client.is_authenticated`, `client.auth`, `LogInRequest`, `LogInResponse` | removed |

Generate the token / find your admin user id at <https://klearing.kalshi.com>
(the "Security" page).

## v2.7 → v3.0

v3.0.0 is the first major release in the v3 line. It renames three groups of
public methods (issues `#348`, `#349`, `#351`). The wire protocol is
unchanged from v2.7.0; v3 is purely a Python-API ergonomics break.

**One-release deprecation window.** All old names continue to work in v3.0.0
as `@typing_extensions.deprecated` aliases. Each emits `DeprecationWarning`
on every call. Aliases will be removed no sooner than v3.1.0.

For full BEFORE/AFTER snippets and a one-page search-and-replace cheat sheet,
see [v2-to-v3.md](migrations/v2-to-v3.md). Quick summary:

| Rename | Old (deprecated v3.0.0) | New (v3.0.0+) |
|---|---|---|
| Communications sub-namespaces | `client.communications.list_rfqs(...)` | `client.communications.rfqs.list(...)` |
|   | `client.communications.get_quote(id)` | `client.communications.quotes.get(id)` |
|   | (12 forwarders total across rfqs/quotes) | (same; sub-resource methods) |
| `*_all` naming | `client.markets.list_trades_all(...)` | `client.markets.list_all_trades(...)` |
| `fills` relocation | `client.orders.fills(...)` | `client.portfolio.fills(...)` |
|   | `client.orders.fills_all(...)` | `client.portfolio.fills_all(...)` |

## v2.5 → v2.6

v2.6 ships two behavioral fences, both surface bugs that were already wrong:
``bool`` no longer slips through on integer request fields (`#295`), and
``extra_headers`` cannot carry ``KALSHI-ACCESS-*`` keys (`#298`). Wire
format is unchanged.

### Breaking: `int` request fields reject `bool`

Per `#295`, every integer field on every Request model that lacks a
dedicated validator now rejects ``bool`` at construction. ``bool`` is an
``int`` subclass, so a caller passing ``True``/``False`` silently became
``1``/``0`` and money-routing fields (``subaccount``, ``from_subaccount``,
``amount_cents``, ``count``, etc.) silently misrouted. The fix mirrors
``CreateOrderRequest.buy_max_cost`` (`#243`) across all request models on
both V1 and V2 surfaces:

```python
# v2.5 (silent True → 1)
ApplySubaccountTransferRequest(
    client_transfer_id=uuid4(),
    from_subaccount=True,   # → 1, transfer from subaccount 1
    to_subaccount=True,     # → 1, transfer TO subaccount 1
    amount_cents=True,      # → 1, one cent
)

# v2.6 (raises ValidationError on each bool)
ApplySubaccountTransferRequest(
    client_transfer_id=uuid4(),
    from_subaccount=True,   # ➜ ValidationError: bool is not a valid int here
)
```

A new public alias ``kalshi.StrictInt = Annotated[int, BeforeValidator(...)]``
is exported for downstream models that want the same guard.

### Breaking: `KALSHI-ACCESS-*` rejected in `extra_headers`

Per `#298`, the SDK promised in docs that auth headers could not be forged
via ``extra_headers``. That promise relied on a case-sensitive Python dict
merge: a caller-supplied lowercase ``"kalshi-access-key"`` co-existed with
the SDK-signed uppercase ``"KALSHI-ACCESS-KEY"`` and httpx shipped both raw
header lines on the wire — a forge surface even though the documented
contract said otherwise. Now both the per-request ``extra_headers`` kwarg
and ``KalshiConfig(extra_headers=...)`` reject any key (case-insensitive)
that starts with ``kalshi-access-`` at the construction boundary:

```python
# v2.5 (silently shipped two KALSHI-ACCESS-KEY header lines)
client.markets.list(
    extra_headers={"kalshi-access-key": "forged"},
)

# v2.6 (raises ValueError naming the leaked keys)
client.markets.list(
    extra_headers={"kalshi-access-key": "forged"},
)
# ValueError: extra_headers must not include KALSHI-ACCESS-* keys ...

# Same rejection now fires at construction:
KalshiConfig(extra_headers={"kalshi-access-key": "x"})
# ValueError
```

Companion behavior: `_post(json=...)` / `_put(json=...)` /
`_delete_with_body(json=...)` (and async mirrors) now pin
``Content-Type: application/json`` explicitly. A caller-supplied
``extra_headers={"content-type": "text/plain"}`` previously suppressed
httpx's implicit inference and shipped a JSON body labelled as plain
text; the explicit pin prevents that. Most callers are unaffected.

### Behavioral note: raw `subscribe_orderbook_delta` consumers

Per `#296`, `OrderbookManager._apply_snapshot_inplace` now adopts
``msg.msg.yes`` / ``.no`` by identity for the recv-loop hot path. Raw
consumers of ``subscribe_orderbook_delta`` who receive an
``OrderbookSnapshotMessage`` and hold a reference to ``msg.msg.yes`` /
``.no`` will observe future delta mutations through that reference:

```python
# v2.6 raw subscriber
async for msg in stream:
    if isinstance(msg, OrderbookSnapshotMessage):
        held = msg.msg.yes        # ← LIVE dict, mutated by next delta
```

The high-level ``client.orderbook(ticker)`` / ``subscribe_book(ticker)``
iterators are unaffected — both materialize fresh ``Orderbook`` instances
that are safe to retain. The public ``OrderbookManager.apply_snapshot()``
is also unaffected: it defensively copies after the inplace adoption so
the caller-supplied ``msg`` keeps its original dicts. If you need an
immutable snapshot view from the raw stream, copy explicitly:

```python
async for msg in stream:
    if isinstance(msg, OrderbookSnapshotMessage):
        immutable_yes = dict(msg.msg.yes)
```

## v2.4 → v2.5

v2.5 ships two user-visible breaking changes — both surface bugs that
v2.4's audit missed — plus performance wins on the WS hot path, REST
per-request headers, and a pluggable REST JSON loader. Wire format is
unchanged.

### Breaking: `orders.create()` requires `count` and `action`

Per #242, the kwarg-form `client.orders.create(ticker=..., side=...)`
previously defaulted `action` to `"buy"` and `count` to `1` if you
forgot them — placing a 1-contract live buy with no error. Now both are
required on the kwarg path and the model: `CreateOrderRequest.count`
no longer has a default.

```python
# v2.4 (silent 1-contract buy on the missing kwargs)
client.orders.create(ticker="EXAMPLE-25-T", side="yes")

# v2.5 (raises TypeError before any HTTP request)
client.orders.create(ticker="EXAMPLE-25-T", side="yes")
# TypeError: create() requires `ticker`, `side`, `count`, and `action`

# v2.5 (explicit, works)
client.orders.create(
    ticker="EXAMPLE-25-T",
    side="yes",
    action="buy",
    count=10,
    yes_price="0.65",
)
```

The `request=...` overload is unaffected — `CreateOrderRequest(...)` is
the recommended path for programmatic order construction.

### Breaking: WS + REST model fields widened to `Decimal`

Per #258 and #259, nine model fields previously typed as `str` or
`float` are now `Decimal`-backed via `DollarDecimal` /
`FixedPointCount` / `Decimal`-via-`_coerce_decimal`. This brings them
under the same coercion contract every other money/count field in the
SDK has used since v2.0:

| Field | Was | Now |
|---|---|---|
| `OrderGroupPayload.contracts_limit` (WS) | `str \| None` | `FixedPointCount \| None` |
| `TickerPayload.dollar_volume` (WS) | `str` | `DollarDecimal` |
| `TickerPayload.dollar_open_interest` (WS) | `str` | `DollarDecimal` |
| `Market.floor_strike` | `Decimal \| None` (bare) | `DollarDecimal \| None` |
| `Market.cap_strike` | `Decimal \| None` (bare) | `DollarDecimal \| None` |
| `Event.fee_multiplier_override` | `Decimal \| None` (bare) | `Decimal \| None` (coerced) |
| `MarketLifecyclePayload.floor_strike` (WS) | `Decimal \| None` (bare) | `DollarDecimal \| None` |
| `Series.fee_multiplier` | `float` | `Decimal` (coerced) |
| `SeriesFeeChange.fee_multiplier` | `float` | `Decimal` (coerced) |

Wire format is unchanged — the spec already specified these as decimal
strings or fixed-point. The behavior change is at the Python boundary:

```python
# v2.4
ticker_payload.dollar_volume          # "1234.5600"  (str)
ticker_payload.dollar_volume + 1.0    # TypeError

# v2.5
ticker_payload.dollar_volume          # Decimal("1234.5600")
ticker_payload.dollar_volume + Decimal("1.00")  # Decimal arithmetic
```

If you were already wrapping these in `Decimal(...)` at the consumer
side, that wrapper now becomes a no-op identity coercion — safe to
keep or remove. Float arithmetic against `Series.fee_multiplier` will
now raise `TypeError`; coerce to `Decimal` first.

### Additive: per-request `extra_headers`

Per #253, every public REST resource method now accepts an
`extra_headers` kwarg for distributed-tracing, idempotency, or
per-call routing. `KALSHI-ACCESS-*` signing headers always win, so
callers cannot forge them via this surface.

```python
import uuid

client.orders.create(
    ticker="EXAMPLE-25-T", side="yes", action="buy",
    count=10, yes_price="0.65",
    extra_headers={"Idempotency-Key": str(uuid.uuid4())},
)
```

Client-wide defaults still go via `KalshiConfig.extra_headers`; per-call
values merge on top (later wins).

### Additive: pluggable REST JSON loader

Per #260, `KalshiConfig.rest_json_loads` mirrors the existing
`ws_json_loads` (v2.4 `#209`). Set to `orjson.loads` for ~2–3× faster
list-endpoint parsing:

```python
import orjson
from kalshi import KalshiClient, KalshiConfig

config = KalshiConfig(rest_json_loads=orjson.loads)
client = KalshiClient(auth=..., config=config)
```

Default (`None`) falls back to `httpx.Response.json()`.

### Additive: unknown-host default-fail

Per #250, `KalshiConfig` now rejects `base_url` / `ws_base_url` hosts
outside `{api.elections.kalshi.com, demo-api.kalshi.co, localhost,
127.0.0.1, ::1}` by default. A typo like `kalsi.com` no longer silently
delivers signed requests to the wrong endpoint. Opt-in for mock servers
or custom proxies:

```python
# Either:
config = KalshiConfig(
    base_url="https://my-mock-server.test/trade-api/v2",
    allow_unknown_host=True,
)

# Or process-wide:
os.environ["KALSHI_ALLOW_UNKNOWN_HOST"] = "1"
```

### Additive: split REST/WS environment guard

Per #239, `KalshiClient(demo=True, base_url="https://api.elections.kalshi.com/...")`
(or the env-var equivalent) now raises `ValueError` at construction
instead of silently producing a config where REST hits production but
WS hits demo. If you genuinely need mixed environments, build the
`KalshiConfig` explicitly with both `base_url` and `ws_base_url`
pointing at hosts in the same environment.

### Additive: new typed exceptions

- `KalshiNetworkError` (#240) — exhausted retries on `httpx.ConnectError`,
  `NetworkError`, `RemoteProtocolError`, `ReadError`, or `WriteError`.
  Transport now retries these on idempotent verbs (GET/HEAD/OPTIONS) and
  on `ConnectError` for POST/DELETE (request never reached the wire).
- `KalshiOrderbookUnavailableError` (#257) — raised by the high-level
  `subscribe_book` iterator when the local book is missing between a
  gap-recovery teardown and the new snapshot. Catch and reattach to a
  fresh iterator:

  ```python
  while True:
      try:
          async for book in session.subscribe_book(ticker="EXAMPLE-25-T"):
              ...
      except KalshiOrderbookUnavailableError:
          # gap recovery in flight; reattach
          continue
  ```

- `KalshiBackpressureError` now carries `channel`, `sid`, `client_id`,
  and `maxsize` (#256). Consumers iterating multiple subscriptions can
  route the error by channel:

  ```python
  try:
      async for msg in session.subscribe_ticker(tickers=[...]):
          ...
  except KalshiBackpressureError as e:
      logger.warning("backpressure on %s (sid=%s)", e.channel, e.sid)
  ```

### Additive: `from_env(**kwargs: Unpack[ClientInitKwargs])`

Per #266, `KalshiClient.from_env` and `AsyncKalshiClient.from_env` now
expose a `typing.Unpack`-driven TypedDict signature so typos like
`time_out=10` trip mypy strict at the call site. No runtime change.

### Additive: `portfolio.positions_all()` / `fcm.positions_all()`

Per #269, both endpoints now ship cursor-iterating `*_all()` helpers
matching the rest of the SDK's pagination convention.

```python
for position in client.portfolio.positions_all():
    print(position.ticker, position.position)
```

### Multivariate endpoints emit `DeprecationWarning`

Per #269, `multivariate.create_market` (sync + async) carries a
`@typing_extensions.deprecated` decorator citing the spec's "should not be
used for new integrations" guidance. Use RFQs instead. The endpoint still
works; calls just emit a `DeprecationWarning` on first use.

(`multivariate.lookup_history` was removed in 6.0.0;
`multivariate.lookup_tickers` was removed in 10.0.0 — see the sections above.)

### `orders.list(event_ticker=...)` accepts lists

Per #269, `event_ticker` accepts `list[str] | str | None` on
`OrdersResource.list` and `list_all` (sync + async). Lists are joined
via `_join_tickers` with a spec-enforced `max_items=10`:

```python
for order in client.orders.list_all(event_ticker=["EV1", "EV2", "EV3"]):
    ...
```

### Observable but not breaking

- WS recv loop no longer allocates a `Task` + `shield` per frame (#245).
  Pause/resume now uses a cooperative `Event` + 50 ms poll; lower
  allocation pressure on high-volume markets.
- `subscribe_book` iterator caches the materialized `Orderbook` per
  ticker (#244); consecutive `mgr.get(ticker)` calls without intervening
  mutations return the same object identity.
- `OrderbookSnapshotPayload.yes` and `.no` are now `dict[Decimal, Decimal]`
  rather than `list[tuple[Decimal, Decimal]]` (#263). External consumers
  reading these fields directly will see a dict; iterate `.items()` if
  you need the prior tuple shape.
- `OrderbookSnapshotPayload.yes`/`.no` are now required (no `default=[]`);
  a malformed snapshot raises `ValidationError` (#268).
- `Decimal('NaN')` / `Decimal('Infinity')` rejected at parse and at
  serialize (#270); construct fresh values from finite inputs.
- WS `user_orders` and `communications` payloads now use
  `pydantic.AwareDatetime` (#270); naive RFC3339 strings raise
  `ValidationError` (REST was already strict per v2.4 #234).
- V1 `CreateOrderRequest` enum-style fields (`side`, `action`,
  `time_in_force`, `self_trade_prevention_type`) are now
  `Literal[...]` typed (#270); typos fail at construction instead of
  server-side.
- `Retry-After: -5` and `Retry-After: <past HTTP-date>` now both clamp
  to 0.0 (retry immediately) — the delta-seconds form previously fell
  back to computed backoff while the date form already clamped (#267).

## v2.3 → v2.4

v2.4 ships one user-visible breaking change — the V1 batch order
return shape (#194) — plus several additive surfaces: new typed
exceptions, passphrase-protected PEMs, opt-in HTTP/2, and per-request
`extra_headers`.

### Breaking: `batch_create` / `batch_cancel` return typed envelopes

Per #194, `orders.batch_create` previously returned `list[Order]` and
crashed with `ValidationError` on the first failed leg;
`orders.batch_cancel` returned `None` and discarded the per-leg
`reduced_by_fp` counts the server actually sent. Both now return
typed envelopes matching the V2 family — pair legs by
`client_order_id` and check `entry.error` per leg.

```python
# v2.3
orders: list[Order] = client.orders.batch_create(request=req)
for order in orders:
    print(order.order_id, order.status)

# v2.4
from kalshi.models import BatchCreateOrdersResponse

resp: BatchCreateOrdersResponse = client.orders.batch_create(request=req)
for entry in resp.orders:
    if entry.error is not None:
        logger.error("leg %s failed: %s", entry.client_order_id, entry.error)
        continue
    assert entry.order is not None
    print(entry.order.order_id, entry.order.status)
```

`batch_cancel` follows the same shape: each `resp.orders[i]` exposes
`order_id`, `reduced_by_fp` (the count of contracts that actually
canceled — load-bearing for risk reconciliation), plus
`order`/`error` for the affected leg.

### New typed exceptions

Per #201 / #204 / #226, three new subclasses of `KalshiError` join
the existing hierarchy:

- `KalshiConflictError` — HTTP **409** (e.g. duplicate
  `client_order_id`).
- `KalshiTimeoutError` — `httpx.TimeoutException` at the request
  level. **The server may or may not have processed the request.**
  POST/DELETE still never retry on this; reconcile by querying with
  the original `client_order_id` before issuing a fresh attempt.
- `KalshiPoolExhaustedError` — `httpx.PoolTimeout`. The request
  never reached the wire and IS safe to retry on POST/DELETE.

422 now also routes to `KalshiValidationError` (was 400 only).

```python
from kalshi import (
    KalshiConflictError,
    KalshiTimeoutError,
    KalshiPoolExhaustedError,
)

try:
    client.orders.create(request=req)
except KalshiConflictError:
    existing = client.orders.get_by_client_order_id(req.client_order_id)
except KalshiPoolExhaustedError:
    # never touched the wire — safe to retry
    client.orders.create(request=req)
except KalshiTimeoutError:
    # reconcile before retrying — server may have committed
    existing = client.orders.get_by_client_order_id(req.client_order_id)
```

### Passphrase-protected PEMs

Per #217 / #233, `KalshiAuth.from_pem`, `from_key_path`, `from_env`,
and `try_from_env` accept a `password=` kwarg (`str` / `bytes` / a
zero-arg callable returning either — the callable form lets you
defer fetching the secret from a vault until load-time). `from_env`
/ `try_from_env` also read `KALSHI_PRIVATE_KEY_PASSPHRASE` from the
environment; the explicit `password=` wins when both are set.
Encrypted PEMs no longer have to be stripped to disk first.

```python
auth = KalshiAuth.from_key_path(
    "your-key-id",
    "~/.kalshi/private_key.pem",
    password=lambda: vault.get_secret("kalshi-pem-pass"),
)
```

### Opt-in HTTP/2

Per #233, `KalshiConfig(http2=True)` enables HTTP/2 on the REST
client (off by default for compat). The `h2` dependency is not
installed by default; `KalshiConfig.__post_init__` fail-fasts with a
clear message when `http2=True` is set without it:

```bash
pip install 'kalshi-sdk[http2]'
```

```python
config = KalshiConfig(http2=True)
client = KalshiClient(auth=auth, config=config)
```

### Per-request `extra_headers` (transport-only, for now)

Per #220, `KalshiConfig.extra_headers` sets client-wide default
headers, and `SyncTransport.request(..., extra_headers=...)` /
`AsyncTransport.request(..., extra_headers=...)` merge per-call
overrides on top. `KALSHI-ACCESS-*` signing headers always win, so
callers cannot forge them via this surface. Resource-method plumbing
— so e.g. `client.orders.create(..., extra_headers=...)` works
directly — is tracked in #253 and not yet shipped in v2.4; only the
transport-level entry point is public.

---

## v2.2 → v2.3

v2.3 is additive on the REST surface and **soft-breaking on the WebSocket
surface** in one place: `KalshiWebSocket.run_forever()` no longer returns
silently when nothing has been subscribed. Everything else is opt-in.

### `run_forever()` requires an active subscription

Per closed #175 / #185, `KalshiWebSocket.run_forever()` now raises
`KalshiSubscriptionError` at the call site when no `subscribe_*` call has
landed on the session. The previous silent no-op masked a common mistake —
registering an `@ws.on(channel)` callback without subscribing, then
wondering why no frames arrived (the server only sends frames for channels
the client explicitly subscribed to).

```python
# v2.2 — silently returned, recv loop never ran
async with ws.connect() as session:
    await session.run_forever()

# v2.3 — wrap a subscribe_* call before run_forever()
async with ws.connect() as session:
    await session.subscribe_ticker(tickers=["EXAMPLE-25-T"])
    await session.run_forever()
```

No production usage of the silent shape is known; the foot-gun was the
bug.

### Cooperative shutdown via `run_forever(stop_event=...)`

Per closed #177 / #186, `run_forever()` now accepts an optional
`stop_event: asyncio.Event | None = None`. When set, the recv loop
closes the connection and exits cleanly without raising `CancelledError`
— typically wired to `SIGINT` so Ctrl+C drains in-flight dispatches:

```python
import asyncio
import signal

stop = asyncio.Event()
asyncio.get_running_loop().add_signal_handler(signal.SIGINT, stop.set)

async with ws.connect() as session:
    await session.subscribe_ticker(tickers=["EXAMPLE-25-T"])
    await session.run_forever(stop_event=stop)
```

Omitting `stop_event` preserves v2.2 behavior — external cancellation
still propagates.

### WS resubscribe-window frame stashing

Per #176, the reconnect path used to silently drop data frames that
arrived between the moment `SubscriptionManager` cleared its
`sid → client_id` map and the moment the new sids landed in the
subscribe-response handler. Under burst reconnects on high-volume
channels (`ticker`, `trade`, `fill`), this lost tens of messages per
reconnect.

`SubscriptionManager` now stashes those frames in a per-sid bounded
`collections.deque(maxlen=stash_maxlen)` (default 1000 per sid). After
`resubscribe_all` completes, the stash is drained through the normal
dispatch path so seq trackers advance, orderbook state applies, and
iterator consumers receive the frames in arrival order. No API change —
behavior change only.

### Async RSA-PSS sign offload — `KalshiAuth.close()` for standalone users

Per #178, `KalshiAuth.sign_request_async()` now routes the RSA-PSS sign
through a dedicated `ThreadPoolExecutor(max_workers=2)` lazy-initialised
on first use, so signs don't queue behind `getaddrinfo` / file I/O / other
`to_thread()` work during WS reconnect storms.

If you use `KalshiAuth` **through** `KalshiClient` / `AsyncKalshiClient`,
`client.close()` already tears the executor down for you and no migration
is required. If you instantiate `KalshiAuth` **standalone** (e.g. signing
requests through a custom transport), call `auth.close()` to release the
executor:

```python
from kalshi import KalshiAuth

auth = KalshiAuth.from_key_path("your-key-id", "~/.kalshi/private_key.pem")
try:
    headers = await auth.sign_request_async("GET", "/trade-api/v2/markets")
    ...
finally:
    auth.close()
```

---

## v2.1 → v2.2

v2.2 is **soft-breaking at the response-parse boundary only** (per
#157 / #172). The wire format is unchanged. The behavior change: server
omission of a previously-optional spec-required field now raises
`pydantic.ValidationError` at parse time, instead of silently producing
`field=None` and pushing the surprise to a downstream `NoneType`
attribute access.

### What changed

226 fields across REST models, WS payloads, and helper classes flipped
from `Optional[X] = None` to required, matching what the OpenAPI /
AsyncAPI specs already declared.

Affected response model categories include `Market`, `Order`, `Fill`,
`Event`, `EventMetadata`, `Settlement`, `Trade`, `IncentiveProgram`,
`RFQ`, `Quote`, `OrderGroup` plus its three group-response shapes, and
11 WebSocket payloads — including the new `*_ts_ms` millisecond
timestamps and the `outcome_side` / `book_side` direction encoding the
server already emits. See `CHANGELOG.md` for the full per-model
breakdown.

### Recovery

If you parse live responses and previously branched on `field is None`
for an optional you read from the SDK, you may now hit
`pydantic.ValidationError` at the parse site when the server omits the
field on a malformed event. Wrap the call site:

```python
from pydantic import ValidationError

try:
    market = client.markets.get(ticker)
except ValidationError as exc:
    logger.warning("skipping malformed market %s: %s", ticker, exc)
    continue
```

The vast majority of fields were already populated in practice — only
models with legitimate live-server omission gaps need the try/except.
Two known cases (`Event.product_metadata`, `EventMetadata.market_details`)
ship in v2.3 with `server_omits_despite_required` exclusions baked in
and need no caller action.

### `extra="allow"` everywhere

All WS envelope and helper classes (and the five REST helpers from the
v2.0 sweep — `Page`, `Orderbook`, `OrderbookLevel`, `BidAskDistribution`,
`PriceDistribution`) now uniformly use `model_config = ConfigDict(extra="allow")`.
Additive server fields no longer raise; they land on
`__pydantic_extra__` and round-trip through `model_dump()`.

---

## v2.0 → v2.1

v2.1 syncs the SDK to OpenAPI spec v3.18.0. It's **additive at the resource
surface** — eight new endpoints, several new optional kwargs on existing
methods, and one soft-breaking model-construction change called out below.
Code that only consumes the SDK's responses needs no edits; code that
constructs models directly in tests/mocks needs one small update.

### `Balance.balance_dollars` — required, soft-breaking at construction

Spec v3.18.0 adds `balance_dollars: FixedPointDollars` to
`GetBalanceResponse` as a required field. The server now guarantees it, so
callers parsing API responses (`client.portfolio.balance()`) are unaffected.
**But** any code that builds `Balance(...)` directly — typically test mocks
— will hit `ValidationError` until it adds the field.

```python
# v2.0 — broken in v2.1
Balance(balance=50000, portfolio_value=75000, updated_ts=ts)

# v2.1
Balance(
    balance=50000,
    balance_dollars=Decimal("500.00"),   # new required field
    portfolio_value=75000,
    updated_ts=ts,
)
```

The accompanying optional `balance_breakdown: list[IndexedBalance] | None`
splits the total across exchange shards when present. `IndexedBalance.balance`
is `DollarDecimal` (matching `balance_dollars` units), not cents — same
field name as `Balance.balance` but a different type. Be deliberate when
reading from `balance.balance_breakdown[i].balance`.

### V2 event-market orders

Six new methods on `OrdersResource` / `AsyncOrdersResource` hit the new
`/portfolio/events/orders/*` paths:

- `create_v2(*, request: CreateOrderV2Request)`
- `cancel_v2(order_id, *, subaccount, exchange_index)`
- `amend_v2(order_id, *, request: AmendOrderV2Request, subaccount)`
- `decrease_v2(order_id, *, request: DecreaseOrderV2Request, subaccount)`
- `batch_create_v2(*, request: BatchCreateOrdersV2Request)`
- `batch_cancel_v2(*, request: BatchCancelOrdersV2Request)`

Legacy `/portfolio/orders` keeps working and will be deprecated no earlier
than May 6, 2026. No migration is required to stay on v1 paths. New
event-market trading should target the V2 family for the cleaner shape
(single `bid`/`ask` side, single `price` field, explicit idempotency).

Two important differences from V1:

1. **`client_order_id` is required** on `CreateOrderV2Request` and acts as
   the server-side idempotency key. Reusing a value returns the original
   order rather than placing a new one. Use a fresh UUID4 per call.
2. **`side` uses `BookSideLiteral` (`"bid"` / `"ask"`)**, not V1's
   `SideLiteral` (`"yes"` / `"no"`).

### Spec-driven asymmetry on V2 amend/decrease

`amend_v2` and `decrease_v2` accept `subaccount` as a **resource-method
kwarg** (query param on the wire) but read `exchange_index` from the
**request body**. `cancel_v2` differs again — both are query params there,
because that endpoint has no body. This mirrors the spec exactly:

```python
client.orders.amend_v2(
    "ord-1",
    subaccount=3,                          # query param
    request=AmendOrderV2Request(
        ticker="EVENT-MKT", side="bid",
        price=Decimal("0.55"),
        count=Decimal("10"),
        exchange_index=0,                  # body field
    ),
)
```

### New optional kwargs on existing endpoints

All additive — existing call sites keep working:

- `orders.cancel(*, exchange_index)`, `order_groups.delete(*, exchange_index)`
- `communications.list_rfqs(*, user_filter)`, `communications.list_all_rfqs(*, user_filter)`
- `communications.list_quotes(*, user_filter, rfq_user_filter)`, `communications.list_all_quotes(*, user_filter, rfq_user_filter)`. `user_filter="self"` and `rfq_user_filter="self"` are now standalone satisfiers for the server-side filter requirement (previously only `quote_creator_user_id` / `rfq_creator_user_id` worked).
- `incentive_programs.list(*, incentive_description)` and the `list_all` variant.
- `CreateQuoteRequest.post_only` — pass `post_only=True` to `create_quote()`.
- `exchange_index` on order/amend/decrease/batch-cancel request models.

### New endpoints (additive)

- `portfolio.deposits()` / `portfolio.deposits_all()` — deposit history.
- `portfolio.withdrawals()` / `portfolio.withdrawals_all()` — withdrawal history.
- `account.endpoint_costs()` — token costs for endpoints whose cost differs
  from the default.

### New public types

Added to `kalshi.*` and `kalshi.models.*`:

- Literals: `BookSideLiteral`, `UserFilterLiteral`, `PaymentStatusLiteral`, `PaymentTypeLiteral`.
- Models: `Deposit`, `Withdrawal`, `IndexedBalance`, `AccountEndpointCosts`, `EndpointTokenCost`, and the V2 request/response family.

---

## v1.x → v2.0

v2.0 is mostly additive (new `max_pages` kwarg, `KalshiConfig.http2`/`limits`,
`RateLimit` model export). There are **3 deliberate breaking changes** —
all on the response-model surface, all driven by spec-or-server reality.
Migrate by find/replace.

### `Order.type` → `Order.order_type`

Renamed to avoid shadowing the Python builtin (matching the existing
`milestone_type` / `target_type` / `incentive_type` pattern). Wire format
is unchanged — incoming JSON `type` still populates the field via
`validation_alias`.

```python
# v1
order = client.portfolio.orders.get(order_id="...")
print(order.type)        # → AttributeError after upgrade

# v2
print(order.order_type)  # str | None — "limit" or "market"
```

### `AccountApiLimits.read_limit` / `.write_limit` removed

Replaced with `AccountApiLimits.read` / `.write` of type `RateLimit`. The
published OpenAPI spec declares the limits as ints; the live server
actually returns nested token buckets. v2 matches the server. The old int
fields never worked against the live API.

```python
# v1
limits = client.account.limits()
limits.read_limit   # → AttributeError after upgrade

# v2
limits.read.bucket_capacity   # int
limits.read.refill_rate       # int
# new model exposed: kalshi.RateLimit
```

### Response-model count/size/volume fields retyped

Fields like `Market.volume`, `Fill.count`, `Trade.count`,
`MarketPosition.position` were annotated `DollarDecimal` but semantically
represent integer counts. v2 retypes them to `FixedPointCount`. Runtime
values still come back as `Decimal` — only the type annotation changed,
so `mypy --strict` users may need to update narrow assertions.
`isinstance(x, Decimal)` checks remain valid.

### Non-breaking but worth knowing

- **`*_all()` is now unbounded by default.** The previous internal 1000-page
  cap silently truncated callers iterating beyond ~100k items. Cursor-repeat
  guard is still the safety net against server bugs. Pass `max_pages=N` for
  an explicit cap.
- **Response models uniformly use `extra="allow"`.** 5 models (`Page`,
  `Orderbook`, `OrderbookLevel`, `BidAskDistribution`, `PriceDistribution`)
  that previously silently dropped unknown fields now preserve them on
  `__pydantic_extra__`.
- **WS callbacks no longer suppress queue delivery.** Holding both an `@on()`
  callback and an iterator on the same channel now sees both fire. A
  WARNING logs at register-time so the change is visible to upgraders.

See [CHANGELOG.md](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/CHANGELOG.md)
for the full list including the WS recv-loop overhaul (5 reconnect races
fixed), URL/trade-data log-leak scrubs, and spec-sync supply-chain
hardening.

---

## From `kalshi_python_async`

If you're coming from the predecessor community client `kalshi_python_async`,
this page summarizes the
v1 SDK differences you'll hit. **If you don't recognize that name, you can
skip this page** — there's nothing here that applies to a greenfield
project on `kalshi-sdk`.

The v1 SDK is a clean rewrite rather than an in-place upgrade, so the move
is closer to a port than a patch. Concrete details below are sourced from
the current SDK; predecessor specifics are documented where they exist
in-tree and called out as **unverified** where they don't.

## Why migrate

- **One transport, two surfaces.** v1 ships hand-crafted sync (`KalshiClient`)
  and async (`AsyncKalshiClient`) clients sharing one transport
  implementation — neither sync-wraps-async nor vice versa.
- **Spec-aligned with drift guards.** Models are generated from the Kalshi
  OpenAPI/AsyncAPI specs, and contract tests fail CI when query, request
  body, or WebSocket payload shapes drift from the spec.
- **`mypy --strict` clean**, `py.typed` shipped, Pydantic v2 models
  end-to-end.
- **Safe-by-default retries.** Only `GET`/`HEAD`/`OPTIONS` retry on transient
  errors; `POST`/`DELETE` never do.
- **v1 stability promise.** Public API is stable as of `1.0.0`; breaking
  changes go through a deprecation cycle.

## Imports

Top-level imports come from `kalshi`:

```python
# v1
from kalshi import (
    KalshiClient,
    AsyncKalshiClient,
    KalshiAuth,
    KalshiConfig,
    CreateOrderRequest,
    Market, Order, Page,
    SideLiteral, ActionLiteral, TimeInForceLiteral,
    KalshiError, KalshiNotFoundError, KalshiRateLimitError,
)
```

WebSocket primitives live in `kalshi.ws`:

```python
from kalshi.ws import KalshiWebSocket, OverflowStrategy, ConnectionState
```

The full export list is in
[`kalshi/__init__.py`](https://github.com/TexasCoding/kalshi-python-sdk/blob/main/kalshi/__init__.py).

If you previously imported `from kalshi_python_async import ...`, swap to
`from kalshi import ...`. The exact symbol-by-symbol map is **unverified**
— the v1 surface is not a renaming of an upstream surface, it's a new one
that happens to talk to the same API.

## Auth and client construction

```python
# v1 — three equivalent paths
from kalshi import KalshiClient, KalshiAuth

# A) key file path
client = KalshiClient(
    key_id="your-key-id",
    private_key_path="~/.kalshi/private_key.pem",
    demo=True,
)

# B) environment
#   KALSHI_KEY_ID, KALSHI_PRIVATE_KEY_PATH | KALSHI_PRIVATE_KEY,
#   KALSHI_DEMO=true, KALSHI_API_BASE_URL=...
client = KalshiClient.from_env()

# C) pre-built KalshiAuth (useful for sharing auth with the WebSocket client)
auth = KalshiAuth.from_key_path("your-key-id", "~/.kalshi/private_key.pem")
client = KalshiClient(auth=auth, demo=True)
```

Calling private endpoints on an unauthenticated client raises
`AuthRequiredError` before any network call. Public endpoints (market
data, events, exchange status) work on an unauthenticated client.

`demo=True` selects the sandbox base URL and WebSocket URL together. There
is no separate "base URL switch" you have to remember.

The signing scheme — RSA-PSS / SHA256 / MGF1(SHA256) / salt = digest length —
is identical to what every other Kalshi client uses. You don't touch it
yourself; pass the PEM and key id and you're done.

## Resource calls

The v1 resource methods accept two equivalent input styles:

```python
# kwargs (default for most call sites)
order = client.orders.create(
    ticker="KXPRES-24-DJT",
    side="yes",
    action="buy",
    count=10,
    yes_price="0.65",
    time_in_force="good_till_canceled",
)

# request model
from kalshi import CreateOrderRequest
order = client.orders.create(request=CreateOrderRequest(
    ticker="KXPRES-24-DJT",
    side="yes",
    action="buy",
    count=10,
    yes_price="0.65",
    time_in_force="good_till_canceled",
))
```

Mixing the two raises `TypeError`. Phantom kwargs (anything not on the
underlying request model) also raise `TypeError`. Enum-valued kwargs use
`Literal[...]` types (`SideLiteral`, `ActionLiteral`,
`TimeInForceLiteral`, etc.) so typos fail mypy and IDEs auto-complete the
values.

Prices and counts are decimal dollars. Pass `Decimal`, `int`, or `str`;
never `float`. Internally the SDK uses `Decimal` via the custom
`DollarDecimal` Pydantic type.

The async surface mirrors sync method-for-method on `AsyncKalshiClient`.

## WebSockets

The WebSocket client is async-only:

```python
import asyncio
from kalshi import KalshiAuth, KalshiConfig
from kalshi.ws import KalshiWebSocket

async def main() -> None:
    auth = KalshiAuth.from_key_path("your-key-id", "~/.kalshi/private_key.pem")
    config = KalshiConfig.demo()

    ws = KalshiWebSocket(auth=auth, config=config)
    async with ws.connect() as session:
        stream = await session.subscribe_orderbook_delta(tickers=["KXPRES-24-DJT"])
        async for msg in stream:
            print(msg)

asyncio.run(main())
```

If your predecessor used a sync-style streaming API, wrap the entry point
in `asyncio.run(...)`. The Kalshi feed is push-driven; a real sync API would
have to spawn a thread and bridge a queue, which is exactly what we don't
want to ship as a public surface. See
[WebSocket Streaming](websockets.md) for the full guide, including
per-channel subscribe methods, sequence-gap recovery, backpressure
strategies, and automatic reconnection semantics.

## Errors

The exception hierarchy is rooted at `KalshiError`. Subclasses correspond
to HTTP statuses (`KalshiAuthError` for 401/403, `KalshiNotFoundError` for
404, `KalshiValidationError` for 400, `KalshiRateLimitError` for 429,
`KalshiServerError` for 5xx) plus WebSocket-specific siblings
(`KalshiConnectionError`, `KalshiSubscriptionError`, etc.). See
[Error Handling](errors.md) for the full tree and the status-to-exception
map.

If your predecessor raised string-based errors or untyped exceptions, the
common rewrite is to catch the specific class:

```python
# Before (predecessor — unverified shape):
# try:
#     market = api.get_market(ticker)
# except Exception as e:
#     ...

# After
from kalshi import KalshiNotFoundError, KalshiRateLimitError

try:
    market = client.markets.get(ticker)
except KalshiNotFoundError:
    ...
except KalshiRateLimitError as e:
    backoff_seconds = e.retry_after
```

## Pagination

`Page[T]` replaces ad-hoc list responses:

```python
page = client.markets.list(status="open", limit=200)

for market in page:        # iterable over .items
    ...
len(page)                  # items on this page
page.cursor                # next-page cursor (None on the last page)
page.has_next              # bool

# pandas / polars (optional extras)
df = page.to_dataframe()
df = page.to_polars()
```

For multi-page traversal:

```python
# Sync — Iterator[T]
for market in client.markets.list_all(status="open"):
    ...

# Async — AsyncIterator[T], works directly with `async for`
async for market in async_client.markets.list_all(status="open"):
    ...
```

`list_all()` is unbounded by default — it walks cursors until the server
returns no more pages. Pass `max_pages=N` for an explicit cap; passing
`max_pages=0` raises `ValueError`. The cursor-repeat detector still raises
`KalshiError` if the server hands back a duplicate cursor. See
[Pagination](pagination.md) for the canonical contract.

## Still missing?

If you're porting a specific predecessor call and can't find the v1
equivalent, the [API Reference](reference.md) is the auto-generated
ground truth. Open an issue on
[`TexasCoding/kalshi-python-sdk`](https://github.com/TexasCoding/kalshi-python-sdk/issues)
with the predecessor call and the closest match you found and we'll either
fill in the gap or point to the right method.
