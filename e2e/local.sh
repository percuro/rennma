#!/usr/bin/env bash
# Build the image and run every end-to-end test against it, on this machine.
#
#   e2e/local.sh                 both browsers; each in three parts, as many at the same time as the machine can take
#   e2e/local.sh chromium        one of them (chromium or webkit)
#   e2e/local.sh all tests/garmin.spec.ts   only these tests (further arguments go to Playwright)
#   E2E_JOBS=2 e2e/local.sh      so many parts at the same time, whatever the machine has
#   ENGINE=docker e2e/local.sh   with Docker instead of Podman
#   STUBS_PORT=5611 e2e/local.sh when port 5601 is taken
#   E2E_SERVER_LOG=server e2e/local.sh   keep what the instances logged: server-chromium-garmin.log …
#   E2E_SHOTS=/some/folder e2e/local.sh  chromium tests/design.spec.ts   pictures of every page
#   E2E_TIMEZONE=Asia/Tokyo e2e/local.sh all tests/balance.spec.ts       the evening before noon (a zone with the same date)
#
# A part with its browser, its tests and its instance needs about 1.2 GB and up to three
# processors; with more at the same time, tests run into their time limits.
# Every part has an instance of its own (ports 8000 to 8050); Dex (5556) and the stand-in for Garmin
# (e2e/stubs/garmin.py) run on the host network. Chromium runs from e2e/node_modules; WebKit runs
# inside the Playwright container, so it also works on systems where WebKit cannot start.
# Everything it starts is removed at the end.
set -euo pipefail

engine="${ENGINE:-podman}"
stubs_port="${STUBS_PORT:-5601}"
export E2E_TIMEZONE="${E2E_TIMEZONE:-Europe/Vienna}"
only="${1:-all}"
shift || true
case "$only" in
  all) browsers=(chromium webkit) ;;
  chromium | webkit) browsers=("$only") ;;
  *) echo "Unknown browser: $only (chromium, webkit or all)" >&2; exit 2 ;;
