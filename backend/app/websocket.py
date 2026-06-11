from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

active_connections: set[WebSocket] = set()


async def broadcast(event: dict):
    dead = set()
    for ws in active_connections:
        try:
            await ws.send_json(event)
        except Exception:
            dead.add(ws)
    active_connections -= dead


@router.websocket("/ws/events")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    active_connections.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        active_connections.discard(ws)
    except Exception:
        active_connections.discard(ws)
