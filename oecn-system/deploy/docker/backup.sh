#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

# Serialize scheduled/manual backups, including stop and restart.
if [[ ${1:-} != --locked ]]; then
    exec flock -n /srv/oecn/backup.lock bash deploy/docker/backup.sh --locked
fi

running=$(docker compose ps --status running --quiet app)
restart_app() {
    if [[ -n "$running" ]]; then
        docker compose start app
    fi
}
trap restart_app EXIT

if [[ -n "$running" ]]; then
    docker compose stop app
fi
name="oecn-$(date -u +%Y%m%dT%H%M%SZ)-$RANDOM.zip"
docker compose run --rm --no-deps --volume /srv/oecn/backups:/backups \
    --entrypoint python app tools/backup.py \
    --data-dir /var/lib/oecn --output "/backups/$name"
