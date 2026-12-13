# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the exact extracted ZIP through both native entry points.
Build host Python is only the test driver/fixture writer, never a child runtime.
"""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_catalog import model_pair, nso
from test_attachments import write_7z
import xc2mod as source

LOGICAL='model/a/test.wismt'
ATTACH='docs/說明 檔.MD'
ATTACH_BYTES=b'\xef\xbb\xbfsynthetic\r\n\x00\xff'


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}


def snapshot(root):
    return {p.relative_to(root).as_posix():
            ('link',os.readlink(p)) if p.is_symlink() else ('dir',) if p.is_dir()
            else ('file',sha(p)) for p in root.rglob('*')}


def isolated_env(local):
    env={k:v for k,v in os.environ.items()
         if not k.upper().startswith(('PYTHON','PYINSTALLER','_PYI','TCL','TK_','XC2_'))
         and k.upper() not in ('PATH','VIRTUAL_ENV','CONDA_PREFIX')}
    system=Path(os.environ['SystemRoot'])
    env['PATH']=str(system/'System32')+os.pathsep+str(system)
    env['LOCALAPPDATA']=str(local)
    return env


def cli(exe,cwd,env,args,rc=0,stream='stdout'):
    result=subprocess.run([str(exe),*map(str,args)],cwd=cwd,env=env,
                          capture_output=True,encoding='utf-8',errors='strict',timeout=45)
    check(result.returncode==rc, f'{args[0]} rc={result.returncode}, expected {rc}: {result.stderr[:800]}')
    check(not (result.stderr if stream=='stdout' else result.stdout), 'unexpected other stream')
    if args[0] in ('--version','--help'):
        return result.stdout
    return json.loads(getattr(result,stream))


def gui(exe,cwd,env):
    user=C.WinDLL('user32',use_last_error=True)
    cbtype=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    user.EnumWindows.argtypes=[cbtype,W.LPARAM]
    user.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
    user.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    user.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
    with subprocess.Popen([str(exe)],cwd=cwd,env=env) as process:
        try:
            deadline=time.monotonic()+30
            hwnd=None
            while time.monotonic()<deadline:
                check(process.poll() is None,'GUI exited before its window was observed')
                found=[]
                @cbtype
                def enum(window,_):
                    pid=W.DWORD()
                    user.GetWindowThreadProcessId(window,C.byref(pid))
                    if pid.value==process.pid:
                        title=C.create_unicode_buffer(256)
                        user.GetWindowTextW(window,title,len(title))
                        if title.value=='XC2 Mod Converter '+source.VERSION:
                            found.append(window)
                    return True
                user.EnumWindows(enum,0)
                if found:
                    hwnd=found[0]
                    break
                time.sleep(0.25)
            check(hwnd is not None,'GUI main Tk window not observed')
            check(user.PostMessageW(hwnd,0x0010,0,0),'GUI WM_CLOSE failed')
            check(process.wait(timeout=15)==0,'GUI did not exit normally')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
    print('GUI_WINDOW_AND_NORMAL_CLOSE PASS',flush=True)


def assert_zip(path,root,expected_model,expected_stream):
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,'ZIP CRC failure')
        names=z.namelist()
        check(len(names)==len(set(names)) and all(n.startswith(root+'/') for n in names),
              'not a single named Mod root')
        check({n for n in names if not n.endswith('/')}==
              {root+'/romfs/'+LOGICAL[:-6]+'.wimdo',root+'/romfs/'+LOGICAL,
               root+'/'+ATTACH,root+'/mod.json'},'unexpected output inventory')
        check(z.read(root+'/'+ATTACH)==ATTACH_BYTES,'attachment bytes/path changed')
        check(z.read(root+'/romfs/'+LOGICAL[:-6]+'.wimdo')==expected_model,'model mismatch')
        check(z.read(root+'/romfs/'+LOGICAL)==expected_stream,'stream mismatch')
        json.loads(z.read(root+'/mod.json'))


def main(deliver):
    manifest=json.loads((deliver/'build-provenance.json').read_text(encoding='utf-8'))
    check(manifest['source_commit']==os.environ.get('GITHUB_SHA',manifest['source_commit']),
          'candidate commit mismatch')
    sums={name:digest for digest,name in
          (line.split('  ',1) for line in (deliver/'SHA256SUMS.txt').read_text().splitlines())}
    for name,digest in sums.items():
        check(sha(deliver/name)==digest,'artifact hash mismatch')
    package=next(deliver.glob('*_win64.zip'))
    with tempfile.TemporaryDirectory(prefix='xc2 portable smoke ') as td:
        work=Path(td).resolve()
        extracted=work/'解壓 Portable'
        extracted.mkdir()
        with zipfile.ZipFile(package) as z:
            check(z.testzip() is None,'Portable CRC')
            # This ZIP was constructed locally from controlled paths.
            z.extractall(extracted)
        app=extracted/'XC2ModConverter'
        exe=app/'xc2mod.exe'
        runtime=json.loads((app/'archive-runtime.json').read_text(encoding='utf-8'))
        lib=app/'_internal'/'archive-runtime'/'libarchive-13.dll'
        check(lib.is_file() and sha(lib)==runtime['dlls'][lib.name]['sha256'],'private DLL mismatch')
        inventory=json.loads((app/'inventory.json').read_text(encoding='utf-8'))
        check(files(app)=={**{n:r['sha256'] for n,r in inventory.items()},
                         'inventory.json':sha(app/'inventory.json')},'extracted inventory mismatch')
        app_before=files(app)
        fixture=work/'合成 資料'
        fixture.mkdir()
        out=work/'輸出 目錄'
        out.mkdir()
        batch_out=work/'批次 輸出'
        batch_out.mkdir()
        local=work/'本機 設定'
        local.mkdir()
        env=isolated_env(local)
        check('XC2_LIBARCHIVE' not in env and 'PYTHONPATH' not in env,'isolation failed')
        # Generate legal synthetic resources using the build-only writer API.
        # It is deliberately not on child PATH and cannot satisfy a missing DLL.
        model,stream=model_pair(15)
        _,donor=model_pair(63,80)
        stock=fixture/'dump'/'romfs'
        main_path=fixture/'dump'/'exefs'/'main'
        main_path.parent.mkdir(parents=True)
        nso(main_path)
        p=stock/LOGICAL
        p.parent.mkdir(parents=True)
        p.write_bytes(donor)
        expected_model,expected_stream=source.patch_pair(model,stream,donor)
        rows=[('romfs/'+LOGICAL[:-6]+'.wimdo',model),
              ('romfs/'+LOGICAL,stream),(ATTACH,ATTACH_BYTES)]
        zpath=fixture/'ZIP 模組.zip'
        seven=fixture/'七 zip.7z'
        folder=fixture/'資料 夾'
        with zipfile.ZipFile(zpath,'w') as z:
            for n,b in rows:
                z.writestr(n,b)
        for n,b in rows:
            p=folder/n
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b)
        # The fixture writer is in the long-lived test-driver process. On
        # Windows ctypes keeps its loaded DLL mapped until process exit.
        # Use the identical *build-only* copy outside the extracted tree,
        # so cleanup tests the EXEs rather than the writer's own DLL handle.
        writer_lib=ROOT/'build'/'portable-deps'/'private'/lib.name
        check(writer_lib.is_file() and sha(writer_lib)==sha(lib),
              'fixture writer library differs from tested candidate')
        previous=os.environ.get('XC2_LIBARCHIVE')
        os.environ['XC2_LIBARCHIVE']=str(writer_lib)
        try:
            write_7z(seven,rows)
        finally:
            if previous is None:
                os.environ.pop('XC2_LIBARCHIVE',None)
            else:
                os.environ['XC2_LIBARCHIVE']=previous
        check(seven.read_bytes()[:6]==b'7z\xbc\xaf\x27\x1c','not a real 7z')
        invalid=fixture/'invalid.zip'
        invalid.write_bytes(b'not an archive')
        bad=fixture/'unsupported.zip'
        with zipfile.ZipFile(bad,'w') as z:
            for n,b in rows+[('romfs/unknown.bin',b'unsupported')]:
                z.writestr(n,b)
        protected=snapshot(fixture)
        check(cli(exe,work,env,['--version']).strip()==source.VERSION,'version mismatch')
        check('batch' in cli(exe,work,env,['--help']),'help missing batch')
        ref=['--stock-romfs',stock,'--main',main_path]
        for src in (zpath,seven,folder):
            report=cli(exe,work,env,['analyze',src])
            check(report['mod_root']==src.stem and
                  report['attachments'][0]['sha256']==hashlib.sha256(ATTACH_BYTES).hexdigest(),
                  'analyze result mismatch')
            dest=out/(src.stem+'.zip')
            args=['convert',src,*ref,'--output',dest,'--name','合成 名稱']
            report=cli(exe,work,env,args)
            check(report['publication_state']=='PUBLISHED','missing publication')
            assert_zip(dest,src.stem,expected_model,expected_stream)
            before=snapshot(out)
            rejected=cli(exe,work,env,args,2,'stderr')
            check(rejected['reason_code']=='OUTPUT_CONFLICT','wrong no-replace reason')
            check(snapshot(out)==before,'no-replace changed output')
            print('ACTUAL_EXE',src.suffix or 'folder','ANALYZE_CONVERT_NO_REPLACE PASS',flush=True)
        before=snapshot(out)
        failure=cli(exe,work,env,['convert',bad,*ref,'--output',out/'bad.zip'],2,'stderr')
        check(failure['publication_state']=='NOT_PUBLISHED' and snapshot(out)==before,'failed conversion published')
        # Batch has the original stock/dump containment guard. Single folder
        # conversion independently guards the source directory.
        denied=cli(exe,work,env,['batch',zpath,*ref,'--output-dir',stock],2)
        check(denied['completed']==0 and denied['not_run']==1,'stock protection failure')
        denied=cli(exe,work,env,['convert',folder,*ref,'--output',folder/'denied.zip'],2,'stderr')
        check(denied['reason_code']=='OUTPUT_CONFLICT' and
              denied['publication_state']=='NOT_PUBLISHED','source protection failure')
        # NTFS limits a filename component to 255 UTF-16 units. A report
        # with an overlong component passes non-existing destination checks
        # but cannot be linked; the already published ZIP must survive.
        dest=out/'report-failure.zip'
        report_path=out/('r'*256+'.json')
        prior=snapshot(out)
        denied=cli(exe,work,env,['convert',zpath,*ref,'--output',dest,'--report',report_path],2,'stderr')
        check(denied['reason_code']=='REPORT_PUBLICATION_FAILED' and
              denied['publication_state']=='PUBLISHED' and
              denied['report_state']=='NOT_PUBLISHED','report failure recovery mismatch')
        assert_zip(dest,zpath.stem,expected_model,expected_stream)
        check(snapshot(out)=={**prior,dest.name:('file',sha(dest))},
              'report failure changed prior outputs or left a partial artifact')
        print('REPORT_FAILURE_RETAINS_PUBLISHED_ZIP PASS',flush=True)
        batch=cli(exe,work,env,['batch',zpath,invalid,seven,folder,*ref,'--output-dir',batch_out],2)
        check((batch['completed'],batch['failed'],batch['not_run'])==(3,1,0),'batch status mismatch')
        check([r['status'] for r in batch['items']]==['COMPLETED','FAILED','COMPLETED','COMPLETED'],'batch order')
        for src in (zpath,seven,folder):
            dest=batch_out/(src.stem+'-NS2.zip')
            assert_zip(dest,src.stem,expected_model,expected_stream)
            check(json.loads((batch_out/(src.stem+'-NS2.json')).read_bytes())['report_state']=='PUBLISHED',
                  'batch report missing')
        check(set(p.name for p in batch_out.iterdir())==
              {src.stem+suffix for src in (zpath,seven,folder) for suffix in ('-NS2.zip','-NS2.json')},
              'partial or unexpected batch outputs')
        prior=snapshot(batch_out)
        batch=cli(exe,work,env,['batch',zpath,seven,folder,*ref,'--output-dir',batch_out],2)
        check(batch['completed']==0 and snapshot(batch_out)==prior,'prior batch outputs changed')
        print('MIXED_BATCH_AND_PRIOR_OUTPUTS PASS',flush=True)
        # Explicit private dependency negative: copy the tested app, remove
        # only that copy's libarchive. A supplied external override must not help.
        missing=work/'missing private'
        shutil.copytree(app,missing)
        (missing/'_internal'/'archive-runtime'/lib.name).unlink()
        badenv=dict(env,XC2_LIBARCHIVE=str(lib))
        denied=cli(missing/'xc2mod.exe',work,badenv,['analyze',seven],2,'stderr')
        check(denied['reason_code']=='MISSING_REFERENCE' and 'Portable private libarchive' in denied['reason'],
              'frozen private library missing did not fail closed')
        print('DIRECT_7Z_PRIVATE_DLL_AND_NO_EXTERNAL_FALLBACK PASS',flush=True)
        gui(app/'XC2ModConverter.exe',work,env)
        check(snapshot(fixture)==protected,'source/dump changed')
        check(files(app)==app_before,'application bytes changed')
        check(sha(package)==sums[package.name],'tested ZIP changed')
    print('PORTABLE_SMOKE PASS',sums[package.name],flush=True)
    (deliver/'smoke-result.json').write_text(json.dumps({
        'status':'PASS','portable_sha256':sums[package.name],
        'source_commit':manifest['source_commit'],'source_tree':manifest['source_tree'],
        'checks':['version/help','actual analyze/convert ZIP/7z/folder','Unicode/space',
                  'CRC/root/attachment/model bytes','no-replace','mixed batch',
                  'reference protection','report failure retains ZIP','private DLL no external fallback','GUI launch/close',
                  'source and application unchanged'],
        'scope':'Windows runner smoke, not clean offline physical-machine acceptance'
    },indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
