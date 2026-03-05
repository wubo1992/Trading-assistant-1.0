"""
engine/db.py — SQLite 数据库持久化模块。

职责：
将生成的交易信号持久化到本地 SQLite 数据库中，以供回退和回测审查。
"""
import logging
import sqlite3
from pathlib import Path

from models import SignalEvent

logger = logging.getLogger(__name__)

DB_PATH = Path("data/trading.db")

def init_db() -> None:
    """初始化数据库表结构。如果表已存在则忽略。"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                market_price REAL NOT NULL,
                avg_target_price REAL NOT NULL,
                upside_pct REAL NOT NULL,
                analyst_count INTEGER NOT NULL,
                confidence TEXT NOT NULL,
                generated_at TEXT NOT NULL,
                UNIQUE(ticker, generated_at)
            )
        ''')
        conn.commit()
        logger.debug("[DB] Database initialized at %s", DB_PATH)

def save_signal(signal: SignalEvent) -> None:
    """将生成的信号即刻入库。"""
    iso_time = signal.generated_at.isoformat()
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO signals 
                (ticker, market_price, avg_target_price, upside_pct, analyst_count, confidence, generated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                signal.ticker,
                float(signal.market_price),
                float(signal.avg_target_price),
                signal.upside_pct,
                signal.analyst_count,
                signal.confidence,
                iso_time
            ))
            conn.commit()
            logger.info("[DB] Saved signal to database: %s (+%.1f%%)", signal.ticker, signal.upside_pct * 100)
    except Exception as e:
        logger.error("[DB] save_signal error: %s", e)

async def on_signal_generated(signal: SignalEvent) -> None:
    """EventBus 事件处理函数：接受到信号时直接存入 DB。"""
    save_signal(signal)
