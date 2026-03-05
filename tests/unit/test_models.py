"""
tests/unit/test_models.py — Pydantic 模型验证测试（目标覆盖率 100%）

遵循 CLAUDE.md: test_should_{behavior}_when_{condition} 命名约定
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest

from models import (
    BarronsMention,
    ErrorEvent,
    SAArticle,
    SignalEvent,
    TargetPriceEstimate,
)


# ── BarronsMention ───────────────────────────────────────────

def test_should_uppercase_ticker_when_lowercase_provided() -> None:
    # Arrange / Act
    mention = BarronsMention(
        ticker="aapl",
        headline="Test",
        date=datetime(2026, 3, 3),
        sentiment_reason="strong",
        source_url="https://example.com",
    )
    # Assert
    assert mention.ticker == "AAPL"


def test_should_strip_whitespace_from_ticker() -> None:
    mention = BarronsMention(
        ticker="  AAPL  ",
        headline="Test",
        date=datetime(2026, 3, 3),
        sentiment_reason="strong",
        source_url="https://example.com",
    )
    assert mention.ticker == "AAPL"


def test_should_be_immutable_when_frozen() -> None:
    mention = BarronsMention(
        ticker="AAPL",
        headline="Test",
        date=datetime(2026, 3, 3),
        sentiment_reason="strong",
        source_url="https://example.com",
    )
    with pytest.raises(Exception):
        mention.ticker = "NVDA"  # type: ignore[misc]


# ── TargetPriceEstimate ──────────────────────────────────────

def test_should_reject_negative_price_target() -> None:
    with pytest.raises(ValueError):
        TargetPriceEstimate(
            price_target=Decimal("-100"),
            extracted_from="https://seekingalpha.com/article/1",
        )


def test_should_reject_zero_price_target() -> None:
    with pytest.raises(ValueError):
        TargetPriceEstimate(
            price_target=Decimal("0"),
            extracted_from="https://seekingalpha.com/article/1",
        )


def test_should_accept_valid_price_target() -> None:
    tp = TargetPriceEstimate(
        analyst="Goldman Sachs",
        price_target=Decimal("220.50"),
        extracted_from="https://seekingalpha.com/article/1",
    )
    assert tp.price_target == Decimal("220.50")
    assert tp.currency == "USD"
    assert tp.analyst == "Goldman Sachs"


def test_should_allow_none_analyst() -> None:
    tp = TargetPriceEstimate(
        price_target=Decimal("200.00"),
        extracted_from="https://seekingalpha.com/article/1",
    )
    assert tp.analyst is None


# ── SAArticle ────────────────────────────────────────────────

def test_should_default_to_empty_target_prices_list() -> None:
    article = SAArticle(
        ticker="AAPL",
        title="Test Article",
        url="https://seekingalpha.com/article/1",
        published_date=datetime(2026, 3, 1),
    )
    assert article.target_prices == []


def test_should_uppercase_ticker_in_sa_article() -> None:
    article = SAArticle(
        ticker="nvda",
        title="Test",
        url="https://seekingalpha.com/article/1",
        published_date=datetime(2026, 3, 1),
    )
    assert article.ticker == "NVDA"


# ── SignalEvent ──────────────────────────────────────────────

def test_should_reject_non_positive_upside_pct() -> None:
    with pytest.raises(ValueError):
        SignalEvent(
            ticker="AAPL",
            market_price=Decimal("180.00"),
            avg_target_price=Decimal("170.00"),
            upside_pct=-0.05,
            analyst_count=3,
            confidence="MEDIUM",
        )


def test_should_accept_valid_signal_event() -> None:
    signal = SignalEvent(
        ticker="AAPL",
        market_price=Decimal("180.00"),
        avg_target_price=Decimal("210.00"),
        upside_pct=round((210 - 180) / 180, 6),
        analyst_count=3,
        confidence="MEDIUM",
        articles_used=["https://seekingalpha.com/article/1"],
    )
    assert signal.ticker == "AAPL"
    assert signal.confidence == "MEDIUM"
    assert signal.upside_pct > 0.10
    assert signal.generated_at is not None


def test_should_accept_all_confidence_levels() -> None:
    base = dict(
        ticker="AAPL",
        market_price=Decimal("180.00"),
        avg_target_price=Decimal("210.00"),
        upside_pct=0.167,
        analyst_count=3,
    )
    for level in ("HIGH", "MEDIUM", "LOW"):
        s = SignalEvent(**base, confidence=level)  # type: ignore[arg-type]
        assert s.confidence == level


# ── ErrorEvent ───────────────────────────────────────────────

def test_should_create_error_event_with_ticker() -> None:
    err = ErrorEvent(
        source_module="fetchers.barrons",
        error_type="TimeoutError",
        message="Connection timed out",
        ticker="AAPL",
    )
    assert err.ticker == "AAPL"
    assert err.occurred_at is not None


def test_should_create_error_event_without_ticker() -> None:
    err = ErrorEvent(
        source_module="fetchers.barrons",
        error_type="ParseError",
        message="Invalid RSS XML",
    )
    assert err.ticker is None
