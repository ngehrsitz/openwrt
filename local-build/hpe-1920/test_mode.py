"""Static mode-button/LED checks; these are not hardware or schema tests."""
import re
import unittest

import validate


def check_mode(text):
    text = validate.clean_dts(text)
    button = re.findall(r"\bkey-mode\s*\{([^{}]*)\};", text)
    led = re.findall(r"\bled-1\s*\{([^{}]*)\};", text)
    validate.require(len(button) == len(led) == 1, "Missing/duplicate mode nodes")
    validate.require('compatible = "gpio-keys";' in text, "Missing GPIO key device")
    for property in ('label = "mode";', 'linux,code = <BTN_0>;',
                     'gpios = <&gpio0 23 GPIO_ACTIVE_LOW>;'):
        validate.require(property in button[0], "Wrong mode button property")
    validate.require("function" not in button[0], "LED function used on GPIO key")
    for property in ('color = <LED_COLOR_ID_GREEN>;',
                     'function = "copper_led_mode";',
                     'gpios = <&gpio1 8 GPIO_ACTIVE_HIGH>;', 'default-state = "on";'):
        validate.require(property in led[0], "Wrong mode LED property")
    validate.require("led-pattern" not in led[0] and "linux,default-trigger" not in led[0],
                     "Mode LED must default to steady-on without a trigger/pattern")


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.path = validate.ROOT / "target/linux/realtek/dts/rtl8393_hpe_1920-48g-poe.dts"
        self.text = self.path.read_text()

    def test_mode_nodes(self):
        check_mode(self.text)

    def test_mode_mutations_rejected(self):
        mutations = (
            self.text.replace("key-mode {", "mode {", 1),
            self.text.replace('label = "mode";', 'function = "mode";', 1),
            self.text.replace("<BTN_0>", "<KEY_RESTART>", 1),
            self.text.replace("&gpio0 23 GPIO_ACTIVE_LOW", "&gpio0 22 GPIO_ACTIVE_LOW", 1),
            self.text.replace("&gpio1 8 GPIO_ACTIVE_HIGH", "&gpio1 8 GPIO_ACTIVE_LOW", 1),
            self.text.replace('default-state = "on";', 'default-state = "off";', 1),
            self.text.replace('function = "copper_led_mode";',
                              'function = "copper_led_mode"; led-pattern = <500 500>;', 1),
        )
        for text in mutations:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_mode(text)

    def test_native_pse_mapping_still_valid(self):
        validate.check_dts(self.text, validate.BOARDS["jg928a"])

    def test_power_led_not_repurposed(self):
        shared = (self.path.parent / "rtl8393_hpe_1920.dtsi").read_text()
        self.assertIn("led_power: led-0", shared)
        self.assertIn("gpios = <&gpio0 9 GPIO_ACTIVE_HIGH>;", shared)
        self.assertNotIn("copper_led_mode", shared)
        self.assertNotIn("key-mode", shared)


if __name__ == "__main__":
    unittest.main()
