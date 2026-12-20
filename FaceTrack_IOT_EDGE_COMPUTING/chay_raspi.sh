#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/detect_and_crop"
if [ -d venv ]; then
    source venv/bin/activate
elif [ -d ../venv ]; then
    source ../venv/bin/activate
fi
: "${SERVER_URL:?Set SERVER_URL to your laptop attendance API URL}"
exec python3 main.py "$@"
