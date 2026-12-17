# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Unit tests for ebuild EoS AI module.

Tests the hardware analyzer, config generator, validator, and boot integrator
without any external dependencies (no yaml, no pip install).
Runs standalone: python -m pytest tests/ or python tests/test_eos_ai.py
"""

import sys
import tempfile
import shutil
from pathlib import Path

import pytest

# pythonpath in pytest.ini handles this for pytest; keep for standalone mode.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ebuild.eos_ai.eos_hw_analyzer import (
    EosHardwareAnalyzer, HardwareProfile, PeripheralInfo
)


@pytest.mark.ebuild
class TestHardwareAnalyzer:
    """Tests for EosHardwareAnalyzer."""

    def setup_method(self):
        self.analyzer = EosHardwareAnalyzer()

    def test_detect_stm32h7(self):
        profile = self.analyzer.interpret_text("STM32H7 board with UART and SPI")
        assert profile.mcu == "STM32H7"
        assert profile.arch == "arm"
        assert profile.core == "cortex-m7"
        assert profile.vendor == "ST"
        assert profile.confidence == 0.8

    def test_detect_nrf52(self):
        profile = self.analyzer.interpret_text("nRF52 module with BLE")
        assert profile.mcu == "NRF52"
        assert profile.arch == "arm"
        assert profile.core == "cortex-m4f"
        assert profile.vendor == "Nordic"

    def test_detect_nrf52840_not_shadowed_by_nrf52(self):
        profile = self.analyzer.interpret_text(
            "nRF52840 BLE sensor with I2C temperature and SPI flash"
        )
        assert profile.mcu == "NRF52840"
        assert profile.arch == "arm"
        assert profile.core == "cortex-m4f"
        assert profile.vendor == "Nordic"

    def test_detect_esp32(self):
        profile = self.analyzer.interpret_text("ESP32 with WiFi and BLE")
        assert profile.mcu == "ESP32"
        assert profile.arch == "xtensa"
        assert profile.vendor == "Espressif"

    def test_detect_imx8m(self):
        profile = self.analyzer.interpret_text("imx8m SoC running Linux")
        assert profile.mcu == "IMX8M"
        assert profile.arch == "arm64"
        assert profile.core == "cortex-a53"

    def test_detect_rp2040(self):
        profile = self.analyzer.interpret_text("RP2040 Pico board")
        assert profile.mcu == "RP2040"
        assert profile.core == "cortex-m0+"

    def test_detect_peripherals(self):
        profile = self.analyzer.interpret_text(
            "Board with UART, SPI, I2C, CAN, USB, ADC, PWM, GPIO, Ethernet"
        )
        types = {p.peripheral_type for p in profile.peripherals}
        assert "uart" in types
        assert "spi" in types
        assert "i2c" in types
        assert "can" in types
        assert "usb" in types
        assert "adc" in types
        assert "pwm" in types
        assert "gpio" in types
        assert "ethernet" in types

    def test_detect_wireless(self):
        profile = self.analyzer.interpret_text("Device with WiFi, BLE, and NFC")
        types = {p.peripheral_type for p in profile.peripherals}
        assert "wifi" in types
        assert "ble" in types
        assert "nfc" in types

    def test_detect_sensors(self):
        profile = self.analyzer.interpret_text("Board with IMU, GPS, camera")
        types = {p.peripheral_type for p in profile.peripherals}
        assert "imu" in types
        assert "gps" in types
        assert "camera" in types

    def test_detect_flash_mb(self):
        profile = self.analyzer.interpret_text("MCU with 2MB flash")
        assert profile.flash_size == 2 * 1024 * 1024

    def test_detect_ram_kb(self):
        profile = self.analyzer.interpret_text("MCU with 256kb ram")
        assert profile.ram_size == 256 * 1024

    @pytest.mark.parametrize("text, size", [
        ("STM32F407 with 2MB SPI flash", 2 * 1024 * 1024),
        ("board with 16MB QSPI NOR flash", 16 * 1024 * 1024),
        ("MCU with 512KB internal flash", 512 * 1024),
        ("MCU with 1MB of flash", 1024 * 1024),
    ])
    def test_detect_flash_with_memory_kind(self, text, size):
        profile = self.analyzer.interpret_text(text)
        assert profile.flash_size == size

    @pytest.mark.parametrize("text, size", [
        ("MCU with 256KB SRAM", 256 * 1024),
        ("STM32H7 with 2MB flash, 1MB SRAM", 1024 * 1024),
        ("MCU with 64KB internal SRAM", 64 * 1024),
        ("module with 8MB external RAM", 8 * 1024 * 1024),
    ])
    def test_detect_ram_with_memory_kind(self, text, size):
        profile = self.analyzer.interpret_text(text)
        assert profile.ram_size == size

    def test_psram_is_not_ram(self):
        profile = self.analyzer.interpret_text("ESP32 with 4MB flash and 8MB PSRAM")
        assert profile.flash_size == 4 * 1024 * 1024
        assert profile.ram_size == 0

    def test_boot_yaml_uses_spi_flash_size(self, tmp_path):
        import yaml
        from ebuild.eos_ai.eos_config_generator import EosConfigGenerator

        profile = self.analyzer.interpret_text("STM32F407 with 2MB SPI flash")
        path = EosConfigGenerator(str(tmp_path)).generate_boot_yaml(profile)
        boot = yaml.safe_load(path.read_text())["boot"]
        assert boot["flash_size"] == 2 * 1024 * 1024

    @pytest.mark.parametrize("text, base", [
        ("ATSAMD51J19A", "0x00000000"),
        ("STM32F407VG", "0x08000000"),
        ("nRF52840", "0x00000000"),
        ("RP2040", "0x10000000"),
    ])
    def test_boot_yaml_flash_base(self, tmp_path, text, base):
        # SAM D parts map internal flash at 0, as core/eboot's
        # board_samd51.h (SAMD51_FLASH_BASE) does; 0x08000000 is STM32's.
        import yaml
        from ebuild.eos_ai.eos_config_generator import EosConfigGenerator

        profile = self.analyzer.interpret_text(text)
        path = EosConfigGenerator(str(tmp_path)).generate_boot_yaml(profile)
        boot = yaml.safe_load(path.read_text())["boot"]
        assert boot["flash_base"] == base

    def test_board_yaml_uses_sram_size(self, tmp_path):
        import yaml
        from ebuild.eos_ai.eos_config_generator import EosConfigGenerator

        profile = self.analyzer.interpret_text("STM32F407 with 1MB flash, 192KB SRAM")
        path = EosConfigGenerator(str(tmp_path)).generate_board_yaml(profile)
        memory = yaml.safe_load(path.read_text())["board"]["memory"]
        assert memory == {"flash": 1024 * 1024, "ram": 192 * 1024}

    def test_detect_clock(self):
        profile = self.analyzer.interpret_text("System clock 480 MHz")
        assert profile.clock_hz == 480_000_000

    def test_no_mcu_detected(self):
        profile = self.analyzer.interpret_text("Some generic board description")
        assert profile.mcu == ""
        assert profile.confidence == 0.6

    def test_duplicate_peripherals_not_added(self):
        profile = self.analyzer.interpret_text("UART USART serial port")
        uart_count = sum(1 for p in profile.peripherals if p.peripheral_type == "uart")
        assert uart_count == 1

    def test_keyword_aliases(self):
        profile = self.analyzer.interpret_text("RMII ethernet, WLAN wifi, IIC i2c")
        types = {p.peripheral_type for p in profile.peripherals}
        assert "ethernet" in types
        assert "wifi" in types
        assert "i2c" in types

    def test_bom_parsing(self):
        bom = "U1, STM32H7, Microcontroller\nU2, LAN8742A, Ethernet PHY\nU3, BME280, Sensor I2C"
        profile = self.analyzer.interpret_bom(bom)
        assert profile.mcu == "STM32H7"
        assert "bom" in profile.source_files

    def test_generate_prompt(self):
        profile = HardwareProfile(mcu="STM32H7", arch="arm", core="cortex-m7",
                                  vendor="ST", flash_size=2097152, ram_size=1048576)
        profile.peripherals.append(PeripheralInfo(name="UART", peripheral_type="uart"))
        prompt = self.analyzer.generate_prompt(profile)
        assert "STM32H7" in prompt
        assert "cortex-m7" in prompt
        assert "uart" in prompt


@pytest.mark.ebuild
class TestHardwareProfile:
    """Tests for HardwareProfile dataclass."""

    def test_has_peripheral(self):
        profile = HardwareProfile()
        profile.peripherals.append(PeripheralInfo(name="U1", peripheral_type="uart"))
        assert profile.has_peripheral("uart") is True
        assert profile.has_peripheral("UART") is True
        assert profile.has_peripheral("spi") is False

    def test_get_eos_enables(self):
        profile = HardwareProfile()
        profile.peripherals.append(PeripheralInfo(name="U", peripheral_type="uart"))
        profile.peripherals.append(PeripheralInfo(name="S", peripheral_type="spi"))
        profile.peripherals.append(PeripheralInfo(name="B", peripheral_type="ble"))
        enables = profile.get_eos_enables()
        assert enables["EOS_ENABLE_UART"] is True
        assert enables["EOS_ENABLE_SPI"] is True
        assert enables["EOS_ENABLE_BLE"] is True
        assert "EOS_ENABLE_CAN" not in enables

    def test_to_dict(self):
        profile = HardwareProfile(mcu="STM32F4", arch="arm", core="cortex-m4")
        d = profile.to_dict()
        assert d["mcu"] == "STM32F4"
        assert d["arch"] == "arm"
        assert isinstance(d["peripherals"], list)
        assert isinstance(d["eos_enables"], dict)

    def test_empty_profile(self):
        profile = HardwareProfile()
        assert profile.mcu == ""
        assert profile.flash_size == 0
        assert len(profile.peripherals) == 0
        assert profile.confidence == 0.0


@pytest.mark.ebuild
@pytest.mark.integration
class TestEosAIIntegration:
    """Integration tests for the full EoS AI pipeline."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp(prefix="ebuild_test_")

    def teardown_method(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_stm32h7_full_pipeline(self):
        """Full pipeline: text -> analyze -> profile -> enables."""
        analyzer = EosHardwareAnalyzer()
        profile = analyzer.interpret_text(
            "STM32H7 with 2MB flash, 1MB SRAM, 480 MHz, "
            "UART SPI I2C CAN USB Ethernet WiFi BLE PWM ADC watchdog RTC DMA"
        )
        assert profile.mcu == "STM32H7"
        assert profile.flash_size == 2 * 1024 * 1024
        assert profile.clock_hz == 480_000_000
        assert len(profile.peripherals) >= 10
        enables = profile.get_eos_enables()
        assert len(enables) >= 10
        assert "EOS_ENABLE_UART" in enables
        assert "EOS_ENABLE_ETHERNET" in enables

    def test_nrf52_ble_device(self):
        """Minimal BLE device detection."""
        analyzer = EosHardwareAnalyzer()
        profile = analyzer.interpret_text("nRF52 BLE sensor with I2C, 512KB flash, 64 MHz")
        assert profile.mcu == "NRF52"
        assert profile.has_peripheral("ble")
        assert profile.has_peripheral("i2c")
        assert profile.flash_size == 512 * 1024

    def test_unknown_mcu_still_detects_peripherals(self):
        """Even without MCU match, peripherals should be detected."""
        analyzer = EosHardwareAnalyzer()
        profile = analyzer.interpret_text("Custom board with UART, SPI, watchdog")
        assert profile.mcu == ""
        assert profile.has_peripheral("uart")
        assert profile.has_peripheral("spi")
        assert profile.has_peripheral("watchdog")


@pytest.mark.ebuild
class TestBootIntegrator:
    """Tests for EosBootIntegrator pack script generation."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp(prefix="ebuild_boot_test_")

    def teardown_method(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_pack_script_hash_field_matches_digest(self):
        """The struct hash field must size itself to the digest, not hardcode 32."""
        import hashlib
        import struct
        import subprocess
        from ebuild.eos_ai.eos_boot_integrator import EosBootIntegrator

        for algo in ("sha256", "sha512"):
            integrator = EosBootIntegrator(output_dir=self.tmpdir)
            boot = {"image": {"hash_algo": algo}}
            script = integrator._generate_pack_script(boot)

            fw_path = Path(self.tmpdir) / f"test_{algo}.bin"
            out_path = Path(self.tmpdir) / f"test_{algo}.signed.bin"
            fw_path.write_bytes(b"hello world")

            # Extract the python snippet from the generated script and run it
            text = script.read_text()
            # The snippet is between 'python3 -c "' and '" $FIRMWARE $OUTPUT'
            start = text.index('python3 -c "') + len('python3 -c "')
            end = text.index('" $FIRMWARE $OUTPUT')
            snippet = text[start:end]

            result = subprocess.run(
                ["python3", "-c", snippet, str(fw_path), str(out_path)],
                capture_output=True, text=True,
            )
            assert result.returncode == 0, f"{algo}: {result.stderr}"

            packed = out_path.read_bytes()
            digest_len = hashlib.new(algo).digest_size
            # header = magic(4) + version(4) + size(4) + hash(digest_len)
            expected_hdr_len = 4 + 4 + 4 + digest_len
            assert len(packed) == expected_hdr_len + 11, (
                f"{algo}: header + firmware length mismatch: "
                f"expected {expected_hdr_len + 11}, got {len(packed)}"
            )
            # Verify the hash in the header matches
            stored_hash = packed[12 : 12 + digest_len]
            expected_hash = hashlib.new(algo, b"hello world").digest()
            assert stored_hash == expected_hash, (
                f"{algo}: stored hash does not match expected digest"
            )


# Allow running standalone without pytest
if __name__ == "__main__":
    import traceback
    tests = [TestHardwareAnalyzer, TestHardwareProfile, TestEosAIIntegration]
    total = 0
    passed = 0
    failed = 0

    for TestClass in tests:
        instance = TestClass()
        for method_name in dir(instance):
            if method_name.startswith("test_"):
                total += 1
                if hasattr(instance, "setup_method"):
                    instance.setup_method()
                try:
                    getattr(instance, method_name)()
                    passed += 1
                    print(f"  PASS: {TestClass.__name__}.{method_name}")
                except Exception as e:
                    failed += 1
                    print(f"  FAIL: {TestClass.__name__}.{method_name} -- {e}")
                    traceback.print_exc()
                finally:
                    if hasattr(instance, "teardown_method"):
                        instance.teardown_method()

    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed")
    print(f"{'='*50}")
    sys.exit(0 if failed == 0 else 1)
