#!/bin/sh
cd "$(dirname "$0")"
(sleep 1; open http://localhost:8765 2>/dev/null || xdg-open http://localhost:8765 2>/dev/null) &
python3 server.py
