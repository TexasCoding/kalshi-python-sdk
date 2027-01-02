# Perps (margin) trading

Kalshi's **Perps** (perpetual futures / margin) API is a separate exchange on its
own host. The SDK exposes it through standalone clients rather than a namespace on
`KalshiClient`, because the perps exchange uses a different host and Kalshi
recommends **separate API keys** for it.

| Surface | Client | Host (prod / demo) | Auth |
|---|---|---|---|
| Perps REST | `PerpsClient` / `AsyncPerpsClient` | Trading (POST/PUT/DELETE): `external-api.kalshi.com` / `external-api.demo.kalshi.co`; GET: `external-api-read.kalshi.com` / `external-api-read.demo.kalshi.co` (`/trade-api/v2`) | RSA-PSS (same signer as `KalshiClient`) |
| Perps WebSocket | `PerpsWebSocket` | `external-api-margin-ws.kalshi.com` / `external-api-margin-ws.demo.kalshi.co` (`/trade-api/ws/v2/margin`) | RSA-PSS apiKey |
| SCM "Klear" | `KlearClient` / `AsyncKlearClient` | `api.klear.kalshi.com` / `demo-api.kalshi.co` (`/klear-api/v1`) | Bearer `admin_user_id:access_token` |

The RSA-PSS signer and HTTP transport are reused from the prediction API.
On the canonical production and demo trading hosts, GET is sent to the
matching `external-api-read` host with the same `/trade-api/v2` path; POST,
PUT, and DELETE stay on the trading host. Signatures still cover
`/trade-api/v2/...`. A custom `base_url` (localhost, a proxy, or
`allow_unknown_host`) keeps GET on that host.

## Client construction

```python
from kalshi import PerpsClient

# Explicit credentials:
with PerpsClient(
    key_id="your-perps-key-id",
    private_key_path="~/.kalshi/perps_key.pem",
    demo=True,
) as perps:
    print(perps.exchange.status())
```

`PerpsConfig.production()` / `PerpsConfig.demo()` build the canonical environments;
pass a `PerpsConfig` for full control (timeouts, retry policy, custom JSON loaders).
See [Authentication](authentication.md) for how RSA-PSS keys are generated and
[Configuration](configuration.md) for the config surface (shared with `KalshiConfig`).

### Environment variables (`from_env`)

Perps credentials live under a **separate** `KALSHI_PERPS_*` namespace so they
never collide with the prediction-API `KALSHI_*` vars:

| Variable | Purpose |
|---|---|
| `KALSHI_PERPS_KEY_ID` | perps API key id (omit for an unauthenticated client) |
| `KALSHI_PERPS_PRIVATE_KEY` / `KALSHI_PERPS_PRIVATE_KEY_PATH` | RSA private key (PEM string or file) |
| `KALSHI_PERPS_PRIVATE_KEY_PASSPHRASE` | optional passphrase for an encrypted PEM (a `password=` kwarg overrides it) |
| `KALSHI_PERPS_API_BASE_URL` | optional REST base-URL override |
| `KALSHI_PERPS_WS_BASE_URL` | optional WS base-URL override (keeps the WS feed off production when overriding REST) |
| `KALSHI_PERPS_DEMO` | `"true"` routes to the demo exchange |

```python
from kalshi import AsyncPerpsClient

async with AsyncPerpsClient.from_env(demo=True) as perps:
    ...
```

## Resource families

| Attribute | Endpoints |
|---|---|
| `exchange` | `status()`, `enabled()` (per-member access gate), `risk_parameters()` |
| `markets` | `list(*, status, tickers)`, `get()`, `orderbook()`, `bulk_orderbooks(*, tickers)`, `candlesticks()`, `schedules(*, tickers)` |
| `orders` | `create()`, `get()`, `list()` / `list_all()`, `cancel()`, `cancel_all()`, `decrease()`, `amend()` |
| `order_groups` | `list()`, `get()`, `create()`, `delete()`, `reset()`, `trigger()`, `update_limit()` |
| `portfolio` | `positions()`, `fills()` / `fills_all()`, `trades()` / `trades_all()`, cross/isolated exit triggers |
| `margin` | `balance()`, `risk()`, `notional_risk_limit()`, `fee_tiers()`, `fee_tier_rates()`, `api_limits()`, `corporate_actions()`, `corporate_action_payment_history()` |
| `funding` | `rate_estimate()`, `historical_rates()`, `premium_index()`, `history()` |
| `transfers` | `transfer_instance()` (Predictions ↔ Perps. Eligible self-clearing members can transfer whole cents between Predictions shard 0 and their USD futures settlement balance. Use the primary account on both sides and specify the amount in centicents, in multiples of 100.), `create_subaccount()`, `transfer_subaccount()` |
| `fcm` | `create_subtrader(subtrader_suffix=..., require_category_cap=...)`; `risk_controls` / `update_risk_controls` / `delete_risk_controls`; `update_notional_risk_limit` / `delete_notional_risk_limit`; `get_im_cap` / `update_im_cap` / `delete_im_cap`; `transfer_position(...)` |

