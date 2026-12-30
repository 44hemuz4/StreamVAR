"""Validate the committed update manifest and package a ready-to-run ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from updater import VERSION_FILE, parse_manifest


def verify(root):
    root = Path(root)
    raw = (root / VERSION_FILE).read_bytes()
    manifest = parse_manifest(raw)
    for name, digest in manifest["files"].items():
        file = root / name
        if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Missing or unsafe file: {name}")
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Stale manifest hash: {name}. Run tools/build_manifest.py.")
    return raw, manifest


def notes(root, version):
    text = (Path(root) / "CHANGELOG.md").read_text(encoding="utf-8")
    headings = list(re.finditer(r"^## (.+)$", text, re.MULTILINE))
    for index, heading in enumerate(headings):
        if re.match(rf"{re.escape(version)}(?:\s|$)", heading.group(1)):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            return text[heading.start():end].strip() + "\n"
    raise ValueError(f"Release {version} has no CHANGELOG entry.")


def package(root, output):
    root, output = Path(root), Path(output)
    raw, manifest = verify(root)
    version = manifest["version"]
    release_notes = notes(root, version)
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"StreamVAR_v{version}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(manifest["files"]):
            data = (root / name).read_bytes()
            # Verify again as the file is written, avoiding a stale archive.
            if hashlib.sha256(data).hexdigest() != manifest["files"][name]:
                raise ValueError(f"File changed while packaging: {name}")
            z.writestr(f"StreamVAR/{name}", data)
        z.writestr(f"StreamVAR/{VERSION_FILE}", raw)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / (archive.name + ".sha256")).write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    (output / "release-notes.md").write_text(release_notes, encoding="utf-8")
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if args.check:
        _, manifest = verify(ROOT)
        notes(ROOT, manifest["version"])
        print(f"Manifest OK: StreamVAR {manifest['version']}, {len(manifest['files'])} files")
    else:
        print(package(ROOT, args.output))


if __name__ == "__main__":
    main()
