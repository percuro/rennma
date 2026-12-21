#!/usr/bin/env bash
# Build the watch app and the watch face with Garmin's Connect IQ SDK.
#
#   ./build.sh            for the simulator; talks to backend/scripts/watch_dev_server.py
#   ./build.sh watch      for the real watch; address and key from ~/.config/rennma/watch.env:
#                             RENNMA_URL=https://…
#                             RENNMA_WATCH_KEY=…
#
# The results hold the key, so they go to ~/.cache/rennma/watch, never into this folder.
set -euo pipefail
cd "$(dirname "$0")"
umask 077

mode=${1:-sim}
config=$HOME/.config/rennma
out=$HOME/.cache/rennma/watch/$mode
sdk_cfg=$HOME/.Garmin/ConnectIQ/current-sdk.cfg

[[ $mode == sim || $mode == watch ]] || { echo "sim oder watch"; exit 2; }
[[ -r $sdk_cfg ]] || { echo "Connect IQ SDK fehlt: zuerst den SDK Manager einrichten (watch/README.md)."; exit 1; }
[[ -d $HOME/.Garmin/ConnectIQ/Devices/fenix6pro ]] || { echo "Gerätedatei „fēnix 6 Pro / 6 Sapphire“ fehlt: im SDK Manager unter Devices laden."; exit 1; }
command -v java >/dev/null || { echo "Java fehlt (jre-openjdk)."; exit 1; }
sdk=$(<"$sdk_cfg")

key=$config/connectiq_key.der
if [[ ! -e $key ]]; then
    # Signs the programs. Losing it means updates count as new programs.
    mkdir -p "$config"
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 2>/dev/null | openssl pkcs8 -topk8 -nocrypt -outform DER -out "$key"
    echo "Schlüssel zum Signieren angelegt: $key"
fi

rm -rf "$out/src"
mkdir -p "$out/src"
cp -r shared app face "$out/src/"
if [[ $mode == watch ]]; then
    python3 - "$config/watch.env" "$out/src" <<'PY'
import pathlib, sys
from xml.sax.saxutils import escape
lines = pathlib.Path(sys.argv[1]).read_text().splitlines()
env = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
url, key = env["RENNMA_URL"].strip().rstrip("/"), env["RENNMA_WATCH_KEY"].strip()
if not url.startswith("https://"):
    sys.exit("RENNMA_URL muss mit https:// beginnen, sonst lehnt die Uhr ab.")
for part in ("app", "face"):
    path = pathlib.Path(sys.argv[2], part, "resources", "settings.xml")
    text = path.read_text()
    for old, new in ((">http://127.0.0.1:8765<", f">{escape(url)}<"), (">test<", f">{escape(key)}<")):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path.write_text(text)
PY
fi

for part in app face; do
    name=$([[ $part == app ]] && echo rennma || echo rennma-zeit)
    "$sdk/bin/monkeyc" -f "$out/src/$part/monkey.jungle" -d fenix6pro -y "$key" -o "$out/$name.prg" -w $([[ $mode == watch ]] && echo -r)
    echo "$out/$name.prg"
done