`markets.list(*, status=, tickers=)` is non-paginated (`GET /margin/markets`).
`tickers` is an optional comma-separated filter (list or pre-joined string);
non-margin tickers are ignored. Omit `tickers` (or pass `None` / `[]`) to
list every margin market.

`markets.bulk_orderbooks(*, tickers)` fetches up to 100 margin orderbooks
in one call (`GET /margin/markets/orderbooks`). `tickers` is required
(1–100) and serializes as a comma-separated query string. A ticker that
is not a margin market returns 404.

```python
books = perps.markets.bulk_orderbooks(tickers=["BTC-PERP", "ETH-PERP"])
for ob in books:
    print(ob.ticker, len(ob.bids), len(ob.asks))

schedules = perps.markets.schedules(tickers=["BTC-PERP", "ETH-PERP"])
for ticker, details in schedules.items():
    print(ticker, len(details.kalshi_trading_holidays))
```

`markets.schedules(*, tickers)` returns recurring Kalshi trading hours and
holiday closures (`GET /margin/markets/schedules`) as a ticker →
`MarginMarketScheduleDetails` map. `tickers` is required (1–100, each 1–200
characters) and serializes as a comma-separated query string. Optional
`kalshi_trading_schedule` is a `MarginTradingCronSchedule` (`timezone` is
`America/New_York`; `open_crons` / `close_crons` are five-field cron lists).
Empty cron arrays mean continuous trading except for
`kalshi_trading_holidays`. Each holiday window's spec field `from` is
`start` on `MarginHolidayWindow` (`until` is the exclusive end).

The margin order side is `bid` / `ask` (not the prediction API's `yes` / `no`).
Order `price` is per contract, not per unit of the underlying.
Orders create/cancel/decrease/amend are POSTs/DELETEs and are **never retried**.
`orders.amend(..., price=)` is required. Send the current price to keep it.
For an expiry-only amend, send the current price and total count. An
explicit `"0.0000"` is rejected. `orders.amend(..., expiration_time=)` is
int64 Unix seconds: omit it to keep
the current expiry, or pass `0` to clear it (good-till-canceled).
`orders.create(..., market_version=)` is the expected market version (starts
at 1 on `MarginMarket.market_version`). If set and the market's current
version differs, the server rejects with HTTP 409 / `market_version_mismatch`.
Omit to skip the check.
`orders.create(..., market_id=)` / `orders.amend(..., market_id=)` is a
stable exchange market UUID. It may be supplied with `ticker` (ticker takes
precedence when both are set). Omit so the key is not sent.
`orders.create(..., subaccount=)` is optional (0 = primary). Omit so the
key is not sent.
Optional `instrument_type` (`"future"` default, `"swap"` for margin event
contracts) on `orders.create` / `decrease` / `amend` (JSON body) and
`orders.cancel` (query param). Requests for margin event contracts must
set it. Send the same value on every request for that order. Omit so the
key is not sent.
The same optional `instrument_type` query param is on
`order_groups.create` / `delete` / `reset` / `trigger` / `update_limit`
(query, not a body field — including on `POST /margin/order_groups/create`).
Send the same value on every request for that order group.
It is also a query param (not a body field) on FCM
`risk_controls` / `update_risk_controls` / `delete_risk_controls`,
`update_notional_risk_limit` / `delete_notional_risk_limit`,
`get_im_cap` / `update_im_cap` / `delete_im_cap`,
`margin.balance` / `margin.notional_risk_limit`, and
`transfers.create_subaccount`. `"future"` selects the futures account
(server default); `"swap"` selects the swaps account. Omit so the key
is not sent.
`portfolio.fills()` omit `subaccount` to return rows across all
subaccounts (subaccount-restricted API keys still only see their locked
subaccount). Pass `subaccount=0` for the primary. `portfolio.positions()`
with `subaccount=0` returns only the primary account's cross-margin
positions; omit `subaccount` to include isolated positions held in a
market's isolated subaccount (64–4095).
`portfolio.trades()` / `trades_all()` take an optional `ticker`; omit it
to retrieve public trades across all margin markets. Optional
`is_block_trade` filters by block / non-block: omit for all trades,
`True` for block trades only, `False` for non-block only (`"false"` is
sent, not dropped). Each `MarginTrade` also carries optional
`is_block_trade` (`bool | None`; `None` when the server omits the key)
and optional `is_auction_trade` (`bool | None`; `None` when the server
omits the key). `is_auction_trade` is true when the trade came from a
market's opening auction (every trade of one auction has the same
price, and `taker_side` is always `bid`).

