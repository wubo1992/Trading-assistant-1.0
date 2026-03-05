# CONTEXT.md — 辅助交易系统 1.0 项目进度日志

> AI 每次迭代前必须读取本文件，完成后必须更新"进度记录"章节。

---

## 项目基本信息

| 项目 | 辅助交易系统 1.0 |
|------|----------------|
| 启动日期 | 2026-03-03 |
| 当前阶段 | **迭代02已完成** — 系统可完整运行 |
| 下一个迭代 | **迭代 03**（集成测试、mypy/ruff 静态检查、通知扩展） |
| Python 版本 | 3.11+（当前环境 3.14.2） |
| 核心技术 | asyncio, aiohttp, pydantic v2, yfinance |
| 虚拟环境 | `.venv/`（`source .venv/bin/activate` 激活）|

---

## 当前项目文件结构

```
辅助交易1.0/
├── CLAUDE.md                    ✅ AI 开发规范（已完成）
├── CONTEXT.md                   ✅ 本文件（已完成）
├── requirements.txt             ❌ 待创建（迭代02）
├── requirements-dev.txt         ❌ 待创建（迭代02）
├── .env.example                 ❌ 待创建（迭代02）
├── config.py                    ❌ 待创建（迭代02）
├── models.py                    ❌ 待创建（迭代02）
├── main.py                      ❌ 待创建（迭代02）
├── engine/
│   ├── __init__.py              ❌ 待创建
│   ├── event_bus.py             ❌ 待创建
│   ├── strategy_one.py          ❌ 待创建
│   └── notifier.py              ❌ 待创建
├── fetchers/
│   ├── __init__.py              ❌ 待创建
│   ├── barrons.py               ❌ 待创建
│   └── seeking_alpha.py         ❌ 待创建
├── tests/
│   ├── __init__.py              ❌ 待创建
│   ├── conftest.py              ❌ 待创建
│   └── unit/                    ❌ 待创建
├── 系统设计/
│   └── 系统架构设计文档.md       ✅ v1.0（已完成）
└── 实施计划/
    └── 迭代01_初始架构设计.md    ✅ 规划已完成
```

---

## 已确认的关键决策

| 决策项 | 已确认内容 |
|--------|-----------|
| 数据源：Barron's | ✅ 用户有 Barron's 订阅，RSS 可用 |
| 数据源：Seeking Alpha | RapidAPI，无 key 时自动 mock |
| SA 调用方式 | ✅ **方案A**：`strategy_one` 直接调用 `seeking_alpha.fetch_sa_articles()` |
| 并发模型 | ✅ 纯 asyncio + asyncio.Queue |
| 数据校验 | ✅ Pydantic v2，所有跨模块数据必须是 Pydantic 模型 |
| 错误事件 payload | ✅ 使用 `ErrorEvent` Pydantic 模型（非裸 dict） |

- **Current Stage**: Iteration 05 Complete (SQLite Persistence Implemented)
- **Next Iteration**: N/A (All initial architecture, real-data pipelines, and persistence tracking closed)
- **Key Blockers/Resolutions**: (迭代 03)
- [Resolved] `seeking-alpha-api` RapidAPI proxy was limited. Switched back to proper `seeking-alpha.p.rapidapi.com` (Api Dojo) endpoint on RapidAPI, allowing full target price regex extraction.
- [Resolved] Fixed `datetime.utcnow()` deprecation warnings by updating codebase to timezone-aware UTC datetime generation.
- [Resolved] Refined SA target price Regex to prevent false positives from generic numbers in text.
- [Resolved] Removed silent mock-data fallback logic. If `yfinance` or RapidAPI limits are hit in a production run (`--dry-run=False`), the strategy properly skips the ticker entirely rather than failing "silently" with fake data.
- [Resolved] Replaced `barrons.com` search RSS which strictly blocked access (403 Cloudflare filter) with public Dow Jones `RSSMarketsMain.xml` logic for ticker discovery.

---

## 迭代进度记录

### 迭代 01 — 初始架构设计
- **状态**：✅ 规划已完成，代码待实现
- **完成内容**：系统架构设计文档、CLAUDE.md、CONTEXT.md、实施计划模板
- **未解决问题**：SA 调用方式（方案A vs B）待用户确认

### 迭代 02 — 完整代码实现
- **状态**：⏳ 等待开始
- **目标**：实现所有模块，`python main.py --dry-run` 可运行
- **阻塞点**：SA 调用方式确认后即可开始

---

## 已知风险与注意事项

1. **Barron's RSS URL** 需在首次运行时验证真实可访问性
2. **SA RapidAPI** 免费层有每月请求限额，需注意用量
3. **yfinance** 依赖雅虎财经接口，偶有不稳定，需有 fallback
4. **ticker 提取准确率**：RSS 文章中 ticker 靠正则提取，可能有误识别，需人工确认初期信号质量
