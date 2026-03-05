"""
tests/unit/test_db.py — 针对 SQLite 持久化模块的测试。
"""
import sqlite3
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from engine import db
from models import SignalEvent


@pytest.fixture
def temp_db(tmp_path: Path):
    """使用 pytest 提供的临时路径测试数据库。"""
    test_db = tmp_path / "test_trading.db"
    with patch("engine.db.DB_PATH", test_db):
        yield test_db


def test_init_db_creates_table_and_file(temp_db: Path) -> None:
    """测试 init_db 能正确创建文件和表结构。"""
    assert not temp_db.exists()
    
    db.init_db()
    
    assert temp_db.exists()
    with sqlite3.connect(temp_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='signals'")
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == "signals"


@pytest.mark.asyncio
async def test_on_signal_generated_saves_valid_data(temp_db: Path) -> None:
    """测试信号事件触发后能够把数据正常写入 SQLite。"""
    db.init_db()
    
    fake_time = datetime(2026, 3, 3, 10, 0, 0, tzinfo=timezone.utc)
    signal = SignalEvent(
        ticker="TSLA",
        market_price=Decimal("200.00"),
        avg_target_price=Decimal("300.00"),
        upside_pct=0.50,
        analyst_count=5,
        confidence="HIGH",
        articles_used=["https://test.com/tsla"],
        generated_at=fake_time
    )
    
    await db.on_signal_generated(signal)
    
    with sqlite3.connect(temp_db) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT ticker, market_price, upside_pct, analyst_count, confidence FROM signals")
        results = cursor.fetchall()
        
        assert len(results) == 1
        row = results[0]
        assert row[0] == "TSLA"
        assert row[1] == 200.0
        assert row[2] == 0.50
        assert row[3] == 5
        assert row[4] == "HIGH"
