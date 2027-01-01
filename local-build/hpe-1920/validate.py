#!/usr/bin/env python3
"""Fixed board selection and fail-closed source/config/image checks (stdlib only)."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
BOARDS = {
    "jg922a": {"board": "jg922a", "subtarget": "rtl838x", "profile": "hpe_1920-8g-poe-180w", "soc": "rtl8380", "ports": 8, "budget": 180000},
    "jg928a": {"board": "jg928a", "subtarget": "rtl839x", "profile": "hpe_1920-48g-poe", "soc": "rtl8393", "ports": 48, "budget": 370000},
}
REQUIRED = (
    "luci-ssl", "luci-app-package-manager", "luci-app-uhttpd", "luci-app-lldpd",
    "kmod-pse-realtek-mcu-uart", "kmod-hwmon-gpiofan", "lm-sensors", "lldpd",
    "tcpdump", "curl", "iperf3", "ethtool-full", "ip-full", "ip-bridge", "nano",
    "coreutils-sha1sum", "coreutils-base64",
)
EXCLUDED = ("realtek-poe", "ethtool", "dnsmasq", "dnsmasq-full", "odhcpd", "odhcpd-ipv6only")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matrix(selection):
    require(selection in ("both", *BOARDS), "Unsupported board selection")
    selected = BOARDS.values() if selection == "both" else [BOARDS[selection]]
    return {"include": [{k: b[k] for k in ("board", "subtarget", "profile")} for b in selected]}


def clean_dts(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def check_dts(text, spec):
    text = clean_dts(text)
    count = spec["ports"]
    expected = set(range(count))
    pis = [int(x) for x in re.findall(r"\bPSE_PI\(\s*(\d+)\s*\)", text)]
    require(len(pis) == count and set(pis) == expected, "Wrong/duplicate PSE PI definitions")
    supplies = [(int(i), body) for i, body in re.findall(r"&pse_pi(\d+)\s*\{([^{}]*)\};", text)]
    require(len(supplies) == count and {i for i, _ in supplies} == expected, "Missing/duplicate PI supply nodes")
    require(all(re.search(r"\bvpwr-supply\s*=\s*<&poe_supply>\s*;", body) for _, body in supplies), "Every PI must use poe_supply for vpwr")
    budgets = re.findall(r"regulator-power-budget-milliwatt\s*=\s*<(\d+)>\s*;", text)
    require(budgets == [str(spec["budget"])], "Wrong board power budget")
    pairs = [(int(a), int(b)) for a, b in re.findall(r"&phy(\d+)\s*\{\s*pses\s*=\s*<&pse_pi(\d+)>\s*;\s*\};", text)]
    # Native MCU mapping after power-on is direct, not the legacy daemon's
    # reversed mapping retained across warm reboots. JG922A starts at phy8.
    first_phy = 8 if count == 8 else 0
    mapping = {first_phy + i: i for i in range(count)}
    require(len(pairs) == count and dict(pairs) == mapping, "Wrong/duplicate PHY-to-PSE mapping or an SFP mapped to PSE")
    require('current-speed = <19200>;' in text, "Wrong PSE UART speed")
    require('vmain-supply = <&poe_supply>;' in text, "Missing main supply")
    compatible = "hpe," + spec["profile"].removeprefix("hpe_") + "-pse"
    require(f'"{compatible}", "realtek,pse-mcu-gen1"' in text, "Wrong PSE compatible")


def check_source(root=ROOT):
    for spec in BOARDS.values():
        dts = root / "target/linux/realtek/dts" / f'{spec["soc"]}_{spec["profile"]}.dts'
        check_dts(dts.read_text(), spec)
        image = (root / "target/linux/realtek/image" / f'{spec["subtarget"]}.mk').read_text()
        match = re.search(rf'^define Device/{re.escape(spec["profile"])}\n(.*?)^endef$', image, re.M | re.S)
        require(match is not None, "Missing board image profile")
        block = match.group(1)
        require("realtek-poe" not in block, "Legacy realtek-poe selection remains in migrated profile")
        require("kmod-pse-realtek-mcu-uart" in block and "kmod-hwmon-gpiofan" in block, "Missing migrated device packages")
    network = (root / "target/linux/realtek/base-files/etc/board.d/02_network").read_text()
    match = re.search(r"realtek_setup_poe\(\)\s*\{(.*?)\n\}", network, re.S)
    require(match is not None, "Missing legacy PoE setup function")
    poe = match.group(1)
    for spec in BOARDS.values():
        require("hpe," + spec["profile"].removeprefix("hpe_") not in poe, "Migrated board remains in legacy PoE setup")
    # Do not remove unrelated HPE legacy devices or their PoE budgets.
    for model in ("8g-poe-65w", "24g-poe-180w", "24g-poe-370w"):
        require("hpe,1920-" + model in poe, "Unrelated HPE legacy PoE setup was removed")
    for model in ("hpe_1920-8g-poe-65w", "hpe_1920-24g-poe-180w", "hpe_1920-24g-poe-370w"):
        image = (root / "target/linux/realtek/image/rtl838x.mk").read_text()
        block = re.search(rf'^define Device/{model}\n(.*?)^endef$', image, re.M | re.S)
        require(block is not None and "realtek-poe" in block.group(1), "Unrelated profile's legacy PoE package was removed")


def pinned_feeds(root=ROOT):
    lock = {}
    for line in (root / "local-build/hpe-1920/feeds.lock").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, url, sha = line.split()
        require(name not in lock and re.fullmatch(r"[0-9a-f]{40}", sha), "Invalid/duplicate feed pin")
        lock[name] = (url, sha)
    active = []
    for line in (root / "feeds.conf.default").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        kind, name, url = line.split()
        require(kind == "src-git" and name in lock and lock[name][0] == url, "Feed list/URL changed: update pins explicitly")
        active.append(name)
    require(len(active) == len(lock) and set(active) == set(lock), "feeds.lock must cover exactly the active default feeds")
    return "\n".join(f"src-git {name} {lock[name][0]}^{lock[name][1]}" for name in active)


def check_config(path, board):
    spec = BOARDS[board]
    values = dict(re.findall(r"^(CONFIG_[^=\s]+)=(.*)$", Path(path).read_text(), re.M))
    for key in ("CONFIG_DEVEL", "CONFIG_TARGET_realtek", f'CONFIG_TARGET_realtek_{spec["subtarget"]}', f'CONFIG_TARGET_realtek_{spec["subtarget"]}_DEVICE_{spec["profile"]}'):
        require(values.get(key) == "y", f"Missing {key}")
    devices = [key for key, value in values.items() if key.startswith("CONFIG_TARGET_") and "_DEVICE_" in key and value == "y"]
    require(len(devices) == 1, "Exactly one device profile must be selected")
    for package in REQUIRED:
        require(values.get("CONFIG_PACKAGE_" + package) == "y", f"Required package missing: {package}")
    for package in EXCLUDED:
        require(values.get("CONFIG_PACKAGE_" + package) not in ("y", "m"), f"Excluded package selected: {package}")
    for key in ("ALL", "ALL_KMODS", "ALL_NONSHARED", "BUILDBOT", "SDK", "IB", "TARGET_ALL_PROFILES", "TARGET_MULTI_PROFILE"):
        require(values.get("CONFIG_" + key) != "y", f"Forbidden bulk build option: {key}")
    for key in ("TARGET_ROOTFS_INITRAMFS", "TARGET_ROOTFS_SQUASHFS", "BPF_TOOLCHAIN_HOST"):
        require(values.get("CONFIG_" + key) == "y", f"Missing {key}")
    require(values.get("CONFIG_BPF_TOOLCHAIN_HOST_PATH") == '"/usr/lib/llvm-18"', "Host LLVM prefix mismatch")


def check_images(path, board):
    files = [p.name for p in Path(path).glob("*") if p.is_file() and p.stat().st_size > 0]
    profile = BOARDS[board]["profile"]
    for kind in ("initramfs", "sysupgrade"):
        require(any(profile in name and kind in name for name in files), f"Missing {board} {kind} image")
    manifests = list(Path(path).glob(f"*{profile}*.manifest"))
    require(bool(manifests), "Missing board package manifest")
    packages = {line.split()[0] for p in manifests for line in p.read_text().splitlines() if line.strip()}
    require(set(REQUIRED) <= packages, "Required packages missing from firmware manifest")
    require(not set(EXCLUDED) & packages, "Excluded packages present in firmware manifest")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--matrix", choices=("both", *BOARDS))
    parser.add_argument("--source", action="store_true")
    parser.add_argument("--feeds-conf", action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--images")
    parser.add_argument("--board", choices=tuple(BOARDS))
    args = parser.parse_args()
    try:
        if args.matrix:
            print(json.dumps(matrix(args.matrix), separators=(",", ":")))
        if args.source:
            check_source()
            print("Both board DTS/profile/legacy PoE checks passed")
        if args.feeds_conf:
            print(pinned_feeds())
        if args.config or args.images:
            require(args.board is not None, "--board is required")
        if args.config:
            check_config(args.config, args.board)
            print("Single-profile package/config checks passed")
        if args.images:
            check_images(args.images, args.board)
            print("Bootable images and firmware package manifest checks passed")
    except ValueError as error:
        parser.exit(1, f"Validation failed: {error}\n")


if __name__ == "__main__":
    main()
