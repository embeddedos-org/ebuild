import pytest
import yaml

from ebuild.core.config import ConfigError, load_config


def write_config(tmp_path, data):
    config_path = tmp_path / "build.yaml"
    config_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return config_path


@pytest.mark.parametrize("invalid_target", ["app", 42, None])
def test_target_definition_must_be_mapping(tmp_path, invalid_target):
    path = write_config(
        tmp_path,
        {"project": {"name": "demo"}, "targets": [invalid_target]},
    )

    with pytest.raises(ConfigError, match="expected a YAML mapping"):
        load_config(path)


@pytest.mark.parametrize("field_name", [
    "sources", "includes", "cflags", "ldflags", "defines", "depends", "uses"
])
def test_target_collection_fields_must_be_lists(tmp_path, field_name):
    target = {"name": "app", "type": "executable", "sources": ["main.c"]}
    target[field_name] = "not-a-list"
    path = write_config(
        tmp_path,
        {"project": {"name": "demo"}, "targets": [target]},
    )

    with pytest.raises(ConfigError, match=rf"field '{field_name}' must be a list"):
        load_config(path)


def test_target_collection_items_must_be_strings(tmp_path):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "demo"},
            "targets": [
                {"name": "app", "type": "executable", "sources": ["main.c", 7]}
            ],
        },
    )

    with pytest.raises(ConfigError, match="must contain only strings"):
        load_config(path)


def test_backend_config_must_be_mapping(tmp_path):
    path = write_config(
        tmp_path,
        {"project": {"name": "demo"}, "backend_config": ["invalid"]},
    )

    with pytest.raises(ConfigError, match="'backend_config' must be a mapping"):
        load_config(path)


def test_toolchain_must_be_mapping(tmp_path):
    path = write_config(
        tmp_path,
        {"project": {"name": "demo"}, "toolchain": "arm-none-eabi"},
    )

    with pytest.raises(ConfigError, match="'toolchain' must be a mapping"):
        load_config(path)


@pytest.mark.parametrize("field_name", ["extra_cflags", "extra_ldflags"])
def test_toolchain_extra_flag_fields_must_be_lists(tmp_path, field_name):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "demo"},
            "toolchain": {
                "compiler": "arm-none-eabi",
                field_name: "-mcpu=cortex-m4",
            },
        },
    )

    with pytest.raises(
        ConfigError,
        match=rf"'toolchain\.{field_name}' must be a list",
    ):
        load_config(path)


@pytest.mark.parametrize("field_name", ["extra_cflags", "extra_ldflags"])
def test_toolchain_extra_flag_fields_must_contain_only_strings(
    tmp_path,
    field_name,
):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "demo"},
            "toolchain": {
                "compiler": "arm-none-eabi",
                field_name: ["-mcpu=cortex-m4", 7],
            },
        },
    )

    with pytest.raises(
        ConfigError,
        match=rf"'toolchain\.{field_name}' must contain only strings",
    ):
        load_config(path)


def test_toolchain_mapping_is_parsed(tmp_path):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "demo"},
            "toolchain": {
                "compiler": "arm-none-eabi",
                "arch": "arm",
                "prefix": "arm-none-eabi-",
                "sysroot": "/opt/arm-none-eabi",
                "extra_cflags": ["-mcpu=cortex-m4"],
                "extra_ldflags": ["--specs=nosys.specs"],
            },
        },
    )

    config = load_config(path)

    assert config.toolchain is not None
    assert config.toolchain.compiler == "arm-none-eabi"
    assert config.toolchain.arch == "arm"
    assert config.toolchain.prefix == "arm-none-eabi-"
    assert config.toolchain.sysroot == "/opt/arm-none-eabi"
    assert config.toolchain.extra_cflags == ["-mcpu=cortex-m4"]
    assert config.toolchain.extra_ldflags == ["--specs=nosys.specs"]


