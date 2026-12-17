# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Eagle packages must come from the library a part names, URN included.

An Eagle 9 schematic can carry two libraries with the same name, told apart
by their ``urn``; each part names its library in ``library`` and
``library_urn``. The package map was keyed by library name only, so the
library read last overwrote the other's devices and parts from the first
library got the second library's package.
"""

from ebuild.eos_ai.eagle_parser import EagleParser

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
