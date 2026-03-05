"""
tests/conftest.py — 共享 fixtures，所有测试文件可直接使用。
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from models import BarronsMention, SAArticle, SignalEvent, TargetPriceEstimate
from engine.event_bus import EventBus


# ── EventBus ────────────────────────────────────────────────
@pytest.fixture
def mock_bus() -> AsyncMock:
    """Mock EventBus — 用于验证事件发布行为。"""
    return AsyncMock(spec=EventBus)


# ── BarronsMention ───────────────────────────────────────────
@pytest.fixture
def sample_barrons_mention() -> BarronsMention:
    """一个合法的 BarronsMention fixture（AAPL）。"""
    return BarronsMention(
        ticker="AAPL",
        headline="Apple Is a Must-Buy as Services Accelerate",
        date=datetime(2026, 3, 3, 9, 0, 0),
        sentiment_reason="Strong services revenue growth",
        source_url="https://www.barrons.com/articles/apple-bullish",
    )


# ── TargetPriceEstimate ──────────────────────────────────────
@pytest.fixture
def sample_target_prices() -> list[TargetPriceEstimate]:
    """3 个目标价样本，平均 = $210，upside vs $180 = 16.7%。"""
    return [
        TargetPriceEstimate(
            analyst="Goldman Sachs",
            price_target=Decimal("220.00"),
            extracted_from="https://seekingalpha.com/article/1",
        ),
        TargetPriceEstimate(
            analyst="Morgan Stanley",
            price_target=Decimal("205.00"),
            extracted_from="https://seekingalpha.com/article/2",
        ),
        TargetPriceEstimate(
            analyst="JPMorgan",
            price_target=Decimal("205.00"),
            extracted_from="https://seekingalpha.com/article/3",
        ),
    ]


# ── SAArticle ────────────────────────────────────────────────
@pytest.fixture
def sample_sa_articles(sample_target_prices: list[TargetPriceEstimate]) -> list[SAArticle]:
    """2 篇含目标价的 SA 文章（共 3 个目标价）。"""
    return [
        SAArticle(
            ticker="AAPL",
            title="Apple: Goldman raises target to $220",
            url="https://seekingalpha.com/article/1",
            published_date=datetime(2026, 3, 1),
            target_prices=[sample_target_prices[0]],
        ),
        SAArticle(
            ticker="AAPL",
            title="Apple: Two banks maintain $205 targets",
            url="https://seekingalpha.com/article/2",
            published_date=datetime(2026, 3, 2),
            target_prices=sample_target_prices[1:],
        ),
    ]


# ── SignalEvent ──────────────────────────────────────────────
@pytest.fixture
def sample_signal_event() -> SignalEvent:
    """一个预期信号（AAPL, upside=16.7%）。"""
    return SignalEvent(
        ticker="AAPL",
        market_price=Decimal("180.00"),
        avg_target_price=Decimal("210.00"),
        upside_pct=round((210 - 180) / 180, 6),
        analyst_count=3,
        confidence="MEDIUM",
        articles_used=[
            "https://seekingalpha.com/article/1",
            "https://seekingalpha.com/article/2",
        ],
    )


# ── Mock RSS XML ─────────────────────────────────────────────
MOCK_BARRONS_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Barron's - Bullish Picks</title>
    <item>
      <title>Why $AAPL Is Still a Must-Buy</title>
      <link>https://www.barrons.com/articles/apple</link>
      <pubDate>Mon, 03 Mar 2026 09:00:00 GMT</pubDate>
      <description>Apple stock looks attractive with strong services growth.</description>
    </item>
    <item>
      <title>$NVDA Remains Top Pick Amid AI Buildout</title>
      <link>https://www.barrons.com/articles/nvidia</link>
      <pubDate>Mon, 03 Mar 2026 09:30:00 GMT</pubDate>
      <description>Nvidia benefits from continued AI infrastructure spending.</description>
    </item>
  </channel>
</rss>"""
