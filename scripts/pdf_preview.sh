#!/usr/bin/env bash
# Generate a PNG preview of the first page of the source-code PDF.
#
# Dependencies:
#   - poppler-utils (provides pdftoppm)
#     Debian/Ubuntu: sudo apt-get install poppler-utils
#     macOS:         brew install poppler
#
# Usage (run from repo root):
#   bash scripts/pdf_preview.sh [input.pdf] [output.png]
#
# Defaults:
#   input:  softdoc/source-code.pdf
#   output: docs/images/pdf-preview.png

set -euo pipefail

INPUT="${1:-softdoc/source-code.pdf}"
OUTPUT="${2:-docs/images/pdf-preview.png}"

if ! command -v pdftoppm &>/dev/null; then
  echo "error: pdftoppm not found. Install poppler-utils first." >&2
  exit 1
fi

if [ ! -f "$INPUT" ]; then
  echo "error: $INPUT not found. Run 'srcdocgen generate' first." >&2
  exit 1
fi

mkdir -p "$(dirname "$OUTPUT")"

TMPBASE=$(mktemp -u /tmp/pdf-preview-XXXXXX)
pdftoppm -png -r 200 -f 1 -l 1 "$INPUT" "$TMPBASE"
mv "${TMPBASE}-01.png" "$OUTPUT"

echo "saved $OUTPUT"
