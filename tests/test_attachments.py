# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic tests for XC2-019; no game files or external downloads."""
import ctypes as C
import ctypes.util
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock
import zipfile

import xc2mod as x
from test_converter import LOGICAL, MODEL, STREAM, make_pair


TITLE='0100E95004038000'
ATTACHMENTS={
    'Preview.PNG':b'\x89PNG\r\n\x1a\nsynthetic\x00\xff',
    'docs/\u8aaa\u660e \u6a94.MD':b'\xef\xbb\xbfline\r\n',
    'docs/Empty.txt':b'',
    'README':b'readme',
    'docs/LICENSE':b'license',
    'docs/NOTICE':b'notice',
    'manual.PDF':b'%PDF synthetic',
}


def write_7z(path, rows):
    """Create a real 7z using the available library's independent writer API."""
    libname=os.environ.get('XC2_LIBARCHIVE') or C.util.find_library('archive')
    if not libname:
        raise unittest.SkipTest('libarchive not installed; real 7z branch not tested')
    a=C.CDLL(libname)
    P=C.c_void_p; I=C.c_int; S=C.c_char_p
    def bind(n,r,args):
        f=getattr(a,n); f.restype=r; f.argtypes=args; return f
    new=bind('archive_write_new',P,[])
    fmt=bind('archive_write_set_format_7zip',I,[P])
    op=bind('archive_write_open_filename',I,[P,S])
    header=bind('archive_write_header',I,[P,P])
    data=bind('archive_write_data',C.c_ssize_t,[P,S,C.c_size_t])
    close=bind('archive_write_close',I,[P])
    free=bind('archive_write_free',I,[P])
    entry_new=bind('archive_entry_new',P,[])
    entry_free=bind('archive_entry_free',None,[P])
    pathname=bind('archive_entry_set_pathname_utf8',None,[P,S])
    filetype=bind('archive_entry_set_filetype',None,[P,I])
    perm=bind('archive_entry_set_perm',None,[P,I])
    size=bind('archive_entry_set_size',None,[P,C.c_longlong])
    h=new()
    if not h: raise RuntimeError('archive_write_new failed')
    try:
        if fmt(h)!=0 or op(h,os.fsencode(path))!=0: raise RuntimeError('7z writer open failed')
        for n,b in rows:
            e=entry_new()
            try:
                pathname(e,n.encode('utf8'))
                filetype(e,stat.S_IFDIR if b is None else stat.S_IFREG)
                perm(e,0o755 if b is None else 0o644)
                size(e,0 if b is None else len(b))
                if header(h,e)!=0: raise RuntimeError('7z writer header failed: '+n)
                if b and data(h,b,len(b))!=len(b): raise RuntimeError('7z writer data failed')
            finally: entry_free(e)
        if close(h)!=0: raise RuntimeError('7z writer close failed')
    finally: free(h)


