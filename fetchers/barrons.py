"""
fetchers/barrons.py — Barron's RSS 抓取器。

Events published:
    - barrons_mention: BarronsMention（每个识别到的看多 ticker 一条）
"""
from __future__ import annotations

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

import aiohttp

import config
from engine.event_bus import EventBus
from models import BarronsMention, ErrorEvent

logger = logging.getLogger(__name__)

# 正则：匹配 $AAPL 格式或独立大写单词（2-5 字母）
_TICKER_RE = re.compile(r'\$([A-Z]{1,5})\b|(?<!\w)([A-Z]{2,5})(?!\w)')

# 常见误匹配的非股票大写词（过滤黑名单）
_BLACKLIST = frozenset({
    "THE", "AND", "FOR", "NYSE", "CEO", "CFO", "EPS", "PE",
    "IPO", "ETF", "GDP", "FED", "SEC", "USD", "AI", "US",
    "CEO", "CTO", "COO", "QE", "YTD", "YOY", "QOQ",
})

# Mock 数据（dry-run 或网络不可用时）
MOCK_BARRONS_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>Why $AAPL Is Still a Must-Buy After Strong Services Quarter</title>
      <link>https://www.barrons.com/articles/apple-bullish</link>
      <pubDate>Mon, 03 Mar 2026 09:00:00 GMT</pubDate>
      <description>Apple's services business continues to power record margins.</description>
    </item>
    <item>
      <title>$NVDA Remains Top AI Pick as Data Center Demand Surges</title>
      <link>https://www.barrons.com/articles/nvidia-bullish</link>
      <pubDate>Mon, 03 Mar 2026 09:30:00 GMT</pubDate>
      <description>Nvidia's data center revenue growth continues unabated.</description>
    </item>
    <item>
      <title>$MSFT Cloud Growth Signals More Upside Ahead</title>
      <link>https://www.barrons.com/articles/msft-bullish</link>
      <pubDate>Mon, 03 Mar 2026 10:00:00 GMT</pubDate>
      <description>Microsoft Azure growth beat expectations again.</description>
    </item>
  </channel>
</rss>"""


async def fetch_barrons_bullish_stocks(
    session: aiohttp.ClientSession,
    bus: EventBus,
    dry_run: bool = False,
) -> None:
    """抓取 Barron's RSS，提取看多 ticker，发布 barrons_mention 事件。"""
    xml_text = await _get_rss_content(session, dry_run)
    if xml_text is None:
        return
    mentions = _parse_rss(xml_text)
    for mention in mentions:
        await bus.publish("barrons_mention", mention)
        logger.info("[BARRONS] published: ticker=%s", mention.ticker)


async def _get_rss_content(
    session: aiohttp.ClientSession,
    dry_run: bool,
) -> str | None:
    """获取 RSS 内容，dry-run 时返回 mock 数据。"""
    if dry_run:
        logger.info("[BARRONS] dry-run mode: using mock RSS data")
        return MOCK_BARRONS_RSS
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    for attempt in range(3):
        try:
            async with asyncio.timeout(config.BARRONS_REQUEST_TIMEOUT):
                async with session.get(config.BARRONS_RSS_URL, headers=headers) as resp:
                    resp.raise_for_status()
                    return await resp.text()
        except (asyncio.TimeoutError, aiohttp.ClientError) as e:
            logger.warning("[BARRONS] attempt %d failed: %s", attempt + 1, e)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
    logger.error("[BARRONS] all retries exhausted, skipping")
    return None


def _parse_rss(xml_text: str) -> list[BarronsMention]:
    """解析 RSS XML，返回去重后的 BarronsMention 列表。"""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        logger.error("[BARRONS] RSS parse error: %s", e)
        return []

    mentions: list[BarronsMention] = []
    seen_tickers: set[str] = set()

    for item in root.iter("item"):
        title = item.findtext("title", "")
        link = item.findtext("link", "")
        pub_date_str = item.findtext("pubDate", "")
        description = item.findtext("description", "")

        tickers = _extract_tickers(f"{title} {description}")
        pub_date = _parse_date(pub_date_str)

        for ticker in tickers:
            if ticker in seen_tickers:
                continue
            seen_tickers.add(ticker)
            mentions.append(BarronsMention(
                ticker=ticker,
                headline=title,
                date=pub_date,
                sentiment_reason=description[:200],
                source_url=link or config.BARRONS_RSS_URL,
            ))
    return mentions


def _extract_tickers(text: str) -> list[str]:
    """从文本中提取股票代码，过滤黑名单词。"""
    found: list[str] = []
    for m in _TICKER_RE.finditer(text):
        ticker = (m.group(1) or m.group(2)).upper()
        if ticker not in _BLACKLIST and len(ticker) >= 2:
            found.append(ticker)
    return found


def _parse_date(date_str: str) -> datetime:
    """解析 RFC 2822 日期字符串，失败时返回当前时间。"""
    try:
        return parsedate_to_datetime(date_str)
    except (ValueError, TypeError):
        return datetime.now(timezone.utc)
