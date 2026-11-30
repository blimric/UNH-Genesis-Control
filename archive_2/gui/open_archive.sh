#!/usr/bin/env bash
# Open the archive in its own Phoebus process with its own CA settings.
set -euo pipefail
shopt -s nullglob
GUI_DIR="$(cd "$(dirname "$0")" && pwd)"
DRY_RUN=false
if [[ "${1:-}" == "--dry-run" ]]; then DRY_RUN=true; shift; fi
if [[ $# != 0 ]]; then echo "Usage: bash $0 [--dry-run]" >&2; exit 2; fi

JARS=()
if [[ -n "${PHOEBUS_HOME:-}" ]]; then
    JARS=("$PHOEBUS_HOME"/product-*.jar)
else
    JARS=("$HOME"/phoebus/product-*/product-*.jar /Applications/CSS_Phoebus.app/phoebus-*/product-*.jar)
fi
if [[ ${#JARS[@]} == 0 ]]; then
    echo 'Set PHOEBUS_HOME to the Phoebus folder containing product-*.jar.' >&2
    exit 1
fi
JAVA_BIN="${JAVA_HOME:+$JAVA_HOME/bin/}java"
if ! command -v "$JAVA_BIN" >/dev/null; then echo 'Java is not available.' >&2; exit 1; fi
PROFILE="${TMPDIR:-/tmp}/genesis-archive-phoebus-preview"
if [[ "$DRY_RUN" == false ]]; then
    PROFILE="$(mktemp -d "${TMPDIR:-/tmp}/genesis-archive-phoebus.XXXXXX")"
fi
COMMAND=("$JAVA_BIN" "-Dphoebus.user=$PROFILE" -DCA_DISABLE_REPEATER=true -Djca.use_env=false
    -jar "${JARS[0]}" -nosplash -settings "$GUI_DIR/phoebus.properties"
    -resource "$GUI_DIR/overview.bob")
if [[ "$DRY_RUN" == true ]]; then printf '%q ' "${COMMAND[@]}"; printf '\n'; exit 0; fi
exec "${COMMAND[@]}"
