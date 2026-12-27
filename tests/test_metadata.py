"""metadata.txt and package files as plugins.qgis.org validates them on upload."""

import configparser
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "gisdeploy")
# PLUGIN_REQUIRED_METADATA in the validator of plugins.qgis.org (QGIS-Plugins-Website,
# qgis-app/plugins/validator.py).
REQUIRED = ("name", "description", "version", "qgisMinimumVersion", "author", "email", "about", "tracker",
            "repository")


def _metadata():
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str  # QGIS keys are case-sensitive
    with open(os.path.join(ROOT, "metadata.txt"), encoding="utf-8") as handle:
        parser.read_file(handle)
    return parser["general"]


def _version(value):
    return tuple(int(part) for part in value.split("."))


def test_required_fields_present():
    general = _metadata()
    for key in REQUIRED + ("homepage", "tags", "icon", "changelog"):
        assert general.get(key, "").strip(), key
    assert "/" not in general["author"]  # the validator refuses slashes in the author name


def test_metadata_parses_the_way_the_repository_reads_it():
    # The server uses ConfigParser with its default interpolation, so a stray "%"
    # in any value (a changelog line, for instance) makes the upload fail.
    parser = configparser.ConfigParser()
    parser.optionxform = str
    with open(os.path.join(ROOT, "metadata.txt"), encoding="utf-8") as handle:
        parser.read_file(handle)
    server_side = dict(parser.items("general"))
    assert server_side == dict(_metadata())
    assert server_side["experimental"] in ("True", "False")
    assert server_side["deprecated"] in ("True", "False")


def test_mandatory_files_exist():
    for name in ("__init__.py", "metadata.txt", "LICENSE"):
        assert os.path.isfile(os.path.join(ROOT, name)), name
    with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as handle:
        assert "GNU GENERAL PUBLIC LICENSE" in handle.read(200)
    assert os.path.isfile(os.path.join(ROOT, _metadata()["icon"]))


def test_qgis_3_and_4_compatibility_declared():
    general = _metadata()
    assert _version(general["qgisMinimumVersion"]) <= (3, 22)
    assert _version(general["qgisMaximumVersion"]) >= (4, 0)
    assert "supportsQt6" not in general  # dropped by QGIS; qgisMaximumVersion is what counts


def test_links_point_to_the_public_plugin_repository():
    general = _metadata()
    for key in ("repository", "tracker", "homepage"):
        assert re.match(r"^https://[^\s]+$", general[key]), key
    assert general["tracker"].startswith(general["repository"])
    assert "geodeploy" not in general["repository"]
    # plugins.qgis.org rejects a homepage that is not a page describing the plugin
    # (the product landing page does not count); the README in the repository does.
    assert general["homepage"] == general["repository"] + "#readme"


def test_about_declares_the_external_paid_service():
    about = _metadata()["about"]
    assert "GISDeploy account" in about
    assert "paid plans" in about


def test_version_matches_latest_changelog_entry():
    general = _metadata()
    assert re.fullmatch(r"\d+\.\d+\.\d+", general["version"])
    assert general["changelog"].strip().splitlines()[0].strip() == general["version"]
