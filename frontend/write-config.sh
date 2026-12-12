#!/bin/sh
# Runs when the web container starts, before nginx.
# If API_BASE is set, write config.js with it; if not, keep the config.js from the image.
set -eu

if [ -n "${API_BASE:-}" ]; then
  echo "const API_BASE = \"$API_BASE\";" > /usr/share/nginx/html/config.js
  echo "write-config: API_BASE is $API_BASE"
fi
