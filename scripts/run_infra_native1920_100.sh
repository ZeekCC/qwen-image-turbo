#!/usr/bin/env bash
# Native 1920x1088 cropped to 1920x1080; 100 images/class (300 total).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra_native1920.sh" --count 100 "$@"
