# SPDX-License-Identifier: GPL-3.0-or-later
"""Build, inventory and package the exact candidate, not a release publisher."""
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tkinter
import zipfile

import pefile

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import xc2mod


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def run(*args,**kw):
    return subprocess.check_output(args,cwd=ROOT,text=True,**kw).strip()


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def inventory(root):
    return {p.relative_to(root).as_posix():{'size':p.stat().st_size,'sha256':sha(p)}
            for p in sorted(root.rglob('*')) if p.is_file()}


def main(deps):
    if sys.platform!='win32' or platform.machine().upper()!='AMD64' or sys.version_info[:3]!=(3,14,10):
        raise RuntimeError('fixed Windows CPython 3.14.10 AMD64 required')
    commit=run('git','rev-parse','HEAD')
    tree=run('git','rev-parse','HEAD^{tree}')
    if os.environ.get('GITHUB_SHA',commit)!=commit or run('git','rev-parse','--show-object-format')!='sha256':
        raise RuntimeError('source identity mismatch')
    if run('git','status','--porcelain'):
        raise RuntimeError('build must use clean tracked source')
    build=ROOT/'build'/'portable'
    dist=ROOT/'dist'
    build.mkdir(parents=True)
    dest=dist/'XC2ModConverter'
    deliver=dist/'candidate'
    if dest.exists() or deliver.exists():
        raise RuntimeError('existing build/output directory')
    command=[sys.executable,'-m','PyInstaller','--noconfirm','--clean',
             '--workpath',str(build),'--distpath',str(dist),str(ROOT/'packaging/portable.spec')]
    print('BUILD_COMMAND', 'python -m PyInstaller --noconfirm --clean --workpath build/portable --distpath dist packaging/portable.spec',flush=True)
    subprocess.run(command,cwd=ROOT,check=True)
    for name in ('XC2ModConverter.exe','xc2mod.exe'):
        pe=pefile.PE(str(dest/name))
        if pe.FILE_HEADER.Machine!=0x8664 or pe.OPTIONAL_HEADER.Magic!=0x20b:
            raise RuntimeError('not AMD64 PE32+: '+name)
        pe.close()
        print('PE AMD64/PE32+',name,sha(dest/name),flush=True)
    runtime=json.loads((deps/'archive-runtime.json').read_text(encoding='utf-8'))
    private=dest/'_internal'/'archive-runtime'
    shutil.copytree(deps/'private',private)
    if {p.name:sha(p) for p in private.iterdir()}!={k:v['sha256'] for k,v in runtime['dlls'].items()}:
        raise RuntimeError('private DLL bytes differ from acquired closure')
    for name in ('LICENSE','NOTICE.md'):
        shutil.copyfile(ROOT/name,dest/name)
    shutil.copyfile(ROOT/'docs/install.md',dest/'INSTALL.md')
    licenses=dest/'third-party-licenses'
    shutil.copytree(deps/'licenses',licenses/'msys2')
    cp=Path(sys.base_prefix)
    shutil.copyfile(cp/'LICENSE.txt',licenses/'CPython-LICENSE.txt')
    # CPython's installed Tcl/Tk scripts may also have separate license terms.
    for p in (cp/'tcl').rglob('license.terms'):
        shutil.copyfile(p,licenses/(p.parent.name+'-license.terms'))
    for name in ('tcl','tk'):
        shutil.copyfile(ROOT/'packaging/licenses'/(name+'-9.0.4-license.terms'),
                        licenses/(name+'-9.0.4-license.terms'))
    tcl=tkinter.Tk()
    tcl.withdraw()
    tcl_version=str(tcl.call('info','patchlevel'))
    tk_version=str(tcl.call('package','present','Tk'))
    tcl.destroy()
    if tcl_version!='9.0.4' or tk_version!='9.0.4':
        raise RuntimeError('Tcl/Tk version differs from fixed license sources')
    # CPython redistributes MSVC runtime app-local; never require a separate install.
    for p in cp.glob('vcruntime*.dll'):
        dst=dest/'_internal'/p.name
        if not dst.exists():
            shutil.copyfile(p,dst)
    if not (dest/'_internal'/'vcruntime140.dll').is_file():
        raise RuntimeError('missing app-local MSVC runtime')
    wheels={}
    for name in ('pyinstaller','pyinstaller-hooks-contrib','altgraph','packaging','pefile','pywin32-ctypes','setuptools'):
        d=metadata.distribution(name)
        wheels[name]={'version':d.version,'source':'https://pypi.org/project/'+name+'/'+d.version+'/'}
        target=licenses/name
        target.mkdir()
        count=0
        for entry in d.files or []:
            if any('license' in q.lower() or 'copying' in q.lower() for q in entry.parts):
                path=d.locate_file(entry)
                if path.is_file():
                    shutil.copyfile(path,target/('_'.join(entry.parts)))
                    count+=1
        if not count:
            raise RuntimeError('missing wheel license: '+name)
    shutil.copyfile(ROOT/'packaging/requirements-win64.txt',dest/'requirements-build.txt')
    shutil.copyfile(ROOT/'packaging/archive-lock.json',dest/'archive-lock.json')
    write_json(dest/'archive-runtime.json',runtime)
    provenance={'source_commit':commit,'source_tree':tree,'version':xc2mod.VERSION,
                'python':platform.python_version(),'tcl':tcl_version,
                'tk':tk_version,'tcl_source':'https://github.com/python/cpython-source-deps/tree/tcl-9.0.4.0','tk_source':'https://github.com/python/cpython-source-deps/tree/tk-9.0.4.1','build_os':platform.platform(),'architecture':'AMD64',
                'wheels':wheels,'source_url':'https://github.com/hwakeyeTW/XC2-NS1-to-NS2-Mod-Converter/tree/'+commit,
                'runtime_origin':'CPython Windows AMD64 distribution via pinned actions/setup-python',
                'archive_runtime':runtime}
    write_json(dest/'build-provenance.json',provenance)
    manifest=inventory(dest)
    if any(p.lower().endswith(('.nso','.wimdo','.wismt','.arh','.ard','.7z')) or
           p.lower().startswith(('tests/','romfs/','exefs/')) for p in manifest):
        raise RuntimeError('unexpected asset in runtime')
    write_json(dest/'inventory.json',manifest)
    deliver.mkdir()
    name='XC2-NS1-to-NS2-Mod-Converter_v'+xc2mod.VERSION+'_win64.zip'
    out=deliver/name
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob('*')):
            if p.is_file():
                z.write(p,dest.name+'/'+p.relative_to(dest).as_posix())
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None or set(z.namelist())!={dest.name+'/'+p for p in inventory(dest)}:
            raise RuntimeError('Portable ZIP inventory/CRC mismatch')
    source=deliver/('XC2-source-'+commit+'.zip')
    subprocess.run(['git','archive','--format=zip','--output='+str(source),commit],cwd=ROOT,check=True)
    (deliver/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in (out,source)),encoding='ascii')
    print('PORTABLE_SHA256',sha(out),out.name,flush=True)
    print('SOURCE_SHA256',sha(source),source.name,flush=True)
    print('ZIP_FILES',len(manifest)+1,'ZIP_BYTES',out.stat().st_size,flush=True)
    write_json(deliver/'build-provenance.json',provenance)
    write_json(deliver/'inventory.json',manifest)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