esac
# About the same time each; a test file that is not named here belongs to "rest".
# The ports are known to Dex (e2e/oidc/dex.yaml).
declare -A files=([garmin]="garmin" [design]="design oidc")
declare -A port=([chromium-garmin]=8000 [chromium-design]=8010 [chromium-rest]=8020 [webkit-garmin]=8030 [webkit-design]=8040 [webkit-rest]=8050)
groups=(garmin design rest)
# Single files are not worth three instances
[ $# -gt 0 ] && groups=(rest)
parts=()
# Both browsers in turn: several WebKits side by side wait for each other
for group in "${groups[@]}"; do for browser in "${browsers[@]}"; do parts+=("$browser-$group"); done; done
free_mb="$(awk '/^MemAvailable/ { print int($2 / 1024) }' /proc/meminfo 2> /dev/null || echo 4800)"
by_memory=$((free_mb / 1200))
by_cpu=$(($(nproc 2> /dev/null || echo 6) / 3))
at_once="${E2E_JOBS:-$((by_memory < by_cpu ? by_memory : by_cpu))}"
[ "$at_once" -ge 1 ] || at_once=1
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
name="app-e2e-$$"
dex="dex-e2e-$$"
stubs="stubs-e2e-$$"
# SELinux hosts need the label on bind mounts; Docker on other systems ignores it
label=":z"

cleanup() {
  # Interrupted: the browsers go first, then what they look at
  for job in $(jobs -rp); do pkill -TERM -P "$job" || true; done
  for part in "${parts[@]}"; do "$engine" rm -f "$name-$part" > /dev/null 2>&1 || true; done
  "$engine" rm -f "$dex" "$stubs" > /dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

"$engine" build -q -t rennma:e2e "$root" > /dev/null
"$engine" run -d --name "$dex" --network host \
  -v "$root/e2e/oidc/dex.yaml:/etc/dex/config.yaml:ro,z" \
  ghcr.io/dexidp/dex:v2.46.1 dex serve /etc/dex/config.yaml > /dev/null
# The same Python as in the image; it is there after the build anyway. "Today" is the instance's: the
# offset of the zone as POSIX writes it (+09:00 is -09:00), because this image knows no zones by name.
offset="$(TZ="$E2E_TIMEZONE" date +%:z | tr '+-' '-+')"
"$engine" run -d --name "$stubs" --network host -e "TZ=LOC$offset" -v "$root/e2e/stubs:/stubs:ro,z" \
  python:3.13.18-slim python /stubs/garmin.py "$stubs_port" > /dev/null

start_instance() {
  local part="$1" base="http://localhost:${port[$1]}"
  # Something else would answer for the instance, or keep it from starting
  if (exec 3<> "/dev/tcp/127.0.0.1/${port[$part]}") 2> /dev/null; then
    echo "Port ${port[$part]} is taken by another program" >&2
    return 1
  fi
  mkdir -m 777 "$work/mail-$part"
  "$engine" run -d --name "$name-$part" --network host -e PUBLIC_URL="$base" \
    -e SECRETS_KEY="$(head -c 32 /dev/urandom | base64 | tr '+/' '-_')" -e GARMIN_URL="http://127.0.0.1:$stubs_port" \
    -e OIDC_ISSUER=http://localhost:5556/dex -e OIDC_CLIENT_ID=app -e OIDC_CLIENT_SECRET=app-e2e-secret -e OIDC_LABEL=Dex \
    -e REGISTRATION=open -e TERMS_URL=https://example.org/terms -e IMPRINT_URL=https://example.org/imprint \
    -e VORZIMMA_URL=https://home.example.org -e DEFAULT_TIMEZONE="$E2E_TIMEZONE" -e PUSH_ALLOWED_HOSTS=push.invalid \
    -e "MAIL_FROM=App <noreply@example.org>" -e MAIL_DIR=/mail -v "$work/mail-$part:/mail$label" \
    rennma:e2e \
    sh -c "alembic upgrade head && exec uvicorn app.web:application --host 0.0.0.0 --port ${port[$part]} --proxy-headers --forwarded-allow-ips='*'" > /dev/null
}

setup_token() {
  local part="$1" token
  for _ in $(seq 1 60); do
    curl -fsS "http://localhost:${port[$part]}/api/health" > /dev/null 2>&1 && break
    sleep 1
  done
  token="$("$engine" logs "$name-$part" 2>&1 | grep -E '^    [A-Za-z0-9_-]{20,}$' | tail -1 | tr -d ' ')"
  test -n "$token" || { echo "The instance did not start:" >&2; "$engine" logs "$name-$part" >&2; return 1; }
  echo "$token"
}

cd "$root/e2e"
test -d node_modules || npm ci
version="$(node -p "require('@playwright/test/package.json').version")"

files_of() {
  local file spec
  for file in tests/*.spec.ts; do
    spec="$(basename "$file" .spec.ts)"
    if [ "$1" = rest ]; then
      [[ " ${files[*]} " == *" $spec "* ]] || echo "$file"
    else
      [[ " ${files[$1]} " == *" $spec "* ]] && echo "$file"
    fi
  done
  return 0
}

run_tests() {
  local part="$1"; shift
  local options=(--output="test-results/$part" "$@")
  [ $# -gt 0 ] || mapfile -t -O "${#options[@]}" options < <(files_of "${part##*-}")
  export E2E_SETUP_TOKEN E2E_BASE_URL="http://localhost:${port[$part]}" E2E_OIDC=1 E2E_GARMIN="http://127.0.0.1:$stubs_port"
  export E2E_MAIL_DIR="$work/mail-$part" E2E_STATE=".auth/$part.json"
  start_instance "$part" || return 1
  E2E_SETUP_TOKEN="$(setup_token "$part")" || return 1
  if [[ "$part" = chromium-* ]]; then
    node_modules/.bin/playwright test --project=chromium "${options[@]}"
  else
    "$engine" run --rm --network host --ipc=host -v "$root:/work$label" -v "$work:$work$label" -w /work/e2e \
      -e E2E_SETUP_TOKEN -e E2E_BASE_URL -e E2E_OIDC -e E2E_MAIL_DIR -e E2E_GARMIN -e E2E_STATE -e E2E_TIMEZONE \
      "mcr.microsoft.com/playwright:v$version-noble" node_modules/.bin/playwright test --project=iphone-webkit "${options[@]}"
  fi
}

run_part() {
  local part="$1" status=0
  run_tests "$@" > "$work/$part.txt" 2>&1 || status=$?
  if [ -n "${E2E_SERVER_LOG:-}" ]; then "$engine" logs "$name-$part" > "$E2E_SERVER_LOG-$part.log" 2>&1 || true; fi
  "$engine" rm -f "$name-$part" > /dev/null 2>&1 || true
  echo "$status" > "$work/$part.status"
}

echo "${#parts[@]} parts, $at_once at the same time"
for part in "${parts[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$at_once" ]; do wait -n; done
  run_part "$part" "$@" &
done
wait
failed=0
for part in "${parts[@]}"; do
  echo "== $part"; cat "$work/$part.txt"
  [ "$(cat "$work/$part.status" 2> /dev/null)" = 0 ] || failed=1
done
exit "$failed"
