"""
engine/event_bus.py — 极简 asyncio 事件总线。

设计：asyncio.Queue + dict[str, list[handler]]
规则：handler 异常被隔离，不影响其他 handler 或主循环。
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)

AsyncHandler = Callable[[Any], Coroutine[Any, Any, None]]


class EventBus:
    """纯 asyncio 实现的发布/订阅事件总线。"""

    def __init__(self) -> None:
        """初始化 handler 注册表和事件队列。"""
        self._handlers: dict[str, list[AsyncHandler]] = {}
        self._queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

    def subscribe(self, event_type: str, handler: AsyncHandler) -> None:
        """注册一个事件处理函数。"""
        self._handlers.setdefault(event_type, []).append(handler)
        name = getattr(handler, "__name__", repr(handler))
        logger.debug("[BUS] subscribe: event=%s handler=%s", event_type, name)

    async def publish(self, event_type: str, payload: Any) -> None:
        """将事件放入队列（非阻塞）。"""
        await self._queue.put((event_type, payload))
        logger.debug("[BUS] publish: event=%s", event_type)

    async def run(self) -> None:
        """持续消费队列，将事件分发给所有对应 handler（生产环境）。"""
        while True:
            event_type, payload = await self._queue.get()
            await self._dispatch(event_type, payload)
            self._queue.task_done()

    async def run_until_empty(self) -> None:
        """主动排空队列并分发（用于测试和单次 dry-run）。不需要后台 runner。"""
        while not self._queue.empty():
            event_type, payload = self._queue.get_nowait()
            await self._dispatch(event_type, payload)

    async def _dispatch(self, event_type: str, payload: Any) -> None:
        """分发事件给所有注册的 handler，单个 handler 异常不影响其他。"""
        handlers = self._handlers.get(event_type, [])
        if not handlers:
            logger.debug("[BUS] no handlers: event=%s", event_type)
            return
        for handler in handlers:
            try:
                await handler(payload)
            except Exception as e:
                logger.error(
                    "[BUS] handler error: event=%s handler=%s err=%s",
                    event_type, handler.__name__, e,
                )
