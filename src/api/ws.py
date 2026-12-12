"""WebSocket: уведомления пользователя о событиях в реальном времени."""

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.events.broker import broker

router = APIRouter(tags=["events"])


@router.websocket("/ws")
async def events_ws(websocket: WebSocket) -> None:
    """Поток событий для подключённого клиента.

    Клиент получает события вида:
    {"event": "order_created", "order_id": ..., "payload": {...}}
    {"event": "order_status_changed", "order_id": ..., "payload": {...}}
    """
    await websocket.accept()
    async with broker.subscribe() as subscriber:
        try:
            while True:
                event = await subscriber.queue.get()
                await websocket.send_json(event)
        except WebSocketDisconnect:
            pass
        except asyncio.CancelledError:
            pass
