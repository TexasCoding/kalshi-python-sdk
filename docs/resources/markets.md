# Markets

Operate on Kalshi markets — the leaf-level YES/NO contracts. List, fetch a
single market, pull its orderbook, get candlesticks (single or bulk), list
recent trades.

## Quick reference

| Method | Endpoint | Auth |
|---|---|---|
| `list(...)` | `GET /markets` | no |
| `list_all(...)` | walks `list` | no |
| `get(ticker)` | `GET /markets/{ticker}` | no |
| `orderbook(ticker, depth=None)` | `GET /markets/{ticker}/orderbook` | **yes** |
| `candlesticks(series_ticker, ticker, *, start_ts, end_ts, period_interval, ...)` | `GET /series/{series_ticker}/markets/{ticker}/candlesticks` | no |
| `bulk_candlesticks(*, market_tickers, ...)` | `GET /markets/candlesticks` | no |
| `bulk_orderbooks(*, tickers)` | `GET /markets/orderbooks` | **yes** |
| `list_trades(...)` | `GET /markets/trades` | no |
| `list_all_trades(...)` | walks `list_trades` | no |
| `create_weather_point_market(...)` | `POST /weather_point_markets` | **yes** |
| `weather_point_availability()` | `GET /weather_point_markets/availability` | no |
| `create_concert_cancellation_market(...)` | `POST /concert_cancellation_markets` | **yes** |
| `concert_cancellation_availability(...)` | `GET /concert_cancellation_markets/availability` | no |
| `list_concerts(*, metro_id, ...)` | `GET /concert_cancellation_markets/concerts` | **yes** |
| `search_concerts(*, q)` | `GET /concert_cancellation_markets/concerts/search` | **yes** |
| `create_flight_disruption_market(...)` | `POST /flight_disruption_markets` | **yes** |
| `flight_disruption_availability()` | `GET /flight_disruption_markets/availability` | no |
| `list_flights(*, carrier, flight_number, date)` | `GET /flight_disruption_markets/flights` | **yes** |

Combo markets (`mve_collection_ticker` set) may include
`allowed_leg_misses` (`int | None`): how many selected legs may lose while
the market still resolves Yes. `0` is a standard combo. Omitted for
non-combo markets and for combos whose collection no longer exists — do
not treat a missing value on a combo as standard.

!!! warning "Orderbook endpoints require auth"
    `orderbook()` and `bulk_orderbooks()` raise `AuthRequiredError` on an
    unauthenticated client. The rest of the market-data surface is public.

## List markets

```python
page = client.markets.list(
    status="open",                 # MarketStatusLiteral
    series_ticker="KXPRES",
    event_ticker="KXPRES-24",
    tickers=["KXPRES-24-DJT", "KXPRES-24-KH"],  # or "KXPRES-24-DJT,KXPRES-24-KH"
    min_close_ts=1_700_000_000,
    max_close_ts=1_800_000_000,
    mve_filter="exclude",          # MveFilterLiteral
    limit=200,
)
for market in page:
    print(market.ticker, market.yes_bid, market.yes_ask)
```

`tickers` accepts a `list[str]` or a comma-joined string — the SDK comma-joins
for the wire (this endpoint uses comma-join form, **not** the explode form
used by `bulk_orderbooks`).

All eight `*_ts` filters (`min_created_ts`, `max_created_ts`, `min_updated_ts`,
`max_updated_ts`, `min_close_ts`, `max_close_ts`, `min_settled_ts`,
`max_settled_ts`) are Unix-second ints. `max_updated_ts` mirrors
`min_updated_ts`: metadata updated no later than that timestamp. It combines
with `min_updated_ts` and `mve_filter=exclude` the same way.

`list_all(...)` walks cursors and returns an iterator — see
[Pagination](../pagination.md).

## Get one market

```python
market = client.markets.get("KXPRES-24-DJT")
print(market.status, market.yes_bid, market.yes_ask, market.volume)
```

## Orderbook (single)

```python
ob = client.markets.orderbook("KXPRES-24-DJT", depth=20)
print(ob.yes[:5])   # list[OrderbookLevel], best-first
print(ob.no[:5])
```

`depth` is the number of price levels per side (default unbounded). Wire keys
`orderbook_fp.yes_dollars` / `no_dollars` are normalized to `ob.yes` / `ob.no`
of type `Decimal`.

## Bulk orderbooks

```python
books = client.markets.bulk_orderbooks(tickers=["KXPRES-24-DJT", "KXPRES-24-KH"])
for ob in books:
    print(ob.market_ticker, ob.yes[0])
```

- **Cap: 100 tickers per call.**
- **Wire format:** explode (`?tickers=a&tickers=b`). The SDK builds this for
  you regardless of whether you pass `list[str]` or a comma-joined string.
- Auth required.

## Candlesticks

```python
candles = client.markets.candlesticks(
    series_ticker="KXPRES",
    ticker="KXPRES-24-DJT",
    start_ts=1_700_000_000,
    end_ts=1_700_100_000,
    period_interval=60,            # seconds: 60, 3600, 86400
    include_latest_before_start=True,
)
for c in candles:                      # list[Candlestick]
    print(c.end_period_ts, c.yes_bid)
```

`include_latest_before_start` includes the most recent candle before
`start_ts` for seamless rendering.

## Bulk candlesticks

```python
batches = client.markets.bulk_candlesticks(
    market_tickers=["KXPRES-24-DJT", "KXPRES-24-KH"],   # 1–100 tickers
    start_ts=1_700_000_000,
    end_ts=1_700_100_000,
    period_interval=3600,
)
for batch in batches:                # list[MarketCandlesticks]
    print(batch.market_ticker, len(batch.candlesticks))
```

Comma-joined wire form (`?market_tickers=a,b,c`). 100-ticker cap.

