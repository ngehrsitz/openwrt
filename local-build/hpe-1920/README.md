# Fork-only HPE 1920 PSE builds

On `build/hpe-1920-mode-test`, the workflow builds **JG928A only** with the
mode-button/LED patch on top of the corrected native-PSE migration. See
[MODE-TEST.md](MODE-TEST.md) for this branch's inputs and hardware checklist.
The migration-only workflow/build results documented below are historical;
they do not validate the new button/LED image.

See [VALIDATION.md](VALIDATION.md) for the final results and limitations, and
[SUBMISSION.md](SUBMISSION.md) for the draft upstream submission and companion
Linux binding work. These documents belong only to the build branch.

**Cold-boot regression resolved:** the old reversed DTS described inherited
realtek-poe state rather than native power-on numbering. Both board DTS files
now use direct mapping; the generic driver is unchanged. Corrected builds
passed in run `53090150557`; JG922A passed two cold boots, physical/LuCI control
on port 6 and admin controls on all eight ports. JG928A remains
hardware-unverified. See `VALIDATION.md` for precise scope and historical results.

Upstream precedent: Netgear GS110TPP conversion `ded52f63db` explicitly leaves
MCU mapping enabled and uses direct port numbering. Legacy realtek-poe disables
mapping and reverses numbering/front-panel PoE LEDs; this state survives warm
reboots but clears on power loss. After upgrading from realtek-poe, perform one
full power cycle before relying on native port controls. See
https://github.com/openwrt/openwrt/pull/25298.

This GitHub Actions workflow runs **only on `ngehrsitz/openwrt`**, on
`ubuntu-24.04`. It builds from source, including the GCC cross-toolchain, one
profile per runner:

| Choice | Hardware | Target | Profile | PoE budget |
| --- | --- | --- | --- | --- |
| `jg922a` | JG922A, 8 ports | realtek/rtl838x | hpe_1920-8g-poe-180w | 180 W |
| `jg928a` | JG928A, 48 ports | realtek/rtl839x | hpe_1920-48g-poe | 370 W |
| `both` | Both, independent jobs | As above | As above | As above |

## Run on the fork, not the 16 GB local disk

Commit board support first; keep these fork-only files in a **separate build
branch/commit**, not the upstream board-support submissions. Pushes to the exact
branch **`build/hpe-1920-pse-ci`** build both boards. If GitHub does not register
the workflow on an older fork, temporarily selecting the build branch as the
fork's default requires the owner's approval. Restore `main` after testing;
do not alter its contents or open a PR merely to register a workflow.
When GitHub makes manual dispatch available, select the build branch under
**Actions → HPE 1920 PSE firmware (fork only) → Run workflow** and choose
`both` (the default), `jg922a`, or `jg928a`. Dispatch availability is subject to
GitHub's default-branch workflow registration rules; the exact-branch push
trigger provides the other entry point. Parent coordination handles the separately
authorized push and actual builds; these scripts do not push anything.

There are no PR/scheduled or other-branch push triggers, Docker dependencies, SSH credentials,
or deployment steps. `contents: read` is the only requested token permission,
and checkout does not persist credentials. **Never put SSH private keys in the
repository, generated firmware, or workflow.** Running this workflow cannot
access or flash a switch. The production JG928A remains untouched.

The build branch adds an exact branch exclusion to the inherited kernel,
tools, toolchain, packages and container-publishing push workflows. This avoids
triggering unrelated bulk builds or publishing containers when the initial
branch push includes changes since the fork's older default branch. These
exclusions belong only to the build branch, not the upstream migration.

## Build policy

Only a single device and the requested diagnostic/LuCI packages are selected;
normal base-image dependencies remain. `config.common` lists the exact required
packages and explicitly excludes `realtek-poe`, reduced `ethtool`, `dnsmasq`,
`dnsmasq-full`, `odhcpd`, and `odhcpd-ipv6only`. Validation after `make defconfig`
fails if dependencies silently reinstate these or drop a required package.
The resulting firmware package manifest is checked too. No ALL, SDK, or
ImageBuilder build is enabled. LuCI HTTPS is included, but this is a switch
image without DHCP servers.

All feeds are pinned, but only the required feed packages and their dependencies
are installed. Installing every package from the pinned video feed introduces
unrelated Qt Kconfig dependency loops. `CONFIG_DEVEL=y` makes the host-LLVM
toolchain choice effective during `make defconfig`.

