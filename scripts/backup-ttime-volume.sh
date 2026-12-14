#!/bin/sh
# Usage: ./scripts/backup-ttime-volume.sh /absolute/path/to/backup-directory
#
# Make the SQLite/WAL files consistent by stopping only the app briefly, then
# archive the persistent Docker volume. Point the destination at an external
# disk or a directory synced off this Mac.
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 /absolute/path/to/backup-directory" >&2
    exit 64
fi

backup_dir=$1
case "$backup_dir" in
    /*) ;;
    *)
        echo "Backup directory must be an absolute path." >&2
        exit 64
        ;;
esac

if [ ! -f deploy/.env ]; then
    echo "deploy/.env is missing; run this script from the repository root." >&2
    exit 1
fi

mkdir -p "$backup_dir"
archive_name="ttime-data-$(date +%Y%m%d-%H%M%S).tar.gz"
compose_cmd="docker compose --env-file deploy/.env -f docker-compose.prod.yml"
app_stopped=false

start_app() {
    if [ "$app_stopped" = true ]; then
        $compose_cmd start app >/dev/null
    fi
}
trap start_app EXIT INT TERM

$compose_cmd stop app
app_stopped=true

docker run --rm \
    -v ttime-data:/source:ro \
    -v "$backup_dir":/backup \
    alpine:3.21 \
    tar -C /source -czf "/backup/$archive_name" .

echo "Backup created: $backup_dir/$archive_name"
