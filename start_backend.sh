#!/bin/bash
echo "Starting Illegal Mining Detection Backend Server..."
cd "$(dirname "$0")"
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000

