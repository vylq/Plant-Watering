import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import db
from bridge import SerialBridge

SERIAL_PORT = os.environ.get("SERIAL_PORT", "/tmp/ttyV1")
BAUD = int(os.environ.get("BAUD", "9600"))
SIMULATE = os.environ.get("SIMULATE", "").strip().lower() in ("1", "true", "yes")

bridge = SerialBridge(SERIAL_PORT, BAUD, simulate=SIMULATE)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    try:
        await bridge.start()
        print(f"[server] serial bridge started on {SERIAL_PORT}")
    except Exception as e:
        print(f"[server] WARNING: bridge failed to start: {e}")
        print("[server] continuing without serial — UI will still load")
    yield


app = FastAPI(lifespan=lifespan)

STATIC_DIR = Path(__file__).parent / "static"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/api/state")
def get_state() -> dict:
    return bridge.latest()


@app.get("/api/history")
def get_history(limit: int = 200) -> list[dict]:
    return db.fetch_history(limit=limit)


@app.get("/api/pump-events")
def get_pump_events(limit: int = 50) -> list[dict]:
    return db.fetch_pump_events(limit=limit)


class PumpCommand(BaseModel):
    action: str  # "on" | "off"


@app.post("/api/pump")
def post_pump(cmd: PumpCommand) -> dict:
    if cmd.action == "on":
        bridge.send("P")
    elif cmd.action == "off":
        bridge.send("S")
    else:
        raise HTTPException(400, "action must be 'on' or 'off'")
    return {"ok": True}


@app.websocket("/ws")
async def ws(socket: WebSocket) -> None:
    await socket.accept()
    queue = bridge.subscribe()
    try:
        latest = bridge.latest()
        if latest.get("ts") is not None:
            await socket.send_text(json.dumps({"type": "reading", **latest}))
        while True:
            msg = await queue.get()
            await socket.send_text(json.dumps(msg))
    except WebSocketDisconnect:
        pass
    except asyncio.CancelledError:
        raise
    finally:
        bridge.unsubscribe(queue)