The runner reclaims only named unused preinstalled Android/.NET/GHC/CodeQL/
PowerShell/Azure directories and requires at least **25 GiB free after package
installation**. It does not delete source, workspace, or build directories.
Full builds can take considerably longer than 30 minutes (six-hour timeout).
Host LLVM 18 (`CONFIG_BPF_TOOLCHAIN_HOST`, supported by this source tree) avoids
building LLVM; the target GCC cross-toolchain is still built normally. The
download-only cache holds at most 2 GiB per target, with weekly keys and GitHub's
normal cache eviction; it never caches the entire toolchain/SDK. The original
`dl` contents and source are preserved, and only the dedicated cache directory
is refreshed. Stale download hashes are still verified by OpenWrt.

## Reproducibility and artifacts

Storage artifacts include byte-accurate allocated workspace/directory sizes at
named build phases, filesystem free/used space sampled every five seconds, and
`storage-summary.json`. The summary distinguishes build workspace size from
whole-filesystem growth and reports the maximum observed, not an unsampled
absolute peak. Measurements include the final firmware/artifact/cache stage.

Measured successful full builds in Actions run `53068731600` (source
`fbd85d7c95030a1a0ee0cd2172f9f240498f1480`, 2027-01-01):

| Board | Maximum measured workspace | Maximum observed filesystem growth | Minimum free space | Job duration |
| --- | --- | --- | --- | --- |
| JG922A | 16.55 GiB | 16.43 GiB | 92.39 GiB | 1h 20m 56s |
| JG928A | 16.57 GiB | 16.46 GiB | 92.36 GiB | 1h 20m 11s |

These include the locally duplicated download cache and artifacts, but exclude
the runner's preinstalled software from workspace usage. They are observations
for these pinned builds, not a guaranteed upper bound; retain the 25 GiB free
space preflight. The roughly 16 GiB available on the local Windows disk is too
tight for a safe full build.

`feeds.lock` pins **all five active feeds** from `feeds.conf.default`. They were
resolved at implementation time using their upstream development heads:
these feed repositories use `master`, not `main` (the public API returned 422
for `main`). Changing the active feed set/URLs fails validation until pins are
updated deliberately. `scripts/feeds` receives `URL^commit`, and actual checked
out SHAs are verified. Action SHAs were resolved from the latest public release
tags using `gh api` on 2027-01-01: checkout v7.0.1, cache v6.1.0, and
upload-artifact v7.0.2.

Artifacts expire after **7 days** and contain only this board's initramfs and
sysupgrade images, package manifests, image metadata, source SHA/commit/status/
tracked diff, feed revisions, requested/resolved config, diffconfig, checksums,
runner compiler versions, build exit code, and build logs. Failures also upload
available diagnostics. No build tree, package repository, or SDK is uploaded.
The live tee build log is excluded from checksums because it is still open;
firmware and the other completed outputs are checksummed. A source SHA plus
feed pins makes inputs repeatable, not a guarantee of bit-identical output
across changing Ubuntu package versions or timestamps.

Download artifacts promptly and verify `SHA256SUMS` before any **separately
authorized**, hardware-specific boot/flash procedure. Initramfs is for a
separate RAM-boot test; the workflow does not automate TFTP or sysupgrade.

## Static tests

```sh
python3 -B -m unittest discover -s local-build/hpe-1920 -p 'test_*.py' -v
python3 -B local-build/hpe-1920/validate.py --source
bash -n local-build/hpe-1920/build.sh
bash -n local-build/hpe-1920/prepare-runner.sh
```

The validator checks every PSE PI/vpwr supply, exact budgets, JG922A's direct
phy8..15 → PI0..7 mapping, and JG928A's direct phy0..47 → PI0..47 mapping.
Regression tests reject legacy reversed mappings and JG928A bank-boundary swaps.
It rejects legacy daemon selection on migrated profiles and legacy
`02_network` entries while retaining unrelated HPE legacy entries/packages.
These are static checks, not hardware tests.

Both migrated board descriptions were also preprocessed and compiled locally
with GCC and DTC 1.6.1. The generated DTBs retain the existing SoC-level DTC
warnings; no new PSE node errors were reported. This checks syntax and node
references, not the controller's behavior or binding-schema compliance.

