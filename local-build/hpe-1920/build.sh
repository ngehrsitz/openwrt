#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
board=${1:?Usage: bash local-build/hpe-1920/build.sh jg922a|jg928a}
case "$board" in
    jg922a) subtarget=rtl838x; profile=hpe_1920-8g-poe-180w ;;
    jg928a) subtarget=rtl839x; profile=hpe_1920-48g-poe ;;
    *) echo "Unsupported board: $board" >&2; exit 2 ;;
esac
out="$PWD/artifacts/$board"
mkdir -p "$out/logs"
if [[ "$board" == jg928a ]]; then
    cp local-build/hpe-1920/{MODE-TEST.md,mode-hardware-test.sh} "$out/"
fi
# Preserve diagnostics, including for feed/config/download failures.
exec > >(tee "$out/logs/build.log") 2>&1
python3 local-build/hpe-1920/storage.py snapshot "$out" --phase before-feeds
python3 local-build/hpe-1920/storage.py monitor "$out" &
storage_pid=$!
finish() {
    result=$?
    trap - EXIT
    set +e
    kill -TERM "$storage_pid" 2>/dev/null
    wait "$storage_pid"
    python3 local-build/hpe-1920/storage.py snapshot "$out" --phase build-finished
    printf '%s\n' "$result" > "$out/build-exit-code.txt"
    [[ ! -f .config ]] || cp .config "$out/config.final"
    [[ ! -f .config ]] || ./scripts/diffconfig.sh > "$out/diffconfig"
    python3 local-build/hpe-1920/collect.py "$board" "$out"
    collect_result=$?
    python3 local-build/hpe-1920/storage.py snapshot "$out" --phase artifacts-and-cache-collected
    python3 local-build/hpe-1920/storage.py summary "$out"
    python3 local-build/hpe-1920/collect.py --checksums "$out"
    if (( result == 0 && collect_result != 0 )); then
        result=$collect_result
        printf '%s\n' "$result" > "$out/build-exit-code.txt"
    fi
    exit "$result"
}
trap finish EXIT
git rev-parse HEAD > "$out/source.sha"
git show -s --format=fuller HEAD > "$out/source.commit.txt"
git status --short --untracked-files=no > "$out/source-status.txt"
git diff --binary HEAD > "$out/source.diff"
cp local-build/hpe-1920/{feeds.lock,config.common} "$out/"
cp feeds.conf.default "$out/feeds.conf.default"
uname -a > "$out/runner.txt"
clang-18 --version >> "$out/runner.txt"
gcc --version >> "$out/runner.txt"
python3 local-build/hpe-1920/validate.py --source
printf '%s\n' \
    'Static DTS/profile/legacy PoE validation: passed (not dt-schema).' \
    'dt-schema: unavailable/not run; backport lacks realtek,pse-mcu-gen1.yaml and new compatibles need upstream binding registration.' \
    'Hardware power delivery: not tested by this build; JG922A 0 W/no-PD baseline needs an attached movable PoE device.' \
    'Production JG928A: not accessed or flashed.' > "$out/validation-status.txt"
python3 local-build/hpe-1920/validate.py --feeds-conf > feeds.conf
./scripts/feeds update -a
# Install only the requested feed packages and their dependencies. Installing
# every feed brings unrelated Qt/video Kconfig dependency loops into defconfig.
./scripts/feeds install luci-ssl luci-app-package-manager luci-app-uhttpd \
    luci-app-lldpd lm-sensors lldpd curl iperf3 nano \
    coreutils-sha1sum coreutils-base64
while read -r name url revision; do
    [[ -n "$name" && "$name" != \#* ]] || continue
    actual=$(git -C "feeds/$name" rev-parse HEAD)
    [[ "$actual" == "$revision" ]] || { echo "Feed pin mismatch: $name"; exit 1; }
    printf '%s %s %s\n' "$name" "$url" "$actual" >> "$out/feed-revisions.txt"
done < local-build/hpe-1920/feeds.lock
python3 local-build/hpe-1920/storage.py snapshot "$out" --phase feeds-installed
cat local-build/hpe-1920/config.common > .config
printf 'CONFIG_TARGET_realtek_%s=y\nCONFIG_TARGET_realtek_%s_DEVICE_%s=y\n' \
    "$subtarget" "$subtarget" "$profile" >> .config
make defconfig
cp .config "$out/config.resolved"
./scripts/diffconfig.sh > "$out/diffconfig"
python3 local-build/hpe-1920/validate.py --config .config --board "$board"
python3 local-build/hpe-1920/storage.py snapshot "$out" --phase configuration-resolved
mkdir -p dl
if [[ -d .hpe-download-cache ]]; then
    cp -an .hpe-download-cache/. dl/
fi
jobs=${BUILD_JOBS:-$(nproc)}
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo 'Invalid BUILD_JOBS'; exit 2; }
make -j"$jobs" download V=s
python3 local-build/hpe-1920/storage.py snapshot "$out" --phase sources-downloaded
# A full source/toolchain build, not an ImageBuilder, SDK, or ALL-packages build.
# No blind retry: preserve the original failure and full verbose log.
make -j"$jobs" V=s
python3 local-build/hpe-1920/storage.py snapshot "$out" --phase firmware-built
python3 local-build/hpe-1920/validate.py --images "bin/targets/realtek/$subtarget" --board "$board"