!!! warning "Deprecated in v7.2.0 — `list_fcm` / `list_all_fcm`"
    Kalshi removed `GET /margin/fcm/orders` from the perps OpenAPI. The SDK
    methods still exist (sync + async) but emit a `DeprecationWarning` and may
    404 against the live API. They will be removed in a future major release
    once the removal is confirmed permanent. Prediction-API FCM
    (`client.fcm.*` on `/fcm/*`) is unchanged.

`fcm.create_subtrader(..., require_category_cap=)` is required (`True` or
`False`). When true, ordinary orders need an explicit asset-class IM cap;
subtrader-wide and market caps do not satisfy this. Dedicated liquidation
remains allowed. The flag is set at create time and cannot be changed.

FCM members can set per-subtrader initial-margin caps. A cap with no
`market_ticker` applies across all markets; a ticker scopes it to one
market. `im_cap` is a non-negative `OrderPrice` (fixed-point dollars):

```python
from decimal import Decimal

caps = perps.fcm.risk_controls(subtrader_id="user_desk1")
perps.fcm.update_risk_controls(
    subtrader_id="user_desk1",
    im_cap=Decimal("100.0000"),
    market_ticker="BTC-PERP",
)
perps.fcm.delete_risk_controls(subtrader_id="user_desk1", market_ticker="BTC-PERP")
# asset_class is mutually exclusive with market_ticker
perps.fcm.risk_controls(subtrader_id="user_desk1", asset_class="Crypto")

# Member-set account notional limit (PUT/DELETE are never retried).
# The exchange enforces the smaller of this value and the Kalshi-set limit.
perps.fcm.update_notional_risk_limit(notional_value_risk_limit=Decimal("5000.0000"))
perps.fcm.delete_notional_risk_limit()

# Account-level initial margin cap (PUT/DELETE are never retried).
# `im_cap` / `current_im` are omitted when unset or unavailable.
cap = perps.fcm.get_im_cap()
perps.fcm.update_im_cap(im_cap=Decimal("10000000.0000"))
perps.fcm.delete_im_cap()
```

`risk_controls()` also returns `notional_limits` (admin-set notional caps for
the same subtrader). Each `FCMSubtraderRiskControls` row includes required
`current_im`. `margin.notional_risk_limit()` reports required
`total_current_usage` and `current_usage_by_market_ticker`, plus optional
`member_notional_value_risk_limit` and
`effective_account_notional_value_risk_limit`.

Exit triggers (stop-loss / take-profit / trailing) sit on a position slot.
Bracket `stop_loss_price` / `take_profit_price` must be strictly positive when
supplied; the client rejects zero and negative values. Optional `count` is
the contracts the trigger closes when it fires; omit it to cover the whole
position. If supplied, it must be a whole number of contracts, or a multiple
of `0.01` on a market whose `fractional_trading_enabled` is true.
Optional per-leg slippage caps: `stop_loss_slippage_amount` /
`take_profit_slippage_amount` (`DollarDecimal`) or
`stop_loss_slippage_bps` / `take_profit_slippage_bps` (0–9999).

```python
from decimal import Decimal
from kalshi.perps.models.portfolio import SetCrossExitTriggerRequest

listed = perps.portfolio.cross_exit_triggers("BTC-PERP")
trig = perps.portfolio.set_cross_exit_trigger(
    "BTC-PERP",
    request=SetCrossExitTriggerRequest(
        kind="bracket",
        stop_loss_price=Decimal("50000.0000"),
        take_profit_price=Decimal("70000.0000"),
    ),
)
perps.portfolio.cancel_cross_exit_trigger("BTC-PERP", trig.id)
```

## Value types & timestamps

- Prices are `DollarDecimal` — `FixedPointDollars` strings with up to 6 decimal
  places, parsed to `Decimal` (no float on the price path).
- Counts are `FixedPointCount` — 2-decimal fixed-point with an `_fp` wire suffix.
- `number/double` ratios (margin thresholds, funding rate) use `MultiplierDecimal`
  to avoid binary-float drift.
- **REST** timestamps are RFC3339 (`AwareDatetime`); some query/response fields are
  Unix-seconds `int`.
- **WebSocket** `*_ms` fields (`ts_ms`, `created_ts_ms`, `next_funding_time_ms`, …)
  are Unix epoch **milliseconds** (`int`). Orderbook deltas also carry optional
  `ts`, tickers optional `time`, and user orders optional `created_time` /
  `last_update_time` / `expiration_time` — RFC3339 with microsecond precision
  (`AwareDatetime | None`). Spec marks ticker `time` and user-order
  `created_time` required (`created_time` may be null); the SDK keeps both
  optional so older messages still parse. Do not convert between the RFC3339
  and millisecond siblings.
