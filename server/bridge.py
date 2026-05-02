import asyncio
import json
import math
import random
import time
from typing import Any

import serial

import db


class SerialBridge:
    def __init__(self, port: str, baud: int = 9600, simulate: bool = False):
        self.port = port
        self.baud = baud
        self.simulate = simulate
        self._ser: serial.Serial | None = None
        self._listeners: set[asyncio.Queue] = set()
        self._latest: dict[str, Any] = {
            "moisture": None,
            "pump": False,
            "manual": False,
            "ts": None,
        }
        self._last_pump_state: bool | None = None
        self._last_manual_state: bool | None = None

        # Состояние встроенного симулятора Arduino
        self._sim_moisture = 65.0
        self._sim_pump = False
        self._sim_manual = False

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        self._listeners.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._listeners.discard(q)

    def latest(self) -> dict[str, Any]:
        return dict(self._latest)

    async def start(self) -> None:
        if self.simulate:
            asyncio.create_task(self._sim_loop())
            print("[bridge] SIMULATE mode — Arduino эмулируется в Python")
            return
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._open)
        loop.create_task(self._read_loop())

    def _open(self) -> None:
        self._ser = serial.Serial(self.port, self.baud, timeout=1)

    def send(self, cmd: str) -> None:
        if self.simulate:
            if cmd == "P":
                self._sim_manual = True
                self._sim_pump = True
            elif cmd == "S":
                self._sim_manual = False
                self._sim_pump = False
            return
        if self._ser is None:
            raise RuntimeError("serial not connected")
        self._ser.write(cmd.encode())
        self._ser.flush()

    async def _sim_loop(self) -> None:
        random.seed()
        tick = 0
        while True:
            await asyncio.sleep(2)
            tick += 1

            if self._sim_manual:
                if self._sim_moisture >= 60:
                    self._sim_manual = False
                    self._sim_pump = False
            else:
                if self._sim_moisture < 30:
                    self._sim_pump = True
                elif self._sim_moisture > 60:
                    self._sim_pump = False

            if self._sim_pump:
                self._sim_moisture += 3.0
            else:
                self._sim_moisture -= 0.5 + 0.2 * math.sin(tick / 30)
            self._sim_moisture += random.uniform(-0.6, 0.6)
            self._sim_moisture = max(5.0, min(95.0, self._sim_moisture))

            self._handle({
                "moisture": int(round(self._sim_moisture)),
                "pump": self._sim_pump,
                "manual": self._sim_manual,
            })

    async def _read_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                line = await loop.run_in_executor(None, self._readline)
            except Exception as e:
                print(f"[bridge] read error: {e}")
                await asyncio.sleep(1)
                continue
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            self._handle(data)

    def _readline(self) -> str:
        if self._ser is None:
            time.sleep(0.5)
            return ""
        raw = self._ser.readline()
        if not raw:
            return ""
        try:
            return raw.decode("utf-8", errors="replace").strip()
        except Exception:
            return ""

    def _handle(self, data: dict[str, Any]) -> None:
        if "moisture" not in data:
            return
        ts = time.time()
        moisture = int(data.get("moisture", 0))
        pump = bool(data.get("pump", False))
        manual = bool(data.get("manual", False))

        self._latest = {
            "moisture": moisture,
            "pump": pump,
            "manual": manual,
            "ts": ts,
        }

        db.insert_reading(ts, moisture, pump, manual)

        if self._last_pump_state is None or pump != self._last_pump_state:
            source = "manual" if manual else "auto"
            action = "on" if pump else "off"
            db.insert_pump_event(ts, action, source)
            self._last_pump_state = pump
        self._last_manual_state = manual

        payload = {"type": "reading", **self._latest}
        for q in list(self._listeners):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass
