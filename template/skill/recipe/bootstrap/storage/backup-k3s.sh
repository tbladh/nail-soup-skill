#!/bin/bash
set -euo pipefail
umask 077

backup_mount=/srv/nail-soup-backup
uuid=$(cat /etc/nail-soup-backup/uuid)
if [[ "$(findmnt -rn -o UUID --mountpoint "$backup_mount")" != "$uuid" ]]; then
    printf 'The configured backup drive is not mounted.\n' >&2
    exit 1
fi

export RESTIC_REPOSITORY="$backup_mount/restic"
export RESTIC_PASSWORD_FILE=/etc/nail-soup-backup/restic-password

server=/var/lib/rancher/k3s/server
stage=/run/nail-soup-backup/staging
mkdir "$stage"
trap 'rm -rf -- "$stage"' EXIT
cd "$stage"
mkdir -p k3s/server/db
install -m 0600 "$server/token" k3s/server/token
cp -a /etc/rancher/k3s k3s/config
sqlite3 -bail "$server/db/state.db" '.timeout 5000' ".backup $stage/k3s/server/db/state.db"
if [[ "$(sqlite3 -readonly -bail k3s/server/db/state.db 'PRAGMA quick_check;')" != ok ]]; then
    printf 'SQLite backup failed its integrity check.\n' >&2
    exit 1
fi
cmp -s "$server/token" k3s/server/token

restic backup --tag k3s k3s
restic forget --tag k3s --group-by host,tags --keep-last 7 --prune

# Application-owned local-path volumes are registered by application repositories.
# Each application owns its snapshot consistency and recovery procedure.
for record in /etc/nail-soup-backup/workloads.d/*.path; do
    [[ -f "$record" ]] || continue
    workload_name=$(basename "$record" .path)
    workload_path=$(cat "$record")
    if [[ ! "$workload_name" =~ ^[a-z0-9-]+$ || "$workload_path" != /var/lib/rancher/k3s/storage/pvc-* || ! -d "$workload_path" ]]; then
        printf 'Invalid or missing registered workload volume.\n' >&2
        exit 1
    fi
    restic backup --tag workload --tag "$workload_name" -- "$workload_path"
    restic forget --tag "workload,$workload_name" --group-by host,tags --keep-last 7 --prune
done
