"""Заливает в БД правдоподобную историю показаний для демонстрации.

Запуск:
    uv run python seed.py            # очистить и засеять заново
    uv run python seed.py --append   # добавить к существующему

Симулирует ~3 часа работы: влажность медленно падает («испарение»),
насос включается на гистерезисе 30/60%, иногда срабатывает ручной полив.
"""

import argparse
import math
import random
import time

import db


INTERVAL_S = 18  # шаг между показаниями
DURATION_S = 3 * 60 * 60  # 3 часа истории
EVAPORATION_PER_STEP = 0.4  # сколько % влажности теряется за шаг
NOISE = 1.5
MOISTURE_LOW = 30
MOISTURE_HIGH = 60


def generate(now: float) -> tuple[list[tuple], list[tuple]]:
    readings: list[tuple] = []
    events: list[tuple] = []

    steps = DURATION_S // INTERVAL_S
    start_ts = now - DURATION_S
    moisture = 72.0
    pump = False
    manual = False
    manual_until = 0.0
    last_pump_state: bool | None = None

    # Заранее запланированные ручные поливы (от начала истории, в секундах)
    manual_pumps = {int(0.4 * DURATION_S), int(0.85 * DURATION_S)}

    for i in range(steps):
        ts = start_ts + i * INTERVAL_S
        elapsed = i * INTERVAL_S

        # Срабатывание ручного полива
        if elapsed in manual_pumps:
            manual = True
            manual_until = ts + 4
            pump = True

        if manual and ts >= manual_until:
            manual = False
            pump = False

        # Авто-логика по гистерезису
        if not manual:
            if moisture < MOISTURE_LOW:
                pump = True
            elif moisture > MOISTURE_HIGH:
                pump = False

        # Динамика влажности
        if pump:
            moisture += 2.5  # полив быстро поднимает
        else:
            # Лёгкая суточная синусоида + испарение + шум
            wave = 0.3 * math.sin(elapsed / 1800)
            moisture -= EVAPORATION_PER_STEP - wave
        moisture += random.uniform(-NOISE, NOISE)
        moisture = max(5.0, min(95.0, moisture))

        m_int = int(round(moisture))
        readings.append((ts, m_int, int(pump), int(manual)))

        if last_pump_state is None or pump != last_pump_state:
            source = "manual" if manual else "auto"
            action = "on" if pump else "off"
            events.append((ts, action, source))
            last_pump_state = pump

    return readings, events


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--append", action="store_true", help="не очищать таблицы")
    args = parser.parse_args()

    db.init()

    if not args.append:
        with db.connect() as conn:
            conn.execute("DELETE FROM readings")
            conn.execute("DELETE FROM pump_events")
        print("[seed] таблицы очищены")

    random.seed(42)
    readings, events = generate(time.time())

    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO readings(ts, moisture, pump, manual) VALUES (?,?,?,?)",
            readings,
        )
        conn.executemany(
            "INSERT INTO pump_events(ts, action, source) VALUES (?,?,?)",
            events,
        )

    print(f"[seed] вставлено {len(readings)} показаний, {len(events)} событий насоса")


if __name__ == "__main__":
    main()
