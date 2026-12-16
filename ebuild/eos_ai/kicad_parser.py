# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""KiCad Schematic Parser — proper S-expression parsing for .kicad_sch files.

Parses KiCad 6/7/8 schematic files to extract:
- Component symbols (reference, value, footprint, library)
- Net connectivity (which pins connect to which nets)
- Pin assignments (MCU pin → peripheral mapping)
- Wire connections between components

Usage:
    from ebuild.eos_ai.kicad_parser import KiCadParser

    parser = KiCadParser()
    result = parser.parse("my_design.kicad_sch")
    for comp in result.components:
        print(f"{comp.reference}: {comp.value} ({comp.footprint})")
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class KiCadPin:
    """A pin on a component symbol."""
    number: str
    name: str
    net: str = ""
    pin_type: str = ""
    position: Tuple[float, float] = (0.0, 0.0)


@dataclass
class KiCadComponent:
    """A component instance in the schematic."""
    reference: str
    value: str
    footprint: str = ""
    lib_id: str = ""
    position: Tuple[float, float] = (0.0, 0.0)
    pins: List[KiCadPin] = field(default_factory=list)
    properties: Dict[str, str] = field(default_factory=dict)

    @property
    def is_mcu(self) -> bool:
        val = self.value.lower()
        mcu_indicators = [
            "stm32", "nrf52", "esp32", "samd", "rp2040", "pic32",
            "atmega", "attiny", "msp430", "lpc", "imx", "sam",
            "efm32", "cc26", "cc13", "cy8c", "psoc",
        ]
        return any(m in val for m in mcu_indicators)


@dataclass
class KiCadNet:
    """A named electrical net connecting component pins."""
    name: str
    pins: List[Tuple[str, str]] = field(default_factory=list)


@dataclass
class KiCadWire:
    """A wire segment in the schematic."""
    start: Tuple[float, float]
    end: Tuple[float, float]


@dataclass
class KiCadParseResult:
    """Complete parse result from a KiCad schematic."""
    components: List[KiCadComponent] = field(default_factory=list)
    nets: List[KiCadNet] = field(default_factory=list)
    wires: List[KiCadWire] = field(default_factory=list)
    version: str = ""
    title: str = ""
    errors: List[str] = field(default_factory=list)

    def find_component(self, reference: str) -> Optional[KiCadComponent]:
        for c in self.components:
            if c.reference == reference:
                return c
        return None

    def find_mcu(self) -> Optional[KiCadComponent]:
        for c in self.components:
            if c.is_mcu:
                return c
        return None

    def get_nets_for_component(self, reference: str) -> List[KiCadNet]:
        result = []
        for net in self.nets:
            for ref, _ in net.pins:
                if ref == reference:
                    result.append(net)
                    break
        return result


class SExprParser:
    """Minimal S-expression parser for KiCad file format.

    KiCad files use a Lisp-like S-expression syntax:
        (kicad_sch (version 20230121) (generator eeschema)
          (symbol (lib_id "Device:R") (at 100 50 0)
            (property "Reference" "R1" ...)
          )
        )
    """

    def __init__(self, text: str):
        self._text = text
        self._pos = 0
        self._len = len(text)

    def parse(self) -> Any:
        self._skip_whitespace()
        if self._pos >= self._len:
            return None
        return self._parse_element()

    def _parse_element(self) -> Any:
        self._skip_whitespace()
        if self._pos >= self._len:
            return None

        ch = self._text[self._pos]

        if ch == '(':
            return self._parse_list()
        elif ch == '"':
            return self._parse_string()
        else:
            return self._parse_atom()

    def _parse_list(self) -> List[Any]:
        self._pos += 1  # skip '('
        items: List[Any] = []
        while self._pos < self._len:
            self._skip_whitespace()
            if self._pos >= self._len:
                break
            if self._text[self._pos] == ')':
                self._pos += 1
                return items
            items.append(self._parse_element())
        return items

    def _parse_string(self) -> str:
        self._pos += 1  # skip opening '"'
        start = self._pos
        while self._pos < self._len:
            ch = self._text[self._pos]
            if ch == '\\' and self._pos + 1 < self._len:
                self._pos += 2
                continue
            if ch == '"':
                result = self._text[start:self._pos]
                self._pos += 1
                return _unescape(result)
            self._pos += 1
        return _unescape(self._text[start:])

    def _parse_atom(self) -> str:
        start = self._pos
        while self._pos < self._len:
            ch = self._text[self._pos]
            if ch in ' \t\n\r()':
                break
            self._pos += 1
        return self._text[start:self._pos]

    def _skip_whitespace(self) -> None:
        while self._pos < self._len and self._text[self._pos] in ' \t\n\r':
            self._pos += 1


