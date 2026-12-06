#!/bin/sh
set -eu
cd "$(dirname "$0")"

if ! docker compose version >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
    echo 'Start Docker Desktop or Docker Engine with Compose v2, then run this launcher again.' >&2
    exit 1
fi

echo 'Starting Consensus. The first run downloads Docker images and the configured model (808 MB by default).'
echo 'For live download progress, run docker compose logs -f app in another terminal.'
if ! docker compose up --build -d --wait --wait-timeout 750; then
    docker compose logs --tail=15 app ollama db
    exit 1
fi

docker compose logs --no-color app | grep 'Consensus ready' | tail -1
url=http://127.0.0.1:8000
echo "Consensus is running at $url"
echo 'To stop it, run docker compose down from the project folder.'
if [ "${CONSENSUS_NO_OPEN:-0}" != 1 ]; then
    case "$(uname -s)" in
        Darwin) open "$url" || echo "Open $url in your browser." ;;
        Linux)
            if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null; then
                xdg-open "$url" >/dev/null 2>&1 || echo "Open $url in your browser."
            fi ;;
    esac
fi
