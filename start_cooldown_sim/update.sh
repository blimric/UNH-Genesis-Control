#!/usr/bin/env bash
# Bring this copy of Genesis up to the newest version of its branch: the same
# update as ../start_cooldown/update.sh (refuses while Genesis runs here, keeps
# the live system's two settings edits in a patch).  Elena Long (2026-11-18).
#
#   update.sh
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../start_cooldown/common.sh"
GENESIS_ROOT="$ROOT" GENESIS_VENV="$GENESIS_SIM_VENV" bash "$ROOT/start_cooldown/update.sh"
