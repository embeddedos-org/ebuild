# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ComponentDB.search must find parts written with dot or slash separators.

The search regex only stripped hyphens and underscores between alphanumerics,
so part numbers written with dots (``MPU.6050``), slashes (``BNO.055``) or
other non-hyphen punctuation were silently missed. The normalised keys have
all punctuation removed, so the text normalisation must strip the same
characters to allow the substring match to succeed.
"""

import pytest

from ebuild.eos_ai.component_db import ComponentDB


@pytest.mark.parametrize("text, part", [
    ("U4 MPU.6050 6-axis IMU", "MPU6050"),
    ("BMP.280 pressure sensor", "BMP280"),
    ("SSD1306 or SH.1106 OLED", "SSD1306"),
])
def test_dot_separated_part_numbers_are_found(text, part):
    assert part in [info.part for info in ComponentDB().search(text)]


def test_hyphen_and_underscore_still_work():
    db = ComponentDB()
    assert "MPU6050" in [i.part for i in db.search("MPU-6050 IMU")]
    assert "HCSR04" in [i.part for i in db.search("HC_SR04 ranger")]


def test_spaces_between_words_do_not_join():
    db = ComponentDB()
    results = db.search("temperature data bus monitor")
    parts = [i.part for i in results]
    assert "MPU6050" not in parts
