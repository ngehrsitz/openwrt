# HPE 1920 native PSE validation

Test date: 2027-01-01. This report belongs to the fork-only build branch,
not the upstream board patches. No PR was opened and JG928A was not flashed.

**Awaiting corrected build and cold-boot retest:** full power loss exposed that
the initial reversed DTS mapping described inherited legacy MCU state. Both
board mappings are now direct; the generic driver is intentionally unchanged.
Earlier passing warm-state tests remain observations of the old image, not
validation of the correction. JG928A remains hardware-unverified.

The corrected series is on `realtek/hpe-1920-native-pse-v2`, with signed-off
board commits `7b58f1f89969c77f8c09eed59d1dffdb4563fb76` (JG922A) and
`6ba667ab9f360e40828dac7c3454d68a6d5e9236` (JG928A). Both corrected DTS files
preprocess/compile/decode successfully, and decoded DTB phandles confirm all
8/48 direct front-panel-to-PHY-to-PI links. Nine static tests pass, including
legacy-reversal and JG928A bank-boundary regression cases. Full schema
validation and corrected-image hardware validation remain outstanding.

## Inputs and builds

- Board commits: JG922A `4a4424e13dea38e2514ab20d8ae18422d90715e7`;
  JG928A `06b93c6aaf361685eb6c260b9ead0a74faba08fa`.
- Upstream base: `9b32d37015`; successful build source:
  `fbd85d7c95030a1a0ee0cd2172f9f240498f1480`.
- Both full-source builds passed in
  [Actions run 53068731600](https://github.com/ngehrsitz/openwrt/actions/runs/53068731600).
- Six original static tests, both DTS preprocessing/compilation checks and 50 downloaded
  artifact checksums passed. Image manifests passed the requested package and
  exclusion checks. These are not device-tree schema validation results.
- JG922A sysupgrade SHA-256:
  `d0655bdacce1bee7160838519de26b5005c0d5391ea731af643d9813480d77ab`.
- JG928A sysupgrade SHA-256:
  `09545c0d77fa904276769255dccc12e17c24840d760a98fd2427afb23e98b0e4`.

| Board | Workspace maximum observed | Filesystem growth maximum observed | Job duration |
| --- | --- | --- | --- |
| JG922A | 16.55 GiB | 16.43 GiB | 1h 20m 56s |
| JG928A | 16.57 GiB | 16.46 GiB | 1h 20m 11s |

Workspace includes artifacts and the duplicated download cache. Filesystem
usage was sampled every five seconds; workspace allocation was measured at
named phases. These are observations, not guaranteed absolute peaks. Retain
the 25 GiB free-space preflight for future builds.

## JG922A results

The image passed `sysupgrade -T` and was installed using normal sysupgrade.
Kernel: 6.18.71. Firmware revision: `r0-fbd85d7` (custom-build revision).

| Check | Result and evidence |
| --- | --- |
| MCU/PSE discovery | Nuvoton M05xx LAN MCU; BCM59121, chip ID `0xe121`; eight ports on one PSE chip |
| Native status | All eight copper ports expose PSE data in ubus and full ethtool |
| SFP exclusion | Neither SFP port exposes PSE status |
| Legacy daemon | No realtek-poe process; no legacy poe ubus object |
| Software controls | All eight ports passed ethtool disable/enable and ubus admin-state checks, then were restored |
| Physical mapping | All eight mappings checked with a UniFi U6 Pro; see evidence attribution below |
| Physical port 8 control | Disable removed carrier and all 5 ping replies; enable restored delivery and ping after approximately 68 seconds; final 10/10 replies |
| LuCI port 6 control | Browser Devices → lan6 → PoE / PSE options → Save & Apply; disable removed power/link and all 5 ping replies; enable restored delivery and final 10/10 replies |
| Warm reboot, AP attached | AP on port 6 and uplink on port 8; delivery, native discovery/status, AP MAC/LLDP, SSH and 10/10 ping replies verified after boot |
| Configuration restore | Network config compared byte-for-byte equal after the LuCI cycle; no pending network changes |
| Fan persistence | Preserved user `/etc/rc.local`; target 5000 RPM, alarm 0, including after reboot; not a firmware default |
| Voltage | Powered port 6: 53.04235 V in initial reading, 53.17125 V in final reading, from MCU-backed PSE regulator sysfs |
| Final observation | Class 4, delivering 5600 mW, AP ping 10/10 with 1.207 ms average RTT |

Mapping attribution: direct native/MAC observations covered ports 8, 7, 5 and 6.
The user verified matching powered status in LuCI on ports 3, 1, 2, 4 and 6.
Syslog Ethernet link events corroborated the sequence 5 → 3 → 1 → 2 → 4 → 6;
link events alone are not proof of PSE channel mapping.

The reboot service watcher timed out because the early console prompt was
`root@(none)` rather than the final hostname. Direct post-boot checks passed;
the timeout was not treated as either a successful or failed hardware check.

Browser control was tested over HTTP after browser HTTPS navigation failed.
HTTPS serving was separately checked and returned the LuCI login page. The
test browser was logged out; no password was set, per the user's temporary-test
policy. The user intends to reset the switch after testing; no reset was done.

## Limits and outstanding upstream work

- Cold boot was subsequently performed using the user-confirmed dedicated
  Tasmota socket: queued OFF, 20-second delay, ON. OFF and ON were confirmed,
  the switch booted, SSH and the fan target/alarm recovered, and AP ping later
  passed 10/10. However, the AP MAC/link was on `lan6` while class-4 delivery
  and approximately 5.5–5.6 W were reported on `lan3`. Port 6 reported searching
  and its voltage fell back to nominal 54 V; PI5 instead measured approximately
  52.98 V. Cold-boot mapping therefore FAILED. Initial recovery pings also lost
  packets while the AP started; later zero-loss ping does not resolve mapping.
- The earlier proposed generic-driver remapping-disable fix was rejected after
  checking upstream GS110TPP conversion `ded52f63db` (PR #25298). That conversion
  intentionally keeps native MCU remapping enabled and uses direct numbering;
  disabling it reverses front-panel PoE LEDs too. The legacy daemon's state
  survives warm reboots until the first power cycle. Our correction therefore
  maps JG922A phy8..15 to PI0..7 and JG928A phy0..47 to PI0..47, leaving the driver
  unchanged. The cold-boot JG922A observation (physical port 6 draws through PI5)
  supports this correction; JG928A is based on matching protocol/upstream
  precedent and remains unverified on hardware. Retest corrected firmware.

- The U6 Pro is a class-4 PD, but observations around 5.6–7.3 W do not prove
  full 30 W port operation or aggregate 180 W supply-budget enforcement.
- No overload, short-circuit, prolonged soak or JG928A native hardware validation
  was performed. The user lacks suitable additional loads.
- The running JG922A device tree contains a 180000 mW supply budget; that is
  configuration evidence, not enforcement evidence.
- The existing BCM59121 driver advertises/clamps per-port limits to 30000 mW.
  Idle regulator voltage readings fall back to nominal 54 V, not measured pin
  voltage. Regulator `microamps` is a current limit, not actual load current.
- Linux's `realtek,pse-mcu-gen1.yaml` needs the two HPE board compatibles
  registered. A separate Linux binding patch is prepared; it has not been
  submitted or merged. Full `dt_binding_check`/`dtbs_check` was not run.

Raw evidence, firmware and exported patches are retained outside the repository
under the session's `hpe-pse-validation` temporary directory. Private SSH keys
remain in a separate directory and are not part of the report or exports.
