#!/usr/bin/env bash
#
# Build, install and launch Civic Nexus on a USB-connected Android phone.
#
#   bash scripts/run-phone.sh                    # first authorized device
#   bash scripts/run-phone.sh ZF6524RFNT         # a specific serial
#   WAIT_SECONDS=900 bash scripts/run-phone.sh   # wait longer for the Allow tap
#
# Steps: start adb, wait for authorization, flutter pub get, build the debug
# APK, install it over the cable, launch MainActivity, print the first logcat
# lines. Everything is logged so the run can be inspected afterwards.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SERIAL="${1:-}"
WAIT_SECONDS="${WAIT_SECONDS:-420}"
APP_ID="in.civicnexus.civic_nexus"
ACTIVITY=".MainActivity"
APK="apps/mobile/build/app/outputs/flutter-apk/app-debug.apk"

say() { printf '\n==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

# --- tools ----------------------------------------------------------------
find_adb() {
  if command -v adb >/dev/null 2>&1; then command -v adb; return 0; fi
  local candidates=(
    "${LOCALAPPDATA:-}/Android/Sdk/platform-tools/adb.exe"
    "${ANDROID_HOME:-}/platform-tools/adb.exe"
    "${ANDROID_SDK_ROOT:-}/platform-tools/adb.exe"
    "$ROOT/tools/android-sdk/platform-tools/adb.exe"
  )
  local c
  for c in "${candidates[@]}"; do
    [ -n "$c" ] && [ -x "$c" ] && { printf '%s\n' "$c"; return 0; }
  done
  return 1
}

find_flutter() {
  if command -v flutter >/dev/null 2>&1; then command -v flutter; return 0; fi
  local c
  for c in "$ROOT/tools/flutter/bin/flutter" "$ROOT/.tools/flutter/bin/flutter"; do
    [ -x "$c" ] && { printf '%s\n' "$c"; return 0; }
  done
  return 1
}

ADB="$(find_adb)" || die "adb not found: install Android platform-tools or set ANDROID_HOME"
FLUTTER="$(find_flutter)" || die "Flutter SDK not found in tools/flutter, .tools/flutter or PATH"

say "adb: $ADB"
say "flutter: $FLUTTER"

# --- 1. wait for an authorized device -------------------------------------
"$ADB" start-server >/dev/null 2>&1 || true

# A killed/restarted server makes the phone show the RSA prompt again.
if ! "$ADB" devices | awk 'NR>1 && $2=="device"' | grep -q .; then
  say "restarting adb so the phone shows the 'Allow USB debugging' prompt"
  "$ADB" kill-server >/dev/null 2>&1 || true
  "$ADB" start-server >/dev/null 2>&1 || true
fi

say "waiting for an authorized device (up to ${WAIT_SECONDS}s)"
elapsed=0
while :; do
  line="$("$ADB" devices -l | awk 'NR>1 && NF' | head -n 1 || true)"
  state="$(printf '%s' "$line" | awk '{print $2}')"
  current="$(printf '%s' "$line" | awk '{print $1}')"
  case "$state" in
    device)
      if [ -z "$SERIAL" ] || [ "$SERIAL" = "$current" ]; then
        SERIAL="$current"
        printf '    device ready: %s\n' "$line"
        break
      fi
      ;;
    unauthorized)
      printf '    %s is unauthorized - tap "Allow" (and "Always allow from this computer") on the phone\r' "$current"
      ;;
    offline)
      printf '    %s is offline - unplug and replug the cable\r' "$current"
      ;;
    "")
      printf '    no device over USB - connect the cable and enable USB debugging\r'
      ;;
  esac
  if [ "$elapsed" -ge "$WAIT_SECONDS" ]; then
    printf '\n'
    die "no authorized device after ${WAIT_SECONDS}s.
  On the phone: Settings > About phone > tap Build number 7x, then
  Settings > System > Developer options > USB debugging ON, replug the cable,
  and tap Allow on the RSA prompt."
  fi
  sleep 3
  elapsed=$((elapsed + 3))
done
printf '\n'

ADB_DEV=("$ADB" -s "$SERIAL")
say "device: $("${ADB_DEV[@]}" shell getprop ro.product.model 2>/dev/null | tr -d '\r') " \
  "Android $("${ADB_DEV[@]}" shell getprop ro.build.version.release 2>/dev/null | tr -d '\r') " \
  "ABI $("${ADB_DEV[@]}" shell getprop ro.product.cpu.abi 2>/dev/null | tr -d '\r')"

# --- 2. dependencies -------------------------------------------------------
say "flutter pub get"
( cd apps/mobile && "$FLUTTER" pub get )

# --- 3. build --------------------------------------------------------------
say "flutter build apk --debug"
( cd apps/mobile && "$FLUTTER" build apk --debug )
[ -f "$APK" ] || die "build finished without $APK"

# --- 4. install ------------------------------------------------------------
# A debug APK from an emulator run can be x86_64-only; rebuild above replaces it,
# and this install fails loudly (INSTALL_FAILED_NO_MATCHING_ABIS) if it did not.
say "installing on $SERIAL"
if ! "${ADB_DEV[@]}" install -r "$APK"; then
  die "install failed - scroll up for the adb reason"
fi

# --- 5. launch -------------------------------------------------------------
say "launching $APP_ID"
"${ADB_DEV[@]}" shell am force-stop "$APP_ID" >/dev/null 2>&1 || true
"${ADB_DEV[@]}" shell am start -W -n "$APP_ID/$ACTIVITY" || die "could not start $APP_ID/$ACTIVITY"

say "started - first logcat lines from the app"
"${ADB_DEV[@]}" logcat -d -v brief -t 40 2>/dev/null | grep -iE "flutter|civic|AndroidRuntime" | tail -n 20 || true

say "done: Civic Nexus is on the phone (serial $SERIAL)"
printf 'Watch live logs with:\n  %s -s %s logcat -s flutter:V\n' "$ADB" "$SERIAL"
