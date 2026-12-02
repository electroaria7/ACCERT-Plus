"""Build a portable reference-input ZIP from the published file checksums."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import zipfile

INPUTS = Path(__file__).resolve().parents[1] / "inputs"


def package(output):
    checksum_file = INPUTS / "SHA256SUMS.txt"
    members = []
    for line in checksum_file.read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise ValueError(f"Expected a relative POSIX member path: {name}")
        content = (INPUTS / relative).read_bytes()
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"Published checksum does not match {name}")
        members.append((relative.as_posix(), content))
    members.append(("SHA256SUMS.txt", checksum_file.read_bytes()))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, content in members:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            # ZipInfo records the build platform; pin it so every OS writes the same archive metadata.
            info.create_system = 0
            bundle.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(f"Packaged {len(members)} verified files with portable paths: {output.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=INPUTS / "verified_input_files.zip")
    package(parser.parse_args().output)
