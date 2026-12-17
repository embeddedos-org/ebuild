# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Eagle packages must come from the library a part names, URN included.

An Eagle 9 schematic can carry two libraries with the same name, told apart
by their ``urn``; each part names its library in ``library`` and
``library_urn``. The package map was keyed by library name only, so the
library read last overwrote the other's devices and parts from the first
library got the second library's package.
"""

from ebuild.eos_ai.eagle_parser import EagleComponent, EagleParser

_SCHEMATIC = """<?xml version="1.0" encoding="utf-8"?>
<eagle version="9.6.2">
  <drawing>
    <schematic>
      <libraries>
        <library name="rcl" urn="urn:adsk.eagle:library:334">
          <devicesets>
            <deviceset name="R-EU_">
              <devices>
                <device name="R0603" package="R0603"/>
              </devices>
            </deviceset>
          </devicesets>
        </library>
        <library name="rcl" urn="urn:adsk.eagle:library:999">
          <devicesets>
            <deviceset name="R-EU_">
              <devices>
                <device name="R0603" package="R0603_HAND"/>
              </devices>
            </deviceset>
          </devicesets>
        </library>
      </libraries>
      <parts>
        <part name="R1" library="rcl" library_urn="urn:adsk.eagle:library:334"
              deviceset="R-EU_" device="R0603" value="10k"/>
        <part name="R2" library="rcl" library_urn="urn:adsk.eagle:library:999"
              deviceset="R-EU_" device="R0603" value="4k7"/>
      </parts>
    </schematic>
  </drawing>
</eagle>
"""

_SCHEMATIC_NO_URN = """<?xml version="1.0" encoding="utf-8"?>
<eagle version="7.7.0">
  <drawing>
    <schematic>
      <libraries>
        <library name="rcl">
          <devicesets>
            <deviceset name="R-EU_">
              <devices>
                <device name="R0603" package="R0603"/>
              </devices>
            </deviceset>
          </devicesets>
        </library>
      </libraries>
      <parts>
        <part name="R1" library="rcl" deviceset="R-EU_" device="R0603" value="10k"/>
      </parts>
    </schematic>
  </drawing>
</eagle>
"""


def test_same_named_libraries_resolve_by_urn(tmp_path):
    sch = tmp_path / "board.sch"
    sch.write_text(_SCHEMATIC, encoding="utf-8")

    result = EagleParser().parse(str(sch))

    assert result.errors == []
    assert result.find_component("R1").package == "R0603"
    assert result.find_component("R2").package == "R0603_HAND"


def test_library_without_urn_still_resolves(tmp_path):
    sch = tmp_path / "old.sch"
    sch.write_text(_SCHEMATIC_NO_URN, encoding="utf-8")

    result = EagleParser().parse(str(sch))

    assert result.find_component("R1").package == "R0603"


def _library(urn_attr, package):
    return f"""
        <library name="rcl"{urn_attr}>
          <devicesets>
            <deviceset name="R-EU_">
              <devices>
                <device name="R0603" package="{package}"/>
              </devices>
            </deviceset>
          </devicesets>
        </library>"""


def _schematic(libraries, part_urn_attr):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<eagle version="9.6.2">
  <drawing>
    <schematic>
      <libraries>{libraries}
      </libraries>
      <parts>
        <part name="R1" library="rcl"{part_urn_attr}
              deviceset="R-EU_" device="R0603" value="10k"/>
      </parts>
    </schematic>
  </drawing>
</eagle>
"""


def _parse(tmp_path, text):
    sch = tmp_path / "mixed.sch"
    sch.write_text(text, encoding="utf-8")
    return EagleParser().parse(str(sch))


def test_part_urn_with_unique_library_lacking_urn_falls_back_to_name(tmp_path):
    text = _schematic(_library("", "R0603"),
                      ' library_urn="urn:adsk.eagle:library:334"')

    assert _parse(tmp_path, text).find_component("R1").package == "R0603"


def test_library_urn_with_part_lacking_urn_falls_back_to_name(tmp_path):
    text = _schematic(_library(' urn="urn:adsk.eagle:library:334"', "R0603"), "")

    assert _parse(tmp_path, text).find_component("R1").package == "R0603"


def test_no_name_fallback_when_library_name_is_ambiguous(tmp_path):
    libraries = (_library(' urn="urn:adsk.eagle:library:334"', "R0603")
                 + _library(' urn="urn:adsk.eagle:library:999"', "R0603_HAND"))
    text = _schematic(libraries, "")

    assert _parse(tmp_path, text).find_component("R1").package == ""


def test_library_urn_is_last_field_so_positional_args_keep_meaning():
    comp = EagleComponent("R1", "10k", "rcl", "R-EU_", "R0603", "R0603")

    assert comp.deviceset == "R-EU_"
    assert comp.device == "R0603"
    assert comp.package == "R0603"
    assert comp.library_urn == ""