**dt-schema limitation:** Linux master's `realtek,pse-mcu-gen1.yaml` enumerates
board-specific compatibles. The new `hpe,1920-8g-poe-180w-pse` and
`hpe,1920-48g-poe-pse` need upstream Linux binding registration before claiming
dt-schema compliance. This OpenWrt driver backport does not include that YAML;
the regex validator cannot prove schema compliance. A successful firmware
compilation is also not a dt-schema validation result. Schema validation is
currently **unavailable/not run**, not "passed".

## JG922A hardware validation (2027-01-01)

The following bullets describe the original reversed-mapping image. Corrected
image results and the resolved cold-boot regression are in `VALIDATION.md`.

The successful build above was installed on the test JG922A using normal
sysupgrade after image compatibility and SHA-256 verification. The management
configuration, temporary SSH key and existing fan setting were preserved.

- Native discovery: Nuvoton M05xx LAN MCU, BCM59121 (`0xe121`), eight ports
  across one PSE chip; no PSE supply warning in the captured driver log.
- All eight copper ports expose native PSE status through ubus and full ethtool,
  enabled/searching with a 30000 mW per-port limit. Both SFP ports expose no PSE.
- Each copper port passed ethtool disable/enable and ubus state verification;
  its original enabled state was restored. The legacy daemon is absent.
- Fan target remains 5000 RPM with alarm 0, via preserved `/etc/rc.local`.
- Warm reboot passed: native discovery/status on all eight ports, SFP exclusion,
  management SSH, enabled port settings and the fan target/alarm were rechecked.
  The running device tree contains the 180000 mW supply budget; this verifies
  configuration, not power-budget enforcement under load.
- Physical port 8 passed with a UniFi U6 Pro: its MAC was learned on `lan8`,
  LLDP identified the AP, class 4 delivery and actual consumption were reported,
  and the AP answered ping. Disabling PoE removed carrier and all five test
  pings failed; re-enabling restored delivery and the AP answered again after
  about 68 seconds. The final ten pings had zero loss. This verifies physical
  delivery/control and mapping for port 8, not the other seven ports.
- Powered-status mapping was subsequently checked on all eight physical ports:
  direct native/MAC observations on 8, 7, 5 and 6, plus user-observed matching
  LuCI status on 3, 1, 2, 4 and 6. Syslog link events corroborate the user's
  sequence 5 → 3 → 1 → 2 → 4 → 6, but do not themselves prove PoE state.
  The AP was identified by MAC/LLDP on port 6 and answered five pings without
  loss. The management uplink was moved to port 8.
- Warm reboot with the AP attached to port 6 passed: after boot the native
  controller was discovered, port 6 delivered class-4 power (5500 mW observed),
  AP MAC/LLDP matched, ten pings had zero loss, SSH worked, and the fan target
  was 5000 RPM with alarm 0. The serial service-completion watcher timed out
  because it expected the final hostname in the early console prompt; these
  results were verified directly after boot, not inferred from that watcher.
- Installed LuCI resources contain native PoE/PSE device options and consume
  the verified ubus PSE status. HTTPS returns the LuCI login page (HTTP 403
  before authentication). The user verified powered status in the authenticated
  web UI. Browser automation then tested Devices → lan6 → PoE / PSE options:
  Disabled → Save & Apply removed power/link and all five pings failed;
  Enabled → Save & Apply restored class-4 delivery and AP connectivity after
  approximately one minute, with a final ten pings and zero loss. The saved
  network configuration was byte-for-byte identical to the pre-test backup.
  The test browser was logged out afterward. HTTP was used for browser testing
  after HTTPS navigation failed; HTTPS login-page serving was checked separately.

LuCI warns that no root password is configured. Temporary SSH access is key-only,
but that does not secure passwordless web login. Set a root password or restrict
web access before leaving the test switch in service; credentials are not part
of this build or the upstream board migration.

**Hardware-test limitation:** powered-status mapping was checked on all ports,
but physical disable/enable control was tested only on port 8. The class-4 PD
consumed roughly 5.6–7.3 W in recorded observations, not a full-power class-4 load.
No overload or full-budget enforcement test is implied; subsequent cold-boot
mapping failed as noted above. The production
JG928A was neither flashed nor power-cycled.

No rootfs overlay or fan-speed default is installed. **Do not add a 5000-RPM
upstream default.** Preserve any existing hardware-specific fan setting through
the switch's existing `/etc/rc.local` and the separately reviewed backup/restore
procedure; the build neither captures nor overwrites it.
