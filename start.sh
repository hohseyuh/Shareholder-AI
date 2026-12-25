#!/usr/bin/env bash
# Starts the Python brain and the game together, and stops the brain when the game closes.
#   ./start.sh          they remember their past fights
#   ./start.sh fresh    they forget them first (deletes python_server/experience.json)
set -u
cd "$(dirname "$(readlink -f "$0")")" || exit 1

mode="${1:-}"
if [ -n "$mode" ] && [ "$mode" != "fresh" ]; then
    echo "Usage: ./start.sh [fresh]"
    exit 1
fi

python=python_server/.venv/bin/python
log=python_server/server.log
memory=python_server/experience.json

if [ ! -x "$python" ]; then
    echo "No Python environment yet. Create it with:"
    echo "  python -m venv python_server/.venv && $python -m pip install -r python_server/requirements.txt"
    exit 1
fi
# A brain that is already running would keep its old memories and write them back
if (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; then
    echo "Something already runs on port 8000, probably another brain. Stop it first (Ctrl+C in its terminal)."
    exit 1
fi

if [ "$mode" = "fresh" ]; then
    rm -f "$memory"
    echo "Past fights forgotten."
elif [ -f "$memory" ]; then
    echo "Keeping the memory of past fights."
else
    echo "No past fights to remember."
fi

"$python" -u python_server/main.py > "$log" 2>&1 &
brain=$!
trap 'kill "$brain" 2>/dev/null; wait "$brain" 2>/dev/null; echo "Brain stopped."' EXIT
trap 'exit 130' INT TERM

echo "Starting the brain..."
until (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; do
    if ! kill -0 "$brain" 2>/dev/null; then
        echo "The brain did not start:"
        tail -n 15 "$log"
        exit 1
    fi
    sleep 0.3
done
echo "Brain ready. Its messages are in $log"
echo "To show the Java backup, stop only the brain from another terminal: kill $brain"

# The game needs Java 21
if [ -z "${JAVA_HOME:-}" ] && [ -d "$HOME/.jdks/temurin-21" ]; then
    export JAVA_HOME="$HOME/.jdks/temurin-21"
fi
./gradlew runClient
