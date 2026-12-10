#!/usr/bin/env bash
# Verified offline backup of the local GraphRAG Neo4j database.
#
# This script is NON-DESTRUCTIVE: it never deletes the local database, volume, container or image.
# It briefly stops the GraphRAG Neo4j container to create a consistent offline dump, then restarts it.
#
# Usage:
#   bash backend/scripts/backup_neo4j.sh [OUTPUT_PARENT_DIR]
# Default output parent: $HOME/graphrag-backups
#
# Requirements: Docker, the existing GraphRAG Neo4j container + named data volume.
set -euo pipefail

CONTAINER="${GRAPHRAG_NEO4J_CONTAINER:-graphrag-neo4j}"
VOLUME="${GRAPHRAG_NEO4J_VOLUME:-graphrag_neo4j-data}"
IMAGE="${GRAPHRAG_NEO4J_IMAGE:-neo4j:5.26-community}"
DATABASE="${GRAPHRAG_NEO4J_DATABASE:-neo4j}"
OUTPUT_PARENT="${1:-${HOME}/graphrag-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUTPUT_DIR="${OUTPUT_PARENT%/}/neo4j-${STAMP}"

command -v docker >/dev/null 2>&1 || { echo "ERROR: docker is required." >&2; exit 1; }
docker inspect "$CONTAINER" >/dev/null 2>&1 || { echo "ERROR: container '$CONTAINER' not found." >&2; exit 1; }
docker volume inspect "$VOLUME" >/dev/null 2>&1 || { echo "ERROR: volume '$VOLUME' not found." >&2; exit 1; }
mkdir -p "$OUTPUT_DIR"

WAS_RUNNING="$(docker inspect -f '{{.State.Running}}' "$CONTAINER")"
restart_container() {
  if [ "$WAS_RUNNING" = "true" ]; then
    echo "Restarting existing container $CONTAINER..."
    docker start "$CONTAINER" >/dev/null
  fi
}
trap restart_container EXIT

if [ "$WAS_RUNNING" = "true" ]; then
  echo "Stopping GraphRAG Neo4j container $CONTAINER for a consistent offline dump..."
  docker stop "$CONTAINER" >/dev/null
fi

echo "Creating Neo4j database dump '$DATABASE' -> $OUTPUT_DIR"
# Neo4j offline dump requires a writable database_lock; it does not modify graph content.
# The image entrypoint is bypassed so it cannot rewrite volume ownership.
docker run --rm --entrypoint neo4j-admin \
  -v "${VOLUME}:/data" \
  -v "${OUTPUT_DIR}:/backup" \
  "$IMAGE" \
  database dump "$DATABASE" --to-path=/backup --verbose

DUMP="${OUTPUT_DIR}/${DATABASE}.dump"
[ -s "$DUMP" ] || { echo "ERROR: dump file missing or empty: $DUMP" >&2; exit 1; }

echo "Verifying dump archive metadata..."
docker run --rm --entrypoint neo4j-admin -v "${OUTPUT_DIR}:/backup:ro" "$IMAGE" \
  database load "$DATABASE" --info --from-path=/backup

echo "Recording checksum + metadata..."
{
  echo "created_utc=${STAMP}"
  echo "database=${DATABASE}"
  echo "source_container=${CONTAINER}"
  echo "source_volume=${VOLUME}"
  echo "source_image=${IMAGE}"
  echo "dump_file=${DUMP}"
  echo "dump_bytes=$(stat -c %s "$DUMP")"
  echo "sha256=$(sha256sum "$DUMP" | awk '{print $1}')"
} | tee "${OUTPUT_DIR}/manifest.txt"

echo
echo "BACKUP COMPLETE (local graph untouched): $OUTPUT_DIR"
echo "Keep this directory until the remote migration is independently verified + cleanup is approved."