#: Single-character escapes, as KiCad's DSNLEXER::NextTok() decodes them
#: (common/dsnlexer.cpp, non-specctra mode).
_SIMPLE_ESCAPES = {
    '"': '"',
    "\\": "\\",
    "a": "\x07",
    "b": "\x08",
    "f": "\x0c",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\x0b",
}

_HEX_DIGITS = "0123456789abcdefABCDEF"
_OCTAL_DIGITS = "01234567"


def _unescape(raw: str) -> str:
    """Undo KiCad's string escaping.

    Follows KiCad's own lexer (``DSNLEXER::NextTok``, non-specctra mode)
    rather than a general "drop the backslash" rule:

    * ``\\"`` ``\\\\`` ``\\a`` ``\\b`` ``\\f`` ``\\n`` ``\\r`` ``\\t`` ``\\v``
      decode to their usual characters.
    * ``\\xHH`` decodes 1-2 hex digits; ``\\x`` with none following is a
      literal ``x``, as KiCad's "goofed hex escape sequence" branch does.
    * ``\\NNN`` decodes 1-3 octal digits.
    * Anything else keeps its backslash. KiCad's ``default:`` branch falls
      through to the octal reader and, finding no octal digit, emits ``\\``
      and re-reads the character. This is what stops a Windows path in a
      schematic field -- ``C:\\parts\\manual.pdf`` written without doubled
      backslashes -- from being silently flattened to ``C:partsmanual.pdf``.
    """
    if "\\" not in raw:
        return raw

    out: List[str] = []
    i = 0
    end = len(raw)
    while i < end:
        char = raw[i]
        if char != "\\":
            out.append(char)
            i += 1
            continue

        i += 1
        if i >= end:
            # Trailing backslash. KiCad reaches its unterminated-string
            # path here; keep the character rather than drop it silently.
            out.append("\\")
            break

        nxt = raw[i]
        if nxt in _SIMPLE_ESCAPES:
            out.append(_SIMPLE_ESCAPES[nxt])
            i += 1
            continue

        if nxt == "x":
            i += 1
            digits = ""
            while len(digits) < 2 and i < end and raw[i] in _HEX_DIGITS:
                digits += raw[i]
                i += 1
            out.append(chr(int(digits, 16)) if digits else "x")
            continue

        digits = ""
        while len(digits) < 3 and i < end and raw[i] in _OCTAL_DIGITS:
            digits += raw[i]
            i += 1
        # No octal digit: emit the backslash and leave `i` on the character,
        # so the next pass copies it verbatim. The pair is preserved.
        out.append(chr(int(digits, 8)) if digits else "\\")

    return "".join(out)


def _find_nodes(tree: List, tag: str) -> List[List]:
    """Find all child nodes with a given tag in an S-expression tree."""
    results = []
    if not isinstance(tree, list):
        return results
    for item in tree:
        if isinstance(item, list) and len(item) > 0 and item[0] == tag:
            results.append(item)
    return results


def _find_node(tree: List, tag: str) -> Optional[List]:
    nodes = _find_nodes(tree, tag)
    return nodes[0] if nodes else None


def _get_property(node: List, name: str) -> str:
    """Get a property value from a symbol node."""
    for item in node:
        if isinstance(item, list) and len(item) >= 3:
            if item[0] == "property" and item[1] == name:
                return str(item[2])
    return ""


def _get_at(node: List) -> Tuple[float, float]:
    """Extract (x, y) position from an 'at' node."""
    at = _find_node(node, "at")
    if at and len(at) >= 3:
        try:
            return (float(at[1]), float(at[2]))
        except (ValueError, TypeError):
            pass
    return (0.0, 0.0)


def _library_pins(tree: List) -> Dict[str, List[Tuple[int, KiCadPin]]]:
    """Map each ``lib_symbols`` entry to its pins as ``(unit, pin)``.

    The sub-symbols are named ``<name>_<unit>_<body style>``; unit 0 is shared
    by every unit. Pin positions are in library coordinates, where y points up.
    """
    library: Dict[str, List[Tuple[int, KiCadPin]]] = {}
    for symbol in _find_nodes(_find_node(tree, "lib_symbols") or [], "symbol"):
        if len(symbol) < 2:
            continue
        pins = library.setdefault(str(symbol[1]), [])
        for body in _find_nodes(symbol, "symbol"):
            name_parts = str(body[1]).rsplit("_", 2) if len(body) >= 2 else []
            unit = int(name_parts[1]) if len(name_parts) == 3 and name_parts[1].isdigit() else 0
            for node in _find_nodes(body, "pin"):
                number = _find_node(node, "number") or []
                name = _find_node(node, "name") or []
                if len(number) < 2:
                    continue
                text = str(name[1]) if len(name) >= 2 else ""
                pins.append((unit, KiCadPin(
                    number=str(number[1]),
                    name="" if text == "~" else text,  # "~" is KiCad's empty name
                    pin_type=str(node[1]) if len(node) >= 2 else "",
                    position=_get_at(node),
                )))
    return library


