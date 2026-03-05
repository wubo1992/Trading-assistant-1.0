"""
engine/notifier.py — 信号通知（控制台版）。

订阅：signal_generated → 格式化打印信号到控制台。
未来迭代：扩展为 EmailNotifier / TelegramNotifier。
"""
from __future__ import annotations

import logging

from models import SignalEvent

logger = logging.getLogger(__name__)

# 置信度对应的颜色符号（纯 ASCII，无需 rich 依赖）
_CONFIDENCE_ICON = {"HIGH": "🟢", "MEDIUM": "🟡", "LOW": "🔴"}


async def on_signal_generated(signal: SignalEvent) -> None:
    """格式化打印交易信号到控制台。"""
    icon = _CONFIDENCE_ICON.get(signal.confidence, "⚪")
    print(
        f"\n{'='*55}\n"
        f"{icon} [SIGNAL]  {signal.ticker}\n"
        f"  市价:       ${signal.market_price:.2f}\n"
        f"  平均目标:   ${signal.avg_target_price:.2f}\n"
        f"  上涨空间:   +{signal.upside_pct:.1%}\n"
        f"  分析师数:   {signal.analyst_count}  置信度: {signal.confidence}\n"
        f"  来源文章:   {len(signal.articles_used)} 篇\n"
        f"  生成时间:   {signal.generated_at.strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
        f"{'='*55}"
    )
    logger.info(
        "[SIGNAL] ticker=%s market=%.2f target=%.2f upside=%.1f%% confidence=%s",
        signal.ticker, signal.market_price, signal.avg_target_price,
        signal.upside_pct * 100, signal.confidence,
    )
