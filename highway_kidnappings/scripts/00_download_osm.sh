#!/usr/bin/env bash
# Task 2: OSM roads and places for Nigeria.
# Geofabrik (download.geofabrik.de) is blocked from this environment, so this
# uses the Humanitarian OpenStreetMap Team's theme exports on HDX (same OSM
# data, split into roads and populated places, refreshed weekly).
#   https://data.humdata.org/dataset/hotosm_nga_roads
#   https://data.humdata.org/dataset/hotosm_nga_populated_places
# Files used in this run were refreshed on HDX on 2026-12-02 and downloaded 2026-12-05.
# They are ~520 MB and are not committed (see .gitignore).
set -euo pipefail
cd "$(dirname "$0")/../data/raw/osm"
CA=/root/.ccr/ca-bundle.crt; [ -f "$CA" ] && CURL="curl -sSf --cacert $CA" || CURL="curl -sSf"
for f in roads populated_places; do
  $CURL -o "$f.parquet" "https://production-raw-data-api.s3.amazonaws.com/ISO3/NGA/_layers/osm/$f.parquet"
done
sha256sum roads.parquet populated_places.parquet > SHA256SUMS
ls -la