- **Notional values** — `MarginMarket` (REST) and the margin ticker WS payload
  carry optional `volume_notional_value` / `volume_24h_notional_value` /
  `open_interest_notional_value` (`DollarDecimal | None`); `MarginMarketCandlestick`
  carries the same fields as **required** (inherent to a settled historical
  record). `MarginMarket.leverage_estimates` maps notional position sizes
  (`"1000"`, `"10000"`, …) to `MultiplierDecimal` leverage, or `None` when margin
  config / price data is unavailable. `MarginMarket.bid_size` / `ask_size`
  (`FixedPointCount | None`) are the resting size at the best bid/ask
  (`bid_size_fp` / `ask_size_fp` on the wire); omitted when market stats are
  unavailable. `MarginMarket.bid` is `0.0000` when there is no bid, so check
  `bid_size` first. `MarginMarket.ask` is a placeholder when there is no
  ask (`922337203685477.5807` or `0.0000`), so check `ask_size` first.
  `MarginMarket.contract_size` is the size of one contract in the market's
  underlying units; `underlying_multiplier` is how many of the underlying
  asset make up one underlying unit. Prices are per contract and track the
  underlying × `underlying_multiplier` × `contract_size`.
  `MarginMarket.reporting_contract_size` (`DollarDecimal | None`;
  spec-required, `None` if absent) is the size of the contract in the
  market's filed product specification, in the same units as
  `contract_size`.
  `MarginMarket.funding_deadband` / `funding_cap`
  (`MultiplierDecimal`) and `funding_limit_unit` (`"percentage"` /
  `"dollar"`) are required; they are the funding limits configured at
  market creation, expressed in `funding_limit_unit`.
  `MarginMarket.funding_invalid_premium_handling` is required
  (`"dampen"` / `"exclude"`): how funding averages a second with no
  premium (no orderbook sample, no index price, or a trading halt).
  `dampen` counts that second as a premium of 0; `exclude` leaves it
  out of the average. `MarginMarket.halt_sources` is optional
  (`list[str] | None`; spec-required, `None` if absent): why the market is halted (`"initial_setup"`,
  `"corporate_action"`, …). Empty means the market is not halted or
  the reason has not been observed — do not read empty as proof the
  market is live.
  `MarginMarket.expiration_ts` (`AwareDatetime | None`) is omitted for
  markets without an expiration. `MarginMarket.underlying_ticker`
  (`str | None`; spec-required, `None` if absent) is the ticker of the
  market's underlying (e.g. `AAPL`, `BRTI`). Empty when the market has
  no underlying. Optional `taker_long_volume_24h` /
  `taker_short_volume_24h` are 24h taker-side contract counts typed like
  `volume_24h` (`FixedPointCount | None`, `_fp` alias accepted).
- **Mark prices** (since the v3.21.0 spec sync) — `MarginMarket` carries three
  optional reference-price objects: `settlement_mark_price`,
  `liquidation_mark_price`, and `reference_price`, each a nested `TickerPrice`
  (`TickerPrice | None`). `TickerPrice` is a new model with `price`
  (`DollarDecimal`, a `FixedPointDollars` USD string) and `ts_ms` (the source
  timestamp in epoch **milliseconds**, `int`). All three are absent from the spec
  `required` list, so they are `None` when the upstream price is unavailable.
  `settlement_mark_price` is a running estimate refreshed every few seconds;
  the mark applied at 12:00 PM / 4:00 PM ET can differ — see
  `GET /margin/settlement_prices`. On the ticker WS payload,
  `liquidation_mark_price` is the last published mark used for margin and
  liquidation; `reference_price` is the underlying reference scaled to one
  contract, from the market's underlying price source, when available.
- **Exchange shard** (SDK v11.0.0) — `MarginMarket.exchange_index` (`int`) is
  required; order groups may only reference markets that share their
  `exchange_index`.
- **Trading schedule** (since the v3.25.0 spec sync / SDK v7.1.0) — `MarginMarket`
  carries a **required** `schedule` key typed `MarginMarketSchedule | None`.
  `None` means the market trades 24/7, except while a 24/7 market is in a
  pre-open session, halted, or waiting for its first open and the pre-open
  data could be read. When present, `MarginMarketSchedule` has `is_open: bool`
  plus `next_close_ts` / `next_open_ts` (`int | None`, Unix epoch **seconds**):
  `next_close_ts` is null while closed, `next_open_ts` is null while open.
  Optional `is_pre_open` (`bool | None`) is whether pre-open order rules apply
  now; `next_pre_open_ts` (`int | None`) is the start of the next pre-open
  session in seconds (null once started or when none is scheduled);
  `pre_open` is a `MarginMarketPreOpen` (`start_ts` / `end_ts` seconds,
  `reference_width_bps` / `top_of_book_width_bps`, 0 when no band) or `None`.
  The spec marks those three required; the SDK keeps them optional so older
  payloads still parse.
- **Market image** — optional `MarginMarket.image_url` (`str | None`), omitted
  when the market has no image.
