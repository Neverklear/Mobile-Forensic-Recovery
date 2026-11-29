#!/usr/bin/env bash
set -euo pipefail
# Only operate on a disposable emulator. No permissions are granted.
serial="${1:?Provide emulator serial}"
expected="${2:?Provide expected API}"
apk="${3:-app/build/outputs/apk/debug/app-debug.apk}"
[[ "$serial" =~ ^emulator-[0-9]+$ ]] || { echo 'Refusing non-emulator serial'; exit 1; }
adb_cmd=(adb -s "$serial")
timeout 480 "${adb_cmd[@]}" wait-for-device
for i in $(seq 1 240); do
  boot=$("${adb_cmd[@]}" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)
  [[ "$boot" == 1 ]] && break
  sleep 2
done
[[ "${boot:-}" == 1 ]] || { echo 'Emulator did not boot'; exit 1; }
api=$("${adb_cmd[@]}" shell getprop ro.build.version.sdk | tr -d '\r')
[[ "$api" == "$expected" ]] || { echo "Expected API $expected; got $api"; exit 1; }
"${adb_cmd[@]}" shell input keyevent 82
"${adb_cmd[@]}" install "$apk"
"${adb_cmd[@]}" shell am start -W -n com.neverklear.mobileforensics/.MainActivity
for i in $(seq 1 10); do
  "${adb_cmd[@]}" shell rm -f /data/local/tmp/neverklear-smoke.xml
  "${adb_cmd[@]}" shell uiautomator dump /data/local/tmp/neverklear-smoke.xml >/dev/null 2>&1 || true
  if "${adb_cmd[@]}" shell cat /data/local/tmp/neverklear-smoke.xml | grep -q 'Mobile Forensic Recovery'; then
    echo "API $api: launch UI present"
    exit 0
  fi
  sleep 2
done
echo "API $api: launch UI not found"
exit 1