def test_system_section_does_not_select_system_backend(tmp_path):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "system-app"},
            "targets": [
                {"name": "app", "type": "executable", "sources": ["main.c"]}
            ],
            "system": {
                "hostname": "eos-device",
                "image_format": "ext4",
            },
        },
    )

    config = load_config(path)

    assert config.backend == "auto"
    assert config.backend_config == {}
    assert config.system_config == {
        "hostname": "eos-device",
        "image_format": "ext4",
    }


def test_system_section_does_not_override_explicit_backend(tmp_path):
    path = write_config(
        tmp_path,
        {
            "project": {"name": "cmake-system-app"},
            "backend": "cmake",
            "cmake": {"defines": {"BUILD_TESTS": "ON"}},
            "system": {"hostname": "eos-device"},
        },
    )

    config = load_config(path)

    assert config.backend == "cmake"
    assert config.backend_config == {"defines": {"BUILD_TESTS": "ON"}}
    assert config.system_config == {"hostname": "eos-device"}


def test_system_config_must_be_mapping(tmp_path):
    path = write_config(
        tmp_path,
        {"project": {"name": "demo"}, "system": ["invalid"]},
    )

    with pytest.raises(ConfigError, match="'system' must be a mapping"):
        load_config(path)


def test_duplicate_target_names_are_all_reported(tmp_path):
    target = {"type": "executable", "sources": ["main.c"]}
    path = write_config(tmp_path, {
        "project": {"name": "demo"},
        "targets": [
            dict(target, name="b"), dict(target, name="a"),
            dict(target, name="b"), dict(target, name="a"),
            dict(target, name="c"), dict(target, name="b"),
        ],
    })

    with pytest.raises(ConfigError, match=r"duplicate target name\(s\): a, b$"):
        load_config(path)


# load_config parses with libyaml when PyYAML has it, and re-parses failures
# with the pure-Python SafeLoader so users keep its error messages. libyaml
# alone words these differently ("found undefined alias", without the name;
# "did not find expected ',' or '}'").
@pytest.mark.parametrize("text, message", [
    (
        "project:\n  name: demo\ntargets: *missing\n",
        "(line 3, column 10): found undefined alias 'missing'",
    ),
    (
        "project: {name: demo\n",
        "(line 2, column 1): expected ',' or '}', but got '<stream end>'",
    ),
])
def test_malformed_yaml_keeps_the_pure_python_error_message(tmp_path, text, message):
    path = tmp_path / "build.yaml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ConfigError) as excinfo:
        load_config(path)
    assert str(excinfo.value) == f"Invalid YAML in {path} {message}"


@pytest.mark.skipif(not getattr(yaml, "__with_libyaml__", False),
                    reason="PyYAML was built without libyaml")
def test_libyaml_loader_is_used_when_available():
    from ebuild.core import config

    assert config._FAST_SAFE_LOADER is yaml.CSafeLoader


_ANCHORS_AND_SCALARS = """\
base: &base {type: executable, sources: [a.c, 'b.c', "c.c"]}
project: {name: demo, version: 1.10}
targets:
  - <<: *base
    name: x
    defines: [X=yes, Y=0o17, 'Z=~']
  - {<<: *base, name: y, depends: [x]}
"""


def test_config_is_identical_with_and_without_libyaml(tmp_path, monkeypatch):
    from ebuild.core import config

    path = tmp_path / "build.yaml"
    path.write_text(_ANCHORS_AND_SCALARS, encoding="utf-8")
    fast = load_config(path)

    monkeypatch.setattr(config, "_FAST_SAFE_LOADER", yaml.SafeLoader)
    assert load_config(path) == fast
    assert fast.version == "1.1"
    assert [t.name for t in fast.targets] == ["x", "y"]
    assert fast.targets[1].sources == ["a.c", "b.c", "c.c"]


def test_malformed_yaml_is_reported_without_libyaml(tmp_path, monkeypatch):
    from ebuild.core import config

    monkeypatch.setattr(config, "_FAST_SAFE_LOADER", yaml.SafeLoader)
    path = tmp_path / "build.yaml"
    path.write_text("project:\n  name: demo\ntargets: *missing\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="found undefined alias 'missing'"):
        load_config(path)
