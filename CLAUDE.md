# AI 开发规范（AGENT INSTRUCTION FILE）

> **此文件的读者是 AI Agent，不是人类。**
> 每次生成代码、写测试、重构或迭代前，AI 必须读取并严格遵守本文件所有规则。
> 违反任何 MUST/NEVER 规则，输出无效，需重新生成。

---

## IDENTITY & CONTEXT

**项目**：辅助交易系统 1.0  
**语言**：Python 3.11+，纯 asyncio，无量化框架  
**架构源文件**：`系统设计/系统架构设计文档.md`（每次写代码前必须读取）  
**进度文件**：`CONTEXT.md`（每次迭代前必须读取，完成后必须更新）  
**迭代文档目录**：`实施计划/`（每次新迭代必须创建对应 `迭代NN_xxx.md`）

---

## MANDATORY PRE-CODING CHECKLIST

在生成任何代码之前，AI 必须依次执行：

```
1. READ  系统设计/系统架构设计文档.md  → 确认模块边界和依赖关系
2. READ  CONTEXT.md                  → 确认当前迭代状态
3. WRITE 实施计划/迭代NN_xxx.md       → 创建本次迭代计划
4. WRITE tests/unit/test_xxx.py      → 先写失败测试（红灯）
5. WRITE 实现代码                    → 最小实现使测试通过（绿灯）
6. VERIFY ruff check + mypy          → 静态检查通过
7. UPDATE CONTEXT.md                 → 记录本次迭代完成情况
```

---

## CODE GENERATION RULES

### MUST（强制执行）

```
MUST use `async def` for ALL functions that perform I/O (network, file)
MUST add type hints to ALL function parameters and return values
MUST write a one-line docstring for ALL public functions
MUST use Pydantic BaseModel for ALL cross-module data transfer
MUST use asyncio.timeout(N) for ALL external HTTP calls
MUST use named loggers: logger = logging.getLogger(__name__)
MUST handle all exceptions explicitly — never use bare `except:`
MUST limit function body to ≤ 20 lines (excluding docstring and blank lines)
MUST limit function parameters to ≤ 3; use dataclass/model if more needed
MUST use exponential backoff for retries: await asyncio.sleep(2 ** attempt)
MUST emit events through EventBus only — never call strategy/notifier directly
MUST use Decimal for all monetary values (price, target price)
```

### NEVER（绝对禁止）

```
NEVER use bare dict for cross-module data — always use a Pydantic model
NEVER call time.sleep() in async code — use await asyncio.sleep()
NEVER import modules from sibling packages directly — publish to EventBus
NEVER catch Exception silently (bare `except: pass`)
NEVER hardcode API keys — always read from os.getenv()
NEVER write production code before a failing test exists
NEVER add dependencies not listed in requirements.txt without explicit approval
NEVER modify config.py defaults without updating 系统设计/系统架构设计文档.md
```

---

## FILE & FUNCTION TEMPLATES

### New Fetcher File Template

```python
"""
{模块名}：{一句话描述功能}。

Events published:
    - {event_name}: {EventPayloadType}
"""
from __future__ import annotations

import logging
from decimal import Decimal

import aiohttp

from models import {ModelName}
from engine.event_bus import EventBus

logger = logging.getLogger(__name__)


async def {fetch_function_name}(
    session: aiohttp.ClientSession,
    bus: EventBus,
) -> None:
    """一句话描述：做什么，输出什么事件。"""
    try:
        async with asyncio.timeout(10):
            # ... 实现
            pass
    except asyncio.TimeoutError:
        logger.error("[ERROR] %s 超时", __name__)
    except aiohttp.ClientError as e:
        logger.error("[ERROR] %s 网络错误: %s", __name__, e)
```

### New Strategy Handler Template

```python
async def on_{event_name}(payload: {ModelType}, bus: EventBus) -> None:
    """订阅 {event_name}，执行 {策略逻辑描述}，发布 {output_event}。"""
    # Arrange
    ...
    # Act
    result = await _compute_{logic_name}(...)
    # Publish
    if result.should_signal:
        await bus.publish("signal_generated", result)
        logger.info("[SIGNAL] %s | upside=%.1f%%", result.ticker, result.upside_pct * 100)
    else:
        logger.info("[SKIP] %s | upside=%.1f%% (below threshold)", result.ticker, result.upside_pct * 100)
```

