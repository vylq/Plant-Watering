#!/usr/bin/env bash
# Запускает виртуальную пару последовательных портов через socat.
# SimulIDE подключается к /tmp/ttyV0, Python bridge — к /tmp/ttyV1.
set -euo pipefail

if ! command -v socat >/dev/null; then
    echo "socat не установлен. Поставь: sudo pacman -S socat" >&2
    exit 1
fi

rm -f /tmp/ttyV0 /tmp/ttyV1

echo "[socat] /tmp/ttyV0 <-> /tmp/ttyV1 (Ctrl+C для остановки)"
exec socat -d -d \
    PTY,link=/tmp/ttyV0,raw,echo=0 \
    PTY,link=/tmp/ttyV1,raw,echo=0
