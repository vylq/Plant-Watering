# Plant Watering — IoT

Структура:
```
firmware/
  plant_watering/plant_watering.ino   Arduino-скетч
  plant_watering.sim1                 схема SimulIDE
  plant_watering.ino.hex              скомпилированная прошивка
server/
  bridge.py             чтение Serial → SQLite + WS
  db.py                 SQLite-обёртка
  main.py               FastAPI (REST + WS + статика)
  static/               веб-дашборд
run.sh                  socat: виртуальная пара ttyV0/ttyV1
```

## Распиновка Arduino

| Pin | Куда                       |
|-----|----------------------------|
| A0  | Потенциометр (влажность)   |
| D2  | Кнопка ручного полива      |
| D3–D6 | LCD данные D4-D7         |
| D7  | Реле (катушка)             |
| D8  | Зелёный светодиод (норма)  |
| D9  | Красный светодиод (полив)  |
| D11 | LCD EN                     |
| D12 | LCD RS                     |
| D0/D1 | Serial (TX/RX)           |

## Как запустить

### 1. Скомпилировать .ino → .hex

Через `arduino-cli`:
```bash
# один раз:
arduino-cli core install arduino:avr
arduino-cli lib install LiquidCrystal

cd firmware
arduino-cli compile --fqbn arduino:avr:uno --output-dir ./build ./plant_watering
cp build/plant_watering.ino.hex .
```

### 2. Поднять виртуальный Serial

В отдельном терминале:
```bash
./run.sh
```
Создаст `/tmp/ttyV0` (для SimulIDE) и `/tmp/ttyV1` (для Python).

### 3. Открыть схему в SimulIDE

```bash
./SimulIDE_1.1.0-SR2_Lin64/simulide firmware/plant_watering.sim1
```
- ПКМ по компоненту Arduino → **Load firmware** → выбрать
  `firmware/plant_watering.ino.hex` (Auto_Load=true: сам подхватит, если
  hex лежит рядом с .sim1).
- ПКМ по `SerialPort` → **Open Port** → выбрать `/tmp/ttyV0`.
- Запустить симуляцию 

### 4. Запустить сервер

```bash
cd server
uv run uvicorn main:app --host 127.0.0.1 --port 8000
```

Опционально — заполнить БД демо-историей перед показом:
```bash
cd server
uv run python seed.py            # 3 часа правдоподобных данных
uv run python seed.py --append   # добавить к существующему
```

### Демо-режим без SimulIDE

В SimulIDE 1.1.0-SR2 RX-направление SerialPort иногда подвисает (видно
по warning'ам `Repeated event SerialPort-1-eElement` в его логе) — кнопки
ручного управления могут не работать. На этот случай есть встроенный
симулятор Arduino в Python:

```bash
cd server
SIMULATE=1 uv run uvicorn main:app
```

В этом режиме `./run.sh` и SimulIDE не нужны — данные генерятся в самом
бридже, кнопки гарантированно работают.

Веб http://127.0.0.1:8000 


## Протокол Serial

Arduino → хост (раз в 2 сек, JSON):
```json
{"moisture": 45, "pump": false, "manual": false, "ms": 12345}
```

Хост → Arduino:
- `P` — включить ручной полив
- `S` — выключить
