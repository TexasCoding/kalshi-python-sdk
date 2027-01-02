# Incentive programs

Time-boxed reward campaigns (maker rebates, volume bonuses) on specific
markets or series. List them to discover what's currently rewarded and on
what terms.

Public — no auth required.

## Quick reference

| Method | Endpoint |
|---|---|
| `list(...)` / `list_all(...)` | `GET /incentive_programs` |
| `list_schedules()` | `GET /incentive_schedules` |
| `dlp_programs()` | `GET /dlp_programs` |

## List active programs

```python
page = client.incentive_programs.list(
    status="active",                     # IncentiveProgramStatusLiteral
    incentive_type="liquidity",          # IncentiveProgramTypeLiteral — spec "type"
    incentive_description="Q2 maker",    # new in v2.1.0 — exact-match filter
    series_ticker="KXHIGHNY",            # optional — one series' incentives
    event_ticker="KXHIGHNY-24",          # optional — one event; omit for a perpetual
    limit=100,
)
for p in page:
    print(p.program_id, p.title, p.start_ts, p.end_ts)
```

`incentive_description` (added in v2.1.0) is an exact-string filter on the
program's description — useful when multiple programs share a status/type.
`series_ticker` and `event_ticker` (added in v22.13.0) restrict the list to
one series or one event. A perpetual's incentives belong to no event.

Use `list_all` to walk every program:

```python
for p in client.incentive_programs.list_all(status="active"):
    ...
```

!!! info "Uses `next_cursor` on the wire"
    The Kalshi endpoint returns the next page cursor under the key
    `next_cursor` rather than the SDK-wide `cursor`. The SDK normalizes both
    directions — you pass `cursor=` and read `.cursor` just like any other
    list call.

!!! info "`incentive_type` is the SDK's name for spec `type`"
    Same renaming logic as [milestones](milestones.md) and
    [structured targets](structured-targets.md). The wire still sends `type=`.

### Available statuses and types

- `IncentiveProgramStatusLiteral`: `"all"`, `"active"`, `"upcoming"`,
  `"closed"`, and additional server-side categories.
- `IncentiveProgramTypeLiteral`: `"all"`, `"liquidity"`, `"volume"`.

## Incentive schedules

Recurring terms for what each market of a series — or of one event — can
expect to earn window after window. Public, no pagination. A schedule is
anticipated unless `all_markets` is true.

```python
schedules = client.incentive_programs.list_schedules()
for s in schedules:
    print(s.series_ticker, s.incentive_type, s.reward, s.window_days)
```

`event_ticker` / `event_title` are empty (or `None` if the server omits
them) when the schedule covers the whole series. `ends` is `None` when the schedule has
no end. `reward` is centi-cents, the same convention as
`IncentiveProgram.period_reward`.

`IncentiveProgram.period_reward` is the total reward pool for the whole
period in centi-cents. A liquidity program that starts at or after
January 1, 2027, 12:00 AM ET splits it into equal daily pools, one for each
24 hours from `start_date`. What a day pays out depends on scores and on
excluded snapshots. `IncentiveProgram.paid_out` is true when all payments
for the incentive have been submitted.

## DLP programs

Public listing of the Designated Liquidity Provider program: programs taking
bids now, and programs whose DLPs are selected and whose incentive period
has not ended. No rates, makers, or quoting requirements. Public, no
pagination.

```python
resp = client.incentive_programs.dlp_programs()
for p in resp.bidding_periods:
    print(p.id, p.title, p.target_dlps, p.closes_ts)
for p in resp.incentivized_series:
    print(p.id, p.title, p.selected_dlps)
```

A missing or null `bidding_periods` / `incentivized_series` array parses as
`[]`.

## Reference

::: kalshi.resources.incentive_programs.IncentiveProgramsResource
    options:
      heading_level: 3

::: kalshi.resources.incentive_programs.AsyncIncentiveProgramsResource
    options:
      heading_level: 3