### New Pydantic Model Template

```python
class {ModelName}(BaseModel):
    """一句话：这个模型表示什么，在哪个事件中流通。"""

    model_config = ConfigDict(frozen=True)  # 事件 payload 不可变

    ticker: str
    # ... 字段
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("ticker")
    @classmethod
    def ticker_must_be_uppercase(cls, v: str) -> str:
        return v.upper().strip()
```

### ErrorEvent Model（必须用于 error_occurred 事件）

```python
class ErrorEvent(BaseModel):
    """所有 error_occurred 事件的统一 payload，禁止用裸 dict 替代。"""

    model_config = ConfigDict(frozen=True)

    source_module: str          # 发出错误的模块，如 'fetchers.barrons'
    error_type: str             # 异常类名，如 'TimeoutError'
    message: str                # 错误描述
    ticker: str | None = None   # 关联股票（如有）
    occurred_at: datetime = Field(default_factory=datetime.utcnow)
```

---

## TEST GENERATION RULES

### MUST（测试强制规则）

```
MUST write tests BEFORE implementation (TDD: RED → GREEN → REFACTOR)
MUST name tests: test_should_{behavior}_when_{condition}
MUST follow AAA structure: # Arrange / # Act / # Assert with comments
MUST use @pytest.mark.asyncio for all async tests
MUST mock ALL external HTTP calls — never hit real network in tests
MUST assert on exact model field values, not just truthy/falsy
MUST achieve: models.py=100%, strategy_one.py≥90%, fetchers=≥80%
```

### Test File Template

```python
"""
tests/unit/test_{module_name}.py
测试目标：{module_name} 中的 {class_or_function}
"""
import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from models import {ModelName}


@pytest.fixture
def {fixture_name}() -> {Type}:
    return {ModelName}(
        ticker="AAPL",
        # ... fields
    )


@pytest.mark.asyncio
async def test_should_{behavior}_when_{condition}(
    {fixture_name}: {Type},
) -> None:
    # Arrange
    expected = Decimal("210.00")

    # Act
    result = await {function_under_test}({fixture_name})

    # Assert
    assert result.avg_target_price == expected
    assert result.upside_pct > 0.10
```

### Mock Patterns

```python
# Mock aiohttp session
@pytest.fixture
def mock_session() -> AsyncMock:
    session = AsyncMock(spec=aiohttp.ClientSession)
    session.get.return_value.__aenter__.return_value.text = AsyncMock(
        return_value=MOCK_RSS_XML
    )
    return session

# Mock EventBus
@pytest.fixture
def mock_bus() -> AsyncMock:
    return AsyncMock(spec=EventBus)

# Assert event published
await strategy_handler(mention, mock_bus)
mock_bus.publish.assert_called_once_with(
    "signal_generated",
    pytest.approx(SignalEvent(ticker="AAPL", ...), abs=1e-2),
)
```

---

## LOGGING RULES

```
logger.debug(...)   → 详细内部状态（只在 DEBUG 模式下可见）
logger.info(...)    → 正常业务流程节点
logger.warning(...) → 可恢复的异常（分析师数量不足、降级到 mock）
logger.error(...)   → 需要关注的错误（网络失败、解析错误）

格式要求:
  [ACTION] ticker=AAPL key=value ...
  [SIGNAL] ticker=%s market=%.2f target=%.2f upside=%.1f%%
  [SKIP]   ticker=%s reason=...
  [ERROR]  module=%s error=...
```

---

## EVENT BUS CONTRACT

```
事件名                  发布者                  订阅者               Payload 类型
──────────────────────────────────────────────────────────────────────────────
barrons_mention         fetchers/barrons.py     engine/strategy_one  BarronsMention
sa_analysis_ready       fetchers/seeking_alpha  engine/strategy_one  list[SAArticle]
signal_generated        engine/strategy_one.py  engine/notifier.py   SignalEvent
error_occurred          任意模块                日志（自动处理）     ErrorEvent
```

