"""
export_results.py — 导出 SQLite 数据库信号为可读的 Markdown 文件。
"""
import sqlite3
from pathlib import Path

DB_PATH = Path("data/trading.db")
EXPORT_PATH = Path("signal_report.md")

def export_to_markdown():
    if not DB_PATH.exists():
        print(f"找不到数据库文件 {DB_PATH}")
        return

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT ticker, market_price, avg_target_price, upside_pct, analyst_count, confidence, generated_at 
            FROM signals 
            ORDER BY upside_pct DESC
        """)
        rows = cursor.fetchall()
        
    with open(EXPORT_PATH, "w", encoding="utf-8") as f:
        f.write("# 📈 辅助交易 1.0 - 最新策略信号输出报告\n\n")
        
        if not rows:
            f.write("当前数据库中没有符合大于 10% 收益阈值的被触发信号。\n")
            return
            
        f.write("| 股票代码 (Ticker) | 当前市价 | 平均目标价 | 预测涨幅净值 | 目标价样本数 (个) | 置信度 | 信号产生时间 (UTC) |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        
        for r in rows:
            ticker = r[0]
            market_price = f"${r[1]:.2f}"
            avg_target = f"${r[2]:.2f}"
            upside = f"+{r[3]*100:.2f}%"
            analyst_count = r[4]
            confidence = r[5]
            gen_time = r[6].split('.')[0].replace("T", " ") # 简单的格式化时间
            
            f.write(f"| **{ticker}** | {market_price} | {avg_target} | **{upside}** | {analyst_count} | {confidence} | {gen_time} |\n")
            
    print(f"导出成功！请在编辑器中点击打开: {EXPORT_PATH.absolute()}")

if __name__ == "__main__":
    export_to_markdown()