class TestAttachments(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)
        self.model,self.stream=make_pair(15,[b'gColor vTex1 s0',b'U_Material s1'])
        _,stock=make_pair(63,[b'gColor vTex1 s0 gMotion',b'U_Material s1 gMotion'],80)
        self.stock=self.root/'stock'; donor=self.stock/LOGICAL; donor.parent.mkdir(parents=True); donor.write_bytes(stock)
        self.main=self.root/'main'; nso=bytearray(96); nso[:4]=b'NSO0'; nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID
        self.main.write_bytes(nso)
        self.mm,self.ww=x.patch_pair(self.model,self.stream,stock)
        self.output=self.root/'output.zip'; self.report=self.root/'report.json'

    def rows(self,wrapper='',resource='romfs'):
        prefix=wrapper+'/' if wrapper else ''
        # Models intentionally use noncanonical input spelling.
        return [(prefix+resource+'/Model/BL/TEST.WIMDO',self.model),
                (prefix+resource+'/Model/BL/TEST.WISMT',self.stream),
                *((prefix+n,b) for n,b in ATTACHMENTS.items())]

    def archive(self,rows,name='Input.zip'):
        p=self.root/name
        with zipfile.ZipFile(p,'w') as z:
            for n,b in rows: z.writestr(n if b is not None else n.rstrip('/')+'/',b if b is not None else b'')
        return p

    def folder(self,rows,name='Input'):
        p=self.root/name; p.mkdir()
        for n,b in rows:
            target=p/n
            if b is None: target.mkdir(parents=True,exist_ok=True)
            else: target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(b)
        return p

    def cli(self,source,analyze=False,report=True,output=None):
        args=['analyze' if analyze else 'convert',str(source)]
        if not analyze:
            args+=['--stock-romfs',str(self.stock),'--main',str(self.main),'--output',str(output or self.output),'--name','Display Name']
        if report: args+=['--report',str(self.report)]
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
        return rc,json.loads(err.getvalue() if rc==2 else out.getvalue())

    def check_output(self,root,report,output=None):
        output=output or self.output
        # Literal independently specified output manifest; no production path helper.
        expected={root+'/'+n:b for n,b in ATTACHMENTS.items()}
        expected[root+'/'+MODEL]=self.mm; expected[root+'/'+STREAM]=self.ww
        directories={root+'/',root+'/docs/',root+'/romfs/',root+'/romfs/model/',root+'/romfs/model/bl/'}
        metadata=root+'/mod.json'
        with zipfile.ZipFile(output) as z:
            names=z.namelist()
            self.assertEqual(len(names),len(set(names)))
            self.assertEqual(set(names),set(expected)|directories|{metadata})
            self.assertIsNone(z.testzip())
            for n in directories:
                self.assertTrue(z.getinfo(n).is_dir()); self.assertEqual(z.read(n),b'')
            for n,b in expected.items(): self.assertEqual(z.read(n),b)
            self.assertEqual(json.loads(z.read(metadata)),{'name':'Display Name','game':'3.0.1',
                'version':x.VERSION,'description':'Offline model shader migration; in-game verification required.'})
        self.assertEqual(report['mod_root'],root)
        self.assertEqual(report['unsupported'],[])
        self.assertEqual(len(report['pairs']),1)
        self.assertEqual(report['pairs'][0]['status'],'CONVERTED_STATIC')
        self.assertEqual({a['logical_path'] for a in report['attachments']},set(ATTACHMENTS))
        for a in report['attachments']:
            n=a['logical_path']; b=ATTACHMENTS[n]
            self.assertEqual(a['status'],'PRESERVED_UNCHANGED')
            self.assertEqual(a['output_path'],root+'/'+n)
            self.assertEqual(a['bytes'],len(b))
            self.assertEqual(a['input_sha256'],hashlib.sha256(b).hexdigest())
            self.assertEqual(a['input_sha256'],a['output_sha256'])
        self.assertEqual(len(report['files']),len(expected))
        self.assertEqual(report['publication_state'],'PUBLISHED')

    def positive(self,source,root,wrapper='',resource='romfs'):
        before=(source.read_bytes() if source.is_file() else
                {p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()})
        rc,analysis=self.cli(source,analyze=True,report=False)
        self.assertEqual(rc,0); self.assertEqual(analysis['mod_root'],root)
        self.assertEqual(analysis['publication_state'],'NOT_REQUESTED')
        self.assertFalse(self.output.exists())
        self.assertEqual(analysis['pairs'][0]['status'],'MISSING_REFERENCE')
        self.assertFalse(analysis['pairs'][0]['reference_checked'])
        self.assertEqual(len(analysis['attachments']),len(ATTACHMENTS))
        for a in analysis['attachments']:
            self.assertEqual(a['status'],'PRESERVE_ELIGIBLE'); self.assertNotIn('output_sha256',a)
        # Attachments must not trigger any additional stock lookup.
        with mock.patch.object(x,'stock_file',wraps=x.stock_file) as lookup:
            rc,report=self.cli(source)
            lookup.assert_called_once_with(str(self.stock),LOGICAL)
        self.assertEqual(rc,0); self.assertEqual(report['report_state'],'PUBLISHED')
        self.assertEqual(report,json.loads(self.report.read_text(encoding='utf8')))
        self.check_output(root,report)
        prefix=wrapper+'/' if wrapper else ''
        inputs={f['logical_path']:f['input_path'] for f in report['files']}
        self.assertEqual(inputs[MODEL],prefix+resource+'/Model/BL/TEST.WIMDO')
        self.assertEqual(inputs[STREAM],prefix+resource+'/Model/BL/TEST.WISMT')
        for n in ATTACHMENTS: self.assertEqual(inputs[n],prefix+n)
        self.assertEqual(before,source.read_bytes() if source.is_file() else
                         {p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()})
        result=self.output.read_bytes()
        self.output.unlink(); self.report.unlink()
        return result,report

    def test_rootless_zip_and_folder_equivalence(self):
        rows=self.rows()+[('Unused',None),('romfs/Model',None)]
        a=self.archive(rows,'My Mod.zip'); b=self.folder(rows,'My Mod')
        self.assertEqual(self.positive(a,'My Mod'),self.positive(b,'My Mod'))

    def test_named_wrapper_unicode_zip_and_folder(self):
        name='\u6a21\u7d44 Name'
        rows=self.rows(name)+[(name,None),(name+'/docs',None)]
        a=self.archive(rows,'Outer.zip'); b=self.folder(rows,'Outer')
        self.assertEqual(self.positive(a,name,name),self.positive(b,name,name))

    def test_title_wrappers(self):
        for resource in ('atmosphere/contents/'+TITLE+'/romfs','contents/'+TITLE+'/romfs',TITLE+'/romfs'):
            for wrapper in ('','Inner Mod'):
                with self.subTest(resource=resource,wrapper=wrapper):
                    rows=self.rows(wrapper,resource)
                    a=self.archive(rows,'Flat.zip')
                    self.positive(a,wrapper or 'Flat',wrapper,resource)

    def test_title_wrapper_folder(self):
        resource='atmosphere/contents/'+TITLE+'/romfs'
        p=self.folder(self.rows('Inner Mod',resource),'Outer')
        self.positive(p,'Inner Mod','Inner Mod',resource)

    def test_archive_stem_only_last_suffix(self):
        self.positive(self.archive(self.rows(),'Example.v1.ZIP'),'Example.v1')

    def test_real_7z_equivalence(self):
        rows=self.rows('Inner Mod')+[('Inner Mod',None),('Inner Mod/docs',None)]
        p=self.root/'Outer.7z'; write_7z(p,rows)
        a=self.archive(rows,'Outer.zip')
        self.assertEqual(self.positive(p,'Inner Mod','Inner Mod'),self.positive(a,'Inner Mod','Inner Mod'))
        bad=self.root/'Mixed.7z'; write_7z(bad,self.rows('Inner Mod')+[('Outside.txt',b'x')])
        self.assert_rejected(bad,'INVALID_MOD_ROOT')

    def assert_rejected(self,source,code=None):
        before=source.read_bytes() if source.is_file() else None
        rc,r=self.cli(source)
        self.assertEqual(rc,2); self.assertEqual(r['publication_state'],'NOT_PUBLISHED')
        self.assertEqual(r['report_state'],'NOT_PUBLISHED')
        if code: self.assertEqual(r['reason_code'],code)
        self.assertTrue(r['reason']); self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())
        if before is not None: self.assertEqual(source.read_bytes(),before)
        return r

    def test_ambiguous_and_invalid_wrappers(self):
        variants=[
            self.rows('A')+self.rows('B'),
            self.rows('A')+[('Preview.PNG',b'x')],
            self.rows('A')+[('Unrelated',None)],
            self.rows('A')+[('romfs',None)],
            self.rows('Outer/Inner'),
            self.rows('','atmosphere/contents/0000000000000000/romfs'),
            self.rows('','contents/romfs'),
            self.rows('','exefs/romfs'),
            self.rows()+[('atmosphere/contents/'+TITLE+'/romfs',None)],
        ]
        for i,rows in enumerate(variants):
            with self.subTest(i=i): self.assert_rejected(self.archive(rows,f'bad{i}.zip'),'INVALID_MOD_ROOT')

    def test_invalid_fallback_root(self):
        self.assert_rejected(self.archive(self.rows(),'romfs.zip'),'INVALID_MOD_ROOT')

    def test_metadata_conflicts(self):
        for n,b in [('mod.json',b'author'),('MOD.JSON',b'author'),('Mod.Json',None),('mod.json/README',b'x')]:
            with self.subTest(n=n):
                p=self.archive(self.rows()+[(n,b)])
                rc,a=self.cli(p,analyze=True,report=False)
                self.assertEqual(rc,1); self.assertTrue(any(v['reason_code']=='METADATA_CONFLICT' for v in a['unsupported']))
                self.assert_rejected(p,'METADATA_CONFLICT')

    def test_unsupported_paths_and_types(self):
        names=['romfs/Preview.PNG','exefs/README','docs/cheats/a.txt','exefs_patches/a.txt',
               '.ard/file.pdf','opts/Preview.PNG','docs/run.exe','docs/run.py','docs/nested.zip',
               'docs/unknown.dat','contents/'+TITLE+'/Preview.PNG','romfs/data.bdat']
        for n in names:
            with self.subTest(n=n):
                p=self.archive(self.rows()+[(n,b'x')])
                rc,a=self.cli(p,analyze=True,report=False)
                self.assertEqual(rc,1); self.assertEqual(a['unsupported'][0]['input_path'],n)
                self.assert_rejected(p,'UNSUPPORTED_FORMAT')
        self.assert_rejected(self.archive(self.rows()+[('opts',None)]),'UNSUPPORTED_FORMAT')

    def test_missing_pair_and_attachment_only(self):
        self.assert_rejected(self.archive([r for r in self.rows() if not r[0].endswith('.WIMDO')]),'MISSING_PAIR')
        self.assert_rejected(self.archive([r for r in self.rows() if not r[0].endswith('.WISMT')]),'MISSING_PAIR')
        p=self.archive(list(ATTACHMENTS.items()))
        rc,a=self.cli(p,analyze=True,report=False)
        self.assertEqual(rc,1); self.assertEqual(len(a['attachments']),len(ATTACHMENTS))
        self.assert_rejected(p,'UNSUPPORTED_FORMAT')

    def test_path_and_directory_conflicts(self):
        variants=[
            [('preview.png',b'x')], [('Preview.PNG',None)],
            [('docs',b'x')], [('DOCS/Extra.txt',b'x')],
            [('docs/Extra.txt',None),('docs/extra.TXT',None)],
            [('Preview.PNG/Extra.txt',b'x')],
            [('docs/\u00e9.txt',b'x'),('docs/e\u0301.txt',b'y')],
            [('docs/I.txt',b'x'),('docs/\u0131.txt',b'y')],
            [('docs/../Escape.txt',b'x')], [('/Abs.txt',b'x')],
            [('docs/Bad:Name.txt',b'x')], [('docs/CON.txt',b'x')],
            [('docs/LPT\u00b9.txt',b'x')], [('docs/Trailing. /x.txt',b'x')],
            [('docs//Empty.txt',b'x')],
            [('romfs/model/bl/test.wimdo',b'x')],
        ]
        for i,rows in enumerate(variants):
            with self.subTest(i=i): self.assert_rejected(self.archive(self.rows()+rows,f'bad{i}.zip'))
        with mock.patch.object(x,'MAX_FILES',2):
            self.assert_rejected(self.archive(self.rows()))
        with mock.patch.object(x,'LIMIT',8):
            self.assert_rejected(self.archive(self.rows()))
        with mock.patch.object(x,'TOTAL',len(self.model)):
            self.assert_rejected(self.archive(self.rows()))

    def test_folder_control_and_destination(self):
        p=self.folder(self.rows()+[('opts',None)])
        self.assert_rejected(p,'UNSUPPORTED_FORMAT')
        q=self.folder(self.rows(),'Safe')
        rc,r=self.cli(q,report=False,output=q/'new.zip')
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'OUTPUT_CONFLICT'); self.assertFalse((q/'new.zip').exists())
        self.report=q/'new.json'
        rc,r=self.cli(q,analyze=True)
        self.assertEqual(rc,2); self.assertFalse(self.report.exists())

    def test_readback_rejects_corrupted_manifest_and_payload(self):
        p=self.archive(self.rows())
        writestr=zipfile.ZipFile.writestr
        for mode in ('bytes','missing','extra','directory','model','metadata'):
            def tamper(z,info,b,*args,**kwargs):
                n=info.filename
                if n.endswith('/Preview.PNG'):
                    if mode=='bytes': b=b'bad'+b[3:]
                    if mode=='missing': return
                    if mode=='extra':
                        writestr(z,'Other/Extra.txt',b'x')
                if mode=='directory' and n.endswith('/docs/'): return
                if mode=='model' and n.endswith('.wimdo'): b=b'bad'+b[3:]
                if mode=='metadata' and n.endswith('/mod.json'): b=b'{}'
                return writestr(z,info,b,*args,**kwargs)
            with self.subTest(mode=mode),mock.patch.object(zipfile.ZipFile,'writestr',tamper):
                self.assert_rejected(p,'ZIP_PUBLICATION_FAILED')

    def test_report_failure_preserves_verified_attachments(self):
        p=self.archive(self.rows('Inner Mod'))
        link=os.link
        def fail(src,dst):
            if Path(dst)==self.report: raise OSError(errno.EOPNOTSUPP,'report publication failed')
            return link(src,dst)
        with mock.patch.object(x.os,'link',fail): rc,r=self.cli(p)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'REPORT_PUBLICATION_FAILED')
        self.assertEqual(r['report_state'],'NOT_PUBLISHED'); self.assertFalse(self.report.exists())
        self.assertEqual(r['publication_state'],'PUBLISHED'); self.assertEqual(r['output'],str(self.output))
        self.assertIn('recovery',r)
        self.check_output('Inner Mod',r['result'])
        original=self.output.read_bytes()
        rc,r=self.cli(p,report=False)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'OUTPUT_CONFLICT')
        self.assertEqual(self.output.read_bytes(),original)

    def test_cleanup_failure_after_zip_publication(self):
        p=self.archive(self.rows('Inner Mod'))
        original=tempfile.TemporaryDirectory
        class FailingCleanup(original):
            def __exit__(self,*args):
                super().__exit__(*args)
                raise OSError('synthetic cleanup failure')
        with mock.patch.object(x.tempfile,'TemporaryDirectory',FailingCleanup): rc,r=self.cli(p)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'ZIP_PUBLICATION_FAILED')
        self.assertEqual(r['publication_state'],'PUBLISHED')
        self.assertEqual(r['report_state'],'NOT_PUBLISHED'); self.assertFalse(self.report.exists())
        self.check_output('Inner Mod',r['result'])


if __name__=='__main__': unittest.main()