def _place_pin(symbol: List, pin: Tuple[float, float]) -> Tuple[float, float]:
    """Convert a library pin position to sheet coordinates for a placed symbol.

    Sheet y points down. A symbol is rotated counter-clockwise by the angle in
    its ``at`` node and then, if it has a ``mirror`` node, flipped about that
    axis of the sheet.
    """
    at = _find_node(symbol, "at") or []
    try:
        angle = math.radians(float(at[3])) if len(at) >= 4 else 0.0
    except (ValueError, TypeError):
        angle = 0.0
    x, y = pin[0], -pin[1]
    x, y = (
        x * math.cos(angle) + y * math.sin(angle),
        y * math.cos(angle) - x * math.sin(angle),
    )
    mirror = _find_node(symbol, "mirror") or []
    if "x" in mirror[1:]:
        y = -y
    if "y" in mirror[1:]:
        x = -x
    origin = _get_at(symbol)
    return (round(origin[0] + x, 4), round(origin[1] + y, 4))


class KiCadParser:
    """Parser for KiCad 6/7/8 schematic files (.kicad_sch).

    Extracts components, nets, wires, and pin assignments using
    proper S-expression parsing of the KiCad file format.
    """

    def parse(self, filepath: str) -> KiCadParseResult:
        """Parse a .kicad_sch file and return structured data."""
        result = KiCadParseResult()
        path = Path(filepath)

        if not path.exists():
            result.errors.append(f"File not found: {filepath}")
            return result

        if not path.suffix.lower() == ".kicad_sch":
            result.errors.append(f"Not a KiCad schematic: {filepath}")
            return result

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            result.errors.append(f"Failed to read file: {e}")
            return result

        try:
            parser = SExprParser(content)
            tree = parser.parse()
        except Exception as e:
            result.errors.append(f"S-expression parse error: {e}")
            return result

        if not isinstance(tree, list) or not tree:
            result.errors.append("Empty or invalid schematic")
            return result

        if tree[0] != "kicad_sch":
            result.errors.append(f"Not a kicad_sch file, got: {tree[0]}")
            return result

        # Extract version
        ver_node = _find_node(tree, "version")
        if ver_node and len(ver_node) >= 2:
            result.version = str(ver_node[1])

        # Extract title block
        title_block = _find_node(tree, "title_block")
        if title_block:
            title_node = _find_node(title_block, "title")
            if title_node and len(title_node) >= 2:
                result.title = str(title_node[1])

        # Extract symbol instances (components)
        self._extract_symbols(tree, result)

        # Extract wires
        self._extract_wires(tree, result)

        # Build net connectivity from labels and global labels
        self._extract_nets(tree, result)

        return result

    def _extract_symbols(self, tree: List, result: KiCadParseResult) -> None:
        """Extract component symbols from the schematic tree."""
        library = _library_pins(tree)

        for item in tree:
            if not isinstance(item, list) or len(item) < 2:
                continue
            if item[0] != "symbol":
                continue

            # Skip library symbol definitions (they have nested 'symbol' with lib_id pattern)
            lib_id_node = _find_node(item, "lib_id")
            if not lib_id_node:
                continue

            lib_id = str(lib_id_node[1]) if len(lib_id_node) >= 2 else ""

            reference = _get_property(item, "Reference")
            value = _get_property(item, "Value")
            footprint = _get_property(item, "Footprint")
            position = _get_at(item)

            if not reference or reference.startswith("#"):
                continue

            comp = KiCadComponent(
                reference=reference,
                value=value,
                footprint=footprint,
                lib_id=lib_id,
                position=position,
            )

            # Extract additional properties
            for prop_node in _find_nodes(item, "property"):
                if len(prop_node) >= 3:
                    pname = str(prop_node[1])
                    pval = str(prop_node[2])
                    if pname not in ("Reference", "Value", "Footprint"):
                        comp.properties[pname] = pval

            comp.pins = self._extract_pins(item, lib_id, library)

            result.components.append(comp)

    def _extract_pins(
        self,
        symbol: List,
        lib_id: str,
        library: Dict[str, List[Tuple[int, KiCadPin]]],
    ) -> List[KiCadPin]:
        """Return the pins of a placed symbol.

        A placed symbol only lists ``(pin "<number>" (uuid ...))``. The name,
        type and position come from its ``lib_symbols`` entry.
        """
        lib_name = _find_node(symbol, "lib_name") or []
        unit_node = _find_node(symbol, "unit") or []
        unit = str(unit_node[1]) if len(unit_node) >= 2 else "1"
        defined = library.get(str(lib_name[1]) if len(lib_name) >= 2 else lib_id, [])

        pins = []
        for pin_node in _find_nodes(symbol, "pin"):
            if len(pin_node) < 2:
                continue
            number = str(pin_node[1])
            matches = [(u, p) for u, p in defined if p.number == number]
            if not matches:
                named = len(pin_node) >= 3 and not isinstance(pin_node[2], list)
                pins.append(KiCadPin(
                    number=number,
                    name=str(pin_node[2]) if named else "",
                    position=_get_at(pin_node),
                ))
                continue

            alternate = _find_node(pin_node, "alternate") or []
            for pin_unit, lib_pin in matches:
                # A pin of another unit belongs to that unit's placed symbol.
                if pin_unit == 0 or str(pin_unit) == unit:
                    pins.append(KiCadPin(
                        number=number,
                        name=str(alternate[1]) if len(alternate) >= 2 else lib_pin.name,
                        pin_type=lib_pin.pin_type,
                        position=_place_pin(symbol, lib_pin.position),
                    ))
                    break
        return pins

    def _extract_wires(self, tree: List, result: KiCadParseResult) -> None:
        """Extract wire segments."""
        for item in tree:
            if not isinstance(item, list) or item[0] != "wire":
                continue
            pts = _find_node(item, "pts")
            if pts and len(pts) >= 3:
                xy_nodes = _find_nodes(pts, "xy")
                if len(xy_nodes) >= 2:
                    try:
                        start = (float(xy_nodes[0][1]), float(xy_nodes[0][2]))
                        end = (float(xy_nodes[1][1]), float(xy_nodes[1][2]))
                        result.wires.append(KiCadWire(start=start, end=end))
                    except (ValueError, TypeError, IndexError):
                        pass

    def _extract_nets(self, tree: List, result: KiCadParseResult) -> None:
        """Extract net labels and global labels to build connectivity."""
        net_map: Dict[str, KiCadNet] = {}

        # Find net labels (local)
        for item in tree:
            if not isinstance(item, list):
                continue
            if item[0] in ("label", "global_label", "hierarchical_label"):
                if len(item) >= 2:
                    net_name = str(item[1])
                    if net_name not in net_map:
                        net_map[net_name] = KiCadNet(name=net_name)

        # Match labels to nearby component pins by position proximity
        label_positions: List[Tuple[str, Tuple[float, float]]] = []
        for item in tree:
            if not isinstance(item, list):
                continue
            if item[0] in ("label", "global_label", "hierarchical_label"):
                name = str(item[1]) if len(item) >= 2 else ""
                pos = _get_at(item)
                if name:
                    label_positions.append((name, pos))

        # For each component pin, check if any label is at the same position
        for comp in result.components:
            for pin in comp.pins:
                for label_name, label_pos in label_positions:
                    dx = abs(pin.position[0] - label_pos[0])
                    dy = abs(pin.position[1] - label_pos[1])
                    if dx < 2.0 and dy < 2.0:
                        pin.net = label_name
                        if label_name in net_map:
                            net_map[label_name].pins.append(
                                (comp.reference, pin.number)
                            )

        result.nets = list(net_map.values())

    def infer_peripheral_connections(
        self, result: KiCadParseResult
    ) -> Dict[str, List[str]]:
        """Infer which peripherals connect to which MCU pins based on nets.

        Returns a dict like:
            {"I2C_SDA": ["U1.PB7", "U2.SDA"],
             "SPI_MOSI": ["U1.PA7", "U3.MOSI"]}
        """
        connections: Dict[str, List[str]] = {}
        peripheral_net_patterns = [
            (r"(?i)sda|i2c.*sda", "I2C_SDA"),
            # "scl" is a substring of an SPI "SCLK"; leave that to SPI_SCK.
            (r"(?i)scl(?!k)|i2c.*scl", "I2C_SCL"),
            (r"(?i)mosi|spi.*mosi", "SPI_MOSI"),
            (r"(?i)miso|spi.*miso", "SPI_MISO"),
            (r"(?i)sck|sclk|spi.*clk", "SPI_SCK"),
            (r"(?i)(?:uart|usart).*tx", "UART_TX"),
            (r"(?i)(?:uart|usart).*rx", "UART_RX"),
            (r"(?i)can.*h", "CAN_H"),
            (r"(?i)can.*l", "CAN_L"),
        ]

        for net in result.nets:
            for pattern, bus_name in peripheral_net_patterns:
                if re.search(pattern, net.name):
                    pin_strs = [f"{ref}.{pin}" for ref, pin in net.pins]
                    if pin_strs:
                        connections.setdefault(bus_name, []).extend(pin_strs)
                    break

        return connections
