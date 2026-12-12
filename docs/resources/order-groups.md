# Order groups

A rolling contracts-limit bucket that several orders can share. Trips when
the group hits its cap; can be `reset()` or `trigger()`ed manually.

Auth required throughout.

## Quick reference

| Method | Endpoint |
|---|---|
| `list(*, subaccount=None)` | `GET /portfolio/order_groups` |
| `get(order_group_id, *, subaccount=None)` | `GET /portfolio/order_groups/{id}` |
| `create(*, contracts_limit, subaccount=None, exchange_index=None)` | `POST /portfolio/order_groups/create` |
| `delete(order_group_id, *, subaccount=None, exchange_index=None)` | `DELETE /portfolio/order_groups/{id}` |
| `reset(order_group_id, *, subaccount=None)` | `PUT /portfolio/order_groups/{id}/reset` |
| `trigger(order_group_id, *, subaccount=None)` | `PUT /portfolio/order_groups/{id}/trigger` |
| `update_limit(order_group_id, *, contracts_limit)` | `PUT /portfolio/order_groups/{id}/limit` |
| `list_multipliers(*, subaccount=None)` | `GET /portfolio/order_group_multipliers` |
| `update_multiplier(*, market_ticker, multiplier, subaccount=None)` | `PUT /portfolio/order_group_multipliers` |

!!! info "Non-standard create path"
    `create()` POSTs to `/portfolio/order_groups/create`, not `/portfolio/order_groups`.
    The other methods follow the conventional pattern.

## Lifecycle

```python
from decimal import Decimal

from kalshi import CreateOrderV2Request

# 1) Create a group with a 100-contract cap.
group = client.order_groups.create(contracts_limit=100)
print(group.order_group_id)

# 2) Attach orders by passing the group id on the order request model.
client.orders.create_v2(
    request=CreateOrderV2Request(
        ticker="KXPRES-24-DJT",
        client_order_id="og-attach-1",
        side="bid",
        count=Decimal("10"),
        price=Decimal("0.65"),
        time_in_force="good_till_canceled",
        self_trade_prevention_type="taker_at_cross",
        order_group_id=group.order_group_id,
    )
)

# 3) Inspect.
detail = client.order_groups.get(group.order_group_id)
print(detail.orders)              # list[str] of order IDs in the group

# 4) Reset (clears the counter) or trigger (forces the cap).
client.order_groups.reset(group.order_group_id)
client.order_groups.trigger(group.order_group_id)

# 5) Tear down.
client.order_groups.delete(group.order_group_id)
```

## List

```python
for g in client.order_groups.list():
    print(g.order_group_id, g.contracts_limit, g.contracts_used)
```

Plain `list[OrderGroup]`, no cursor.

## Update limit

```python
client.order_groups.update_limit("og_abc", contracts_limit=200)
```

`update_limit` has **no `subaccount=` kwarg** — the OpenAPI spec omits the
subaccount query parameter on this path. Route via the group's own
subaccount-on-create instead.

## Multipliers

How much one market's fills count toward order group limits for a
subaccount. Markets left at the default of 1 are not listed. A multiplier
of `0` exempts the market; `1` restores the default. The new value applies
to later fills only, and it is cleared when the market settles.

```python
from kalshi import UpdateOrderGroupMultiplierRequest

for m in client.order_groups.list_multipliers():
    print(m.market_ticker, m.multiplier, m.subaccount_number)

client.order_groups.update_multiplier(market_ticker="KXWTI-26", multiplier=2)
client.order_groups.update_multiplier(
    request=UpdateOrderGroupMultiplierRequest(market_ticker="KXWTI-26", multiplier=0),
    subaccount=1,
)
```

## Exchange index (v2.1.0)

`create()` and `delete()` gained an optional `exchange_index: int | None`
parameter. Currently only `exchange_index=0` is supported per spec; the
field is reserved for future multi-shard fanout. Pass it for forward
compatibility if you're writing infrastructure that may target a non-zero
shard later:

```python
client.order_groups.create(contracts_limit=100, exchange_index=0)
client.order_groups.delete("og_abc", exchange_index=0)
```

!!! info "Delete is not server-idempotent"
    `delete(order_group_id)` propagates a 404 as `KalshiNotFoundError`
    when the order group is already torn down or never existed. The SDK
    does **not** swallow it — the caller owns safe-retry idempotency:

    ```python
    from kalshi.errors import KalshiNotFoundError

    try:
        client.order_groups.delete(group_id)
    except KalshiNotFoundError:
        pass  # already deleted — idempotent
    ```

## Reference

::: kalshi.resources.order_groups.OrderGroupsResource
    options:
      heading_level: 3

::: kalshi.resources.order_groups.AsyncOrderGroupsResource
    options:
      heading_level: 3
