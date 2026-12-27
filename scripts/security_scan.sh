#!/usr/bin/env bash
# Run, on the package scripts/package.sh builds, the two checks that block an
# upload to plugins.qgis.org: Bandit and detect-secrets
# (https://plugins.qgis.org/docs/security-scanning). Any finding fails.
#
#   python3 -m pip install "bandit~=1.9" "detect-secrets~=1.5"
#   scripts/security_scan.sh
#
# This is stricter than the server, which runs only the Bandit tests its
# administrators have enabled; a clean run here means a clean scan there.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

zip_path="$(bash "$here/scripts/package.sh" "$work/dist")"
unzip -q "$zip_path" -d "$work/package"

bandit --quiet --recursive "$work/package"

cd "$work/package"
# The server scans every file except metadata.txt.
detect-secrets scan --all-files --exclude-files 'metadata\.txt' . > "$work/secrets.json"
python3 - "$work/secrets.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    results = json.load(handle)["results"]
for path, found in results.items():
    for item in found:
        print(f"{path}:{item['line_number']}: {item['type']}", file=sys.stderr)
sys.exit(1 if results else 0)
PY

echo "security scan clean: $(basename "$zip_path")"