- **Subaccounts** (since the v3.21.0 spec sync) — `MarginPosition` (the
  `portfolio.positions()` rows) carries a **required** `subaccount` (`int`)
  identifying which subaccount holds the position (0 for primary, 1–63 for
  numbered subaccounts, 64–4095 for a market's isolated subaccount).
  `subaccount_type`
  (`"cross"` / `"isolated"` / `"auto_rebalance"` / `"managed_isolated"` /
  `"swaps"`, or `None` when the key is absent) is optional on `MarginPosition`,
  `MarginSubaccountBalance`, `MarginRiskPosition`, and
  `MarginFundingHistoryEntry`. `managed_isolated` uses the same subaccount
  number as the market's isolated subaccount. `swaps` is a cross-margined
  swaps wallet whose subaccount number is its swaps code. The spec marks it
  required; the SDK keeps it optional so older payloads still parse.
  `MarginPosition.unrealized_pnl` and `MarginFill.realized_pnl` are before
  fees (`fees` is reported separately).
- **Portfolio hedging** (since the v3.23.0 spec sync) — `MarginPosition` and
  `MarginRiskPosition` carry a **required** `is_portfolio` (`bool`), `True` when
  the position is hedged within a portfolio so its margin is computed at the
  portfolio level. `MarginOrder` gained an optional `order_reason`
  (`"liquidation"` / `"take_profit_stop_loss"`) identifying system-generated
  orders. `MarginOrder.subaccount` (`int | None`, 0–63) is present when
  cancel, amend, and decrease can target the order by subaccount number
  (0 primary, 1–63 numbered) and omitted otherwise (managed isolated, ISV,
  and swaps orders).

## Funding mechanics

Funding is the perpetual-futures tether: periodic payments between longs and shorts
keep the perp's mark price near its index. The `funding` resource exposes the
current in-progress estimate, historical applied rates, and the authenticated
user's per-payment history:

```python
est = perps.funding.rate_estimate(ticker="BTC-PERP")
print(est.funding_rate, est.next_funding_time)        # in-progress estimate
print(est.premium_index, est.premium_index_ts)        # optional final-second premium
points = perps.funding.premium_index(
    ticker="BTC-PERP", start_ts=1_700_000_000, end_ts=1_700_003_600
)
rows = perps.funding.history(start_date="2026-01-01", end_date="2026-02-01")
```

`subscribe_ticker` on the WS also carries the live `funding_rate` and
`next_funding_time_ms`.

## Risk & balance introspection

```python
bal = perps.margin.balance(compute_available_balance=True)
for sub in bal.subaccount_balances:
    print(sub.subaccount, sub.account_equity, sub.maintenance_margin)

risk = perps.margin.risk()
print(risk.account_leverage, risk.total_maintenance_margin)
for pos in risk.positions:
    print(pos.market_ticker, pos.position_leverage, pos.estimated_liquidation_price)
```

`perps.margin.api_limits()` (`GET /account/limits/perps`) returns the Perps API
tier limits in the same shape as the prediction API's `client.account.limits()`
(an `AccountApiLimits` with `usage_tier`, `read`/`write` token buckets, and the
`grants` list of `ApiUsageLevelGrant`).

`perps.margin.corporate_actions()` (`GET /margin/corporate_actions`) lists
scheduled notices and notices updated in the last 30 days. Optional
`ticker` / `market_id` filters; omit both for all margin markets. Public
market data (no auth). Scheduled and applied notices include exactly one
terms object matching `type` (`cash`, `split`, `final_settlement`, or
`ticker_change`). Cancelled notices omit terms and `execution_time`.
`status` still accepts the legacy value `lapsed` so stored or older
notices parse. Cash terms may include `adjust_mark_price`,
`halts_trading`, `halt_time` (omitted when trading continues), and
`reopen_time`. Split terms may include `halts_trading` (always true for
stock splits when present), `halt_time`, and `reopen_time`. Spec marks
the halt flags required; the SDK keeps them optional (`None` when
absent) so older payloads still parse. Amounts are `DollarDecimal` US
dollar strings.

```python
notices = perps.margin.corporate_actions(ticker="AAPL-PERP")
for action in notices.corporate_actions:
    print(action.id, action.type, action.status)
    if action.cash is not None:
        print(action.cash.cash_per_contract, action.cash.ex_date)
```

`perps.margin.corporate_action_payment_history(*, start_date, end_date)`
(`GET /margin/corporate_action_payment_history`) returns cash received or
paid for corporate actions (cash dividends, special dividends, and cash
spin-offs) over an inclusive UTC date range. Auth required. `start_date`
and `end_date` are required YYYY-MM-DD (`datetime.date` or `str`). Optional
`ticker` filters to one market; omit for all markets. Optional
`subaccount`; omit for all subaccounts. Stock split adjustments are not
included. `payment_amount` is gross dollars before withholding (positive =
received, negative = paid).

```python
from datetime import date

history = perps.margin.corporate_action_payment_history(
    start_date=date(2026, 10, 1),
    end_date=date(2026, 10, 31),
    ticker="AAPL-PERP",
)
for row in history.payment_history:
    print(row.corporate_action_id, row.payment_amount, row.withholding_amount)
```

## WebSocket streaming

```python
from kalshi import PerpsWebSocket
from kalshi.perps import PerpsConfig

ws = PerpsWebSocket(auth=perps._auth, config=PerpsConfig.demo())
async with ws.connect() as session:
    async for msg in await session.subscribe_ticker(tickers=["BTC-PERP"]):
        if msg.msg.funding_rate is not None:
            print(msg.msg.funding_rate.rate, msg.msg.funding_rate.next_funding_time_ms)
```

Ten data channels — `orderbook_delta` (snapshot + delta, sequenced), `ticker`,
`trade`, `auction`, `fill`, `user_orders`, `order_group_updates`,
`corporate_actions`, `market_lifecycle_v2`, `exchange_status`. The connection,
sequence-gap detection, reconnect, and backpressure machinery are reused from
the event-contract WS stack (see [WebSocket](websockets.md)); the perps
orderbook is `bid` / `ask`. On conflated (batched) `orderbook_delta`, `msg.ts`
and `msg.ts_ms` give the time of the latest change included in each delta.
Those timestamps can decrease between deltas; follow the subscription's `seq`
for delivery order. The prediction-only channels
(`market_positions`, `multivariate*`, `communications`,
`cfbenchmarks_value`) have no perps counterpart. `corporate_actions` streams
applied split / final-settlement / ticker-change notices (cash actions are
REST-only); subscribe with `session.subscribe(channel="corporate_actions")`.
Upcoming and recent notices are listed by `margin.corporate_actions()`.
`subscribe_auction(tickers=...)` yields
`MarginIndicativeOpeningPriceMessage` when the indicative opening price
changes in pre-open (`indicative_opening_price` omitted and `count` `"0.00"`
when there is none) and `MarginAuctionMessage` once when the opening
auction trades. Auction trades are not sent on `trade`. An empty market
filter means all markets.
`subscribe_market_lifecycle()` yields `MarginMarketLifecycleV2Message` for
deactivation, pre-open, and activation of every margin market (`event_type`
is `activated` or `deactivated`). The channel sends nothing when a market is
finally settled. `is_deactivated` is true when trading is paused because the
market is halted, outside its trading hours, waiting for its first open, or
past its close time. Optional `is_pre_open` (`bool | None`; spec-required,
kept optional so older frames still parse) is true while a pre-open session
applies; `pre_open` (`MarginMarketLifecyclePreOpen | None`) carries
`start_ts_ms` / `end_ts_ms` (epoch milliseconds) while `is_pre_open` is true
and is omitted otherwise. Ticker filters are not supported on that channel.
`subscribe_exchange_status()` yields `MarginExchangeStatusMessage` when
trading is paused or resumed, or when the exchange status changes.
Trading messages carry `trading_active`; exchange status messages carry
`exchange_active`. `msg.instrument_type` is `"future"` or `"swap"`; track
both flags separately for each instrument type, including swaps. Trading is
open for an instrument type only while both are true for that type.
The spec marks `instrument_type` required; the SDK keeps it optional
(`None` when absent) so older messages still parse. Per-market halts and
trading hours ride `market_lifecycle_v2`.

## FCM position transfer

FCM members can move a perps position in one market from a customer
subtrader into a subtrader under the FCM's error account. **Kalshi must
enable this endpoint for your FCM**; until then the server returns 400.
While transfers are switched off for the exchange, requests return 409.
POST is never retried. `client_transfer_id` is a required UUID
idempotency key per source subtrader. Supply `ticker` or `market_id`
(ticker wins if both). Optional `instrument_type` is `"future"` (default)
or `"swap"` for margin event contracts; omit so the key is not sent.

```python
resp = perps.fcm.transfer_position(
    source_subtrader_id="user_CUST123",
    target_subtrader_id="err_ERR1",
    ticker="KXBTCPERP",
    side="long",
    count="10",
    price="63000.00",
    client_transfer_id="6d1f0c5a-2b3e-4f7a-9c8d-0e1f2a3b4c5d",
)
print(resp.position_transfer_id)
```

## Self-Clearing-Member "Klear" API

The Klear API (settlement balances, obligations, margin reports, withdrawals) is a
third surface with a **different auth model** — a pre-generated Bearer token passed
as `Authorization: Bearer <admin_user_id>:<access_token>` on every request. Generate
the token and find your admin user id at <https://klearing.kalshi.com> (the
"Security" page). It is exposed via `KlearClient` / `AsyncKlearClient`:

