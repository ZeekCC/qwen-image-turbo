#!/usr/bin/env bash
ROOT=$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --task banner_text --count 700 "$@"
