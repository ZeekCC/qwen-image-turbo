#!/usr/bin/env bash
# Native 1920x1088 cropped to 1920x1080; 200 images/class (600 total).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra_native1920.sh" --count 200 "$@"
