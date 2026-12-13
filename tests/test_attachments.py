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
    if os.name=='nt':
        op=bind('archive_write_open_filename_w',I,[P,C.c_wchar_p])
        filename=os.fspath(path)
    else:
        op=bind('archive_write_open_filename',I,[P,S])
        filename=os.fsencode(path)
    header=bind('archive_write_header',I,[P,P])
    data=bind('archive_write_data',C.c_ssize_t,[P,S,C.c_size_t])
    close=bind('archive_write_close',I,[P])
    free=bind('archive_write_free',I,[P])
    entry_new=bind('archive_entry_new',P,[])
    entry_free=bind('archive_entry_free',None,[P])
    # Windows archive writer expects its native WCS representation for
    # conversion to UTF-16LE; do not depend on the process ANSI code page.
    if os.name=='nt':
        pathname=bind('archive_entry_copy_pathname_w',None,[P,C.c_wchar_p])
        encode_name=lambda n:n
    else:
        pathname=bind('archive_entry_set_pathname_utf8',None,[P,S])
        encode_name=lambda n:n.encode('utf8')
    error=bind('archive_error_string',S,[P])
    filetype=bind('archive_entry_set_filetype',None,[P,I])
    perm=bind('archive_entry_set_perm',None,[P,I])
    size=bind('archive_entry_set_size',None,[P,C.c_longlong])
    h=new()
    if not h: raise RuntimeError('archive_write_new failed')
    try:
        if fmt(h)!=0 or op(h,filename)!=0: raise RuntimeError('7z writer open failed')
        for n,b in rows:
            e=entry_new()
            try:
                pathname(e,encode_name(n))
                filetype(e,stat.S_IFDIR if b is None else stat.S_IFREG)
                perm(e,0o755 if b is None else 0o644)
                size(e,0 if b is None else len(b))
                if header(h,e)!=0: raise RuntimeError('7z writer header failed: '+n+' '+repr(error(h)))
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
        with mock.patch.object(x.catalog.ReferenceContext,'lookup',autospec=True,
                               side_effect=x.catalog.ReferenceContext.lookup) as lookup:
            rc,report=self.cli(source)
            lookup.assert_called_once()
            self.assertIsInstance(lookup.call_args.args[0],x.catalog.ReferenceContext)
            self.assertEqual(lookup.call_args.args[1:],(LOGICAL,))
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


    def test_component_length_encoding_boundaries(self):
        # The independent expected counts include the suffix, not separators.
        cases=[('a'*251+'.txt',255,255),('a'*252+'.txt',256,256),
               ('\u4e00'*83+'aa.txt',89,255),('\u4e00'*83+'aaa.txt',90,256),
               ('\U0001f680'*62+'abc.txt',131,255),('\U0001f680'*62+'abcd.txt',132,256),
               ('\U0001f680'*125+'a.txt',255,505),('\U0001f680'*125+'ab.txt',256,506)]
        for name,units,size in cases:
            with self.subTest(units=units,size=size):
                self.assertEqual(sum(1+(ord(c)>0xffff) for c in name),units)
                self.assertEqual(len(name.encode('utf8')),size)
                if units<=255 and size<=255:
                    self.assertEqual(x.safe_name('docs/'+name),'docs/'+name)
                else:
                    with self.assertRaises(x.Failure) as caught: x.safe_name('docs/'+name)
                    self.assertEqual(caught.exception.code,'PATH_COMPONENT_TOO_LONG')
                    self.assertIn(repr(name),str(caught.exception))
                    self.assertIn(f'UTF-16 {units} code units',str(caught.exception))
                    self.assertIn(f'UTF-8 {size} bytes',str(caught.exception))

    def check_component_boundary_output(self,source,root,extra,extract=False):
        rc,a=self.cli(source,analyze=True,report=False)
        self.assertEqual(rc,0); self.assertEqual(a['mod_root'],root)
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())
        self.assertEqual({v['logical_path'] for v in a['attachments']},set(ATTACHMENTS)|set(extra))
        self.assertTrue(all(v['status']=='PRESERVE_ELIGIBLE' for v in a['attachments']))
        rc,r=self.cli(source); self.assertEqual(rc,0)
        self.assertEqual((r['publication_state'],r['report_state']),('PUBLISHED','PUBLISHED'))
        self.assertEqual(r,json.loads(self.report.read_text(encoding='utf8')))
        self.assertEqual(r['mod_root'],root); self.assertEqual(r['unsupported'],[])
        self.assertEqual(r['pairs'][0]['status'],'CONVERTED_STATIC')
        expected={root+'/'+n:b for n,b in {**ATTACHMENTS,**extra,MODEL:self.mm,STREAM:self.ww}.items()}
        dirs={root+'/'}
        for name in expected:
            parts=name.split('/')
            dirs.update('/'.join(parts[:i])+'/' for i in range(1,len(parts)))
        metadata=root+'/mod.json'
        with zipfile.ZipFile(self.output) as z:
            names=z.namelist(); self.assertEqual(len(names),len(set(names)))
            self.assertEqual(set(names),set(expected)|dirs|{metadata}); self.assertIsNone(z.testzip())
            for n in dirs: self.assertTrue(z.getinfo(n).is_dir()); self.assertEqual(z.read(n),b'')
            for n,b in expected.items(): self.assertEqual(z.read(n),b)
            self.assertEqual(json.loads(z.read(metadata)),{'name':'Display Name','game':'3.0.1',
                'version':x.VERSION,'description':'Offline model shader migration; in-game verification required.'})
            if extract:
                target=self.root/'Extracted'; z.extractall(target)
                for n,b in expected.items(): self.assertEqual((target/n).read_bytes(),b)
                self.assertTrue((target/metadata).is_file())
        for v in r['attachments']:
            n=v['logical_path']; b={**ATTACHMENTS,**extra}[n]
            self.assertEqual(v['status'],'PRESERVED_UNCHANGED'); self.assertEqual(v['output_path'],root+'/'+n)
            self.assertEqual(v['bytes'],len(b)); self.assertEqual(v['input_sha256'],hashlib.sha256(b).hexdigest())
            self.assertEqual(v['output_sha256'],v['input_sha256'])
        self.assertEqual({v['logical_path'] for v in r['attachments']},set(ATTACHMENTS)|set(extra))
        return self.output.read_bytes()

    def test_component_length_valid_zip(self):
        root='R'*255; parent='P'*255; unicode_parent='\u4e00'*85
        extra={'a'*251+'.txt':b'\x00\xff',parent+'/Empty.txt':b'',
               unicode_parent+'/\u8aaa.txt':b'\xef\xbb\xbf',
               '\u4e00'*83+'aa.txt':b'bmp', '\U0001f680'*62+'abc.txt':b'non-bmp'}
        rows=self.rows(root)+[(root+'/'+n,b) for n,b in extra.items()]+[(root+'/'+parent,None)]
        p=self.archive(rows); before=p.read_bytes()
        # Do not require a particular Windows long-path configuration for this ZIP test.
        self.check_component_boundary_output(p,root,extra,extract=os.name=='posix')
        self.assertEqual(p.read_bytes(),before)

    def assert_component_length_rejected(self,source,name,existing_output=False):
        # Exercise both CLI modes with an actual non-UTF-8 diagnostic stream.
        for mode in ('analyze','convert'):
            args=[mode,str(source),'--report',str(self.report)]
            if mode=='convert':
                args+=['--stock-romfs',str(self.stock),'--main',str(self.main),'--output',str(self.output)]
            out=io.StringIO(); raw=io.BytesIO()
            with io.TextIOWrapper(raw,encoding='ascii',errors='strict') as err:
                with redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
                err.flush(); wire=raw.getvalue()
            self.assertEqual(rc,2); self.assertEqual(out.getvalue(),'')
            r=json.loads(wire.decode('ascii'))
            self.assertEqual(r['reason_code'],'PATH_COMPONENT_TOO_LONG'); self.assertIn(repr(name),r['reason'])
            self.assertEqual(r['publication_state'],'NOT_REQUESTED' if mode=='analyze' else 'NOT_PUBLISHED')
            self.assertEqual(r['report_state'],'NOT_PUBLISHED'); self.assertFalse(self.report.exists())
            if existing_output: self.assertEqual(self.output.read_bytes(),b'prior output')
            else: self.assertFalse(self.output.exists())

    def test_component_length_reject_zip_entries(self):
        filename='a'*252+'.txt'; root='R'*256; parent='P'*256
        bmp='\u4e00'*83+'aaa.txt'; supplementary='\U0001f680'*62+'abcd.txt'
        cases=[(self.rows()+[(filename,b'x')],filename), (self.rows(root),root),
               (self.rows()+[(parent+'/README',b'x')],parent),
               (self.rows()+[(parent,None)],parent),
               (self.rows()+[(bmp,b'x')],bmp), (self.rows()+[(supplementary,b'x')],supplementary)]
        for i,(rows,name) in enumerate(cases):
            with self.subTest(case=i):
                p=self.archive(rows,f'length{i}.zip'); before=p.read_bytes()
                self.assert_component_length_rejected(p,name)
                self.output.write_bytes(b'prior output')
                try: self.assert_component_length_rejected(p,name,existing_output=True)
                finally: self.output.unlink()
                self.assertEqual(p.read_bytes(),before)

    def test_component_length_derived_root_and_canonical(self):
        # Archive basename/stem and canonical paths are exercised without requiring
        # the host filesystem to create an unrepresentable name.
        self.assertEqual(x.resolve_package(self.rows(),'R'*255).mod_root,'R'*255)
        with self.assertRaises(x.Failure) as caught: x.resolve_package(self.rows(),'R'*256)
        self.assertEqual(caught.exception.code,'PATH_COMPONENT_TOO_LONG')
        good='\u0130'*83; bad='\u0130'*84
        canonical='i\u0307'*83
        self.assertEqual(len((canonical+'.wismt').encode('utf8')),255)
        p=x.resolve_package([('romfs/'+good+'.wimdo',self.model),('romfs/'+good+'.wismt',self.stream)],'Mod')
        self.assertEqual(set(p.models),{'romfs/'+canonical+'.wimdo','romfs/'+canonical+'.wismt'})
        # Original component is within both limits; lower() expands it past 255 UTF-8 bytes.
        original=bad+'.wismt'; expanded='i\u0307'*84+'.wismt'
        self.assertEqual(len(original.encode('utf8')),174); self.assertEqual(len(expanded.encode('utf8')),258)
        source=self.archive([('romfs/'+original,self.stream)])
        self.assert_component_length_rejected(source,expanded)

    def test_component_length_folder_shared_validation(self):
        good='a'*251+'.txt'; bad='a'*252+'.txt'
        if os.name=='posix':
            p=self.folder(self.rows()+[(good,b'boundary')],'Folder')
            a=self.archive(self.rows()+[(good,b'boundary')],'Folder.zip')
            before=(p/good).read_bytes()
            actual=self.check_component_boundary_output(p,'Folder',{good:b'boundary'})
            self.output.unlink(); self.report.unlink()
            self.assertEqual(actual,self.check_component_boundary_output(a,'Folder',{good:b'boundary'}))
            self.assertEqual((p/good).read_bytes(),before)
            self.output.unlink(); self.report.unlink()
        # An overlong file cannot be created on the usual host FS. Inject reader
        # rows at the shared parser boundary, not the validation itself.
        p=self.folder(self.rows(),'SyntheticFolder')
        with mock.patch.object(x,'read_folder',side_effect=lambda _:iter(self.rows()+[(bad,b'x')])):
            self.assert_component_length_rejected(p,bad)

    def test_component_length_final_manifest_and_readback(self):
        bad='a'*252+'.txt'; root='Mod'; self.output.write_bytes(b'prior output')
        with self.assertRaises(x.Failure) as caught:
            x.write_zip(self.output,{root+'/mod.json':b'{}',root+'/'+bad:b'x'},root)
        self.assertEqual(caught.exception.code,'PATH_COMPONENT_TOO_LONG')
        self.assertEqual(self.output.read_bytes(),b'prior output'); self.output.unlink()
        # Fault-inject an actual overlong member into the temporary ZIP only.
        # CRC is valid; readback must reject the actual name and never publish.
        source=self.archive(self.rows()); before=source.read_bytes()
        writestr=zipfile.ZipFile.writestr
        def tamper(z,info,b,*args,**kwargs):
            if info.filename.endswith('/Preview.PNG'):
                info.filename=info.filename.rsplit('/',1)[0]+'/'+bad
                info.orig_filename=info.filename
            return writestr(z,info,b,*args,**kwargs)
        with mock.patch.object(zipfile.ZipFile,'writestr',tamper):
            r=self.assert_rejected(source,'ZIP_PUBLICATION_FAILED')
        self.assertIn('PATH_COMPONENT_TOO_LONG',r['reason']); self.assertIn(repr(bad),r['reason'])
        self.assertEqual(source.read_bytes(),before)

    def test_component_length_real_7z(self):
        good='\u4e00'*83+'aa.txt'; bad='a'*252+'.txt'
        rows=self.rows('Inner Mod')+[('Inner Mod/'+good,b'boundary')]
        p=self.root/'Outer.7z'; write_7z(p,rows); before=p.read_bytes()
        self.check_component_boundary_output(p,'Inner Mod',{good:b'boundary'})
        self.assertEqual(p.read_bytes(),before); self.output.unlink(); self.report.unlink()
        q=self.root/'TooLong.7z'; write_7z(q,self.rows()+[(bad,b'x')]); before=q.read_bytes()
        self.assert_component_length_rejected(q,bad); self.assertEqual(q.read_bytes(),before)



    # XC2-020: literal source IDs/paths are independent of the production allowlist.
    def title_resources(self):
        return ('romfs', *(
            resource for tid in ('0100E95004038000','0100e95004038000',
                                 '0100E95004039001','0100e95004039001')
            for resource in (tid+'/RoMfS','CoNtEnTs/'+tid+'/romfs',
                             'AtMoSpHeRe/CONTENTS/'+tid+'/ROMFS')))

    def title_rows(self,wrapper,resource):
        # Real directory entries as well as inferred parents; no game assets.
        prefix=wrapper+'/' if wrapper else ''
        parts=(prefix+resource).split('/')
        return self.rows(wrapper,resource)+[('/'.join(parts[:i]),None)
                                           for i in range(1,len(parts)+1)]

    def title_projection(self,report):
        # Only the input spellings differ between equivalent wrappers; every
        # logical/output path and all other report fields remain comparable.
        result=dict(report)
        for field in ('files','attachments'):
            rows=[dict(row) for row in report[field]]
            for row in rows: row.pop('input_path')
            result[field]=sorted(rows,key=lambda row:row['logical_path'])
        return result

    def title_failure(self,source,code):
        before=(source.read_bytes() if source.is_file() else
                {p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()})
        rc,r=self.cli(source,analyze=True)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],code)
        self.assertEqual((r['publication_state'],r['report_state']),('NOT_REQUESTED','NOT_PUBLISHED'))
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())
        self.assert_rejected(source,code)
        self.output.write_bytes(b'existing output')
        rc,r=self.cli(source)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],code)
        self.assertEqual((r['publication_state'],r['report_state']),('NOT_PUBLISHED','NOT_PUBLISHED'))
        self.assertEqual(self.output.read_bytes(),b'existing output'); self.assertFalse(self.report.exists())
        self.output.unlink()
        self.assertEqual(before,source.read_bytes() if source.is_file() else
                         {p.relative_to(source).as_posix():p.read_bytes() for p in source.rglob('*') if p.is_file()})

    def test_source_title_wrapper_zip_folder_matrix(self):
        stock=(self.stock/LOGICAL).read_bytes(); main=self.main.read_bytes()
        for wrapper in ('','\u6a21\u7d44 Title'):
            root=wrapper or 'Package'; expected=None
            for i,resource in enumerate(self.title_resources()):
                with self.subTest(wrapper=wrapper,resource=resource):
                    parent=self.root/('case-'+str(bool(wrapper))+'-'+str(i)); parent.mkdir()
                    rows=self.title_rows(wrapper,resource)
                    a=self.archive(rows,str(parent.relative_to(self.root)/'Package.zip'))
                    b=self.folder(rows,str(parent.relative_to(self.root)/'Package'))
                    # The existing helper verifies actual manifest/CRC/payload,
                    # exact input paths, attachments and one exact donor lookup.
                    actual=self.positive(a,root,wrapper,resource)
                    self.assertEqual(actual,self.positive(b,root,wrapper,resource))
                    data,report=actual
                    pair=report['pairs'][0]
                    self.assertEqual(pair['stock_source_type'],'LOOSE')
                    self.assertEqual(pair['stock_sha256'],hashlib.sha256(stock).hexdigest())
                    self.assertEqual((pair['wimdo'],pair['wismt']),(MODEL,STREAM))
                    rc,analysis=self.cli(a,analyze=True,report=False)
                    self.assertEqual(rc,0); self.assertNotIn('stock_source_type',analysis['pairs'][0])
                    inputs={row['logical_path']:row['input_path'] for row in analysis['files']}
                    self.assertEqual(inputs[MODEL],(wrapper+'/' if wrapper else '')+resource+'/Model/BL/TEST.WIMDO')
                    self.assertEqual(inputs[STREAM],(wrapper+'/' if wrapper else '')+resource+'/Model/BL/TEST.WISMT')
                    projected=(data,self.title_projection(report),self.title_projection(analysis))
                    if expected is None: expected=projected
                    else: self.assertEqual(projected,expected)
        self.assertEqual((self.stock/LOGICAL).read_bytes(),stock); self.assertEqual(self.main.read_bytes(),main)

    def test_source_title_wrapper_real_7z_matrix(self):
        resources=('romfs','0100E95004038000/romfs','contents/0100e95004038000/romfs',
                   'atmosphere/contents/0100E95004038000/romfs',
                   '0100e95004039001/romfs','CoNtEnTs/0100E95004039001/RoMfS',
                   'AtMoSpHeRe/CONTENTS/0100e95004039001/ROMFS')
        for wrapper in ('','Inner Mod'):
            expected=None
            for i,resource in enumerate(resources):
                with self.subTest(wrapper=wrapper,resource=resource):
                    parent=self.root/('seven-'+str(bool(wrapper))+'-'+str(i)); parent.mkdir()
                    rows=self.title_rows(wrapper,resource)
                    p=parent/'Package.7z'; write_7z(p,rows)
                    a=self.archive(rows,str(parent.relative_to(self.root)/'Package.zip'))
                    root=wrapper or 'Package'
                    actual=self.positive(p,root,wrapper,resource)
                    self.assertEqual(actual,self.positive(a,root,wrapper,resource))
                    projected=(actual[0],self.title_projection(actual[1]))
                    if expected is None: expected=projected
                    else: self.assertEqual(projected,expected)
        for i,rows in enumerate((self.rows('Inner Mod','contents/0100E95004039002/romfs'),
                                 self.rows('Inner Mod','contents/0100E95004039001/romfs')+
                                 [('Inner Mod/contents/0100E95004038000/romfs',None)])):
            p=self.root/f'bad-title-{i}.7z'; write_7z(p,rows); self.title_failure(p,'INVALID_MOD_ROOT')

    def test_source_title_wrapper_rejections(self):
        variants=[]
        for tid in ('0100E95004039002','0100E95004038800','0100E95004038001','0100E95104038000',
                    '0000000000000000'):
            for resource in (tid+'/romfs','contents/'+tid+'/romfs','atmosphere/contents/'+tid+'/romfs'):
                variants.extend(self.rows(wrapper,resource) for wrapper in ('','Inner Mod'))
        variants.extend([
            self.rows('Inner Mod','contents/0100E9500403900\uFF11/romfs'),
            self.rows('Outer/Inner','contents/0100E95004039001/romfs'),
            self.rows('Inner Mod','contents/0100E95004039001/Extra/romfs'),
            self.rows('Inner Mod','contents/0100E95004039001/romfs')+[('Outside.txt',b'x')],
            self.rows('Inner Mod','contents/0100E95004039001/romfs')+[('Unrelated',None)],
            self.rows('Inner Mod','contents/0100E95004039001/romfs')+[('Inner Mod/romfs',None)],
            self.rows('Inner Mod','contents/0100E95004039001/romfs')+[('Inner Mod/contents/0100E95004038000/romfs',None)],
            self.rows('Inner Mod','contents/0100E95004039001/romfs')+[('Inner Mod/0100E95004039001/romfs',None)],
            self.rows('','contents/0100E95004039001/romfs')+[('romfs/Model/BL/TEST.WIMDO',self.model),
                                                            ('romfs/Model/BL/TEST.WISMT',self.stream)],
            self.rows('','contents/0100E95004039001/romfs')+[('contents/0100E95004038000/romfs/Model/BL/TEST.WIMDO',self.model),
                                                                             ('contents/0100E95004038000/romfs/Model/BL/TEST.WISMT',self.stream)],
        ])
        stock=(self.stock/LOGICAL).read_bytes(); main=self.main.read_bytes()
        for i,rows in enumerate(variants):
            with self.subTest(case=i):
                a=self.archive(rows,f'BadTitle{i}.zip'); b=self.folder(rows,f'BadTitle{i}')
                self.title_failure(a,'INVALID_MOD_ROOT'); self.title_failure(b,'INVALID_MOD_ROOT')
        self.assertEqual((self.stock/LOGICAL).read_bytes(),stock); self.assertEqual(self.main.read_bytes(),main)

    def test_dlc_wrapper_original_guardrails(self):
        resource='contents/0100E95004039001/romfs'; prefix='Inner Mod/'
        rows=self.rows('Inner Mod',resource)
        for i,(name,data,code) in enumerate((
            (prefix+'mod.json',b'{}','METADATA_CONFLICT'),
            (prefix+'docs/Run.exe',b'x','UNSUPPORTED_FORMAT'),
            (prefix+'contents/0100E95004039002/README',b'x','UNSUPPORTED_FORMAT'),
            (prefix+resource+'/data.bdat',b'x','UNSUPPORTED_FORMAT'),
            (prefix+'docs/../Escape.txt',b'x','FAILED'),
            (prefix+'docs/CON.txt',b'x','FAILED'),
            (prefix+resource+'/model/bl/test.wimdo',b'x','FAILED'),
        )):
            with self.subTest(name=name):
                p=self.archive(rows+[(name,data)],f'Guard{i}.zip')
                with mock.patch.object(x.catalog.ReferenceContext,'lookup',side_effect=AssertionError('unexpected donor lookup')):
                    self.assert_rejected(p,code)

    def test_dlc_wrapper_exact_donor_and_target(self):
        import struct
        from test_converter import make_arh
        resource='contents/0100E95004039001/romfs'
        plain=self.archive(self.rows('Inner Mod'),'Plain.zip')
        dlc=self.archive(self.rows('Inner Mod',resource),'DLC.zip')
        donor=self.stock/LOGICAL; stock=donor.read_bytes(); main=self.main.read_bytes()
        original=(plain.read_bytes(),dlc.read_bytes())
        expected=None
        for kind in ('LOOSE','ARH_RAW','ARH_XBC1'):
            with self.subTest(kind=kind):
                if kind!='LOOSE':
                    if donor.exists(): donor.unlink()
                    make_arh(self.stock,stock,0 if kind=='ARH_RAW' else 2)
                before={p.relative_to(self.stock).as_posix():p.read_bytes()
                        for p in self.stock.rglob('*') if p.is_file()}
                a=self.positive(plain,'Inner Mod','Inner Mod')
                b=self.positive(dlc,'Inner Mod','Inner Mod',resource)
                self.assertEqual(a[0],b[0])
                self.assertEqual(self.title_projection(a[1]),self.title_projection(b[1]))
                self.assertEqual(b[1]['pairs'][0]['stock_source_type'],kind)
                self.assertEqual(b[1]['pairs'][0]['stock_sha256'],hashlib.sha256(stock).hexdigest())
                if expected is None: expected=b[0]
                else: self.assertEqual(b[0],expected)
                self.assertEqual(before,{p.relative_to(self.stock).as_posix():p.read_bytes()
                                         for p in self.stock.rglob('*') if p.is_file()})
        # A DLC-prefixed file is not an alternate donor namespace.
        (self.stock/'bf2.arh').unlink(); (self.stock/'bf2.ard').unlink()
        alternate=self.stock/'0100E95004039001'/LOGICAL
        alternate.parent.mkdir(parents=True); alternate.write_bytes(stock)
        self.assert_rejected(dlc,'MISSING_REFERENCE')
        make_arh(self.stock,stock,0)
        arh=self.stock/'bf2.arh'; data=bytearray(arh.read_bytes())
        to,ts=struct.unpack_from('<II',data,20); key=struct.unpack_from('<I',data,36)[0]^0x0c0cacac
        trie=bytearray(x.xor4(data[to:to+ts],key)); struct.pack_into('<ii',trie,8*ord('M'),1,-1)
        data[to:to+ts]=x.xor4(trie,key); arh.write_bytes(data)
        self.assertEqual(len(x.arh_matches(data,LOGICAL)),2); self.assert_rejected(dlc,'AMBIGUOUS_REFERENCE')
        donor.write_bytes(stock)
        self.main.write_bytes(b'NSO0'+bytes(92)); self.assert_rejected(dlc,'FAILED')
        self.main.write_bytes(main)
        _,bad=make_pair(63,[b'gOther',b'U_Material s1'])
        donor.write_bytes(bad); self.assert_rejected(dlc,'UNSUPPORTED_FORMAT')
        self.assertEqual((plain.read_bytes(),dlc.read_bytes()),original)
        self.assertEqual(alternate.read_bytes(),stock); self.assertEqual(self.main.read_bytes(),main)

    def test_dlc_wrapper_report_recovery_and_no_replace(self):
        resource='contents/0100E95004039001/romfs'
        p=self.archive(self.rows('Inner Mod',resource))
        before=p.read_bytes(); stock=(self.stock/LOGICAL).read_bytes(); main=self.main.read_bytes()
        expected,report=self.positive(p,'Inner Mod','Inner Mod',resource)
        link=os.link
        def fail_report(src,dst):
            if Path(dst)==self.report: raise OSError(errno.EOPNOTSUPP,'synthetic report failure')
            return link(src,dst)
        with mock.patch.object(x.os,'link',fail_report): rc,r=self.cli(p)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'REPORT_PUBLICATION_FAILED')
        self.assertEqual((r['publication_state'],r['report_state']),('PUBLISHED','NOT_PUBLISHED'))
        self.assertFalse(self.report.exists()); self.assertEqual(r['output'],str(self.output))
        self.assertIn('recovery',r); self.check_output('Inner Mod',r['result'])
        report['report_state']='NOT_PUBLISHED'; self.assertEqual(r['result'],report)
        self.assertEqual(self.output.read_bytes(),expected)
        rc,r=self.cli(p,report=False)
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'OUTPUT_CONFLICT')
        self.assertEqual(self.output.read_bytes(),expected); self.assertFalse(self.report.exists())
        self.assertEqual(p.read_bytes(),before); self.assertEqual((self.stock/LOGICAL).read_bytes(),stock)
        self.assertEqual(self.main.read_bytes(),main)


if __name__=='__main__': unittest.main()