## List trades

```python
page = client.markets.list_trades(
    ticker="KXPRES-24-DJT",
    min_ts=1_700_000_000,
    max_ts=1_700_100_000,
    is_block_trade=False,   # omit for all trades; True = only block, False = only non-block
    limit=200,
)
for trade in page:
    print(trade.trade_id, trade.taker_side, trade.yes_price, trade.count, trade.is_block_trade)
```

`is_block_trade` (SDK v3.1.0; OpenAPI v3.20.0) filters by whether a trade is a
block trade. Omit it to return all trades. Each `Trade` also carries an
`is_block_trade: bool`.

!!! warning "Deprecated since v3.0.0"
    `list_trades_all` is the legacy name; it still works but emits
    `DeprecationWarning` and will be removed in a future release. Use
    `list_all_trades` instead — see [#349][issue-349].

    [issue-349]: https://github.com/TexasCoding/kalshi-python-sdk/issues/349

## Weather point markets

On-request weather markets for a location, time window, and threshold.
Creation is authenticated; availability is public. POST is never retried.

```python
avail = client.markets.weather_point_availability()
print(avail.enabled, [d.name for d in avail.domains], avail.max_window_days)

resp = client.markets.create_weather_point_market(
    latitude=40.785,
    longitude=-73.965,
    variable="precip_hours",       # WeatherPointVariableLiteral
    strike_type="greater",         # "greater" / "less" / "between"
    date="2026-11-11",             # YYYY-MM-DD in timezone
    start_hour=0,
    end_hour=24,
    timezone="America/New_York",
    floor_value=2,
    end_date="2026-11-12",         # optional; omit for a same-day window
)
print(resp.market_ticker, resp.created, resp.latitude, resp.longitude)
```

`floor_value` is required by the server for `"greater"` and `"between"`;
`cap_value` for `"less"` and `"between"`. The SDK does not enforce that —
unset optional fields are omitted from the wire body. The same request
always returns the same market; `created` is false when it already existed.
Coordinates are rounded to three decimal places; requests that agree to
three decimals share a market. A new market's window must start at least
6 hours from now (15 minutes on demo). `timezone` only says which span of
time `date` and the hours mean; the market's title and rules are written in
the location's IANA zone, and `max_window_days` limits go by that zone too.
Optional `end_date` (the day after `date`) opens a window that crosses
midnight in `timezone`, at most 24 hours. Whether a window across midnight
is offered does not go by `end_date`: where `max_window_days` is 1, a
request with `end_date` is accepted when the window lies within one date at
the location.

## Concert cancellation markets

On-request markets on whether a concert is called off. Creation, listing, and
search are authenticated; availability is public. POST is never retried.

```python
avail = client.markets.concert_cancellation_availability()
print(avail.enabled, avail.covers, avail.max_days_ahead)
print([m.name for m in avail.metros])

page = client.markets.list_concerts(metro_id=avail.metros[0].id)
show = page.concerts[0]

hits = client.markets.search_concerts(q="Madison Square")

resp = client.markets.create_concert_cancellation_market(
    jambase_event_id=show.jambase_event_id,
    scheduled_date=show.scheduled_date,  # YYYY-MM-DD
    cover="postponed",                   # ConcertCoverLiteral: "postponed" / "cancelled" / "either"
)
print(resp.market_ticker, resp.created, resp.cover)
```

Take `jambase_event_id` and `scheduled_date` from `list_concerts` or
`search_concerts`. A cover missing from `avail.covers` cannot be created.
`enabled` means concerts are listed; it does not promise that a create will
succeed — where listing is on before markets are offered, create returns 409.
A new market's show must start more than 7 days from now. An existing market
is returned only while the show is more than 7 days away too; inside that,
create returns 409. Further out, `created` is false when a market for the
same request already existed. Cover is what the listing first shows from
creation to the show's scheduled start: a new start time on the scheduled
date, or within six hours of the scheduled start, is not a postponement.
Pass the returned `market_ticker` to `POST /communications/rfqs`.
`list_concerts` is paged by the server (`page` / `total_pages`); there is no
SDK paginator.

## Flight disruption markets

On-request markets on whether a flight is canceled or delayed. Creation and
flight lookup are authenticated; availability is public. POST is never
retried. These endpoints are marked `x-excluded` in the spec; they may not
be launched yet.

```python
avail = client.markets.flight_disruption_availability()
print(avail.enabled, avail.covers, avail.delay_bases, avail.delay_step_minutes)

flights = client.markets.list_flights(
    carrier="AA",
    flight_number="100",
    date="2026-11-25",             # YYYY-MM-DD
)
leg = flights.flights[0]

resp = client.markets.create_flight_disruption_market(
    carrier=leg.carrier,
    flight_number=leg.flight_number,
    departure_airport=leg.departure_airport,
    arrival_airport=leg.arrival_airport,
    scheduled_date=leg.scheduled_date,
    cover="cancelled",             # FlightCoverLiteral: "cancelled" / "delayed" / "either"
)
print(resp.market_ticker, resp.created, resp.cover)
```

Take the five flight fields from `list_flights`. For `"delayed"` and
`"either"`, also pass `delay_basis` (`"departure"` / `"arrival"`) and
`delay_minutes` (a multiple of `avail.delay_step_minutes`, up to
`avail.max_delay_minutes`); leave both out for `"cancelled"`. A cover
missing from `avail.covers` cannot be created. The same request always
returns the same market; `created` is false when it already existed.
Pass the returned `market_ticker` to `POST /communications/rfqs`.

## Reference

::: kalshi.resources.markets.MarketsResource
    options:
      heading_level: 3

::: kalshi.resources.markets.AsyncMarketsResource
    options:
      heading_level: 3
