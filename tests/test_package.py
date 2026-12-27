"""The zip built by scripts/package.sh, checked like plugins.qgis.org checks an upload.

The rules come from the validator and the security scanner of the official
repository (QGIS-Plugins-Website: qgis-app/plugins/validator.py and
security_scanner.py) and from https://plugins.qgis.org/docs/publish.
"""

import configparser
import os
import shutil
import subprocess
import zipfile

import pytest

REPO = os.path.join(os.path.dirname(__file__), "..")
MAX_UPLOAD_BYTES = 25_000_000
FORBIDDEN_DIRS = ("__MACOSX", ".git", "__pycache__")
SUSPICIOUS = (".exe", ".dll", ".so", ".dylib", ".bat", ".sh", ".ps1", ".cmd")
# What an installed plugin needs: code, icons, Qt Designer forms, compiled translations.
INSTALLABLE = (".py", ".svg", ".ui", ".qm")


@pytest.fixture(scope="module")
def package(tmp_path_factory):
    if not (shutil.which("bash") and shutil.which("zip")):
        pytest.skip("scripts/package.sh needs bash and zip")
    out = tmp_path_factory.mktemp("dist")
    done = subprocess.run(["bash", os.path.join(REPO, "scripts", "package.sh"), str(out)],
                          capture_output=True, text=True, check=True)
    path = done.stdout.strip().splitlines()[-1]
    assert os.path.dirname(path) == str(out)
    return path


def test_package_has_the_structure_the_repository_requires(package):
    assert os.path.getsize(package) <= MAX_UPLOAD_BYTES
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
    # The validator takes the plugin folder from the first entry of the archive.
    folder = names[0].split("/")[0]
    assert folder == "gisdeploy" and folder.isidentifier()
    assert {name.split("/")[0] for name in names} == {folder}
    for mandatory in ("__init__.py", "metadata.txt", "LICENSE"):
        assert f"{folder}/{mandatory}" in names, mandatory
    for name in names:
        assert ".." not in name and "\\" not in name and not name.startswith("/"), name
        assert ".pyc" not in name, name
        assert not set(name.split("/")) & set(FORBIDDEN_DIRS), name


def test_package_ships_only_installable_files_and_no_binaries(package):
    with zipfile.ZipFile(package) as archive:
        entries = archive.infolist()
    for entry in entries:
        name = entry.filename
        base = os.path.basename(name)
        assert not name.lower().endswith(SUSPICIOUS), name
        assert not base.startswith("."), name
        assert base in ("metadata.txt", "LICENSE") or name.endswith(INSTALLABLE), name
        assert not (entry.external_attr >> 16) & 0o111, f"{name} is executable"
    # The only compiled files are Qt translations, whose .ts sources are in the repository.
    for name in (entry.filename for entry in entries if entry.filename.endswith(".qm")):
        source = os.path.join(REPO, os.path.splitext(name)[0] + ".ts")
        assert os.path.isfile(source), name


def test_package_metadata_and_icon_are_the_ones_in_the_repository(package):
    with zipfile.ZipFile(package) as archive:
        packaged = archive.read("gisdeploy/metadata.txt").decode("utf-8")
        parser = configparser.ConfigParser()
        parser.optionxform = str
        parser.read_string(packaged)
        general = dict(parser.items("general"))
        assert archive.read("gisdeploy/" + general["icon"])  # the listing shows this icon
        assert b"GNU GENERAL PUBLIC LICENSE" in archive.read("gisdeploy/LICENSE")[:200]
    with open(os.path.join(REPO, "gisdeploy", "metadata.txt"), encoding="utf-8") as handle:
        assert packaged == handle.read()
    assert os.path.basename(package) == f"gisdeploy-plugin-{general['version']}.zip"
