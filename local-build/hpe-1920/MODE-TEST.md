# JG928A mode-button/LED hardware test

## Build inputs and limits

- Fork-only branch: `build/hpe-1920-mode-test`.
- Base: corrected native-PSE build branch `ca578d793b`, containing migrations
  `7b58f1f899` (JG922A) and `6ba667ab9f` (JG928A).
- Adds the button/LED commit from `7812394c17` without the unrelated JG922A
  LED-trigger/provider or PSE performance experiments.
- Builds only `realtek/rtl839x`, profile `hpe_1920-48g-poe`, with the previous
  pinned feeds, LuCI/diagnostic package suite and full ethtool. No realtek-poe
  or DHCP server is included.
- The original main-based submission remains on `hpe-1920-48g-mode-controls`.
- `MODE-TEST.md` and `mode-hardware-test.sh` are checksummed build artifacts,
  not a firmware overlay. No credentials, production configuration, automatic
  button action, deployment or power cycling is added.

Use the existing GitHub-hosted source-build recipe, not ImageBuilder. The
shared local Docker cache now contains other experiments; this workflow does
not alter that cache or the original migration build branch.

## Before touching hardware

1. Obtain approval for a JG928A maintenance window and the chosen RAM-boot or
   sysupgrade procedure. This is a production switch; do not act on JG922A.
2. Download this run's artifacts and check `SHA256SUMS`, source SHA, package
   manifest and build exit code. Do not use an earlier migration-only image.
3. Save the current configuration and fan setting. Keep serial recovery and
   the known-good factory image available. Do not introduce a new fan default.
4. Account for the native driver's power-on behavior and attached PoE devices.
   Switching from realtek-poe requires an approved full power cycle to clear
   retained legacy MCU mapping; a warm reboot alone is not a mapping test.
5. After approval, prefer the initramfs image for an initial RAM-boot test.
   Permanent installation and `sysupgrade -T`/sysupgrade are separate steps.

## Test procedure

Copy the helper to `/tmp/jg928a-mode-test.sh` only after test access is approved.
The helper rejects every other board model.

1. Run `sh /tmp/jg928a-mode-test.sh status` and save the output. Confirm the
   revision, `green:copper_led_mode` LED (possibly with a device-name prefix),
   maximum brightness 1, current trigger `[none]`, and initial brightness 1.
2. Run `sh /tmp/jg928a-mode-test.sh button`. Press/release three times, then
   hold/release once. Confirm `BUTTON=BTN_0` with one `pressed`/`released` pair
   per operation. Ctrl+C removes only the helper's temporary logging hook.
3. Run `sh /tmp/jg928a-mode-test.sh led`. Visually verify off and on at the
   prompts. The helper restores the original brightness on exit and refuses
   to override a preconfigured trigger.
4. Confirm the power LED, fan target/alarm, management uplink, forwarding,
   SFP links and existing PoE devices still work. Inspect the kernel log for
   GPIO/LED/PSE probe failures or repeated UART errors.
5. During separately approved native-mapping tests, sample physical ports
   1, 8, 9, 16, 17, 24, 25, 32, 33, 40, 41 and 48 with a suitable movable PD.
   Physical port N must map to PI N-1 after a cold boot; SFP ports have no PSE.
   Never disable a production port merely to complete this checklist.
6. If approved, repeat button/LED and regression checks after a warm reboot.
   Record cold-boot behavior separately when that operation is approved.

These definitions expose the mode button and mode LED only. They do not make
the button switch copper-port LEDs between link and PoE status, and do not
configure it as reset, shutdown or PoE power control.

Record the tested image SHA-256/revision, board model, observed event pairs,
visual LED results, regression results and any skipped tests. Compilation,
static checks and prior JG922A results are not JG928A hardware validation.
