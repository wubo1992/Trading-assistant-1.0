# 迭代 05 — 信号与数据 SQLite 持久化

**状态**：已完成
**创建日期**：2026-03-03
**完成日期**：2026-03-03
**依赖迭代**：迭代 04（已完成）

## 变更背景

当前系统在运行结束或由于异常退出后，所有生成的信号和抓取到的元数据全都丢失在内存中。为了支撑后续的回测、统计分析以及防止重复推送相同的信号，必须引入轻量级的数据库将数据持久化存储。

## 目标

- 引入 Python 标准库 `sqlite3` 作为本地存储，不增加额外的重型 ORM 依赖以保持轻量级（或者如果为了 Pydantic 兼容性考虑轻量的 `sqlmodel`，但由于我们坚守无复杂第三方框架原则，我们优先纯 SQL 或轻度封装）。
- 每次程序启动时确保库和表结构存在。
- 在目标价被处理后、信号生成的时刻，持久化以下内容：
  1. **Articles**: 存储 SAArticle 的基本信息。
  2. **Signals**: 存储最终计算出来的超阈值信号 (`SignalEvent`)，包括产生的置信度、上涨潜力和市价。

## 核心任务

1. **新建模块 `engine/db.py`**:
   - 实现数据库连接与建表脚本 `init_db()`。
   - 包含保存信号的函数 `save_signal(signal: SignalEvent)`。
2. **连接 EventBus**:
   - `engine/db.py` 直接订阅 `signal_generated` 事件。与 `notifier.py` 类似，这使得存储动作和计算逻辑完全解耦。
3. **数据去重（可选）**:
   - 在插入库前查询同一股票同一天内是否已经记录过相似信号，如有则更新或忽略。

## 详细 To-Do Checklist

- [x] 在根目录下预留 `data/` 目录用于存放 `trading.db`。
- [x] 编写 `engine/db.py` 实现 SQLite 初始化和表结构（`signals` 表）。
- [x] 编写 `engine/db.py` 中监听 `signal_generated` 并在数据库内执行 `INSERT/REPLACE` 操作的 Handler。
- [x] 在 `main.py` 中引入 db 并将 Handler 挂载至 EventBus。
- [x] 为 db 模块编写简单的单元测试用以保证 SQL 语法正确。
- [x] 测试运行，并在 SQLite Viewer 中确认有数据写入。
