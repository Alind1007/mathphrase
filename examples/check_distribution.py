"""Check artifacts from the source distribution and wheel without importing from them."""

import re
import tarfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile


def main():
    wheels = list(Path("dist").glob("*.whl"))
    sdists = list(Path("dist").glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError("Build exactly one wheel and sdist in dist/ before running this check")
    with ZipFile(wheels[0]) as wheel:
        names = wheel.namelist()
        metadata_paths = [name for name in names if name.endswith(".dist-info/METADATA")]
        assert len(metadata_paths) == 1
        metadata = BytesParser().parsebytes(wheel.read(metadata_paths[0]))
        assert metadata["Name"] == "mathphrase"
        version = re.search(r'__version__ = "(.+)"', Path("mathphrase/__init__.py").read_text())
        assert version and metadata["Version"] == version.group(1)
        assert not metadata.get_all("Requires-Dist")
        assert metadata["Requires-Python"] == ">=3.10"
        for source in Path("mathphrase").rglob("*.*"):
            if source.is_file() and "__pycache__" not in source.parts:
                assert wheel.read(source.as_posix()) == source.read_bytes(), source
        assert any(name.endswith("/LICENSE") for name in names)
    with tarfile.open(sdists[0]) as archive:
        names = archive.getnames()
        assert any(name.endswith("/mathphrase/parser.py") for name in names)
        assert any(name.endswith("/README.md") for name in names)
        assert any(name.endswith("/LICENSE") for name in names)
    print("Distribution metadata, license, dependency-free wheel and packaged files verified.")


if __name__ == "__main__":
    main()
