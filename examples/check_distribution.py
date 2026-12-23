"""Check artifacts from the source distribution and wheel without importing from them."""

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
        assert metadata["Version"] == "0.2.0"
        assert not metadata.get_all("Requires-Dist")
        assert metadata["Requires-Python"] == ">=3.10"
        assert wheel.read("mathphrase.py") == Path("mathphrase.py").read_bytes()
        assert any(name.endswith("/LICENSE") for name in names)
    with tarfile.open(sdists[0]) as archive:
        names = archive.getnames()
        assert any(name.endswith("/mathphrase.py") for name in names)
        assert any(name.endswith("/README.md") for name in names)
        assert any(name.endswith("/LICENSE") for name in names)
    print("Distribution metadata, license, dependency-free wheel and packaged module verified.")


if __name__ == "__main__":
    main()