```python
from kalshi import KlearClient

with KlearClient(admin_user_id="...", access_token="...", demo=True) as klear:
    reports = klear.margin.margin_reports(start_date="2026-01-01", end_date="2026-02-01")
    bal = klear.margin.settlement_balance()
    gf = klear.margin.guaranty_fund_balance()
```

Credentials can also come from the environment via `KlearClient.from_env()` (reads
`KALSHI_KLEAR_ADMIN_USER_ID` / `KALSHI_KLEAR_ACCESS_TOKEN`).

`klear.margin.active_obligations()` returns all currently-active settlement
obligations. `klear.margin.obligation_history()` / `obligation_history_all()`
page historical obligations; each cycle produces at most one obligation per
asset class, and none when nothing settles. Optional `settlement_start_ts` /
`settlement_end_ts` (RFC3339 `datetime` or `str`) bound settlement time.
`klear.margin.settlement_balance_history()` /
`settlement_balance_history_all()` page settlement-buffer history; optional
`start_ts` / `end_ts` bound entry creation time. Omit a bound to leave it
unfiltered. Each history entry may include `instrument_type` (`"future"` or
`"swap"`) for the settlement-balance pool this entry affected; `None` when
the server omits the key. `collateral_balance_deltas` is a map keyed by
instrument ID (`SettlementCollateralBalanceDelta` with required
`balance_delta_fp` / `locked_balance_delta_fp` native-unit strings). Spec
marks it required; the SDK keeps it optional (`None` when absent) so older
payloads still parse. Swaps return an empty map, which is preserved as `{}`,
distinct from `None`. `klear.margin.settlement_estimate_by_asset_class()`
returns next-settlement estimates keyed by asset class, plus futures
`settlement_balance_*` and swaps `swaps_settlement_balance_*` (spec-required,
kept optional so older payloads still parse). `klear.margin.settlement_balance()`
returns the settlement-buffer balance: futures `balance_available_*` /
`locked_balance_*` beside swaps `swaps_balance_available_*` /
`swaps_locked_balance_*`. Spec marks the swaps fields and `locked_balance_*`
required; the SDK keeps them optional (`None` when absent) so older payloads
still parse. Both the estimate and the balance responses may include
`collateral_balances`, a map keyed by instrument ID
(`SettlementCollateralBalance` with required `balance_available_fp` /
`locked_balance_fp` native-unit strings, 6 decimal places, before valuation
or haircuts, including USD). The USD entry includes the futures cash shown
in the top-level fields; count it only once. Spec marks the map required;
the SDK keeps it optional so older payloads still parse. An empty map is
preserved as `{}`, distinct from `None`. Both responses may also include
`swaps_collateral_balances`, a separate map of swaps collateral keyed by
instrument ID (including USD), using the same `SettlementCollateralBalance`
values in native units with 6 decimal places. The swaps USD entry includes
the swaps cash shown in the top-level fields; count it only once. Instruments
with zero available and locked balances are omitted. Each history entry may
include `swaps_collateral_balance_deltas` (`SettlementCollateralBalanceDelta`
values). Swaps USD deltas match the top-level cash deltas and must be
counted only once; non-USD entries have zero top-level cash deltas. Futures
history entries return an empty swaps map. The spec marks both swaps
collateral fields required; the SDK keeps them optional (`None` when absent)
so older payloads still parse, and preserves empty maps as `{}`.
(The singular `active_obligation()`
/ `settlement_estimate()` endpoints were removed upstream in the v11.0.0
reconcile.)

