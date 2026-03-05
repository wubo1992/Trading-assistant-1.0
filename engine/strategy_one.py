"""
engine/strategy_one.py — Strategy One 核心逻辑。

订阅：barrons_mention → 直接调用 SA fetcher（方案A）→ 计算 P̄ → 发出信号。
"""
from __future__ import annotations

import logging
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean

import aiohttp

import config
from engine.event_bus import EventBus
from fetchers.seeking_alpha import fetch_sa_articles
from models import BarronsMention, ErrorEvent, SignalEvent, TargetPriceEstimate

logger = logging.getLogger(__name__)


async def on_barrons_mention(
    mention: BarronsMention,
    bus: EventBus,
    session: aiohttp.ClientSession,
    dry_run: bool = False,
) -> None:
    """处理 barrons_mention 事件：抓取 SA → 计算 P̄ → 条件发出信号。"""
    ticker = mention.ticker
    logger.info("[S1] processing ticker=%s", ticker)

    try:
        articles = await fetch_sa_articles(session, ticker, dry_run=dry_run)
        all_targets = _collect_targets(articles)

        if len(all_targets) < config.MIN_ANALYST_COUNT:
            logger.warning(
                "[SKIP] ticker=%s reason=insufficient_analysts count=%d min=%d",
                ticker, len(all_targets), config.MIN_ANALYST_COUNT,
            )
            return

        avg_target = _calculate_avg_target(all_targets)
        market_price = await _get_market_price(ticker, dry_run, session)
        if market_price is None:
            logger.warning("[SKIP] ticker=%s reason=no_market_price (yfinance issue)", ticker)
            return
            
        upside = float((avg_target - market_price) / market_price)

        if upside <= config.UPSIDE_THRESHOLD:
            logger.info("[SKIP] ticker=%s upside=%.1f%% (below threshold %.0f%%)",
                        ticker, upside * 100, config.UPSIDE_THRESHOLD * 100)
            return

        signal = SignalEvent(
            ticker=ticker,
            market_price=market_price,
            avg_target_price=avg_target,
            upside_pct=round(upside, 6),
            analyst_count=len(all_targets),
            confidence=_assess_confidence(len(all_targets)),
            articles_used=[a.url for a in articles],
        )
        await bus.publish("signal_generated", signal)

    except Exception as e:
        logger.error("[ERROR] ticker=%s err=%s", ticker, e)
        await bus.publish("error_occurred", ErrorEvent(
            source_module=__name__,
            error_type=type(e).__name__,
            message=str(e),
            ticker=ticker,
        ))


def _collect_targets(articles: list) -> list[TargetPriceEstimate]:
    """从所有文章中聚合目标价列表。"""
    return [tp for article in articles for tp in article.target_prices]


def _calculate_avg_target(targets: list[TargetPriceEstimate]) -> Decimal:
    """计算平均目标价 P̄，精确到小数点后 2 位。"""
    avg = mean(float(t.price_target) for t in targets)
    return Decimal(str(avg)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


async def _get_market_price(ticker: str, dry_run: bool, session: aiohttp.ClientSession = None) -> Decimal | None:
    """获取当前市价：通过 CNBC 公开 API 规避 Yahoo Finance 严格的 403 拦截。"""
    if config.USE_YFINANCE and not dry_run:
        import asyncio
        import random
        # 增加随机延迟防防刷
        await asyncio.sleep(random.uniform(0.5, 1.5))
        
        try:
            # CNBC 的公开 Quote API，极少拦截
            url = f"https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols={ticker}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
            
            async def _fetch(sess):
                async with sess.get(url, headers=headers, timeout=5) as resp:
                    data = await resp.json()
                    quotes = data.get("FormattedQuoteResult", {}).get("FormattedQuote", [])
                    if quotes:
                        price_str = quotes[0].get("last_calc") or quotes[0].get("last")
                        if price_str:
                            return Decimal(str(price_str)).quantize(Decimal("0.01"))
                    return None

            if not session:
                async with aiohttp.ClientSession() as temp_session:
                    return await _fetch(temp_session)
            else:
                return await _fetch(session)

        except Exception as e:
            logger.warning("[S1] Market price fetch failed ticker=%s err=%s", ticker, e)
            return None # 生产环境失败就是失败，绝不 mock

    if dry_run:
        mock = config.MOCK_MARKET_PRICES.get(ticker)
        if mock:
            logger.debug("[S1] using mock price ticker=%s price=%s", ticker, mock)
            return mock
        logger.warning("[S1] no mock price data for ticker=%s, using $100 fallback (dry-run only)", ticker)
        return Decimal("100.00")
        
    return None


def _assess_confidence(analyst_count: int) -> str:
    """评估信号置信度。"""
    if analyst_count >= 5:
        return "HIGH"
    if analyst_count >= 2:
        return "MEDIUM"
    return "LOW"
