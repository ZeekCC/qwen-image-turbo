#!/usr/bin/env bash
# Native 1920x1088 sampling, crop to 1920x1080; 700 images/class (2,100 total).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra_native1920.sh" --count 700 "$@"
