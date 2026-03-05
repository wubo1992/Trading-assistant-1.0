"""
models.py — 所有跨模块数据结构（Pydantic v2）。

规则：所有事件 payload 必须是本文件中定义的模型，禁止使用裸 dict。
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


# ── Barron's 看多提及 ────────────────────────────────────────

class BarronsMention(BaseModel):
    """Barron's 文章中提到的看多股票。事件：barrons_mention。"""

    model_config = ConfigDict(frozen=True)

    ticker: str
    headline: str
    date: datetime
    sentiment_reason: str
    source_url: str

    @field_validator("ticker")
    @classmethod
    def ticker_must_be_uppercase(cls, v: str) -> str:
        """确保 ticker 始终大写。"""
        return v.upper().strip()


# ── Seeking Alpha 目标价 ─────────────────────────────────────

class TargetPriceEstimate(BaseModel):
    """单个分析师/机构的目标价估计。"""

    model_config = ConfigDict(frozen=True)

    analyst: str | None = None
    price_target: Decimal
    currency: str = "USD"
    extracted_from: str  # 来源文章 URL

    @field_validator("price_target")
    @classmethod
    def price_must_be_positive(cls, v: Decimal) -> Decimal:
        """目标价必须为正数。"""
        if v <= 0:
            raise ValueError(f"目标价必须为正数，收到: {v}")
        return v


class SAArticle(BaseModel):
    """Seeking Alpha 单篇分析文章。事件：sa_analysis_ready。"""

    model_config = ConfigDict(frozen=True)

    ticker: str
    title: str
    url: str
    published_date: datetime
    target_prices: list[TargetPriceEstimate] = Field(default_factory=list)
    summary: str | None = None

    @field_validator("ticker")
    @classmethod
    def ticker_must_be_uppercase(cls, v: str) -> str:
        """确保 ticker 始终大写。"""
        return v.upper().strip()


# ── 信号 ─────────────────────────────────────────────────────

class SignalEvent(BaseModel):
    """策略一生成的交易信号。事件：signal_generated。"""

    model_config = ConfigDict(frozen=True)

    ticker: str
    market_price: Decimal
    avg_target_price: Decimal
    upside_pct: float
    analyst_count: int
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    articles_used: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("ticker")
    @classmethod
    def ticker_must_be_uppercase(cls, v: str) -> str:
        """确保 ticker 始终大写。"""
        return v.upper().strip()

    @field_validator("upside_pct")
    @classmethod
    def upside_must_be_positive(cls, v: float) -> float:
        """信号只在 upside 为正时才应发出。"""
        if v <= 0:
            raise ValueError(f"信号的 upside_pct 必须为正，收到: {v}")
        return v


# ── 错误事件 ─────────────────────────────────────────────────

class ErrorEvent(BaseModel):
    """所有 error_occurred 事件的统一 payload，禁止用裸 dict 替代。"""

    model_config = ConfigDict(frozen=True)

    source_module: str
    error_type: str
    message: str
    ticker: str | None = None
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
