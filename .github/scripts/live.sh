#!/usr/bin/env bash
# R2 steps for the themes bucket (served at api.holyarrs.com/addons/themes; bucket holyarrs-themes).
#   live.sh upload DIR   new pack files first (never overwritten; ones already live must match), then themes.json last.
#                        (stats.json is only seeded when absent; live counts are served by holyarrs-counter)
#   live.sh check DIR    read the live themes.json back and compare with DIR
# Needs AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID for upload.
set -euo pipefail
LIVE=https://api.holyarrs.com/addons/themes
BUCKET=holyarrs-themes
cmd=${1:?command}; dir=${2:?folder}
case "$cmd" in
upload)
  export AWS_DEFAULT_REGION=auto
  EP="https://${R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
  cd "$dir"
  err=$(mktemp)
  # 1. Packs: a published file never changes (the write refuses an existing key).
  while read -r key; do
    if aws s3api put-object --endpoint-url "$EP" --bucket "$BUCKET" --key "$key" \
        --body "$key" --if-none-match '*' \
        --cache-control "public, max-age=31536000, immutable" >/dev/null 2>"$err"; then
      echo "uploaded $key"
    elif grep -q 'PreconditionFailed\|(412)' "$err"; then
      # Already published: fine when it is the same file, refused when it differs.
      if curl -fsS "$LIVE/$key" -o "$err.live" && cmp -s "$err.live" "$key"; then
        echo "$key is already live, unchanged"
      else
        echo "$key is already on R2 with other bytes; a published file never changes (raise the version)"; exit 1
      fi
    else
      echo "uploading $key failed:"; cat "$err"; exit 1
    fi
  done < <(find themes -type f -name '*.theme' | sort)
  # 2. stats.json is only seeded; counts after that come from the stats job.
  if aws s3api put-object --endpoint-url "$EP" --bucket "$BUCKET" --key stats.json --body stats.json \
      --if-none-match '*' --cache-control "no-cache" --content-type application/json >/dev/null 2>"$err"; then
    echo "seeded stats.json"
  elif grep -q 'PreconditionFailed\|(412)' "$err"; then
    echo "stats.json already live, left as it is"
  else
    cat "$err"; exit 1
  fi
  # 3. The list last, so it never names a pack that is not there yet.
  aws s3 cp --endpoint-url "$EP" --no-progress --cache-control "no-cache" --content-type application/json themes.json "s3://$BUCKET/themes.json" ;;
check)
  L=$(mktemp -d)
  for _ in $(seq 1 15); do
    if curl -fsS -H 'Cache-Control: no-cache' "$LIVE/themes.json?r=$RANDOM" -o "$L/themes.json" && cmp -s "$L/themes.json" "$dir/themes.json"; then
      echo "live list matches"; exit 0
    fi
    sleep 20
  done
  echo "the live list still differs after 5 minutes"; exit 1 ;;
*) echo "unknown command $cmd"; exit 1 ;;
esac
