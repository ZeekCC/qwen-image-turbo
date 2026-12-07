#!/usr/bin/env bash
ROOT=$(cd "$(dirname "$0")/.." && pwd)"
exec bash "$ROOT/scripts/run_infra.sh" --task guardrail_damage --count 700 "$@"
