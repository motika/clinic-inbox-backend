"""WebSocket endpoint for real-time dashboard updates.

The frontend connects once and receives a {"type": "refresh"} push after
every successful ingest, triggering a re-fetch of the requests list.

Trade-off: in a multi-worker deployment, replace ConnectionManager with a
Redis pub/sub channel so all worker processes share the same broadcast.
"""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.websocket_manager import manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/requests")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await manager.connect(websocket)
    try:
        while True:
            # Keep the connection alive by waiting for any client message
            # (e.g. a periodic ping). We don't act on incoming data.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        logger.exception("Unexpected WebSocket error — disconnecting.")
        manager.disconnect(websocket)
