#!/bin/sh
set -eu

# Preserve the normal Ollama CLI for one-off commands.
if [ "${1:-serve}" != serve ]; then
    exec ollama "$@"
fi

export OLLAMA_MODEL="${OLLAMA_MODEL:-tev1:0.8b}"
ollama serve &
server_pid=$!
cleanup() {
    trap - EXIT INT TERM
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# The server and the CLI run in the same container.
export OLLAMA_HOST=http://127.0.0.1:11434
attempt=0
until ollama list >/dev/null 2>&1; do
    if ! kill -0 "$server_pid" 2>/dev/null; then
        echo 'Ollama server exited before becoming ready' >&2
        exit 1
    fi
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 120 ]; then
        echo 'Ollama server did not become ready within 120 seconds' >&2
        exit 1
    fi
    sleep 1
done

if ollama show "$OLLAMA_MODEL" >/dev/null 2>&1; then
    echo "Ollama model already available: $OLLAMA_MODEL"
else
    echo "Preparing Ollama model: $OLLAMA_MODEL"
    ollama pull "$OLLAMA_MODEL"
fi
echo "Ollama model ready: $OLLAMA_MODEL"
wait "$server_pid"