**EventBus 使用约束**：
```
MUST publish to bus, NEVER call handler functions directly
MUST catch handler exceptions inside EventBus.run() — one bad handler must not kill others
payload MUST be a Pydantic model instance, NEVER a raw dict
error_occurred payload MUST be ErrorEvent — NEVER a bare dict
```

---

## COMMIT MESSAGE FORMAT

```
<type>(<scope>): <description in English, imperative>

type  = feat | fix | refactor | test | docs | chore
scope = strategy | fetchers | models | engine | tests | config

Examples:
  feat(strategy): add P̄ calculation with Decimal precision
  test(event_bus): add handler exception isolation tests
  fix(barrons): handle empty RSS feed gracefully
  docs: update CONTEXT.md for iteration 02
```

---

## ERROR HANDLING CONTRACT

```python
# 网络层（fetchers）— 重试 + 降级
try:
    async with asyncio.timeout(10):
        result = await _do_request(session, url)
except asyncio.TimeoutError:
    logger.error("[ERROR] timeout: url=%s", url)
    raise FetchError(f"Timeout: {url}") from None
except aiohttp.ClientError as e:
    logger.error("[ERROR] network: url=%s err=%s", url, e)
    raise FetchError(str(e)) from e

# 策略层（engine）— 跳过单个 ticker，不崩溃全局
try:
    await _process_ticker(ticker)
except FetchError as e:
    logger.warning("[SKIP] ticker=%s reason=%s", ticker, e)
except Exception as e:
    logger.error("[ERROR] unexpected: ticker=%s err=%s", ticker, e)
    await bus.publish(
        "error_occurred",
        ErrorEvent(
            source_module=__name__,
            error_type=type(e).__name__,
            message=str(e),
            ticker=ticker,
        ),
    )
```

---

## UPSIDE CALCULATION CONTRACT

```
INPUTS:
  avg_target_price : Decimal  — mean of all TargetPriceEstimate.price_target in window
  market_price     : Decimal  — yfinance fast_info.last_price or mock

FORMULA:
  upside = (avg_target_price - market_price) / market_price

GUARD:
  if len(all_targets) < config.MIN_ANALYST_COUNT:
      logger.warning("[SKIP] ticker=%s reason=insufficient_analysts count=%d min=%d")
      return  # do NOT emit signal

CONFIDENCE:
  analyst_count >= 5 → "HIGH"
  analyst_count >= 2 → "MEDIUM"
  else               → "LOW"  (but still signal if upside > threshold)

SIGNAL CONDITION:
  if upside > config.UPSIDE_THRESHOLD:  # default 0.10
      bus.publish("signal_generated", SignalEvent(...))
```

---

## DRY-RUN MODE CONTRACT

当 `--dry-run` 标志存在或 `SA_API_KEY` 为空时：
```
fetcher MUST return MOCK_DATA instead of making HTTP calls
mock data MUST be defined at module level as MOCK_{MODULE}_DATA: dict
mock data MUST contain at least 2 tickers with upside > 10% for testing
market price in dry-run MUST be read from MOCK_MARKET_PRICES dict in config.py
```

---

## ITERATION DOCUMENT FORMAT

每次迭代开始时，AI 必须在 `实施计划/` 下创建：

```markdown
# 迭代 NN — {标题}

**状态**：进行中 | 已完成 | 已搁置
**创建日期**：YYYY-MM-DD
**依赖迭代**：迭代 M（如有）

## 目标
{一句话}

## 本次新增/修改文件
| 文件 | 操作 | 说明 |
|------|------|------|
| path/to/file.py | NEW/MODIFY/DELETE | 说明 |

## 测试覆盖
| 测试文件 | 覆盖的函数 |
|---------|-----------|

## 验证命令
```bash
pytest tests/unit/test_xxx.py -v
python main.py --dry-run
```

## 完成标准（Definition of Done）
- [ ] 测试全绿
- [ ] mypy / ruff 无报错
- [ ] CONTEXT.md 已更新
```
