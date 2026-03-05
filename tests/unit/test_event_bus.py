"""
tests/unit/test_event_bus.py — EventBus 事件发布/订阅/隔离测试
"""
from __future__ import annotations

import pytest

from engine.event_bus import EventBus
from models import BarronsMention, ErrorEvent


@pytest.mark.asyncio
async def test_should_deliver_event_to_subscribed_handler() -> None:
    # Arrange
    bus = EventBus()
    received: list[str] = []

    async def handler(payload: str) -> None:
        received.append(payload)

    bus.subscribe("test_event", handler)

    # Act
    await bus.publish("test_event", "hello")
    await bus.run_until_empty()

    # Assert
    assert received == ["hello"]


@pytest.mark.asyncio
async def test_should_deliver_to_multiple_handlers() -> None:
    bus = EventBus()
    log: list[str] = []

    async def h1(p: str) -> None:
        log.append(f"h1:{p}")

    async def h2(p: str) -> None:
        log.append(f"h2:{p}")

    bus.subscribe("evt", h1)
    bus.subscribe("evt", h2)
    await bus.publish("evt", "x")
    await bus.run_until_empty()

    assert "h1:x" in log
    assert "h2:x" in log


@pytest.mark.asyncio
async def test_should_not_deliver_to_wrong_event_type() -> None:
    bus = EventBus()
    received: list[str] = []

    async def handler(p: str) -> None:
        received.append(p)

    bus.subscribe("event_a", handler)
    await bus.publish("event_b", "should_not_arrive")
    await bus.run_until_empty()

    assert received == []


@pytest.mark.asyncio
async def test_should_isolate_failing_handler_from_others() -> None:
    """一个 handler 崩溃不应影响同事件的其他 handler。"""
    bus = EventBus()
    good_received: list[str] = []

    async def bad_handler(p: str) -> None:
        raise RuntimeError("模拟 handler 崩溃")

    async def good_handler(p: str) -> None:
        good_received.append(p)

    bus.subscribe("evt", bad_handler)
    bus.subscribe("evt", good_handler)
    await bus.publish("evt", "test")
    await bus.run_until_empty()

    # Assert: good_handler 仍然收到事件
    assert good_received == ["test"]


@pytest.mark.asyncio
async def test_should_handle_no_subscribers_gracefully() -> None:
    bus = EventBus()
    # 没有任何 subscriber，发布不应崩溃
    await bus.publish("orphan_event", "data")
    await bus.run_until_empty()  # 无异常即通过


@pytest.mark.asyncio
async def test_should_process_multiple_events_in_order() -> None:
    bus = EventBus()
    order: list[int] = []

    async def handler(n: int) -> None:
        order.append(n)

    bus.subscribe("num", handler)
    for i in range(5):
        await bus.publish("num", i)
    await bus.run_until_empty()

    assert order == [0, 1, 2, 3, 4]
