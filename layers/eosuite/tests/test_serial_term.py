# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Unit tests for serial port detection.
"""
import sys
import pytest

tk = pytest.importorskip("tkinter")


class TestSerialPortDetection:
    def test_detect_returns_list(self):
        from gui.apps.serial_term import detect_serial_ports
        ports = detect_serial_ports()
        assert isinstance(ports, list)

    def test_detect_returns_strings(self):
        from gui.apps.serial_term import detect_serial_ports
        ports = detect_serial_ports()
        for port in ports:
            assert isinstance(port, str)

    def test_baud_rates_defined(self):
        from gui.apps.serial_term import BAUD_RATES
        assert isinstance(BAUD_RATES, list)
        assert "9600" in BAUD_RATES
        assert "115200" in BAUD_RATES

    def test_windows_port_format(self):
        if sys.platform != "win32":
            pytest.skip("Windows-only test")
        from gui.apps.serial_term import detect_serial_ports
        ports = detect_serial_ports()
        for port in ports:
            assert port.startswith("COM")


@pytest.mark.gui
class TestRefreshPorts:
    """The refresh button next to the port list."""

    @pytest.fixture
    def dialog(self, tk_root, monkeypatch):
        import gui.apps.serial_term as serial_term

        self.connected = ["/dev/ttyUSB0", "/dev/ttyUSB1"]
        monkeypatch.setattr(
            serial_term, "detect_serial_ports", lambda: list(self.connected))
        # A grab needs a visible window, and the test root is hidden.
        monkeypatch.setattr(serial_term.SerialDialog, "grab_set", lambda self: None)
        app = type("App", (), {
            "theme": type("T", (), {"colors": {"bg": "#1e1e1e"}})()})()
        dialog = serial_term.SerialDialog(tk_root, app)
        yield dialog
        dialog.destroy()

    @staticmethod
    def _walk(widget):
        for child in widget.winfo_children():
            yield child
            yield from TestRefreshPorts._walk(child)

    def _listed(self, dialog):
        """The ports in the drop-down list that is bound to the port variable."""
        (combo,) = [
            w for w in self._walk(dialog)
            if w.winfo_class() == "TCombobox"
            and str(w.cget("textvariable")) == str(dialog.port_var)]
        return list(combo.cget("values"))

    def _press_refresh(self, dialog):
        (button,) = [
            w for w in self._walk(dialog)
            if w.winfo_class() == "TButton" and w.cget("text") == "↻"]
        button.invoke()

    def test_new_port_is_in_the_list(self, dialog):
        self.connected.append("/dev/ttyUSB2")
        self._press_refresh(dialog)
        assert self._listed(dialog) == ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyUSB2"]

    def test_removed_port_is_not_in_the_list(self, dialog):
        self.connected.remove("/dev/ttyUSB1")
        self._press_refresh(dialog)
        assert self._listed(dialog) == ["/dev/ttyUSB0"]

    def test_chosen_port_is_kept(self, dialog):
        dialog.port_var.set("/dev/ttyUSB1")
        self.connected.append("/dev/ttyUSB2")
        self._press_refresh(dialog)
        assert dialog.port_var.get() == "/dev/ttyUSB1"

    def test_first_port_is_chosen_when_the_chosen_one_is_gone(self, dialog):
        dialog.port_var.set("/dev/ttyUSB1")
        self.connected.remove("/dev/ttyUSB1")
        self._press_refresh(dialog)
        assert dialog.port_var.get() == "/dev/ttyUSB0"
