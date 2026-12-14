#!/bin/sh
# Hourly hot backup of the ttime-data Docker volume.
#
# The app keeps running: the backup container mounts the volume read-only and
# uses the SQLite backup API for consistent database snapshots.
#
# Configure via environment (or edit the defaults below):
#   TTIME_BACKUP_DIR   destination on this Mac (default below)
#   TTIME_IMAGE        app image to run the backup with
#   TTIME_DATA_VOLUME  Docker volume name
#   BACKUP_KEEP        snapshots to retain (default 168 = 1 week hourly)
#
# Schedule with launchd — see com.ttime.backup.plist in this directory.
set -eu

BACKUP_ROOT="${TTIME_BACKUP_DIR:-$HOME/backup/ttime}"
IMAGE="${TTIME_IMAGE:-ghcr.io/how2loveme/ttime/ttime:main}"
VOLUME="${TTIME_DATA_VOLUME:-ttime-data}"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

mkdir -p "$BACKUP_ROOT"

# Only one backup at a time: launchd and deploy can both trigger this script.
# The lock is a directory containing the holder's PID so a stale lock left by
# a killed process can be detected and reclaimed.
LOCK_DIR="$BACKUP_ROOT/.backup.lock"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    lock_pid=$(cat "$LOCK_DIR/pid" 2>/dev/null || true)
    if [ -n "$lock_pid" ] && kill -0 "$lock_pid" 2>/dev/null; then
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] backup already running (pid $lock_pid); skipping" >> "$BACKUP_ROOT/backup.log"
        exit 0
    fi
    rm -rf "$LOCK_DIR"
    mkdir "$LOCK_DIR"
fi
echo $$ > "$LOCK_DIR/pid"
trap 'rm -rf "$LOCK_DIR"' EXIT

echo "[$(date '+%Y-%m-%d %H:%M:%S')] backup start -> $BACKUP_ROOT" >> "$BACKUP_ROOT/backup.log"

# The image may have been pulled only inside the runner; make sure it exists.
docker pull "$IMAGE" >/dev/null 2>&1 || true

docker run --rm \
    --user 0:0 \
    --entrypoint python \
    -v "$VOLUME":/data:ro \
    -v "$SCRIPT_DIR/backup_data.py":/backup_data.py:ro \
    -v "$BACKUP_ROOT":/backup \
    -e BACKUP_KEEP="${BACKUP_KEEP:-3}" \
    "$IMAGE" /backup_data.py >> "$BACKUP_ROOT/backup.log" 2>&1

echo "[$(date '+%Y-%m-%d %H:%M:%S')] backup done" >> "$BACKUP_ROOT/backup.log"
