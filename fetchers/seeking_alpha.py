"""
fetchers/seeking_alpha.py — Seeking Alpha 文章抓取器 + 目标价提取。

策略：
  - 有 SA_API_KEY → 调用 RapidAPI Seeking Alpha endpoint
  - 无 key 或 dry_run=True → 返回内置 mock 数据
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import aiohttp

import config
from models import SAArticle, TargetPriceEstimate

logger = logging.getLogger(__name__)

# 正则：提取目标价（多种表达方式）
_TARGET_PRICE_PATTERNS = [
    # Limit to 30 chars between "price target" and the actual price to prevent grabbing generic dollar numbers far away
    re.compile(r'(?:price target|target price|PT\s*(?:of)?|TP\s*(?:of)?)[^\$]{0,30}\$\s*(\d+(?:\.\d+)?)', re.IGNORECASE),
    re.compile(r'\$\s*(\d+(?:\.\d+)?)[^\$]{0,20}(?:price target|target|PT|TP)', re.IGNORECASE),
    re.compile(r'(?:raise[sd]?|maintain[sd]?|lower[sd]?|cut[sd]?)\s+(?:its\s+)?(?:target\s+)?(?:price\s+)?to\s+\$(\d+(?:\.\d+)?)', re.IGNORECASE),
]

# Mock 数据（dry-run 时使用）
MOCK_SA_DATA: dict[str, list[dict]] = {
    "AAPL": [
        {
            "title": "Apple: Goldman Sachs Raises Target to $220 on Services Momentum",
            "url": "https://seekingalpha.com/article/mock-aapl-1",
            "published_date": "2026-02-25",
            "summary": "Goldman Sachs raises price target to $220, maintaining Buy rating. Services revenue accelerating.",
            "targets": [("Goldman Sachs", "220.00")],
        },
        {
            "title": "Apple Inc.: Two Banks Maintain $205 Targets After Earnings",
            "url": "https://seekingalpha.com/article/mock-aapl-2",
            "published_date": "2026-02-28",
            "summary": "Morgan Stanley and JPMorgan both maintain price target of $205 after strong Q1 results.",
            "targets": [("Morgan Stanley", "205.00"), ("JPMorgan", "205.00")],
        },
    ],
    "NVDA": [
        {
            "title": "Nvidia: UBS and BofA Raise Targets Citing AI Infrastructure Supercycle",
            "url": "https://seekingalpha.com/article/mock-nvda-1",
            "published_date": "2026-02-26",
            "summary": "UBS raises PT to $900, BofA raises target to $880 after data center beat.",
            "targets": [("UBS", "900.00"), ("BofA", "880.00")],
        },
        {
            "title": "Nvidia: Bernstein Sees $950 PT on Blackwell Ramp",
            "url": "https://seekingalpha.com/article/mock-nvda-2",
            "published_date": "2026-03-01",
            "summary": "Bernstein raises price target to $950, expects Blackwell GPU shipments to accelerate.",
            "targets": [("Bernstein", "950.00")],
        },
    ],
    "MSFT": [
        {
            "title": "Microsoft: Azure Growth Drives Wedbush $500 Price Target",
            "url": "https://seekingalpha.com/article/mock-msft-1",
            "published_date": "2026-02-27",
            "summary": "Wedbush raises Microsoft price target to $500 citing accelerating Azure cloud adoption.",
            "targets": [("Wedbush", "500.00"), ("Oppenheimer", "480.00")],
        },
    ],
}


async def fetch_sa_articles(
    session: aiohttp.ClientSession,
    ticker: str,
    lookback_days: int = config.LOOKBACK_DAYS,
    dry_run: bool = False,
) -> list[SAArticle]:
    """获取 SA 近 N 天分析文章，提取目标价。方案A：直接返回列表。"""
    if dry_run or not config.SA_API_KEY:
        return _get_mock_articles(ticker)
    return await _fetch_from_api(session, ticker, lookback_days)


async def _fetch_from_api(
    session: aiohttp.ClientSession,
    ticker: str,
    lookback_days: int,
) -> list[SAArticle]:
    """从 RapidAPI Seeking Alpha (Api Dojo) 抓取真实数据。"""
    list_url = f"https://{config.SA_RAPIDAPI_HOST}/analysis/v2/list"
    headers = {
        "X-RapidAPI-Key": config.SA_API_KEY,
        "X-RapidAPI-Host": config.SA_RAPIDAPI_HOST,
    }
    params = {"id": ticker.lower(), "size": str(config.SA_MAX_ARTICLES), "number": "1"}
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    articles: list[SAArticle] = []
    
    # 1. Fetch analysis list
    for attempt in range(3):
        try:
            async with asyncio.timeout(config.SA_REQUEST_TIMEOUT):
                async with session.get(list_url, headers=headers, params=params) as resp:
                    resp.raise_for_status()
                    list_data = await resp.json()
                    break
        except (asyncio.TimeoutError, aiohttp.ClientError) as e:
            logger.warning("[SA] LIST ticker=%s attempt=%d err=%s", ticker, attempt + 1, e)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
    else:
        logger.error("[SA] LIST ticker=%s all retries exhausted", ticker)
        return []

    # 2. Iterate and fetch details
    items = list_data.get("data", [])
    for item in items:
        attrs = item.get("attributes", {})
        pub_str = attrs.get("publishOn", "")
        try:
            pub_date = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            continue
        
        # Check cutoff
        if pub_date < cutoff:
            continue
            
        article_id = item.get("id")
        if not article_id:
            continue
            
        title = attrs.get("title", "")
        article_url = f"https://seekingalpha.com/article/{article_id}"
        
        # 3. Fetch article content
        content = ""
        detail_url = f"https://{config.SA_RAPIDAPI_HOST}/articles/get-details"
        detail_params = {"id": article_id}
        
        try:
            async with asyncio.timeout(config.SA_REQUEST_TIMEOUT):
                async with session.get(detail_url, headers=headers, params=detail_params) as detail_resp:
                    if detail_resp.status == 200:
                        detail_data = await detail_resp.json()
                        content = detail_data.get("data", {}).get("attributes", {}).get("content", "")
        except (asyncio.TimeoutError, aiohttp.ClientError) as e:
            logger.warning("[SA] DETAIL article=%s err=%s", article_id, e)
            
        # 4. Extract target prices from content
        targets = extract_target_prices(f"{title} {content}", article_url)
        
        articles.append(SAArticle(
            ticker=ticker,
            title=title,
            url=article_url,
            published_date=pub_date,
            target_prices=targets,
            summary=content[:500] if content else None,
        ))

    return articles


def _get_mock_articles(ticker: str) -> list[SAArticle]:
    """返回内置 mock 数据（dry-run 或无 API key 时）。"""
    raw = MOCK_SA_DATA.get(ticker.upper(), [])
    if not raw:
        logger.debug("[SA] no mock data for ticker=%s", ticker)
        return []
    articles: list[SAArticle] = []
    for item in raw:
        targets = [
            TargetPriceEstimate(
                analyst=analyst,
                price_target=Decimal(price),
                extracted_from=item["url"],
            )
            for analyst, price in item.get("targets", [])
        ]
        articles.append(SAArticle(
            ticker=ticker,
            title=item["title"],
            url=item["url"],
            published_date=datetime.fromisoformat(item["published_date"]),
            target_prices=targets,
            summary=item.get("summary"),
        ))
    return articles


def extract_target_prices(text: str, source_url: str) -> list[TargetPriceEstimate]:
    """从文本中用正则提取所有目标价（去重）。"""
    seen: set[str] = set()
    results: list[TargetPriceEstimate] = []

    for pattern in _TARGET_PRICE_PATTERNS:
        for match in pattern.finditer(text):
            raw_price = match.group(1)
            if raw_price in seen:
                continue
            try:
                price = Decimal(raw_price)
                if price <= 0 or price > 100_000:
                    continue
                # Reject absurdly small numbers for typical large caps to avoid noise like $5.00
                if price < 50:
                    logger.debug("[SA Regex] Rejecting suspiciously low price target: $%s from text context: %s", raw_price, text[max(0, match.start() - 30):min(len(text), match.end() + 30)])
                    continue

                seen.add(raw_price)
                logger.debug("[SA Regex] Match: %s -> $%s", pattern.pattern, price)
                results.append(TargetPriceEstimate(
                    price_target=price,
                    extracted_from=source_url,
                ))
            except InvalidOperation:
                continue
    return results
