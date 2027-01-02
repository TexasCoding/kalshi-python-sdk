"""Contract map: hand-written SDK models → OpenAPI schema components.

The map links each hand-written model to its OpenAPI schema name.
Field aliases are auto-extracted from Pydantic model_fields at test time
(via validation_alias / serialization_alias), NOT duplicated here.

Only the sdk_model → spec_schema mapping and intentional exclusions live here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ContractEntry:
    """Maps one hand-written model to its OpenAPI schema."""

    sdk_model: str  # e.g., "kalshi.models.markets.Market"
    spec_schema: str  # e.g., "Market" (OpenAPI component name)
    ignored_fields: frozenset[str] = frozenset()
    notes: str = ""


# One entry per hand-written model that maps to a spec schema.
# Add entries as new resources are built.
CONTRACT_MAP: list[ContractEntry] = [
    ContractEntry(
        sdk_model="kalshi.models.markets.Market",
        spec_schema="Market",
        notes="DollarDecimal fields use short names with _dollars/_fp aliases",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.Order",
        spec_schema="Order",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.Fill",
        spec_schema="Fill",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.OrderQueuePosition",
        spec_schema="OrderQueuePosition",
    ),
    ContractEntry(
        sdk_model="kalshi.models.events.Event",
        spec_schema="EventData",
        ignored_fields=frozenset({"available_on_brokers"}),
        notes=(
            "Spec uses 'EventData', not 'Event'. available_on_brokers was "
            "dropped from the spec; kept optional for constructor compat."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.models.events.EventFeeChange",
        spec_schema="EventFeeChange",
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.ExchangeStatus",
        spec_schema="ExchangeStatus",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.Balance",
        spec_schema="GetBalanceResponse",
        notes="Spec wraps balance in GetBalanceResponse, not a standalone Balance schema",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.MarketPosition",
        spec_schema="MarketPosition",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.EventPosition",
        spec_schema="EventPosition",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.Settlement",
        spec_schema="Settlement",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.TargetBalanceAllocation",
        spec_schema="TargetBalanceAllocation",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.TargetBalanceAllocationInput",
        spec_schema="TargetBalanceAllocationInput",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.GetTargetBalanceAllocationResponse",
        spec_schema="GetTargetBalanceAllocationResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.SetTargetBalanceAllocationRequest",
        spec_schema="SetTargetBalanceAllocationRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.historical.Trade",
        spec_schema="Trade",
    ),
    # Sub-models (no aliases, but track for field presence drift)
    ContractEntry(
        sdk_model="kalshi.models.markets.Orderbook",
        spec_schema="MarketOrderbookFp",
        notes="Spec uses 'MarketOrderbookFp', SDK uses 'Orderbook'",
    ),
    # Announcement intentionally unmapped: spec sync 3.24.0 removed the
    # `Announcement` schema and GET /exchange/announcements. The SDK model +
    # method are soft-deprecated (retained pending confirmation the removal is
    # permanent), so they no longer have a spec schema to drift-check against.
    # See _SOFT_DEPRECATED_MODELS in tests/test_contracts.py.
    ContractEntry(
        sdk_model="kalshi.models.historical.HistoricalCutoff",
        spec_schema="GetHistoricalCutoffResponse",
        notes="Spec wraps in GetHistoricalCutoffResponse, not standalone",
    ),
    ContractEntry(
        sdk_model="kalshi.models.events.EventMetadata",
        spec_schema="GetEventMetadataResponse",
        notes="Spec wraps in GetEventMetadataResponse, not standalone",
    ),
    ContractEntry(
        sdk_model="kalshi.models.series.Series",
        spec_schema="Series",
        notes="volume uses DollarDecimal with _fp alias",
    ),
    ContractEntry(
        sdk_model="kalshi.models.series.SeriesFeeChange",
        spec_schema="SeriesFeeChange",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.FCMSubtrader",
        spec_schema="FCMSubtrader",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.ListFCMSubtradersResponse",
        spec_schema="ListFCMSubtradersResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.CreateFCMPositionTransferRequest",
        spec_schema="CreateFCMPositionTransferRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.CreateFCMPositionTransferResponse",
        spec_schema="CreateFCMPositionTransferResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.CreateFCMSubtraderRequest",
        spec_schema="CreateFCMSubtraderRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.CreateFCMSubtraderResponse",
        spec_schema="CreateFCMSubtraderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.GetFCMSubtraderBlockedCategoriesResponse",
        spec_schema="GetFCMSubtraderBlockedCategoriesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.UpdateFCMSubtraderBlockedCategoriesRequest",
        spec_schema="UpdateFCMSubtraderBlockedCategoriesRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.UpdateFCMSubtraderBlockedCategoriesResponse",
        spec_schema="UpdateFCMSubtraderBlockedCategoriesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.GetFCMEventContractDailyCapResponse",
        spec_schema="GetFCMEventContractDailyCapResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.UpdateFCMEventContractDailyCapRequest",
        spec_schema="UpdateFCMEventContractDailyCapRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.FcmFill",
        spec_schema="FcmFill",
        notes="yes_price/count use short names with _dollars/_fp aliases",
    ),
    ContractEntry(
        sdk_model="kalshi.models.fcm.GetFcmFillsResponse",
        spec_schema="GetFcmFillsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.multivariate.MultivariateEventCollection",
        spec_schema="MultivariateEventCollection",
    ),
    ContractEntry(
        sdk_model="kalshi.models.multivariate.TickerPair",
        spec_schema="TickerPair",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQ",
        spec_schema="RFQ",
        notes="contracts/target_cost use short names with _fp/_dollars aliases",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.Quote",
        spec_schema="Quote",
        notes="bid/contracts fields use short names with _dollars/_fp aliases",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.QuoteCounts",
        spec_schema="QuoteCounts",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.GetQuoteStatsResponse",
        spec_schema="GetQuoteStatsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.CreateRFQRequest",
        spec_schema="CreateRFQRequest",
        notes="Uses serialization_alias (outbound) for target_cost → target_cost_dollars",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.CreateQuoteRequest",
        spec_schema="CreateQuoteRequest",
        notes="Spec wire uses yes_bid/no_bid without _dollars suffix (unlike other requests)",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.AcceptQuoteRequest",
        spec_schema="AcceptQuoteRequest",
    ),
    # Block trade proposals (openapi 3.21.0). The response item + the two
    # request bodies get response-side drift coverage here, matching Quote/RFQ
    # and CreateQuoteRequest/AcceptQuoteRequest. The list wrapper
    # (GetBlockTradeProposalsResponse) and create response
    # (ProposeBlockTradeResponse) are intentionally omitted, consistent with
    # GetQuotesResponse / CreateQuoteResponse not being mapped.
    ContractEntry(
        sdk_model="kalshi.models.communications.BlockTradeProposal",
        spec_schema="BlockTradeProposal",
        notes="price_centi_cents/centicount are plain int (centi-cents/centicounts), not _fp.",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.ProposeBlockTradeRequest",
        spec_schema="ProposeBlockTradeRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.AcceptBlockTradeProposalRequest",
        spec_schema="AcceptBlockTradeProposalRequest",
    ),
    # RFQ batches. Response items + request bodies, matching Quote/RFQ and
    # CreateQuoteRequest/AcceptQuoteRequest. List/create wrappers omitted.
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatch",
        spec_schema="RFQBatch",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatchQuote",
        spec_schema="RFQBatchQuote",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatchBestQuote",
        spec_schema="RFQBatchBestQuote",
        notes="bid/contracts fields use short names with _dollars/_fp aliases",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatchBestQuotes",
        spec_schema="RFQBatchBestQuotes",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.CreateRFQBatchRequest",
        spec_schema="CreateRFQBatchRequest",
        notes="Uses serialization_alias for contracts_fp / target_cost_dollars",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.CreateRFQBatchQuoteRequest",
        spec_schema="CreateRFQBatchQuoteRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.AcceptRFQBatchRequest",
        spec_schema="AcceptRFQBatchRequest",
        notes="bid serializes as bid_dollars",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.CreateRFQBatchChild",
        spec_schema="CreateRFQBatchChild",
        notes="Uses serialization_alias + AliasChoices for contracts_fp / target_cost_dollars",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatchQuoteEntry",
        spec_schema="RFQBatchQuoteEntry",
    ),
    ContractEntry(
        sdk_model="kalshi.models.communications.RFQBatchAcceptLimit",
        spec_schema="RFQBatchAcceptLimit",
        notes="bid serializes as bid_dollars",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.SubaccountBalance",
        spec_schema="SubaccountBalance",
        notes="balance uses DollarDecimal; updated_ts is Unix int",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.SubaccountTransfer",
        spec_schema="SubaccountTransfer",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.SubaccountNettingConfig",
        spec_schema="SubaccountNettingConfig",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.ApplySubaccountTransferRequest",
        spec_schema="ApplySubaccountTransferRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.CreateSubaccountRequest",
        spec_schema="CreateSubaccountRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.subaccounts.UpdateSubaccountNettingRequest",
        spec_schema="UpdateSubaccountNettingRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.api_keys.ApiKey",
        spec_schema="ApiKey",
    ),
    ContractEntry(
        sdk_model="kalshi.models.api_keys.CreateApiKeyRequest",
        spec_schema="CreateApiKeyRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.api_keys.CreateApiKeyResponse",
        spec_schema="CreateApiKeyResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.api_keys.GenerateApiKeyRequest",
        spec_schema="GenerateApiKeyRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.api_keys.GenerateApiKeyResponse",
        spec_schema="GenerateApiKeyResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.milestones.Milestone",
        spec_schema="Milestone",
        notes="details is dict[str, Any] per spec additionalProperties:true",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.LiveData",
        spec_schema="LiveData",
        notes="details is dict[str, Any] per spec additionalProperties:true",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.EventLiveData",
        spec_schema="EventLiveData",
        notes="event-keyed live data; details is dict[str, Any]",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.WeatherIndexStationReading",
        spec_schema="WeatherIndexStationReading",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.WeatherIndexPoint",
        spec_schema="WeatherIndexPoint",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.GetWeatherIndexResponse",
        spec_schema="GetWeatherIndexResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.WeatherIndexCalibrationStation",
        spec_schema="WeatherIndexCalibrationStation",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.WeatherIndexCalibration",
        spec_schema="WeatherIndexCalibration",
    ),
    ContractEntry(
        sdk_model="kalshi.models.live_data.GetWeatherIndexCalibrationsResponse",
        spec_schema="GetWeatherIndexCalibrationsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.MarketCandlesticks",
        spec_schema="MarketCandlesticksResponse",
        notes=(
            "Per-market candlestick bundle in bulk response; spec name "
            "MarketCandlesticksResponse, SDK name MarketCandlesticks"
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.UserDataTimestamp",
        spec_schema="GetUserDataTimestampResponse",
        notes="Spec wraps single as_of_time in GetUserDataTimestampResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.account.AccountApiLimits",
        spec_schema="GetAccountApiLimitsResponse",
        notes=(
            "SPEC DRIFT: spec declares int 'read_limit'/'write_limit' but the "
            "live server returns nested 'read'/'write' token-bucket objects. "
            "SDK model follows the server. 'grants' is the per-exchange-lane "
            "usage-level grant list (NullableList: null -> [])."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.models.account.ApiUsageLevelGrant",
        spec_schema="ApiUsageLevelGrant",
        notes="exchange_instance/level/source required; expires_ts nullable (None = permanent).",
    ),
    ContractEntry(
        sdk_model="kalshi.models.account.AccountVolumeProgress",
        spec_schema="GetAccountApiUsageLevelVolumeProgressResponse",
        notes="Wrapper: volume_progress list of cron-computed snapshots.",
    ),
    ContractEntry(
        sdk_model="kalshi.models.account.AccountApiUsageLevelVolumeProgress",
        spec_schema="AccountApiUsageLevelVolumeProgress",
        notes=(
            "computed_ts/trailing_30d_volume/goals all required. "
            "trailing_30d_volume uses the trailing_30d_volume_fp alias "
            "(FixedPointCount)."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.models.account.AccountApiUsageLevelVolumeGoal",
        spec_schema="AccountApiUsageLevelVolumeGoal",
        notes=(
            "level/earn_volume_goal/keep_volume_goal all required; the two "
            "goal fields use *_fp FixedPointCount aliases."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.models.structured_targets.StructuredTarget",
        spec_schema="StructuredTarget",
        notes="All fields optional per spec; details is dict[str, Any]",
    ),
    ContractEntry(
        sdk_model="kalshi.models.search.SportFilterDetails",
        spec_schema="SportFilterDetails",
    ),
    ContractEntry(
        sdk_model="kalshi.models.search.ScopeList",
        spec_schema="ScopeList",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.IncentiveProgram",
        spec_schema="IncentiveProgram",
        notes="period_reward is int centi-cents; target_size_fp DollarDecimal",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.IncentiveSchedule",
        spec_schema="IncentiveSchedule",
        notes="reward is int centi-cents; event_ticker/event_title optional (server omits empties)",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.GetIncentiveSchedulesResponse",
        spec_schema="GetIncentiveSchedulesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.DlpBiddingProgram",
        spec_schema="DlpBiddingProgram",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.DlpIncentivizedProgram",
        spec_schema="DlpIncentivizedProgram",
    ),
    ContractEntry(
        sdk_model="kalshi.models.incentive_programs.GetDlpProgramsResponse",
        spec_schema="GetDlpProgramsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.TotalRestingOrderValue",
        spec_schema="GetPortfolioRestingOrderTotalValueResponse",
        notes="total_resting_order_value in cents + IndexedBalance breakdown",
    ),
    ContractEntry(
        sdk_model="kalshi.models.order_groups.OrderGroup",
        spec_schema="OrderGroup",
        notes="contracts_limit uses FixedPointCount with _fp alias",
    ),
    ContractEntry(
        sdk_model="kalshi.models.order_groups.GetOrderGroupResponse",
        spec_schema="GetOrderGroupResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.order_groups.CreateOrderGroupResponse",
        spec_schema="CreateOrderGroupResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.order_groups.OrderGroupMultiplier",
        spec_schema="OrderGroupMultiplier",
    ),
    ContractEntry(
        sdk_model="kalshi.models.order_groups.GetOrderGroupMultipliersResponse",
        spec_schema="GetOrderGroupMultipliersResponse",
    ),
    # -- markets sub-models (#171) ---------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.markets.BidAskDistribution",
        spec_schema="BidAskDistribution",
        notes="OHLC sub-model on Candlestick.yes_bid / .yes_ask",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.PriceDistribution",
        spec_schema="PriceDistribution",
        notes="OHLC sub-model on Candlestick.price",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.Candlestick",
        spec_schema="MarketCandlestick",
        notes="Spec uses 'MarketCandlestick'; SDK calls it 'Candlestick'",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.OrderbookLevel",
        spec_schema="PriceLevelDollarsCountFp",
        notes=(
            "Spec encodes price levels as a positional 2-tuple "
            "['<dollars_string>', '<fp_count_string>']; the SDK exposes it "
            "as a named object with `price` / `quantity`. No field-by-field "
            "comparison is meaningful — _get_schema_fields returns {} for "
            "this array-typed schema."
        ),
    ),
    # -- list-response envelopes (#404) ----------------------------------
    ContractEntry(
        sdk_model="kalshi.models.markets.GetMarketCandlesticksResponse",
        spec_schema="GetMarketCandlesticksResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.BatchGetMarketCandlesticksResponse",
        spec_schema="BatchGetMarketCandlesticksResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetMarketOrderbooksResponse",
        spec_schema="GetMarketOrderbooksResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateWeatherPointMarketRequest",
        spec_schema="CreateWeatherPointMarketRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateWeatherPointMarketResponse",
        spec_schema="CreateWeatherPointMarketResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.WeatherPointDomain",
        spec_schema="WeatherPointDomain",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.WeatherPointVariableAvailability",
        spec_schema="WeatherPointVariableAvailability",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetWeatherPointAvailabilityResponse",
        spec_schema="GetWeatherPointAvailabilityResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateConcertCancellationMarketRequest",
        spec_schema="CreateConcertCancellationMarketRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateConcertCancellationMarketResponse",
        spec_schema="CreateConcertCancellationMarketResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.ConcertMetro",
        spec_schema="ConcertMetro",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetConcertCancellationAvailabilityResponse",
        spec_schema="GetConcertCancellationAvailabilityResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.ConcertMarket",
        spec_schema="ConcertMarket",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.Concert",
        spec_schema="Concert",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetConcertsResponse",
        spec_schema="GetConcertsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.SearchConcertsResponse",
        spec_schema="SearchConcertsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateFlightDisruptionMarketRequest",
        spec_schema="CreateFlightDisruptionMarketRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.CreateFlightDisruptionMarketResponse",
        spec_schema="CreateFlightDisruptionMarketResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetFlightDisruptionAvailabilityResponse",
        spec_schema="GetFlightDisruptionAvailabilityResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.FlightCoverEvent",
        spec_schema="FlightCoverEvent",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.Flight",
        spec_schema="Flight",
    ),
    ContractEntry(
        sdk_model="kalshi.models.markets.GetFlightsResponse",
        spec_schema="GetFlightsResponse",
    ),
    # -- orders V2 family (#171) -----------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.orders.CreateOrderV2Request",
        spec_schema="CreateOrderV2Request",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.CreateOrderWithExitTriggerRequest",
        spec_schema="CreateOrderWithExitTriggerRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.CreateOrderV2Response",
        spec_schema="CreateOrderV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.AmendOrderV2Request",
        spec_schema="AmendOrderV2Request",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.AmendOrderV2Response",
        spec_schema="AmendOrderV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.DecreaseOrderV2Request",
        spec_schema="DecreaseOrderV2Request",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.DecreaseOrderV2Response",
        spec_schema="DecreaseOrderV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.CancelOrderV2Response",
        spec_schema="CancelOrderV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCreateOrdersV2Request",
        spec_schema="BatchCreateOrdersV2Request",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCreateOrdersV2Response",
        spec_schema="BatchCreateOrdersV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCreateOrdersV2ResponseEntry",
        spec_schema="BatchCreateOrdersV2Response.orders.items",
        notes="Inline object schema (no named component)",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCancelOrdersV2Request",
        spec_schema="BatchCancelOrdersV2Request",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCancelOrdersV2RequestOrder",
        spec_schema="BatchCancelOrdersV2Request.orders.items",
        notes="Inline object schema (no named component)",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCancelOrdersV2Response",
        spec_schema="BatchCancelOrdersV2Response",
    ),
    ContractEntry(
        sdk_model="kalshi.models.orders.BatchCancelOrdersV2ResponseEntry",
        spec_schema="BatchCancelOrdersV2Response.orders.items",
        notes="Inline object schema (no named component)",
    ),
    # -- events sub-models (#171) ----------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.events.MarketMetadata",
        spec_schema="MarketMetadata",
    ),
    ContractEntry(
        sdk_model="kalshi.models.events.SettlementSource",
        spec_schema="SettlementSource",
    ),
    # -- exchange sub-models (#171) --------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.exchange.ExchangeIndexStatus",
        spec_schema="ExchangeIndexStatus",
        notes="Per-index status on ExchangeStatus.exchange_index_statuses (#460)",
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.Schedule",
        spec_schema="Schedule",
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.DailySchedule",
        spec_schema="DailySchedule",
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.WeeklySchedule",
        spec_schema="WeeklySchedule",
    ),
    ContractEntry(
        sdk_model="kalshi.models.exchange.MaintenanceWindow",
        spec_schema="MaintenanceWindow",
    ),
    # -- portfolio sub-models (#171) -------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.portfolio.IndexedBalance",
        spec_schema="IndexedBalance",
        notes="Per-shard balance entry on Balance.balance_breakdown",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.PositionsResponse",
        spec_schema="GetPositionsResponse",
        notes="Spec uses 'GetPositionsResponse'; SDK exposes as 'PositionsResponse'",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.Deposit",
        spec_schema="Deposit",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.CreditHistory",
        spec_schema="CreditHistory",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.EventContractExitSlippage",
        spec_schema="EventContractExitSlippage",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.AttachedEventContractExitTrigger",
        spec_schema="AttachedEventContractExitTrigger",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.SetEventContractExitTriggerRequest",
        spec_schema="SetEventContractExitTriggerRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.EventContractExitTrigger",
        spec_schema="EventContractExitTrigger",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.GetEventContractExitTriggersResponse",
        spec_schema="response|GET|/portfolio/positions/{ticker}/exit_trigger|200",
        notes="Inline 200 schema on the GET; not a named component",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.Withdrawal",
        spec_schema="Withdrawal",
    ),
    # -- series sub-models (#171) ----------------------------------------
    ContractEntry(
        sdk_model="kalshi.models.series.EventCandlesticks",
        spec_schema="GetEventCandlesticksResponse",
        notes="Spec wraps event candlesticks in GetEventCandlesticksResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.series.PercentilePoint",
        spec_schema="PercentilePoint",
    ),
    ContractEntry(
        sdk_model="kalshi.models.series.ForecastPercentilesPoint",
        spec_schema="ForecastPercentilesPoint",
    ),
    # -- multivariate sub-models (#171) ----------------------------------
    ContractEntry(
        sdk_model="kalshi.models.multivariate.AssociatedEvent",
        spec_schema="AssociatedEvent",
    ),
    ContractEntry(
        sdk_model="kalshi.models.multivariate.CreateMarketInMultivariateEventCollectionRequest",
        spec_schema="CreateMarketInMultivariateEventCollectionRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.models.multivariate.CreateMarketResponse",
        spec_schema="CreateMarketInMultivariateEventCollectionResponse",
        notes="Long-form CreateMarketInMultivariateEventCollectionResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.models.portfolio.IntraExchangeInstanceTransfer",
        spec_schema="IntraExchangeInstanceTransfer",
        notes="GET transfer history/detail response item (#496/#497)",
    ),
]

# WS payload models → AsyncAPI schema components.
# Same ContractEntry type as REST, but tested via _get_ws_msg_fields()
# which navigates into the AsyncAPI msg.properties nesting.
#
# NOTE: WS models use AliasChoices(spec_name, sdk_name) so the contract
# test pipeline can auto-discover spec-to-SDK field mappings. The aliases
# serve the TEST PIPELINE, not runtime parsing. The real Kalshi WS API
# sends the SDK field names (e.g., "yes_bid": 56), not the spec field
# names (e.g., "yes_bid_dollars": "0.5600"). If Kalshi changes their wire
# format to match the spec, the int-typed fields would reject dollar
# strings — the spec drift pipeline is designed to detect that change.
WS_CONTRACT_MAP: list[ContractEntry] = [
    ContractEntry(
        sdk_model="kalshi.ws.models.ticker.TickerPayload",
        spec_schema="tickerPayload",
        notes=(
            "price_dollars is aliased to price. time is spec-required RFC3339; "
            "kept optional so older frames still parse (see EXCLUSIONS)."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.cfbenchmarks.CFBenchmarksValuePayload",
        spec_schema="cfbenchmarksValuePayload",
        notes=(
            "avg_60s_data required; last_60s_windowed_average_15min present only "
            "near quarter-hour close."
        ),
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.cfbenchmarks.CFBenchmarksIndexListPayload",
        spec_schema="cfbenchmarksIndexListPayload",
        notes="indexlist response: msg.index_ids only.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.cfbenchmarks.CFBenchmarksValue5HzPayload",
        spec_schema="cfbenchmarksValue5HzPayload",
        notes="5Hz tick feed; lean ticks without trailing averages.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.cfbenchmarks.CFBenchmarks5HzIndexListPayload",
        spec_schema="cfbenchmarks5HzIndexListPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.ebattle.EbattleScoresPayload",
        spec_schema="ebattleScoresPayload",
        notes="data is a JSON-encoded string of the full score state; left unparsed.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.ebattle.EbattleScoresMatchlistPayload",
        spec_schema="ebattleScoresMatchlistPayload",
        notes="matchlist response: msg.match_ids only (IDs seen in the past two hours).",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.fill.FillPayload",
        spec_schema="fillPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.orderbook_delta.OrderbookSnapshotPayload",
        spec_schema="orderbookSnapshotPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.orderbook_delta.OrderbookDeltaPayload",
        spec_schema="orderbookDeltaPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.trade.TradePayload",
        spec_schema="tradePayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.user_orders.UserOrdersPayload",
        spec_schema="userOrderPayload",
        notes="Aligned to spec v0.14.0 (2026-04-19): envelope type is "
        "singular 'user_order' on the wire; channel name stays plural "
        "'user_orders'. Live-captured on demo.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.market_lifecycle.MarketLifecyclePayload",
        spec_schema="marketLifecycleV2Payload",
        notes="SDK conflates lifecycle + event fields; all spec msg fields "
        "(incl. additional_metadata, price_level_structure, price_ranges) mapped.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.event_fee.EventFeeUpdatePayload",
        spec_schema="eventFeeUpdatePayload",
        notes="New v3.20.0 message (#385); rides the market_lifecycle_v2 channel.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.event_finalized.EventFinalizedPayload",
        spec_schema="eventFinalizedPayload",
        notes="New #601 message; rides the market_lifecycle_v2 channel.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.milestone.MilestoneUpdatedPayload",
        spec_schema="milestoneUpdatedPayload",
        notes="New #594 message; rides the market_lifecycle_v2 channel.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.cover.CoverMarketLifecyclePayload",
        spec_schema="coverMarketLifecyclePayload",
        notes="Cover market lifecycle (#594); same msg shape as market_lifecycle_v2.",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.market_positions.MarketPositionsPayload",
        spec_schema="marketPositionPayload",
        notes="Aligned to spec v0.14.0 (2026-04-19): envelope type is "
        "singular 'market_position' on the wire; channel name stays plural "
        "'market_positions'. Pattern matches the directly-confirmed "
        "user_order drift. No direct demo capture (demo account idle for "
        "positions during capture window).",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.order_group.OrderGroupPayload",
        spec_schema="orderGroupUpdatesPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.RfqCreatedPayload",
        spec_schema="rfqCreatedPayload",
        notes="Spec has mve_collection_ticker, mve_selected_legs not in SDK",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.RfqBatchCreatedPayload",
        spec_schema="rfqBatchCreatedPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.RfqDeletedPayload",
        spec_schema="rfqDeletedPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.QuoteCreatedPayload",
        spec_schema="quoteCreatedPayload",
        notes="Spec has extra _fp/_dollars fields + event_ticker not in SDK",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.QuoteAcceptedPayload",
        spec_schema="quoteAcceptedPayload",
        notes="Spec has extra _fp/_dollars fields + event_ticker not in SDK",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.communications.QuoteExecutedPayload",
        spec_schema="quoteExecutedPayload",
    ),
    ContractEntry(
        sdk_model="kalshi.ws.models.base.ErrorPayload",
        spec_schema="errorResponsePayload",
        notes=(
            "WS error-frame payload surfaced via KalshiSubscriptionError. "
            "Spec name is `errorResponsePayload`; SDK class is `ErrorPayload`."
        ),
    ),
    # Intentionally excluded:
    # - eventLifecyclePayload: SDK reuses MarketLifecyclePayload for both channels
    # - multivariateMarketLifecyclePayload: allOf with marketLifecycleV2Payload, covered by base
    # - Control envelopes (SubscriptionInfo, OkMessage): structural, low drift risk
]


# ── Perps (margin) API response-side contract maps ──────────────────────────
# Map perps SDK response models to their schema names in the perps specs. These
# are consumed by ``TestPerpsSpecDrift`` / ``TestPerpsScmSpecDrift`` and resolved
# against ``specs/perps_openapi.yaml`` / ``specs/perps_scm_openapi.yaml`` rather
# than the prediction-API spec. The foundation issue (#388) ships them empty;
# the per-resource perps issues append their entries.
#
# NOTE: ``TestSpecDrift.test_contract_map_completeness`` only scans the
# prediction-API ``kalshi.models.*`` modules, so perps models under
# ``kalshi.perps.models.*`` are not subject to that completeness gate — these
# maps are additive coverage, populated as response models land.
PERPS_CONTRACT_MAP: list[ContractEntry] = [
    # ── perps exchange (#389) ───────────────────────────────────────────
    ContractEntry(
        sdk_model="kalshi.perps.models.exchange.ExchangeStatus",
        spec_schema="ExchangeStatus",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.exchange.MarginEnabledResponse",
        spec_schema="MarginEnabledResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.exchange.GetMarginRiskParametersResponse",
        spec_schema="GetMarginRiskParametersResponse",
    ),
    # ── perps markets (#390) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginMarket",
        spec_schema="MarginMarket",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginMarketPreOpen",
        spec_schema="MarginMarketPreOpen",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginMarketSchedule",
        spec_schema="MarginMarketSchedule",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginHolidayWindow",
        spec_schema="MarginHolidayWindow",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginMarketScheduleDetails",
        spec_schema="MarginMarketScheduleDetails",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginTradingCronSchedule",
        spec_schema="MarginTradingCronSchedule",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginMarketCandlestick",
        spec_schema="MarginMarketCandlestick",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.BidAskDistributionHistorical",
        spec_schema="BidAskDistributionHistorical",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.MarginAskDistributionHistorical",
        spec_schema="MarginAskDistributionHistorical",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.PriceDistributionHistorical",
        spec_schema="PriceDistributionHistorical",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.GetMarginMarketsResponse",
        spec_schema="GetMarginMarketsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.GetMarginMarketOrderbooksResponse",
        spec_schema="GetMarginMarketOrderbooksResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.markets.GetMarginMarketCandlesticksResponse",
        spec_schema="GetMarginMarketCandlesticksResponse",
    ),
    # ── perps orders (#391) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.CreateMarginOrderResponse",
        spec_schema="CreateMarginOrderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.MarginOrder",
        spec_schema="MarginOrder",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.GetMarginOrderResponse",
        spec_schema="GetMarginOrderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.GetMarginOrdersResponse",
        spec_schema="GetMarginOrdersResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.CancelMarginOrderResponse",
        spec_schema="CancelMarginOrderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.DecreaseMarginOrderResponse",
        spec_schema="DecreaseMarginOrderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.orders.AmendMarginOrderResponse",
        spec_schema="AmendMarginOrderResponse",
    ),
    # ── perps order_groups (#392) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.order_groups.OrderGroup",
        spec_schema="OrderGroup",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.order_groups.GetOrderGroupResponse",
        spec_schema="GetOrderGroupResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.order_groups.CreateOrderGroupResponse",
        spec_schema="CreateOrderGroupResponse",
    ),
    # ── perps portfolio (#393) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.MarginPosition",
        spec_schema="MarginPosition",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.GetMarginPositionsResponse",
        spec_schema="GetMarginPositionsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.MarginFill",
        spec_schema="MarginFill",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.MarginTrade",
        spec_schema="MarginTrade",
    ),
    # NOTE: GetMarginFillsResponse / GetMarginTradesResponse are intentionally
    # NOT response-drift-mapped — their `cursor` is spec-`required` but the SDK
    # keeps it Optional for safe terminal-page parsing (the leaf MarginFill /
    # MarginTrade above carry the field coverage). Mirrors how the prediction-API
    # Page envelopes are excluded from CONTRACT_MAP.
    # ── perps margin_account (#394) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginSubaccountBalance",
        spec_schema="MarginSubaccountBalance",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginBalanceResponse",
        spec_schema="GetMarginBalanceResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginRiskPosition",
        spec_schema="MarginRiskPosition",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginRiskResponse",
        spec_schema="GetMarginRiskResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.NotionalRiskLimitResponse",
        spec_schema="NotionalRiskLimitResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginFeeTiersResponse",
        spec_schema="GetMarginFeeTiersResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginFeeTierRate",
        spec_schema="MarginFeeTierRate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginFeeTierRatesResponse",
        spec_schema="GetMarginFeeTierRatesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginCorporateActionsResponse",
        spec_schema="GetMarginCorporateActionsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateAction",
        spec_schema="MarginCorporateAction",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.GetMarginCorporateActionPaymentHistoryResponse",
        spec_schema="GetMarginCorporateActionPaymentHistoryResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateActionPaymentHistoryEntry",
        spec_schema="MarginCorporateActionPaymentHistoryEntry",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateActionCashTerms",
        spec_schema="MarginCorporateActionCashTerms",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateActionSplitTerms",
        spec_schema="MarginCorporateActionSplitTerms",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateActionFinalSettlementTerms",
        spec_schema="MarginCorporateActionFinalSettlementTerms",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.margin_account.MarginCorporateActionTickerChangeTerms",
        spec_schema="MarginCorporateActionTickerChangeTerms",
    ),
    ContractEntry(
        # /account/limits/perps returns the same shape as the prediction API's
        # /account/limits, so the perps resource reuses kalshi.models.account.AccountApiLimits.
        sdk_model="kalshi.models.account.AccountApiLimits",
        spec_schema="GetAccountApiLimitsResponse",
        notes="Reused prediction-API model; perps spec schema is field-identical.",
    ),
    # ── perps funding (#395) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.MarginFundingRate",
        spec_schema="MarginFundingRate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.MarginFundingHistoryEntry",
        spec_schema="MarginFundingHistoryEntry",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.MarginFundingRateEstimate",
        spec_schema="GetMarginFundingRateEstimateResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.GetMarginHistoricalFundingRatesResponse",
        spec_schema="GetMarginHistoricalFundingRatesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.GetMarginFundingHistoryResponse",
        spec_schema="GetMarginFundingHistoryResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.MarginPremiumIndexPoint",
        spec_schema="MarginPremiumIndexPoint",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.funding.GetMarginPremiumIndexResponse",
        spec_schema="GetMarginPremiumIndexResponse",
    ),
    # ── perps transfers (#396) ──
    ContractEntry(
        sdk_model="kalshi.perps.models.transfers.IntraExchangeInstanceTransferResponse",
        spec_schema="IntraExchangeInstanceTransferResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.transfers.CreateSubaccountResponse",
        spec_schema="CreateSubaccountResponse",
    ),
    # ── perps FCM subtraders ──
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.CreateMarginFCMSubtraderRequest",
        spec_schema="CreateMarginFCMSubtraderRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.CreateMarginFCMSubtraderResponse",
        spec_schema="CreateMarginFCMSubtraderResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.FCMSubtraderRiskControls",
        spec_schema="FCMSubtraderRiskControls",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.GetFCMSubtraderRiskControlsResponse",
        spec_schema="GetFCMSubtraderRiskControlsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.UpdateFCMSubtraderRiskControlsRequest",
        spec_schema="UpdateFCMSubtraderRiskControlsRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.FCMSubtraderNotionalRiskLimit",
        spec_schema="FCMSubtraderNotionalRiskLimit",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.UpdateFCMNotionalRiskLimitRequest",
        spec_schema="UpdateFCMNotionalRiskLimitRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.GetFCMIMCapResponse",
        spec_schema="GetFCMIMCapResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.UpdateFCMIMCapRequest",
        spec_schema="UpdateFCMIMCapRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.CreateMarginFCMPositionTransferRequest",
        spec_schema="CreateMarginFCMPositionTransferRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.fcm.CreateMarginFCMPositionTransferResponse",
        spec_schema="CreateMarginFCMPositionTransferResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.ExitTrigger",
        spec_schema="ExitTrigger",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.GetExitTriggersResponse",
        spec_schema="GetExitTriggersResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.SetCrossExitTriggerRequest",
        spec_schema="SetCrossExitTriggerRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.SetIsolatedExitTriggerRequest",
        spec_schema="SetIsolatedExitTriggerRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.models.portfolio.UpdateExitTriggerRequest",
        spec_schema="UpdateExitTriggerRequest",
    ),
]

PERPS_SCM_CONTRACT_MAP: list[ContractEntry] = [
    # ── perps SCM/Klear (#400) ──────────────────────────────────────────
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MarginReport",
        spec_schema="MarginReport",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetMarginReportsResponse",
        spec_schema="GetMarginReportsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.ObligationReceiveInfo",
        spec_schema="ObligationReceiveInfo",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.SettlementDetail",
        spec_schema="SettlementDetail",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MaintenanceMarginDetail",
        spec_schema="MaintenanceMarginDetail",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.FundingPaymentDetail",
        spec_schema="FundingPaymentDetail",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.CorporateActionPaymentDetail",
        spec_schema="CorporateActionPaymentDetail",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.ObligationEntry",
        spec_schema="ObligationEntry",
        notes="Folds spec allOf[ObligationInfo, inline] into one model",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetActiveMarginObligationsResponse",
        spec_schema="GetActiveMarginObligationsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetObligationSettlementDetailsResponse",
        spec_schema="GetObligationSettlementDetailsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetObligationMaintenanceMarginDetailsResponse",
        spec_schema="GetObligationMaintenanceMarginDetailsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetObligationFundingPaymentsResponse",
        spec_schema="GetObligationFundingPaymentsResponse",
    ),
    ContractEntry(
        sdk_model=(
            "kalshi.perps.klear.models.margin.GetObligationCorporateActionPaymentsResponse"
        ),
        spec_schema="GetObligationCorporateActionPaymentsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MarketSettlementEstimate",
        spec_schema="MarketSettlementEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.SettlementEstimate",
        spec_schema="SettlementEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.AssetClassSettlementEstimate",
        spec_schema="AssetClassSettlementEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetSettlementEstimateByAssetClassResponse",
        spec_schema="GetSettlementEstimateByAssetClassResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetSettlementBalanceResponse",
        spec_schema="GetSettlementBalanceResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetGuarantyFundBalanceResponse",
        spec_schema="GetGuarantyFundBalanceResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GuarantyFundPoolBalance",
        spec_schema="GuarantyFundPoolBalance",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.WithdrawSettlementBalanceResponse",
        spec_schema="WithdrawSettlementBalanceResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetSettlementBalanceWithdrawalResponse",
        spec_schema="GetSettlementBalanceWithdrawalResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.SettlementBalanceHistoryEntry",
        spec_schema="SettlementBalanceHistoryEntry",
    ),
    # ── perps SCM subtrader groups ──
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MarginSubtraderGroup",
        spec_schema="MarginSubtraderGroup",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetMarginSubtraderGroupsResponse",
        spec_schema="GetMarginSubtraderGroupsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.CreateMarginSubtraderGroupRequest",
        spec_schema="CreateMarginSubtraderGroupRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.CreateMarginSubtraderGroupResponse",
        spec_schema="CreateMarginSubtraderGroupResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.UpdateMarginSubtraderGroupRequest",
        spec_schema="UpdateMarginSubtraderGroupRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetSettlementPricesResponse",
        spec_schema="GetSettlementPricesResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.EstimatePortfolioMaintenanceMarginPosition",
        spec_schema="EstimatePortfolioMaintenanceMarginPosition",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.EstimatePortfolioMaintenanceMarginRequest",
        spec_schema="EstimatePortfolioMaintenanceMarginRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.EstimatePortfolioMaintenanceMarginResponse",
        spec_schema="EstimatePortfolioMaintenanceMarginResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MarginFcmApiKey",
        spec_schema="MarginFcmApiKey",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.ListMarginFcmApiKeysResponse",
        spec_schema="ListMarginFcmApiKeysResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.CreateMarginFcmApiKeyRequest",
        spec_schema="CreateMarginFcmApiKeyRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.CreateMarginFcmApiKeyResponse",
        spec_schema="CreateMarginFcmApiKeyResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GenerateMarginFcmApiKeyRequest",
        spec_schema="GenerateMarginFcmApiKeyRequest",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GenerateMarginFcmApiKeyResponse",
        spec_schema="GenerateMarginFcmApiKeyResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MemberFundingPayment",
        spec_schema="MemberFundingPayment",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetMemberFundingPaymentsResponse",
        spec_schema="GetMemberFundingPaymentsResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MaintenanceMarginMatrix",
        spec_schema="MaintenanceMarginMatrix",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MaintenanceMarginMatrices",
        spec_schema="MaintenanceMarginMatrices",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MaintenanceMarginLiquidationConfig",
        spec_schema="MaintenanceMarginLiquidationConfig",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetMaintenanceMarginMetadataResponse",
        spec_schema="GetMaintenanceMarginMetadataResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.MarketFundingEstimate",
        spec_schema="MarketFundingEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.FundingEstimate",
        spec_schema="FundingEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.AssetClassFundingEstimate",
        spec_schema="AssetClassFundingEstimate",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetFundingEstimateByAssetClassResponse",
        spec_schema="GetFundingEstimateByAssetClassResponse",
    ),
    ContractEntry(
        sdk_model="kalshi.perps.klear.models.margin.GetMarginFundingScheduleResponse",
        spec_schema="GetMarginFundingScheduleResponse",
    ),
]
