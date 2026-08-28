#!/usr/bin/env bash
set -euo pipefail

iot_root=/home/qlf/IOT
magic="$iot_root/scripts/env/bin/magic"
pdk_root=/home/qlf/.ciel/ciel/sky130/versions/7b70722e33c03fcb5dabcf4d479fb0822d9251c9

standard_version="$(
  PDK_ROOT="$pdk_root" \
  MAGICAL_MAGIC_PROFILE=pcs_pex_8_3_637 \
  "$magic" --version
)"
test "$standard_version" = "8.3.637"

legacy_version="$(
  PDK_ROOT="$pdk_root" \
  MAGICAL_MAGIC_PROFILE=legacy_8_3_483 \
  "$magic" --version
)"
test "$legacy_version" = "8.3.483"

if PDK_ROOT="$pdk_root" MAGICAL_MAGIC_PROFILE=unsupported "$magic" --version >/tmp/magic-profile-unsupported.out 2>&1; then
  echo "unsupported profile unexpectedly succeeded" >&2
  exit 1
fi
grep -F "unsupported MAGICAL_MAGIC_PROFILE" /tmp/magic-profile-unsupported.out >/dev/null

echo "magic profile dispatch: PASS"
