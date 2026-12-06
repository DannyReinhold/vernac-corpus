#!/usr/bin/env bash
# Verifies the golden solution of a task against the Vernac 1.0.0 daemon.
# Usage: harness/verify_solution.sh T01-library-loan
set -euo pipefail
TASK_ID="${1:?usage: verify_solution.sh <taskId>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SOL="$ROOT/solutions/$TASK_ID"
[ -d "$SOL/main" ] || { echo "no golden solution at $SOL"; exit 1; }
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
# 1. create a wizard project (interactive here; automate with the wizard's
#    non-interactive mode in CI)
echo "Create/point to a Vernac 1.0.0 wizard project, then press Enter."
read -r PROJECT_DIR
# 2. copy solution, preserving namespace paths
cp -R "$SOL/main/." "$PROJECT_DIR/src/main/vernac/"
cp -R "$SOL/test/."  "$PROJECT_DIR/src/test/vernac/"
# 3. the oracle: compiler + scenarios
( cd "$PROJECT_DIR" && ./mvnw clean test )
echo "daemon green: $TASK_ID"