`AssetClassLiteral` is `"Crypto"`, `"Equities"`, `"Metals"`, `"Indices"`,
`"Energy"`, or `"FX"`. `klear.margin.settlement_prices(asset_class="Crypto", settlement_time=...)`
returns a ticker → centicents map at a settlement cycle.
`klear.margin.estimate_maintenance_margin(asset_class="Crypto", positions=[...])`
margins a hypothetical portfolio. Each position takes `market_ticker` and a
size — `quantity` (whole contracts) or `quantity_fp` (fixed-point string such
as `"0.25"`). Optional `date=` (YYYY-MM-DD) and `clearing_type=` (`"FCM"` /
`"SelfClearing"`) select the matrix day and clearing arrangement.
`klear.margin.estimate_maintenance_margin_metadata(asset_class="Crypto", date=...)`
returns the matrices, liquidation configs, and subgroups that feed that
estimate.

`klear.margin.funding_estimate_by_asset_class()` returns the next-funding
estimate keyed by asset class.
`klear.margin.funding_schedule(asset_class="Crypto")` returns a cron
expression evaluated in US Eastern Time.

`klear.margin.guaranty_fund_balance()` returns the contribution
balance. Optional `pools` (`list[GuarantyFundPoolBalance] | None`;
spec-required, kept optional so older payloads still parse) splits the
balance by pool (`instrument_type` `"future"` or `"swap"`). A pool you
have not funded has `amount_centicents` 0 and `updated_ts` `null`.
`klear.margin.member_funding_payments(funding_time=...)` returns the
member's funding payments for one funding execution (distinct from the
obligation-scoped `funding_payments(obligation_id)`).
`MarginReport.report_type` includes `"monthly_statement"`.

