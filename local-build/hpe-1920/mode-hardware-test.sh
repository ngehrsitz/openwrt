#!/bin/sh
# Run explicitly on the JG928A after separately authorizing its test boot.
set -eu

board=$(cat /tmp/sysinfo/board_name)
[ "$board" = hpe,1920-48g-poe ] || {
    echo "Refusing to test another board: $board" >&2
    exit 1
}

find_led() {
    led=
    for candidate in /sys/class/leds/*:copper_led_mode; do
        [ -d "$candidate" ] || continue
        [ -z "$led" ] || { echo 'Multiple mode LEDs found' >&2; exit 1; }
        led=$candidate
    done
    [ -n "$led" ] || { echo 'Mode LED is missing' >&2; exit 1; }
}

case ${1:-status} in
    status)
        ubus call system board
        find_led
        for property in brightness max_brightness trigger; do
            printf '%s: ' "$property"
            cat "$led/$property"
        done
        echo 'Fan state:'
        for property in /sys/class/hwmon/hwmon*/fan*_target /sys/class/hwmon/hwmon*/fan*_alarm; do
            [ -f "$property" ] || continue
            printf '%s: ' "$property"
            cat "$property"
        done
        echo 'Native PSE status (read-only boundary samples):'
        for port in 1 24 25 48; do
            ethtool --show-pse "lan$port"
        done
        ;;
    button)
        [ "$(id -u)" = 0 ] || { echo 'Root is required' >&2; exit 1; }
        mkdir -p /etc/hotplug.d/button
        hook=$(mktemp /etc/hotplug.d/button/99-jg928a-mode.XXXXXX)
        trap 'rm -f "$hook"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' HUP TERM
        cat > "$hook" <<'EOF'
[ "${BUTTON:-}" = BTN_0 ] || return 0
logger -t jg928a-mode-test "BUTTON=$BUTTON ACTION=${ACTION:-} SEEN=${SEEN:-}"
EOF
        echo 'Press and release the mode button three times, then hold/release once.'
        echo 'Expect one pressed and one released event each time. Ctrl+C removes the test hook.'
        echo 'This hook only logs events; it does not change PoE or port LEDs.'
        logread -f -e jg928a-mode-test
        ;;
    led)
        [ "$(id -u)" = 0 ] || { echo 'Root is required' >&2; exit 1; }
        find_led
        trigger=$(sed -n 's/.*\[\([^]]*\)\].*/\1/p' "$led/trigger")
        [ "$trigger" = none ] || {
            echo "Refusing to override the configured trigger: $trigger" >&2
            exit 1
        }
        brightness=$(cat "$led/brightness")
        maximum=$(cat "$led/max_brightness")
        trap 'printf "%s\n" "$brightness" > "$led/brightness"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' HUP TERM
        printf '0\n' > "$led/brightness"
        printf 'Confirm the green mode LED is OFF, then press Enter: '
        read -r answer
        printf '%s\n' "$maximum" > "$led/brightness"
        printf 'Confirm the green mode LED is ON, then press Enter: '
        read -r answer
        echo 'Restoring the original brightness.'
        ;;
    *)
        echo "Usage: sh $0 status|button|led" >&2
        exit 2
        ;;
esac
