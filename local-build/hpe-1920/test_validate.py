"""Positive and mutation tests without writing to source/board files."""
from pathlib import Path
import re
import tempfile
import unittest

import validate


class ValidationTests(unittest.TestCase):
    def test_fixed_matrix(self):
        self.assertEqual(len(validate.matrix("both")["include"]), 2)
        for board in validate.BOARDS:
            self.assertEqual(validate.matrix(board)["include"][0]["board"], board)
        for value in ("", "JG922A", "$(id)", "rtl838x", "other"):
            with self.assertRaises(ValueError):
                validate.matrix(value)

    def test_source(self):
        validate.check_source()

    def test_all_feeds_pinned(self):
        lines = validate.pinned_feeds().splitlines()
        self.assertEqual(len(lines), 5)
        self.assertTrue(all("^" in line for line in lines))

    def test_dts_mutations_rejected(self):
        for spec in validate.BOARDS.values():
            path = validate.ROOT / "target/linux/realtek/dts" / f'{spec["soc"]}_{spec["profile"]}.dts'
            text = path.read_text()
            validate.check_dts(text, spec)
            mutations = (
                text.replace("PSE_PI(0)", "PSE_PI(1)", 1),
                text.replace("vpwr-supply", "wrong-supply", 1),
                text.replace(str(spec["budget"]), "1", 1),
                text.replace("pses = <&pse_pi7>", "pses = <&pse_pi6>", 1),
                text + "\n&phy99 { pses = <&pse_pi0>; };\n",
            )
            for mutated in mutations:
                with self.subTest(board=spec["board"]):
                    with self.assertRaises(ValueError):
                        validate.check_dts(mutated, spec)

    def test_native_mapping_after_power_on(self):
        for board, spec in validate.BOARDS.items():
            path = validate.ROOT / "target/linux/realtek/dts" / f'{spec["soc"]}_{spec["profile"]}.dts'
            text = path.read_text()
            pairs = [(int(phy), int(pi)) for phy, pi in
                     re.findall(r"&phy(\d+)\s*\{\s*pses\s*=\s*<&pse_pi(\d+)>;", text)]
            first_phy = 8 if board == "jg922a" else 0
            self.assertEqual(pairs, [(first_phy + pi, pi) for pi in range(spec["ports"])])
            if board == "jg922a":
                # Cold-boot observation: physical lan6 is phy13 and MCU PI5,
                # not PI2 as in the inherited realtek-poe warm state.
                self.assertEqual(dict(pairs)[13], 5)
            else:
                for boundary in (0, 7, 8, 15, 16, 23, 24, 31, 32, 39, 40, 47):
                    self.assertEqual(dict(pairs)[boundary], boundary)
            validate.check_dts(text, spec)

    def test_legacy_reversed_mappings_rejected(self):
        for spec in validate.BOARDS.values():
            path = validate.ROOT / "target/linux/realtek/dts" / f'{spec["soc"]}_{spec["profile"]}.dts'
            text = path.read_text()
            # Keep a bijection and all supplies intact: only reverse PI numbers
            # within banks, reproducing the old warm-state mapping exactly.
            mutated = re.sub(r"pses = <&pse_pi(\d+)>;", lambda match:
                             f'pses = <&pse_pi{int(match[1]) ^ 7}>;', text)
            with self.subTest(board=spec["board"]):
                with self.assertRaisesRegex(ValueError, "PHY-to-PSE mapping"):
                    validate.check_dts(mutated, spec)

    def test_jg928a_bank_boundary_swaps_rejected(self):
        spec = validate.BOARDS["jg928a"]
        path = validate.ROOT / "target/linux/realtek/dts" / f'{spec["soc"]}_{spec["profile"]}.dts'
        for boundary in (7, 15, 23, 31, 39):
            text = path.read_text()
            swap = {boundary: boundary + 1, boundary + 1: boundary}
            mutated = re.sub(r"pses = <&pse_pi(\d+)>;", lambda match:
                             f'pses = <&pse_pi{swap.get(int(match[1]), int(match[1]))}>;', text)
            with self.subTest(boundary=boundary):
                with self.assertRaisesRegex(ValueError, "PHY-to-PSE mapping"):
                    validate.check_dts(mutated, spec)

    def test_requested_config_and_mutations(self):
        common = (validate.ROOT / "local-build/hpe-1920/config.common").read_text()
        # Only new build-tooling directory is used for temporary test files.
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            config = Path(directory) / "config"
            for board, spec in validate.BOARDS.items():
                text = common + f'\nCONFIG_TARGET_realtek_{spec["subtarget"]}=y\nCONFIG_TARGET_realtek_{spec["subtarget"]}_DEVICE_{spec["profile"]}=y\n'
                config.write_text(text)
                validate.check_config(config, board)
                for mutation in ("CONFIG_PACKAGE_realtek-poe=y", "CONFIG_PACKAGE_dnsmasq=y", "CONFIG_ALL=y", "CONFIG_TARGET_realtek_rtl838x_DEVICE_other=y"):
                    config.write_text(text + mutation + "\n")
                    with self.assertRaises(ValueError):
                        validate.check_config(config, board)
                config.write_text(text.replace("CONFIG_PACKAGE_luci-ssl=y", "CONFIG_PACKAGE_luci-ssl=n"))
                with self.assertRaises(ValueError):
                    validate.check_config(config, board)
                config.write_text(text.replace("CONFIG_DEVEL=y", "# CONFIG_DEVEL is not set"))
                with self.assertRaises(ValueError):
                    validate.check_config(config, board)

    def test_image_and_manifest_validation(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            target = Path(directory)
            profile = validate.BOARDS["jg922a"]["profile"]
            with self.assertRaises(ValueError):
                validate.check_images(target, "jg922a")
            for kind in ("initramfs-kernel", "sysupgrade"):
                (target / f"openwrt-{profile}-{kind}.bin").write_bytes(b"test-only-not-firmware")
            manifest = target / f"openwrt-{profile}.manifest"
            manifest.write_text("\n".join(f"{package} - test" for package in validate.REQUIRED))
            validate.check_images(target, "jg922a")
            manifest.write_text(manifest.read_text() + "\nrealtek-poe - test\n")
            with self.assertRaises(ValueError):
                validate.check_images(target, "jg922a")


if __name__ == "__main__":
    unittest.main()
