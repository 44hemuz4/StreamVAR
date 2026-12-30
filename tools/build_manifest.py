"""Generate version.json after all changes and media builds, before publishing."""
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from updater import valid_path,version_tuple,parse_manifest
version=sys.argv[1]
version_tuple(version)
files={}
for p in sorted(ROOT.rglob("*")):
    if p.is_file():
        name=p.relative_to(ROOT).as_posix()
        if valid_path(name) and not p.is_symlink() and p.suffix not in {".pyc",".log",".zip"}:
            files[name]=hashlib.sha256(p.read_bytes()).hexdigest()
raw=json.dumps({"version":version,"files":files},indent=2,ensure_ascii=False)+"\n"
parse_manifest(raw)
(ROOT/"version.json").write_text(raw,encoding="utf-8")
