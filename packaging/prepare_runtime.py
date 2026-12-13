# SPDX-License-Identifier: GPL-3.0-or-later
"""Build-time acquisition only. Verify publisher package hashes, then select DLL closure."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import urllib.request

import pefile

ROOT = Path(__file__).resolve().parent
SYSTEM = set("""kernel32.dll kernelbase.dll ntdll.dll msvcrt.dll ucrtbase.dll
advapi32.dll bcrypt.dll crypt32.dll user32.dll shell32.dll ole32.dll
ws2_32.dll secur32.dll rpcrt4.dll shlwapi.dll gdi32.dll
normaliz.dll version.dll psapi.dll winmm.dll xmllite.dll""".split())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def acquire(work):
    private = work/'private'
    private.mkdir(parents=True)
    licenses = work/'licenses'
    licenses.mkdir()
    pool = {}
    package_licenses = {}
    lock = json.loads((ROOT/'archive-lock.json').read_text(encoding='utf-8'))
    for package in lock:
        name = package['name']
        target = work/(name+'.tar.zst')
        with urllib.request.urlopen(package['url'], timeout=60) as response, target.open('xb') as dst:
            shutil.copyfileobj(response, dst)
        if digest(target) != package['sha256']:
            raise RuntimeError('package digest mismatch: '+name)
        package_licenses[name] = {}
        # Python 3.14 tarfile supports zstd. Never extract archive paths.
        with tarfile.open(target, 'r:zst') as archive:
            for member in archive:
                p = PurePosixPath(member.name)
                parts = p.parts
                if not member.isfile() or '..' in parts or p.is_absolute():
                    continue
                if len(parts)==3 and parts[:2]==('mingw64','bin') and p.suffix.lower()=='.dll':
                    key = p.name.lower()
                    if key in pool:
                        raise RuntimeError('duplicate DLL name: '+key)
                    pool[key] = (archive.extractfile(member).read(), package)
                elif len(parts)>=5 and parts[:3]==('mingw64','share','licenses'):
                    package_licenses[name]['_'.join(parts[3:])] = archive.extractfile(member).read()
        print('PACKAGE',name,package['version'],package['sha256'],flush=True)
    # Only files actually reachable from libarchive are redistributed.
    todo=['libarchive-13.dll']
    used={}
    missing=set()
    while todo:
        name=todo.pop()
        if name in used:
            continue
        if name not in pool:
            missing.add(name)
            continue
        data,package=pool[name]
        out=private/name
        out.write_bytes(data)
        pe=pefile.PE(str(out))
        if pe.FILE_HEADER.Machine!=0x8664 or pe.OPTIONAL_HEADER.Magic!=0x20b:
            raise RuntimeError('not AMD64 PE32+: '+name)
        dependencies=sorted({d.dll.decode('ascii').lower()
                             for field in ('DIRECTORY_ENTRY_IMPORT','DIRECTORY_ENTRY_DELAY_IMPORT')
                             for d in getattr(pe,field,[])})
        pe.close()
        for dep in dependencies:
            if dep not in SYSTEM and not dep.startswith(('api-ms-win-','ext-ms-win-')):
                todo.append(dep)
        used[name]={'package':package['name'],'sha256':digest(out),'imports':dependencies}
    if missing:
        raise RuntimeError('unlocked native dependencies: '+', '.join(sorted(missing)))
    for name in sorted({v['package'] for v in used.values()}):
        texts=package_licenses[name]
        if name=='lz4':
            texts['LICENSE']=(ROOT/'licenses/lz4-LICENSE.txt').read_bytes()
        if not texts:
            raise RuntimeError('missing distribution license: '+name)
        dest=licenses/name
        dest.mkdir()
        for filename,data in texts.items():
            (dest/filename).write_bytes(data)
    result={'packages':[p for p in lock if p['name'] in {v['package'] for v in used.values()}],
            'dlls':used}
    (work/'archive-runtime.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('PRIVATE_DLL_CLOSURE',json.dumps(used,sort_keys=True),flush=True)


if __name__=='__main__':
    if sys.platform!='win32' or sys.version_info[:2]!=(3,14):
        raise SystemExit('Windows CPython 3.14 required')
    acquire(Path(sys.argv[1]).resolve())
