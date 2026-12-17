# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A bare ``version:`` key in build.yaml means the default version.

YAML loads ``version:`` with no value as None. load_config() only fell back
to "0.0.0" when the key was absent, then took ``str()`` of the None, so the
project's version became the text "None": ``ebuild build`` printed
"Project: demo vNone" and ``ebuild package`` stamped "None" into the image.
"""

import pytest

from ebuild.core.config import load_config


@pytest.mark.parametrize(
    "text",
    [
        "project:\n  name: demo\n  version:\n",
        "name: demo\nversion:\n",
    ],
    ids=["project-section", "flat"],
)
def test_a_blank_version_is_the_default_version(tmp_path, text):
    path = tmp_path / "build.yaml"
    path.write_text(text, encoding="utf-8")

    assert load_config(path).version == "0.0.0"


def test_a_written_version_is_kept(tmp_path):
    path = tmp_path / "build.yaml"
    path.write_text("project:\n  name: demo\n  version: '1.2.3'\n", encoding="utf-8")

    assert load_config(path).version == "1.2.3"
