"""WebSocket message models for Kalshi channels."""
from kalshi.ws.models.base import (
    BaseMessage,
    ErrorMessage,
    ErrorPayload,
    OkMessage,
    SubscribedMessage,
    SubscriptionInfo,
    UnsubscribedMessage,
)
from kalshi.ws.models.cfbenchmarks import (
    CFBenchmarks5HzIndexListMessage,
    CFBenchmarks5HzIndexListPayload,
    CFBenchmarksAvgData,
    CFBenchmarksIndexListMessage,
    CFBenchmarksIndexListPayload,
    CFBenchmarksValue5HzMessage,
    CFBenchmarksValue5HzPayload,
    CFBenchmarksValueMessage,
    CFBenchmarksValuePayload,
)
from kalshi.ws.models.communications import (
    CommunicationsMessage,
    QuoteAcceptedPayload,
    QuoteCreatedPayload,
    QuoteExecutedPayload,
    RfqBatchCreatedPayload,
    RfqCreatedPayload,
    RfqDeletedPayload,
)
from kalshi.ws.models.cover import (
    CoverMarketLifecycleMessage,
    CoverMarketLifecyclePayload,
)
from kalshi.ws.models.ebattle import (
    EbattleScoresMatchlistMessage,
    EbattleScoresMatchlistPayload,
    EbattleScoresMessage,
    EbattleScoresPayload,
)
from kalshi.ws.models.event_fee import (
    EventFeeUpdateMessage,
    EventFeeUpdatePayload,
)
from kalshi.ws.models.event_finalized import (
    EventFinalizedMessage,
    EventFinalizedPayload,
)
from kalshi.ws.models.fill import FillMessage, FillPayload
from kalshi.ws.models.market_lifecycle import (
    MarketLifecycleMessage,
    MarketLifecyclePayload,
)
from kalshi.ws.models.market_positions import (
    MarketPositionsMessage,
    MarketPositionsPayload,
)
from kalshi.ws.models.milestone import (
    MilestoneUpdatedMessage,
    MilestoneUpdatedPayload,
)
from kalshi.ws.models.multivariate import (
    MultivariateLifecycleMessage,
)
from kalshi.ws.models.order_group import (
    OrderGroupMessage,
    OrderGroupPayload,
)
from kalshi.ws.models.orderbook_delta import (
    OrderbookDeltaMessage,
    OrderbookDeltaPayload,
    OrderbookSnapshotMessage,
    OrderbookSnapshotPayload,
)
from kalshi.ws.models.ticker import TickerMessage, TickerPayload
from kalshi.ws.models.trade import TradeMessage, TradePayload
from kalshi.ws.models.user_orders import UserOrdersMessage, UserOrdersPayload

__all__ = [
    # Base envelope
    "BaseMessage",
    # CF Benchmarks value feed
    "CFBenchmarks5HzIndexListMessage",
    "CFBenchmarks5HzIndexListPayload",
    "CFBenchmarksAvgData",
    "CFBenchmarksIndexListMessage",
    "CFBenchmarksIndexListPayload",
    "CFBenchmarksValue5HzMessage",
    "CFBenchmarksValue5HzPayload",
    "CFBenchmarksValueMessage",
    "CFBenchmarksValuePayload",
    # Communications
    "CommunicationsMessage",
    # Cover market lifecycle
    "CoverMarketLifecycleMessage",
    "CoverMarketLifecyclePayload",
    # eBattle scores
    "EbattleScoresMatchlistMessage",
    "EbattleScoresMatchlistPayload",
    "EbattleScoresMessage",
    "EbattleScoresPayload",
    "ErrorMessage",
    "ErrorPayload",
    # Event fee update
    "EventFeeUpdateMessage",
    "EventFeeUpdatePayload",
    # Event finalized
    "EventFinalizedMessage",
    "EventFinalizedPayload",
    # Fill
    "FillMessage",
    "FillPayload",
    # Market lifecycle
    "MarketLifecycleMessage",
    "MarketLifecyclePayload",
    # Market positions
    "MarketPositionsMessage",
    "MarketPositionsPayload",
    # Milestone updated
    "MilestoneUpdatedMessage",
    "MilestoneUpdatedPayload",
    # Multivariate
    "MultivariateLifecycleMessage",
    "OkMessage",
    # Order group
    "OrderGroupMessage",
    "OrderGroupPayload",
    # Orderbook
    "OrderbookDeltaMessage",
    "OrderbookDeltaPayload",
    "OrderbookSnapshotMessage",
    "OrderbookSnapshotPayload",
    "QuoteAcceptedPayload",
    "QuoteCreatedPayload",
    "QuoteExecutedPayload",
    "RfqBatchCreatedPayload",
    "RfqCreatedPayload",
    "RfqDeletedPayload",
    "SubscribedMessage",
    "SubscriptionInfo",
    # Ticker
    "TickerMessage",
    "TickerPayload",
    # Trade
    "TradeMessage",
    "TradePayload",
    "UnsubscribedMessage",
    # User orders
    "UserOrdersMessage",
    "UserOrdersPayload",
]
