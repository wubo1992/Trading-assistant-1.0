"""
batch_test.py — 本地股票池批量抓取与验证工具。

用法:
    python batch_test.py
    (这会读取 data/custom_pool.txt 中的 ticker 并挨个执行策略一引擎)
"""
import asyncio
import logging
from pathlib import Path
from datetime import datetime, timezone
import aiohttp
import random

import config
from engine import db
from engine.event_bus import EventBus
from models import BarronsMention
from engine.strategy_one import on_barrons_mention
from engine.notifier import on_signal_generated

logger = logging.getLogger("batch_main")

def _setup_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

def read_pool_tickers() -> list[str]:
    pool_file = Path("data/custom_pool.txt")
    if not pool_file.exists():
        logger.error("文件 %s 不存在", pool_file)
        return []
    
    tickers = []
    with open(pool_file, "r") as f:
        for line in f:
            line = line.strip()
            # 过滤空行和注释行
            if line and not line.startswith("#"):
                # 如果同一行写了多个可以用空格分隔，我们这里假设每行一个
                tickers.append(line.upper())
    return tickers

async def main():
    _setup_logging()
    
    tickers = read_pool_tickers()
    if not tickers:
        logger.error("没有从 custom_pool.txt 中读取到任何 ticker, 退出")
        return
        
    logger.info("[BATCH] 开始批量测试，共载入 %d 个 Ticker", len(tickers))
    
    # 初始化数据库
    db.init_db()
    
    bus = EventBus()
    
    async with aiohttp.ClientSession() as session:
        # 注册事件
        bus.subscribe("signal_generated", on_signal_generated)
        bus.subscribe("signal_generated", db.on_signal_generated)
        
        # 订阅 barrons_mention (我们以此模拟触发单支持策略)
        bus.subscribe(
            "barrons_mention",
            lambda event: on_barrons_mention(event, bus=bus, session=session, dry_run=False)
        )
        
        # 将所有 ticker 推入总线, 加延时防止瞬间并发打挂 API
        for i, t in enumerate(tickers):
            if i > 0 and i % 5 == 0:
                 logger.info("Batch rate-limiting sleep...")
                 await asyncio.sleep(random.uniform(5.0, 10.0))

            fake_mention = BarronsMention(
                ticker=t,
                headline="Batch test triggered",
                date=datetime.now(timezone.utc),
                sentiment_reason="Manual batch injection",
                source_url="https://local_batch_test",
            )
            await bus.publish("barrons_mention", fake_mention)
            # 等待单个任务处理完毕再推下一个，严格防并发限流
            await bus.run_until_empty()
            
        # 等待事件处理完毕
        await bus.run_until_empty()
        
    logger.info("[BATCH] 批量测试全部结束")

if __name__ == "__main__":
    asyncio.run(main())
