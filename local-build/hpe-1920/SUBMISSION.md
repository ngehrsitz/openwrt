# Draft upstream submission

Suggested title: **realtek: migrate HPE JG922A and JG928A to native PSE**

**DO NOT SUBMIT YET:** subsequent cold-boot testing exposed a PoE mapping
mismatch (`lan6` Ethernet/AP, `lan3` reported power). The native driver's Gen1
startup likely needs to disable MCU internal remapping as the legacy daemon
does. Resolve and cold-boot retest before updating this draft to ready status.

## Description

Migrate the HPE 1920-8G-PoE+ 180W (JG922A) and 1920-48G-PoE (JG928A)
from realtek-poe to the native Realtek MCU UART PSE driver.

Both boards use the first-generation MCU protocol on UART1 at 19200 baud.
Describe fixed 180 W/370 W PoE supplies and connect them to the controller
`vmain-supply` and every PI's `vpwr-supply`. Preserve the existing MCU port
numbering: reverse the eight JG922A copper ports and reverse each eight-port
group on JG928A. Keep SFP ports outside the PSE topology.

Select `kmod-pse-realtek-mcu-uart` and remove the two boards' legacy
`ucidef_set_poe` cases and default realtek-poe selection. Other HPE boards and
their existing daemon selections remain unchanged. Native netifd device
settings and LuCI handle per-port controls.

## Commit scope

Only these two signed-off commits belong in the OpenWrt submission:

1. `4a4424e13dea38e2514ab20d8ae18422d90715e7`
   `realtek: migrate HPE JG922A to the native PSE driver`
2. `06b93c6aaf361685eb6c260b9ead0a74faba08fa`
   `realtek: migrate HPE JG928A to the native PSE driver`

Exclude `local-build/`, workflow changes, build feed pins, this draft, hardware
logs, temporary access keys and the user-specific fan configuration.

## Validation summary

- Both boards passed full source firmware builds and DTS compilation.
- JG922A was installed on hardware: native controller discovery, eight copper
  ports, SFP exclusion, physical powered-status mapping on all eight ports,
  physical ethtool and LuCI power cycling, and warm reboot with a PD attached
  were checked. Final AP ping was 10/10 with no loss.
- JG922A MCU identifies a Nuvoton M05xx and BCM59121 (`0xe121`).
- JG928A was build-tested only; production equipment was not flashed or reset.
- No full-load, aggregate budget enforcement, overload or cold power-cycle
  success is claimed. Cold-boot mapping failed and is a submission blocker.
  See `VALIDATION.md` for evidence attribution and details.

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

No PR, push, mailing-list submission or switch reset is performed by this draft.