FCM-bound margin API keys:

```python
keys = klear.margin.list_fcm_api_keys()
created = klear.margin.create_fcm_api_key(
    name="desk", public_key=pem, fcm_subtrader_id="user_desk1"
)
klear.margin.delete_fcm_api_key(created.api_key_id)
```

When an `ObligationEntry` inline detail array is capped at 1000 rows, the
matching `*_truncated` flag is set; page the full set via the methods below.

`corporate_action_payments` is required and may be empty. Those rows are
cash and split corporate-action payments already included in settlement PnL
— do not add them to the obligation total.
`CorporateActionPaymentDetail.payment_time` is always present and is `null`
for splits. Centicents fields on that model stay plain integers.
`payment_amount_fp` is the optional dollar-string counterpart of
`payment_amount_centicents` (separate attribute, not an alias).
`withholding_fp`, `withholding_rate_bps`, and `withholding_reason` are
optional (omitted on older payloads). `position_quantity_fp` and
`post_position_quantity_fp` are fixed-point contract counts.
`ObligationEntry.obligation_type` is optional (`None` when the server
omits it). `corporate_action_payments` / `corporate_action_payments_all`
page the full set when `corporate_action_payments_truncated` is true (limit
max 1000):

```python
for row in klear.margin.settlement_details_all(ob.id):
    ...
for row in klear.margin.maintenance_margin_details_all(ob.id):
    ...
for row in klear.margin.funding_payments_all(ob.id):
    ...
for row in klear.margin.corporate_action_payments_all(ob.id):
    ...
```

Each `AssetClassSettlementEstimate` exposes optional
`omitted_subtrader_count` / `group_breakdowns` / `omitted_group_count`.
`MaintenanceMarginDetail` may include `margin_group_id`.

Subtrader groups — margined as one netted portfolio. FCM members use
`/fcm/margin/subtrader_groups`; self-clearing members use the matching
`list_self_clearing_subtrader_groups` / `create_self_clearing_subtrader_group`
/ `update_self_clearing_subtrader_group` / `delete_self_clearing_subtrader_group`
methods on `/margin/subtrader_groups` (own subaccounts, primary and numbered
1-63). Optional `name` (max 128 characters) is sent when set; surrounding
spaces are trimmed by the server and a non-empty name must be unique among
the member's groups (409 Conflict on duplicate). Update is a full
replacement: omitting `name` **clears** the group's name, so resend the
current name to keep it.

```python
groups = klear.margin.list_subtrader_groups()
created = klear.margin.create_subtrader_group(
    subtrader_ids=["st-a", "st-b"], name="desk"
)
klear.margin.update_subtrader_group(
    created.group_id, subtrader_ids=["st-a", "st-c"], name="desk"
)
klear.margin.delete_subtrader_group(created.group_id)

own = klear.margin.list_self_clearing_subtrader_groups()
own_created = klear.margin.create_self_clearing_subtrader_group(
    subtrader_ids=["1", "2"], name="own-desk"
)
klear.margin.update_self_clearing_subtrader_group(
    own_created.group_id, subtrader_ids=["1", "3"], name="own-desk"
)
klear.margin.delete_self_clearing_subtrader_group(own_created.group_id)
```

Money fields on the Klear margin schemas are integer **centicents** (`1 USD =
10,000 centicents`), plain `int` on the Python models. Where the spec also
publishes a `*_fp` counterpart (the same amount as a fixed-point dollar
string, 6 decimal places), the SDK exposes it as a separate optional
`DollarDecimal` attribute with that `*_fp` name. `None` means the key was
absent. There is no aliasing: a payload can carry both the integer and the
dollar string, and `model_dump(by_alias=True)` emits both names. The
withdrawal `amount`, `GetSettlementBalanceWithdrawalResponse.amount`, and
`MarketSettlementEstimate.session_avg_price_fp` are fixed-point dollar
strings that were never centicents.
`klear.margin.withdraw_settlement_balance(amount="500.00")` posts to
`POST /margin/settlement_balance_withdrawal` and validates the amount as
positive at construction (the single real-money write) before any request is sent.
Pass `mfa_code=` when the clearing member requires MFA.
The Bearer `access_token` is never logged and is redacted in `repr()` (only the
non-secret `admin_user_id` is shown).

## Perps over FIX

The margin product is also reachable over the FIX protocol via `MarginFixClient`
(`from kalshi import MarginFixClient`), which reuses the shared FIX core with the
`KALSHI_PERPS_*` key and fixed-point-dollar pricing. Margin supports the
order-entry, drop-copy, and market-data sessions (no RFQ / post-trade). See
[FIX protocol](fix.md).
