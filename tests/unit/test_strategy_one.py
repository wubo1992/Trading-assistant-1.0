"""
tests/unit/test_strategy_one.py — Strategy One 核心逻辑测试（目标覆盖率 ≥90%）
"""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from engine.strategy_one import (
    _assess_confidence,
    _calculate_avg_target,
    _collect_targets,
    on_barrons_mention,
)
from models import BarronsMention, SAArticle, SignalEvent, TargetPriceEstimate
from datetime import datetime


# ── Helpers ──────────────────────────────────────────────────

def make_mention(ticker: str = "AAPL") -> BarronsMention:
    return BarronsMention(
        ticker=ticker,
        headline="Test headline",
        date=datetime(2026, 3, 3),
        sentiment_reason="strong",
        source_url="https://barrons.com/test",
    )


def make_target(price: str, analyst: str = "Test") -> TargetPriceEstimate:
    return TargetPriceEstimate(
        analyst=analyst,
        price_target=Decimal(price),
        extracted_from="https://seekingalpha.com/test",
    )


def make_article(ticker: str, targets: list[TargetPriceEstimate]) -> SAArticle:
    return SAArticle(
        ticker=ticker,
        title="Test Article",
        url="https://seekingalpha.com/test",
        published_date=datetime(2026, 3, 1),
        target_prices=targets,
    )


# ── _collect_targets ─────────────────────────────────────────

def test_should_collect_all_targets_from_multiple_articles() -> None:
    articles = [
        make_article("AAPL", [make_target("200"), make_target("210")]),
        make_article("AAPL", [make_target("220")]),
    ]
    result = _collect_targets(articles)
    assert len(result) == 3


def test_should_return_empty_when_no_articles() -> None:
    assert _collect_targets([]) == []


def test_should_return_empty_when_articles_have_no_targets() -> None:
    articles = [make_article("AAPL", [])]
    assert _collect_targets(articles) == []


# ── _calculate_avg_target ─────────────────────────────────────

def test_should_calculate_correct_average_target_price() -> None:
    targets = [make_target("200"), make_target("210"), make_target("220")]
    result = _calculate_avg_target(targets)
    assert result == Decimal("210.00")


def test_should_round_avg_to_two_decimal_places() -> None:
    # 200 + 201 + 202 = 603 / 3 = 201.0 (exact)
    targets = [make_target("200"), make_target("201"), make_target("202")]
    result = _calculate_avg_target(targets)
    assert result == Decimal("201.00")


# ── _assess_confidence ────────────────────────────────────────

def test_should_return_high_when_5_or_more_analysts() -> None:
    assert _assess_confidence(5) == "HIGH"
    assert _assess_confidence(10) == "HIGH"


def test_should_return_medium_when_2_to_4_analysts() -> None:
    assert _assess_confidence(2) == "MEDIUM"
    assert _assess_confidence(4) == "MEDIUM"


def test_should_return_low_when_1_analyst() -> None:
    assert _assess_confidence(1) == "LOW"


# ── on_barrons_mention (integration-style unit test) ──────────

@pytest.mark.asyncio
async def test_should_emit_signal_when_upside_exceeds_threshold() -> None:
    """AAPL: mock 市价 $180，mock SA 平均目标 $210 → upside 16.7% > 10%。"""
    mention = make_mention("AAPL")
    mock_bus = AsyncMock()
    mock_session = AsyncMock()

    # strategy_one 内部调用 fetch_sa_articles 和 _get_market_price
    mock_articles = [
        make_article("AAPL", [make_target("210"), make_target("220"), make_target("200")]),
    ]

    with (
        patch("engine.strategy_one.fetch_sa_articles", return_value=mock_articles),
        patch("engine.strategy_one._get_market_price", return_value=Decimal("180.00")),
    ):
        await on_barrons_mention(mention, mock_bus, mock_session, dry_run=True)

    mock_bus.publish.assert_called_once()
    event_type, signal = mock_bus.publish.call_args[0]
    assert event_type == "signal_generated"
    assert isinstance(signal, SignalEvent)
    assert signal.ticker == "AAPL"
    assert signal.upside_pct > 0.10


@pytest.mark.asyncio
async def test_should_not_emit_signal_when_upside_below_threshold() -> None:
    """市价 $200，目标 $205 → upside 2.5% < 10%，不发信号。"""
    mention = make_mention("AAPL")
    mock_bus = AsyncMock()
    mock_session = AsyncMock()

    mock_articles = [
        make_article("AAPL", [make_target("205"), make_target("205")]),
    ]

    with (
        patch("engine.strategy_one.fetch_sa_articles", return_value=mock_articles),
        patch("engine.strategy_one._get_market_price", return_value=Decimal("200.00")),
    ):
        await on_barrons_mention(mention, mock_bus, mock_session, dry_run=True)

    mock_bus.publish.assert_not_called()


@pytest.mark.asyncio
async def test_should_skip_when_analyst_count_below_minimum() -> None:
    """只有 0 个目标价（< MIN_ANALYST_COUNT=1），跳过。"""
    mention = make_mention("AAPL")
    mock_bus = AsyncMock()
    mock_session = AsyncMock()

    mock_articles = [make_article("AAPL", [])]

    with (
        patch("engine.strategy_one.fetch_sa_articles", return_value=mock_articles),
        patch("engine.strategy_one._get_market_price", return_value=Decimal("180.00")),
    ):
        await on_barrons_mention(mention, mock_bus, mock_session, dry_run=True)

    mock_bus.publish.assert_not_called()


@pytest.mark.asyncio
async def test_should_publish_error_event_on_unexpected_exception() -> None:
    mention = make_mention("AAPL")
    mock_bus = AsyncMock()
    mock_session = AsyncMock()

    with patch(
        "engine.strategy_one.fetch_sa_articles",
        side_effect=RuntimeError("网络崩溃"),
    ):
        await on_barrons_mention(mention, mock_bus, mock_session, dry_run=True)

    mock_bus.publish.assert_called_once()
    event_type, payload = mock_bus.publish.call_args[0]
    assert event_type == "error_occurred"
    assert payload.error_type == "RuntimeError"
    assert payload.ticker == "AAPL"
