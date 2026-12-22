#!/usr/bin/env bash
# Makes the previews for some themes with a real HolyArrs.
#   capture.sh HOLYARRS THEMES OUT id [id ...]
# HOLYARRS  a HolyArrs checkout with app/frontend built (npm ci, npm run build)
#           and Playwright's Chromium installed
# THEMES    this repo (the packs are built from its themes/ into a temp folder)
# OUT       gets cards/ and previews/ (see encode.py)
set -euo pipefail
app=$(cd "${1:?HolyArrs checkout}" && pwd); themes=$(cd "${2:?themes checkout}" && pwd)
mkdir -p "${3:?output folder}"; out=$(cd "$3" && pwd); shift 3
[ $# -gt 0 ] || { echo "no theme ids"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)

# The packs, built the same way as the list (the checkout itself is left alone).
mkdir -p "$work/repo"
cp -r "$themes/themes" "$themes/.github" "$work/repo/"
python3 "$work/repo/.github/scripts/build.py" >/dev/null
mkdir -p "$app/app/tests/theme-preview"
cp "$here/capture.spec.ts" "$app/app/tests/theme-preview/"
cp "$here/preview.config.ts" "$app/app/tests/setups/theme-preview.config.ts"
(cd "$app/app/frontend" && THEME_IDS="$*" PACKS_DIR="$work/repo/list/themes" PICTURES_DIR="$here/pictures" OUT_DIR="$work/raw" \
  npx playwright test -c ../tests/setups/theme-preview.config.ts)
python3 "$here/encode.py" "$work/raw" "$out" "$@"
rm -rf "$work"
