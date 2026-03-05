"""
main.py — 程序入口。

用法：
    python main.py                  # 生产模式（需要 SA API Key）
    python main.py --dry-run        # Dry-run（使用 mock 数据，无需 API key）
    python main.py --ticker AAPL    # 单 ticker 测试
    python main.py --log-level DEBUG
"""
from __future__ import annotations

import argparse
import asyncio
import functools
import logging
from datetime import datetime, timezone
import sys

import aiohttp

import config
from engine import db
from engine.event_bus import EventBus
from engine.notifier import on_signal_generated
from engine.strategy_one import on_barrons_mention
from fetchers.barrons import fetch_barrons_bullish_stocks
from models import BarronsMention

logger = logging.getLogger(__name__)


def _parse_args() -> argparse.Namespace:
    """解析 CLI 参数。"""
    parser = argparse.ArgumentParser(description="辅助交易系统 1.0 — Strategy One")
    parser.add_argument("--dry-run", action="store_true", help="使用 mock 数据，不请求真实 API")
    parser.add_argument("--ticker", type=str, help="只分析指定 ticker（测试用）")
    parser.add_argument("--log-level", default=config.LOG_LEVEL,
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args()


def _setup_logging(level: str) -> None:
    """配置结构化日志。"""
    logging.basicConfig(
        level=getattr(logging, level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def main() -> None:
    """系统主入口：组装模块，运行事件循环。"""
    args = _parse_args()
    _setup_logging(args.log_level)

    dry_run: bool = args.dry_run or not config.SA_API_KEY
    if not config.SA_API_KEY:
        logger.warning("[MAIN] SA_API_KEY not set, running in dry-run mode")
        # If SA_API_KEY is not set and dry_run is not explicitly enabled,
        # we should exit or force dry_run. For now, we'll just warn and proceed with dry_run.
        # If the intention is to exit, uncomment the line below:
        # sys.exit(0)

    logger.info("[MAIN] starting Strategy One | dry_run=%s", dry_run)

    # 1. 数据库初始化
    db.init_db()

    # 2. 启动事件总线
    bus = EventBus()
    
    # 3. 注册统一入口的 HTTP 客户端上下文
    async with aiohttp.ClientSession() as session:
        # 注册事件监听器
        bus.subscribe("signal_generated", on_signal_generated)
        bus.subscribe("signal_generated", db.on_signal_generated)  # <--- SQLite 存储 Handler
        
        # 注册 barrons_mention → strategy_one
        # The dry_run parameter for on_barrons_mention should come from args.dry_run
        # to ensure consistency with the CLI argument.
        bus.subscribe(
            "barrons_mention", 
            functools.partial(on_barrons_mention, bus=bus, session=session, dry_run=args.dry_run)
        )

        if args.ticker:
            # 单 ticker 模式：手动构造事件
            logger.info("[MAIN] single-ticker mode: %s", args.ticker)
            from datetime import datetime
            from fetchers.barrons import _parse_date
            fake_mention = BarronsMention(
                ticker=args.ticker,
                headline=f"Manual test for {args.ticker}",
                date=datetime.now(timezone.utc),
            sentiment_reason="Manual test run",
                source_url="https://www.barrons.com",
            )
            await bus.publish("barrons_mention", fake_mention)
        else:
            # 正常模式：抓取 Barron's RSS
            await fetch_barrons_bullish_stocks(session, bus, dry_run=dry_run)

        # 处理完所有已入队事件后退出
        await bus.run_until_empty()

    logger.info("[MAIN] done")


if __name__ == "__main__":
    asyncio.run(main())
