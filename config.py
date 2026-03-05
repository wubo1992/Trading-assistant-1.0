"""
config.py — 全局配置常量，支持通过环境变量覆盖。

所有模块从此处导入配置，禁止在其他模块中硬编码常量。
"""
from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

# 加载 .env 文件（开发环境）
load_dotenv(Path(__file__).parent / ".env")

# ── 策略参数 ─────────────────────────────────────────────────
UPSIDE_THRESHOLD: float = float(os.getenv("UPSIDE_THRESHOLD", "0.10"))
LOOKBACK_DAYS: int = int(os.getenv("LOOKBACK_DAYS", "30"))
MIN_ANALYST_COUNT: int = int(os.getenv("MIN_ANALYST_COUNT", "1"))

# ── 数据源：Barron's ──────────────────────────────────────────
BARRONS_RSS_URL: str = os.getenv(
    "BARRONS_RSS_URL",
    "https://feeds.a.dj.com/rss/RSSMarketsMain.xml"
)
BARRONS_REQUEST_TIMEOUT: int = 15

# ── 数据源：Seeking Alpha (RapidAPI) ─────────────────────────
SA_API_KEY: str = os.getenv("SA_API_KEY", "")
SA_RAPIDAPI_HOST: str = "seeking-alpha.p.rapidapi.com"
SA_REQUEST_TIMEOUT: int = 15
SA_MAX_ARTICLES: int = 20

# ── 市价数据 ─────────────────────────────────────────────────
USE_YFINANCE: bool = os.getenv("USE_YFINANCE", "true").lower() == "true"
MARKET_PRICE_CACHE_TTL: int = 300  # 秒

# Mock 市价（dry-run 或 yfinance 不可用时使用）
MOCK_MARKET_PRICES: dict[str, Decimal] = {
    "AAPL": Decimal("180.00"),
    "NVDA": Decimal("750.00"),
    "MSFT": Decimal("390.00"),
    "AMZN": Decimal("185.00"),
    "GOOGL": Decimal("165.00"),
    "META": Decimal("490.00"),
    "TSLA": Decimal("200.00"),
}

# ── 日志 ─────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

# ── 通知 ─────────────────────────────────────────────────────
NOTIFY_CONSOLE: bool = True
NOTIFY_EMAIL: bool = False  # 迭代03实现
