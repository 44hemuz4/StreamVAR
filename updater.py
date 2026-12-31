"""GitHub source updates, pinned to a single commit; no OBS or external dependencies."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
REPO = "44hemuz4/StreamVAR"
MAX_ARCHIVE = 40 * 1024 * 1024
MAX_MANIFEST = 256 * 1024
VERSION_FILE = "version.json"
ROOT_FILES = {"app.py", "controller.py", "themes.py", "tray.py", "updater.py", "START.bat", "START.vbs", "README.md", "CHANGELOG.md", ".gitignore"}
FOLDERS = {"assets", "docs", "tests", "tools", "vendor"}

def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Некорректная версия обновления.")
    return tuple(int(i) for i in (value + ".0").split(".")[:3])

def local_version(root=ROOT):
    return json.loads((root / VERSION_FILE).read_text(encoding="utf-8"))["version"]

def valid_path(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+",name):
        return False
    parts = name.split("/")
    reserved = {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}
    if any(not p or p in (".","..") or p.endswith(".") or p.split(".")[0].upper() in reserved for p in parts):
        return False
    return (len(parts)==1 and name in ROOT_FILES) or (len(parts)>1 and parts[0] in FOLDERS and not any(p.startswith(".") or p=="__pycache__" for p in parts[1:]))

def parse_manifest(raw):
    obj = json.loads(raw)
    if not isinstance(obj, dict): raise ValueError("Некорректный манифест.")
    version_tuple(obj.get("version"))
    files = obj.get("files")
    if not isinstance(files, dict) or not ROOT_FILES <= files.keys() or len(files)>1000:
        raise ValueError("Неполный список файлов обновления.")
    if len({k.casefold() for k in files}) != len(files):
        raise ValueError("Дублирование путей обновления.")
    for name, digest in files.items():
        if not valid_path(name) or not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Небезопасный путь или хеш обновления.")
    return obj

def get(url, limit, stop=None):
    req = urllib.request.Request(url, headers={"User-Agent":"StreamVAR-Updater/2.3","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as response:
        chunks=[]; total=0
        while True:
            if stop and stop.is_set(): raise InterruptedError("Обновление отменено.")
            chunk=response.read(65536)
            if not chunk: break
            total+=len(chunk)
            if total>limit: raise ValueError("Слишком большой файл обновления.")
            chunks.append(chunk)
        return b"".join(chunks)

def check(root=ROOT, stop=None):
    ref=json.loads(get(f"https://api.github.com/repos/{REPO}/git/ref/heads/main",MAX_MANIFEST,stop))
    sha=ref["object"]["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}",sha): raise ValueError("Не удалось определить коммит GitHub.")
    raw=get(f"https://raw.githubusercontent.com/{REPO}/{sha}/{VERSION_FILE}",MAX_MANIFEST,stop)
    info=parse_manifest(raw)
    if version_tuple(info["version"])<=version_tuple(local_version(root)): return None
    return sha,raw,info["version"]

def stage_archive(zip_path, raw, stage):
    """Extract only the agreed file list with size/hash checks, never extractall."""
    manifest=parse_manifest(raw); stage=Path(stage)
    total=0
    with zipfile.ZipFile(zip_path) as z:
        members={}
        for i in z.infolist():
            if i.is_dir(): continue
            _,sep,name=i.filename.partition("/")
            if not sep or name in members: raise ValueError("Некорректный архив GitHub.")
            members[name]=i
        for name,digest in manifest["files"].items():
            i=members.get(name)
            if i is None or stat.S_ISLNK(i.external_attr>>16):
                raise ValueError(f"Файл отсутствует или является ссылкой: {name}")
            total+=i.file_size
            if total>MAX_ARCHIVE: raise ValueError("Распакованный архив слишком большой.")
            data=z.read(i)
            if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(f"Контрольная сумма не совпадает: {name}")
            target=stage/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(data)
        if VERSION_FILE not in members or members[VERSION_FILE].file_size>MAX_MANIFEST or z.read(members[VERSION_FILE])!=raw:
            raise ValueError("Манифест архива не совпадает.")
    (stage/VERSION_FILE).write_bytes(raw)

def download(update,stop=None):
    sha,raw,_=update
    if not re.fullmatch(r"[0-9a-f]{40}",sha): raise ValueError("Некорректный коммит.")
    work=Path(tempfile.mkdtemp(prefix="streamvar-update-"))
    try:
        archive=work/"source.zip"
        archive.write_bytes(get(f"https://codeload.github.com/{REPO}/zip/{sha}",MAX_ARCHIVE,stop))
        stage=work/"stage"; stage.mkdir()
        stage_archive(archive,raw,stage)
        archive.unlink()
        if stop and stop.is_set(): raise InterruptedError("Обновление отменено.")
        shutil.copy2(Path(__file__),work/"helper.py")
        return work
    except BaseException:
        shutil.rmtree(work,ignore_errors=True)
        raise

def safe_target(root,name):
    target=root/name
    for p in [target,*target.parents]:
        if p==root: break
        if p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction()):
            raise ValueError(f"Ссылка в каталоге приложения: {name}")
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Файл вне каталога приложения.")
    return target

def install(root,stage,backup):
    root,stage,backup=map(Path,(root,stage,backup))
    raw=(stage/VERSION_FILE).read_bytes(); manifest=parse_manifest(raw)
    if version_tuple(manifest["version"])<=version_tuple(local_version(root)):
        raise ValueError("Эта версия уже установлена.")
    names=[*manifest["files"],VERSION_FILE]
    # Validate all inputs and snapshot existing files before modifying anything.
    existing=set()
    for name in names:
        source=stage/name; target=safe_target(root,name)
        if name!=VERSION_FILE and hashlib.sha256(source.read_bytes()).hexdigest()!=manifest["files"][name]:
            raise ValueError(f"Файл повреждён: {name}")
        if target.exists():
            if not target.is_file(): raise ValueError(f"Необычный тип файла: {name}")
            saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(target,saved); existing.add(name)
    changed=[]
    try:
        for name in names:
            target=safe_target(root,name); target.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix=".streamvar-",dir=target.parent); os.close(fd)
            try:
                shutil.copy2(stage/name,tmp); os.replace(tmp,target); changed.append(name)
            finally: Path(tmp).unlink(missing_ok=True)
    except BaseException:
        for name in reversed(changed):
            target=root/name
            if name in existing: shutil.copy2(backup/name,target)
            else: target.unlink(missing_ok=True)
        raise

def start_helper(root,work):
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    subprocess.Popen([sys.executable,str(work/"helper.py"),"--install",str(root),str(work),str(os.getpid())],creationflags=flags,cwd=str(root))

def wait_parent(pid):
    if sys.platform=="win32":
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]; k.OpenProcess.restype=wintypes.HANDLE
        k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]; k.WaitForSingleObject.restype=wintypes.DWORD
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        h=k.OpenProcess(0x00100000,False,pid)
        if h:
            try:
                if k.WaitForSingleObject(h,30000)!=0: raise RuntimeError("Не удалось дождаться закрытия приложения.")
            finally: k.CloseHandle(h)
        elif ctypes.get_last_error()!=87: raise RuntimeError("Не удалось проверить завершение приложения.")

def helper(root,work,pid):
    error=None; parent_gone=False
    try:
        wait_parent(pid); parent_gone=True
        install(root,work/"stage",work/"backup")
    except Exception as e:
        error=str(e)
        try: (root/"update_error.log").write_text(error,encoding="utf-8")
        except OSError: pass
    if error and sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,"Не удалось обновить Stream VAR.\n"+error+"\nРезервная копия: "+str(work/"backup"),"Stream VAR",0x10)
    if not parent_gone: return
    try:
        command=["wscript.exe","//nologo",str(root/"START.vbs")] if sys.platform=="win32" else [sys.executable,str(root/"app.py")]
        subprocess.Popen(command,cwd=str(root),creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    finally:
        if not error: shutil.rmtree(work,ignore_errors=True)

if __name__=="__main__" and len(sys.argv)==5 and sys.argv[1]=="--install":
    helper(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
