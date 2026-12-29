#!/bin/bash
# run_cleanup.sh - wrapper for cron/launchd: runs cleanup_old_reports.py --confirm and logs it.
# Dry-run first:  .venv/bin/python3 scripts/cleanup_old_reports.py
# Log: logs/cleanup_YYYY-MM.log
WORKSPACE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$WORKSPACE" || exit 1
mkdir -p logs
LOG="logs/cleanup_$(date +%Y-%m).log"
"$WORKSPACE/.venv/bin/python3" scripts/cleanup_old_reports.py --confirm >> "$LOG" 2>&1
echo "exit=$? $(date '+%Y-%m-%d %H:%M:%S')" >> "$LOG"
