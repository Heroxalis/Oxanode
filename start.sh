
#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

CONFIG_FILE="$ROOT_DIR/oxanode.conf"
API_DIR="$ROOT_DIR/services/management-api"
DASHBOARD_DIR="$ROOT_DIR/dashboard"

VENV_DIR="$API_DIR/.venv"
PYTHON="$VENV_DIR/bin/python"

API_PID=""
DASHBOARD_PID=""

cleanup() {
    trap - EXIT INT TERM

    echo
    echo "[Oxanode] Stopping services..."

    for pid in "$DASHBOARD_PID" "$API_PID"; do
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done

    for pid in "$DASHBOARD_PID" "$API_PID"; do
        if [[ -n "$pid" ]]; then
            wait "$pid" 2>/dev/null || true
        fi
    done

    echo "[Oxanode] All services stopped."
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "================================"
echo "       OXANODE DEVELOPMENT"
echo "================================"

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "[Error] oxanode.conf not found."
    exit 1
fi

if [[ ! -x "$PYTHON" ]]; then
    echo "[Error] Management API virtual environment not found."
    echo "Expected: $VENV_DIR"
    exit 1
fi

if [[ ! -d "$DASHBOARD_DIR/node_modules" ]]; then
    echo "[Error] Dashboard dependencies are missing."
    echo "Run: cd dashboard && npm install"
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "[Error] Python 3 is not installed."
    exit 1
fi

if ! command -v node >/dev/null 2>&1; then
    echo "[Error] Node.js is not installed."
    exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
    echo "[Error] npm is not installed."
    exit 1
fi

if ! "$PYTHON" -c "import uvicorn, oxanode_runner" >/dev/null 2>&1; then
    echo "[Error] Management API dependencies are incomplete."
    echo "Run:"
    echo "cd services/management-api"
    echo "source .venv/bin/activate"
    echo "pip install -r requirements.txt"
    echo "pip install -e ../host-runner"
    exit 1
fi

if ! grep -Eq '^OXANODE_HOST=' "$CONFIG_FILE" ||
   ! grep -Eq '^OXANODE_API_PORT=' "$CONFIG_FILE" ||
   ! grep -Eq '^OXANODE_DASHBOARD_PORT=' "$CONFIG_FILE" ||
   ! grep -Eq '^OXANODE_API_URL=' "$CONFIG_FILE"; then
    echo "[Error] oxanode.conf is missing required settings."
    exit 1
fi

if ! grep -Eq '^[[:space:]]*OXANODE_HOST=[a-zA-Z0-9._:-]+[[:space:]]*$' "$CONFIG_FILE"; then
    echo "[Error] Invalid OXANODE_HOST."
    exit 1
fi

if ! grep -Eq '^[[:space:]]*OXANODE_API_PORT=[0-9]{1,5}[[:space:]]*$' "$CONFIG_FILE" ||
   ! grep -Eq '^[[:space:]]*OXANODE_DASHBOARD_PORT=[0-9]{1,5}[[:space:]]*$' "$CONFIG_FILE"; then
    echo "[Error] Invalid service port."
    exit 1
fi

set -a
source "$CONFIG_FILE"
set +a

API_HOST="$OXANODE_HOST"
API_PORT="$OXANODE_API_PORT"
DASHBOARD_HOST="$OXANODE_HOST"
DASHBOARD_PORT="$OXANODE_DASHBOARD_PORT"

export OXANODE_API_URL

echo
echo "[Oxanode] Configuration loaded."
echo "[Oxanode] Host: $OXANODE_HOST"
echo "[Oxanode] Management API: $API_PORT"
echo "[Oxanode] Dashboard: $DASHBOARD_PORT"
echo

echo "[Oxanode] Starting Management API..."

cd "$API_DIR"

"$PYTHON" -m uvicorn app.main:app \
    --host "$API_HOST" \
    --port "$API_PORT" \
    --reload &

API_PID=$!

sleep 2

if ! kill -0 "$API_PID" 2>/dev/null; then
    echo "[Error] Management API failed to start."
    exit 1
fi

echo "[Oxanode] Starting Dashboard..."

cd "$DASHBOARD_DIR"

npm run dev -- \
    --hostname "$DASHBOARD_HOST" \
    --port "$DASHBOARD_PORT" &

DASHBOARD_PID=$!

sleep 2

if ! kill -0 "$DASHBOARD_PID" 2>/dev/null; then
    echo "[Error] Dashboard failed to start."
    exit 1
fi

echo
echo "================================"
echo "       OXANODE IS STARTING"
echo "================================"
echo "Management API: http://$OXANODE_HOST:$API_PORT"
echo "API Health:     http://$OXANODE_HOST:$API_PORT/api/health"
echo "Dashboard:      http://$OXANODE_HOST:$DASHBOARD_PORT"
echo
echo "Press Ctrl+C to stop Oxanode."
echo

wait -n "$API_PID" "$DASHBOARD_PID"

EXIT_CODE=$?

exit "$EXIT_CODE"