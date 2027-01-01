# Draft upstream submission

Suggested title: **realtek: migrate HPE JG922A and JG928A to native PSE**

The old reversed-DTS cold-boot regression is resolved: both corrected builds
passed in Actions run 53090150557, and JG922A passed two cold boots and physical
and LuCI control on port 6. Both boards use direct native mapping; the generic
driver is unchanged. JG928A remains build-only/hardware-unverified. Complete
Linux compatible registration and full dt-schema validation before claiming
binding compliance or submitting a schema-clean series.

## Description

Migrate the HPE 1920-8G-PoE+ 180W (JG922A) and 1920-48G-PoE (JG928A)
from realtek-poe to the native Realtek MCU UART PSE driver.

Both boards use the first-generation MCU protocol on UART1 at 19200 baud.
Describe fixed 180 W/370 W PoE supplies and connect them to the controller
`vmain-supply` and every PI's `vpwr-supply`. Use the MCU's native power-on port
numbering: JG922A lan1..8 → PI0..7 and JG928A lan1..48 → PI0..47. Do not preserve
the legacy daemon's reversed mapping. Keep SFP ports outside the PSE topology.

Select `kmod-pse-realtek-mcu-uart` and remove the two boards' legacy
`ucidef_set_poe` cases and default realtek-poe selection. Other HPE boards and
their existing daemon selections remain unchanged. Native netifd device
settings and LuCI handle per-port controls.

An upgrade from realtek-poe requires a full power cycle to clear the old daemon's
retained MCU mapping state before relying on native port numbering or controls.
This follows the Netgear GS110TPP migration in PR #25298; no generic Gen1 mapping
command or board-specific startup script is added.

## Commit scope

Only these two signed-off commits belong in the OpenWrt submission:

1. `7b58f1f89969c77f8c09eed59d1dffdb4563fb76`
   `realtek: migrate HPE JG922A to the native PSE driver`
2. `6ba667ab9f360e40828dac7c3454d68a6d5e9236`
   `realtek: migrate HPE JG928A to the native PSE driver`

Exclude `local-build/`, workflow changes, build feed pins, this draft, hardware
logs, temporary access keys and the user-specific fan configuration.
The corrected two-commit series is on local branch
`realtek/hpe-1920-native-pse-v2`; the original migration branch is preserved.

## Validation summary

- Both boards passed full source firmware builds and DTS compilation.
- Corrected JG922A firmware was installed on hardware: native status on all eight
  copper ports, SFP exclusion, physical mapping/control on port 6, browser LuCI
  power cycling, admin controls on the other seven ports, and two cold boots
  with a PD attached passed. Each final AP ping was 10/10 with no loss.
- Earlier all-port physical mapping and warm-reboot observations were on the
  original image with retained legacy MCU state, not a corrected cold-state
  port-by-port sweep. Do not conflate these with corrected-image validation.
- JG922A MCU identifies a Nuvoton M05xx and BCM59121 (`0xe121`).
- JG928A was build-tested only; production equipment was not flashed or reset.
- No full-load, aggregate budget enforcement, overload or corrected front-panel
  LED result is claimed. See `VALIDATION.md` for evidence attribution and details.

## Binding dependency and review status

Prepare a separate Linux patch adding `hpe,1920-8g-poe-180w-pse` and
`hpe,1920-48g-poe-pse` to the UART Gen1 enum in
`Documentation/devicetree/bindings/net/pse-pd/realtek,pse-mcu-gen1.yaml`.
The local companion patch targets Linux
`4282ca8931bb8199f569bb2bb46752b22b6b31f4` and can be checked with
`git apply --check`. It is not an OpenWrt build-only patch and is not yet
submitted. Do not claim dt-schema compliance until the binding and full
validation are completed.

OpenWrt HEAD inspected on 2027-01-01:
`dc90bac4ce4525d56c87a16a49ea81c9a59a40aa`. None of the five board-change
files changed between that HEAD and the tested upstream base. The firmware
was not rebuilt on this newer HEAD; refresh/retest if rebasing before sending.

References:
- https://github.com/openwrt/openwrt/pull/26999
- https://github.com/openwrt/openwrt/pull/27418
- https://github.com/openwrt/openwrt/pull/25298

No PR, push, mailing-list submission or switch reset is performed by this draft.
