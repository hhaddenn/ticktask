#!/bin/sh
# Daily PostgreSQL backup of the Ticktask stack. Runs on the Pi as root,
# from a systemd timer (ops/ticktask-backup.timer).
#
# The Pi runs an installed copy, /usr/local/sbin/ticktask-backup, not this
# file: after changing it, reinstall it (docs/deploy.md, "Backups").
#
# -e: stop at the first failing command, so a failed dump never reaches the
#     mv below. -u: stop on an unset variable (a typo would otherwise expand
#     to "" and, e.g., point find at the wrong folder).
set -eu

# Overridable from the environment; the defaults are what production uses.
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ticktask}"
KEEP_DAYS="${KEEP_DAYS:-14}"
# UTC, so names sort in time order and never repeat on a DST change.
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
TARGET="$BACKUP_DIR/ticktask_${STAMP}.dump"

# A dump holds the whole database (password hashes, sessions): files are
# created readable by root only, and the folder is closed to everyone else.
umask 077
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

# The dump runs inside the db container. Single quotes so that
# $POSTGRES_USER/$POSTGRES_DB expand there (from env_file), not on the Pi:
# this script holds no secrets. -T: no pseudo-terminal (systemd has none,
# and one would corrupt the binary output). Custom format: compressed, and
# restored with pg_restore.
docker compose -p ticktask exec -T db \
    sh -c 'pg_dump --format=custom --no-owner --no-acl --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
    > "$TARGET.partial"
# Only a complete dump gets the final name: a half-written file never looks
# like a good backup.
mv "$TARGET.partial" "$TARGET"

# Fingerprint, to check later that the file didn't change on the SD card:
# sha256sum -c <file>.sha256
sha256sum "$TARGET" > "$TARGET.sha256"

# Retention: delete dumps (and their .sha256) older than KEEP_DAYS.
find "$BACKUP_DIR" -type f -mtime +"${KEEP_DAYS}" -delete
