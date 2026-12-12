# SPDX-License-Identifier: GPL-3.0-or-later
import errno, io, json, os, struct, tempfile, unittest, zipfile, zlib
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock
import xc2mod as x

LOGICAL='model/bl/test.wismt'
MODEL='romfs/model/bl/test.wimdo'
STREAM='romfs/'+LOGICAL

def rooted_entries(root):
    return {root+'/'+n for n in ('','romfs/','romfs/model/','romfs/model/bl/',MODEL,STREAM,'mod.json')}

def spch(names, padding=0):
    # Two independent synthetic programs; no game data.
    base=0x50; programs=[b'SLCT\x00'+n+b'\x00'+b'x'*padding for n in names]
    table=bytearray(base); table[:4]=b'HCPS'; x.put(table,8,0x30); x.put(table,12,len(programs)); x.put(table,24,base); x.put(table,28,sum(map(len,programs)))
    off=0
    for i,p in enumerate(programs): x.put(table,0x30+i*8,off); off+=len(p)
    return bytes(table)+b''.join(programs)

def wrap(raw):
    c=zlib.compress(raw); h=bytearray(48); h[:4]=b'xbc1'; x.put(h,4,1);x.put(h,8,len(raw));x.put(h,12,len(c));
    b=bytes(h)+c;return b+bytes(x.align(len(b),16)-len(b))

def make_pair(flags,names,padding=0):
    c=spch(names,padding); raw=b'ABCD'+c+b'TAIL'; s0=wrap(raw); s1=wrap(b'other-stream');
    h=bytearray(0xc0);h[:4]=b'DRSM';x.put(h,4,10001);x.put(h,12,0x10)
    struct.pack_into('<8I',h,0x10,0x1001,flags,3,0x28,2,0x64,0,1)
    for i,(off,sz) in enumerate([(0,4),(4,len(c)),(4+len(c),4)]): struct.pack_into('<IIH',h,0x10+0x28+20*i,off,sz,0)
    struct.pack_into('<III',h,0x10+0x64,len(s0),len(raw),len(h));struct.pack_into('<III',h,0x10+0x64+12,len(s1),12,len(h)+len(s0))
    w=bytes(h)+s0+s1; d=x.parse_drsm(w);m=bytearray(0x80+d['header_len']);m[:4]=b'DMXM';x.put(m,0x24,0x80);m[0x80:]=w[d['main']:d['main']+d['header_len']];return bytes(m),w

def make_arh(root, payload, flags):
    # Single exact logical path in an artificial arh1 radix trie.
    key=0x12345678; st=b'\0\0'+LOGICAL[1:].encode()+b'\0'+struct.pack('<I',0)
    trie=bytearray(8*110);struct.pack_into('<ii',trie,0,-1,0);struct.pack_into('<ii',trie,8*ord('m'),1,-1)
    so=40;to=so+len(st);eo=to+len(trie);h=bytearray(40);h[:4]=b'arh1';struct.pack_into('<7I',h,12,so,len(st),to,len(trie),eo,1,key)
    if flags==0: data=payload;comp=len(data);unc=0
    else: data=wrap(payload);comp=x.u32(data,12);unc=len(payload);data=data[:48+comp]
    index=bytes(h)+x.xor4(st,key^0x0c0cacac^0xffffffff)+x.xor4(trie,key^0x0c0cacac)+struct.pack('<QIIII',3,comp,unc,flags,0)
    (root/'bf2.arh').write_bytes(index);(root/'bf2.ard').write_bytes(b'pad'+data)

class TestConverter(unittest.TestCase):
    def setUp(self):
        self.model,self.mod=make_pair(15,[b'gColor vTex1 s0',b'U_Material s1']);_,self.stock=make_pair(63,[b'gColor vTex1 s0 gMotion',b'U_Material s1 gMotion'],80)
    def test_convert_pair(self):
        m,w=x.patch_pair(self.model,self.mod,self.stock); d=x.parse_drsm(w);a=x.parse_drsm(self.mod);b=x.parse_drsm(self.stock)
        self.assertEqual(d['flags'],63);self.assertEqual(d['chunk'],b['chunk']); self.assertEqual(d['raw'][:4],b'ABCD');self.assertEqual(d['raw'][-4:],b'TAIL');self.assertEqual(w[d['stream0_off']+d['stream0_comp']:],self.mod[a['stream0_off']+a['stream0_comp']:]); self.assertEqual(x.mx_offset(m,d,w),0x80)
        self.assertEqual(m[:0x80],self.model[:0x80]);self.assertEqual(len(m),len(self.model));self.assertEqual(d['streams'][1][2],a['streams'][1][2]+d['stream0_comp']-a['stream0_comp'])
    def test_shader_mismatch(self):
        _,s=make_pair(63,[b'gOther',b'U_Material s1']);self.assertRaisesRegex(x.Failure,'interfaces',x.patch_pair,self.model,self.mod,s)
    def test_shader_count_mismatch(self):
        _,s=make_pair(63,[b'gColor']);self.assertRaisesRegex(x.Failure,'different shader counts',x.patch_pair,self.model,self.mod,s)
    def test_stock_ns1_rejected(self): self.assertRaisesRegex(x.Failure,'NS2 stock',x.patch_pair,self.model,self.mod,self.mod)
    def test_mx_mismatch(self):
        m=bytearray(self.model);m[0x84]^=1;self.assertRaisesRegex(x.Failure,'mismatch',x.patch_pair,bytes(m),self.mod,self.stock)
    def test_truncation(self): self.assertRaises(x.Failure,x.parse_drsm,self.mod[:-1])
    def test_wrong_target(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'main';p.write_bytes(b'NSO0'+bytes(92));self.assertRaisesRegex(x.Failure,'Build ID',x.version_check,p)
    def test_zip_path_escape(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('../bad',b'x')
            self.assertRaises(x.Failure,x.intake,p)
    def test_zip_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('A/romfs/foo',b'x');z.writestr('A/romfs/FOO',b'y')
            self.assertRaisesRegex(x.Failure,'duplicate',x.intake,p)
    def test_zip_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.zip';i=zipfile.ZipInfo('romfs/a');i.create_system=3;i.external_attr=(0o120777<<16)
            with zipfile.ZipFile(p,'w') as z:z.writestr(i,'/tmp/a')
            self.assertRaisesRegex(x.Failure,'nonregular',x.intake,p)
    def test_unsupported(self):
        r=x.inspect_mod({'romfs/common.bdat':b'not game data'});self.assertEqual(r['unsupported'][0]['status'],'UNSUPPORTED');self.assertEqual(r['pairs'],[])
    def test_missing_pair(self): self.assertEqual(x.inspect_mod({STREAM:self.mod})['pairs'][0]['status'],'FAILED')
    def test_missing_wismt(self): self.assertEqual(x.inspect_mod({MODEL:self.model})['pairs'][0]['status'],'FAILED')
    def test_archived_raw(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);make_arh(p,self.stock,0);self.assertEqual(x.stock_file(p,LOGICAL),self.stock)
    def test_archived_zlib(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);make_arh(p,self.stock,2);self.assertEqual(x.stock_file(p,LOGICAL),self.stock)
    def test_missing_stock(self):
        with tempfile.TemporaryDirectory() as t:self.assertRaisesRegex(x.Failure,'MISSING_REFERENCE',x.stock_file,t,LOGICAL)
    def test_package_and_no_replace(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);nso=bytearray(96);nso[:4]=b'NSO0';nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID;(p/'main').write_bytes(nso)
            make_arh(p,self.stock,2);o=p/'result.zip';r=x.convert({MODEL:self.model,STREAM:self.mod},p,p/'main',o,'Synthetic')
            self.assertEqual(r['pairs'][0]['status'],'CONVERTED_STATIC')
            with zipfile.ZipFile(o) as z:self.assertEqual(json.loads(z.read('Mod/mod.json'))['game'],'3.0.1');self.assertEqual(set(z.namelist()),rooted_entries('Mod'))
            before=o.read_bytes();self.assertRaises(x.Failure,x.convert,{MODEL:self.model,STREAM:self.mod},p,p/'main',o,'Synthetic');self.assertEqual(o.read_bytes(),before)
    def test_no_partial_on_missing_reference(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);nso=bytearray(96);nso[:4]=b'NSO0';nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID;(p/'main').write_bytes(nso);out=p/'result.zip'
            self.assertRaisesRegex(x.Failure,'MISSING_REFERENCE',x.convert,{MODEL:self.model,STREAM:self.mod},p,p/'main',out,'Synthetic');self.assertFalse(out.exists())
class TestPublication(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.source=self.root/'source.zip'
        self.output=self.root/'output.zip'; self.report=self.root/'report.json'; self.main=self.root/'main'
        model,mod=make_pair(15,[b'gColor vTex1 s0',b'U_Material s1'])
        self.files={MODEL:model,STREAM:mod}
        _,self.stock=make_pair(63,[b'gColor vTex1 s0 gMotion',b'U_Material s1 gMotion'],80)
        self.write_source(); self.stock_path=self.root/LOGICAL; self.stock_path.parent.mkdir(parents=True); self.stock_path.write_bytes(self.stock)
        nso=bytearray(96); nso[:4]=b'NSO0'; nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID; self.main.write_bytes(nso)

    def write_source(self):
        with zipfile.ZipFile(self.source,'w') as z:
            for n,b in self.files.items(): z.writestr(n,b)

    def cli(self, args=None):
        if args is None:
            args=['convert',str(self.source),'--stock-romfs',str(self.root),'--main',str(self.main),'--output',str(self.output),'--report',str(self.report)]
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
        return rc,json.loads(err.getvalue() if rc==2 else out.getvalue())

    def check_failure(self,code,published='NOT_PUBLISHED',report='NOT_PUBLISHED'):
        rc,result=self.cli(); self.assertEqual(rc,2); self.assertEqual(result['reason_code'],code)
        self.assertEqual(result['publication_state'],published); self.assertEqual(result['report_state'],report)
        return result

    def check_zip(self):
        with zipfile.ZipFile(self.output) as z:
            self.assertIsNone(z.testzip()); self.assertEqual(set(z.namelist()),rooted_entries('source'))

    def test_cli_success(self):
        rc,r=self.cli(); self.assertEqual(rc,0); self.check_zip(); self.assertEqual(r,json.loads(self.report.read_text(encoding='utf8')))
        self.assertEqual((r['publication_state'],r['report_state']),('PUBLISHED','PUBLISHED')); self.assertTrue(r['pairs'][0]['reference_checked'])

    def test_cli_without_report(self):
        rc,r=self.cli(['convert',str(self.source),'--stock-romfs',str(self.root),'--main',str(self.main),'--output',str(self.output)])
        self.assertEqual(rc,0); self.assertEqual((r['publication_state'],r['report_state']),('PUBLISHED','NOT_REQUESTED')); self.check_zip(); self.assertFalse(self.report.exists())

    def test_analyze_rc_and_reference(self):
        rc,r=self.cli(['analyze',str(self.source)]); self.assertEqual(rc,0); self.assertEqual(r['publication_state'],'NOT_REQUESTED'); self.assertEqual(r['pairs'][0]['status'],'MISSING_REFERENCE'); self.assertFalse(r['pairs'][0]['reference_checked'])
        self.files['romfs/unsupported.bdat']=b'synthetic'; self.write_source()
        rc,r=self.cli(['analyze',str(self.source),'--report',str(self.report)]); self.assertEqual(rc,1); self.assertEqual(r['report_state'],'PUBLISHED'); self.assertEqual(r,json.loads(self.report.read_text(encoding='utf8')))

    def test_missing_reference(self):
        self.stock_path.unlink(); self.check_failure('MISSING_REFERENCE'); self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_missing_archive_match(self):
        self.stock_path.unlink(); make_arh(self.root,self.stock,0)
        # Real exact-path miss in an otherwise valid archive, not an obsolete facade mock.
        p=self.root/'bf2.arh'; data=bytearray(p.read_bytes()); so,ss=struct.unpack_from('<II',data,12)
        key=struct.unpack_from('<I',data,36)[0]^0x0c0cacac^0xffffffff
        strings=bytearray(x.xor4(data[so:so+ss],key)); strings[2]=ord('x')
        data[so:so+ss]=x.xor4(strings,key); p.write_bytes(data)
        self.assertEqual(x.arh_matches(data,LOGICAL),[])
        self.assertEqual(len(x.arh_matches(data,'mxdel/bl/test.wismt')),1)
        self.check_failure('MISSING_REFERENCE')
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_ambiguous_reference(self):
        self.stock_path.unlink(); make_arh(self.root,self.stock,0)
        p=self.root/'bf2.arh'; data=bytearray(p.read_bytes()); to,ts=struct.unpack_from('<II',data,20)
        key=struct.unpack_from('<I',data,36)[0]^0x0c0cacac
        trie=bytearray(x.xor4(data[to:to+ts],key)); struct.pack_into('<ii',trie,8*ord('M'),1,-1); data[to:to+ts]=x.xor4(trie,key); p.write_bytes(data)
        self.assertEqual(len(x.arh_matches(data,LOGICAL)),2)
        self.check_failure('AMBIGUOUS_REFERENCE'); self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_unsupported_asset(self):
        self.files['romfs/unsupported.bdat']=b'synthetic'; self.write_source(); self.check_failure('UNSUPPORTED_FORMAT'); self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_unsupported_shader_count(self):
        _,stock=make_pair(63,[b'gColor']); self.stock_path.write_bytes(stock); self.check_failure('UNSUPPORTED_FORMAT'); self.assertFalse(self.output.exists())

    def test_missing_pair(self):
        del self.files[MODEL]; self.write_source(); self.check_failure('MISSING_PAIR'); self.assertFalse(self.output.exists())

    def test_output_conflict(self):
        self.output.write_bytes(b'existing'); self.check_failure('OUTPUT_CONFLICT'); self.assertEqual(self.output.read_bytes(),b'existing'); self.assertFalse(self.report.exists())

    def test_report_conflict_preflight(self):
        self.report.write_bytes(b'existing'); self.check_failure('REPORT_CONFLICT'); self.assertEqual(self.report.read_bytes(),b'existing'); self.assertFalse(self.output.exists())

    def test_zip_compression_failure(self):
        with mock.patch.object(x.zipfile.ZipFile,'writestr',side_effect=zlib.error('synthetic compression failure')): self.check_failure('ZIP_PUBLICATION_FAILED')
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_zip_crc_failure(self):
        with mock.patch.object(x.zipfile.ZipFile,'testzip',return_value='bad entry'): self.check_failure('ZIP_PUBLICATION_FAILED')
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_zip_link_failure(self):
        with mock.patch.object(x.os,'link',side_effect=OSError('synthetic link failure')): self.check_failure('ZIP_PUBLICATION_FAILED')
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_partial_report_write_failure(self):
        def fail(path,*args,**kwargs):
            path.write_bytes(b'partial'); raise OSError('synthetic report write failure')
        with mock.patch.object(Path,'write_text',fail): r=self.check_failure('REPORT_PUBLICATION_FAILED','PUBLISHED')
        self.check_zip(); self.assertFalse(self.report.exists()); self.assertIn('recovery',r); self.assertEqual(r['output'],str(self.output)); self.assertEqual(r['result']['report_state'],'NOT_PUBLISHED'); self.assertEqual(r['result']['pairs'][0]['status'],'CONVERTED_STATIC')
        self.assertEqual(set(p.name for p in self.root.iterdir()),{'source.zip','output.zip','main','model'})

    def test_unicode_recovery_json_stderr_encodings(self):
        # The successful invocation provides the complete expected result and ZIP.
        rc,expected=self.cli(); self.assertEqual(rc,0)
        original={p:p.read_bytes() for p in (self.source,self.stock_path,self.main,self.output,self.report)}
        expected['report_state']='NOT_PUBLISHED'
        link=os.link
        for encoding,errors in (('cp950','backslashreplace'),('ascii','strict'),('utf-8','strict')):
            with self.subTest(encoding=encoding,errors=errors):
                output=self.root/f'output-{encoding}-\u6e2c\u8a66\U0001f680.zip'
                report=self.root/f'report-{encoding}-\u5831\u544a\U0001f680.json'
                failure=OSError(errno.EOPNOTSUPP,'synthetic report link failure',str(report))
                def fail_report(src,dst):
                    if Path(dst)==report: raise failure
                    return link(src,dst)
                args=['convert',str(self.source),'--stock-romfs',str(self.root),'--main',str(self.main),'--output',str(output),'--report',str(report)]
                out=io.StringIO(); raw=io.BytesIO()
                with io.TextIOWrapper(raw,encoding=encoding,errors=errors) as err:
                    with mock.patch.object(x.os,'link',fail_report),redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
                    err.flush(); wire=raw.getvalue()
                self.assertEqual(rc,2); self.assertEqual(out.getvalue(),'')
                self.assertFalse(report.exists()); self.assertEqual(output.read_bytes(),original[self.output])
                with zipfile.ZipFile(output) as z:
                    self.assertIsNone(z.testzip()); self.assertEqual(set(z.namelist()),rooted_entries('source'))
                r=json.loads(wire.decode(encoding))
                self.assertEqual(r,{'status':'FAILED','reason':'REPORT_PUBLICATION_FAILED: '+str(failure),
                    'reason_code':'REPORT_PUBLICATION_FAILED','publication_state':'PUBLISHED','report_state':'NOT_PUBLISHED',
                    'output':str(output),'report_path':str(report),'result':expected,
                    'recovery':'ZIP already published; retain it and do not overwrite it. Recover the report from result or use a new destination.'})
                for p,content in original.items(): self.assertEqual(p.read_bytes(),content)

    def test_output_race(self):
        link=os.link
        def race(src,dst):
            if Path(dst)==self.output: self.output.write_bytes(b'other writer'); raise FileExistsError('race')
            return link(src,dst)
        with mock.patch.object(x.os,'link',race): self.check_failure('OUTPUT_CONFLICT')
        self.assertEqual(self.output.read_bytes(),b'other writer'); self.assertFalse(self.report.exists())

    def test_report_race(self):
        link=os.link
        def race(src,dst):
            if Path(dst)==self.report: self.report.write_bytes(b'other writer'); raise FileExistsError('race')
            return link(src,dst)
        with mock.patch.object(x.os,'link',race): self.check_failure('REPORT_CONFLICT','PUBLISHED')
        self.check_zip(); self.assertEqual(self.report.read_bytes(),b'other writer')

    def test_cleanup_after_zip_publish(self):
        original=tempfile.TemporaryDirectory
        class FailingCleanup(original):
            def __exit__(self,*args):
                super().__exit__(*args); raise OSError('synthetic cleanup failure')
        with mock.patch.object(x.tempfile,'TemporaryDirectory',FailingCleanup): r=self.check_failure('ZIP_PUBLICATION_FAILED','PUBLISHED')
        self.check_zip(); self.assertFalse(self.report.exists()); self.assertEqual(r['result']['publication_state'],'PUBLISHED')

    def test_same_destination(self):
        rc,r=self.cli(['convert',str(self.source),'--stock-romfs',str(self.root),'--main',str(self.main),'--output',str(self.output),'--report',str(self.output)])
        self.assertEqual(rc,2); self.assertEqual(r['reason_code'],'OUTPUT_CONFLICT'); self.assertFalse(self.output.exists())

class TestCoreModules(unittest.TestCase):
    def test_independent_import_orders(self):
        import subprocess, sys
        root=Path(__file__).resolve().parents[1]
        code="""
import importlib, sys
sys.path.insert(0, sys.argv[1])
for name in sys.argv[2:]:
    importlib.import_module('xc2mod_core.'+name)
assert 'xc2mod' not in sys.modules
assert 'gui' not in sys.modules and 'tkinter' not in sys.modules
"""
        with tempfile.TemporaryDirectory() as td:
            for order in (('formats','model'),('model','formats')):
                with self.subTest(order=order):
                    result=subprocess.run([sys.executable,'-I','-B','-c',code,str(root),*order],
                                          cwd=td,capture_output=True,text=True,timeout=20)
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(result.stdout,''); self.assertEqual(result.stderr,'')
                    self.assertEqual(list(Path(td).iterdir()),[])

    def test_shared_failure_and_legacy_exports(self):
        import inspect
        import xc2mod_core as common
        from xc2mod_core import formats, model
        self.assertIs(x.Failure,common.Failure); self.assertIs(x.require,common.require)
        self.assertIs(formats.require,common.require); self.assertIs(model.require,common.require)
        self.assertEqual(x.LIMIT,256*1024**2); self.assertEqual(x.STREAM0_LIMIT,64*1024**2)
        self.assertEqual(x.LIMIT,formats.LIMIT); self.assertEqual(x.STREAM0_LIMIT,model.STREAM0_LIMIT)
        signatures={'u32':'(b, o)','put':'(b, o, v)','align':'(n, a)',
                    'inflate':f'(data, expected, limit={x.LIMIT})',
                    'xbc1':f'(block, expected=None, limit={x.LIMIT})',
                    'parse_drsm':'(b)','mx_offset':'(m, d, w)','shader_names':'(chunk, count)'}
        for name,signature in signatures.items():
            with self.subTest(name=name):
                self.assertIs(getattr(x,name),getattr(formats,name))
                self.assertEqual(str(inspect.signature(getattr(formats,name))),signature)
        self.assertIs(x.SYMBOLS,formats.SYMBOLS)
        self.assertIs(x.patch_pair,model.patch_pair)
        self.assertEqual(str(inspect.signature(model.patch_pair)),'(model, mod, stock)')
        with self.assertRaises(x.Failure) as caught:
            formats.u32(b'',0)
        self.assertEqual((caught.exception.code,caught.exception.published,caught.exception.result,str(caught.exception)),
                         ('FAILED',False,None,'u32 outside buffer'))
        failure=common.Failure('synthetic','TEST',published=True)
        self.assertEqual((failure.code,failure.published,failure.result,str(failure)),
                         ('TEST',True,None,'TEST: synthetic; artifact already published'))

    def test_fixed_base_payload_and_report(self):
        import hashlib, sys
        from xc2mod_core import model as core_model
        # Synthetic stored DEFLATE input avoids dependency on the fixture
        # compressor's choices. Expected hashes were captured by executing
        # fixed Base 29982b86aa234a929bf7e63b46ef52563e0a5e0948fdd2a5fd17540a5b4e7b09.
        def stored_wrap(raw):
            payload=b'\x78\x01\x01'+struct.pack('<HH',len(raw),len(raw)^0xffff)+raw+struct.pack('>I',zlib.adler32(raw)&0xffffffff)
            header=bytearray(48); struct.pack_into('<4sIII',header,0,b'xbc1',1,len(raw),len(payload))
            block=bytes(header)+payload
            return block+bytes((-len(block))%16)
        with mock.patch.object(sys.modules[__name__],'wrap',stored_wrap):
            m,w=make_pair(15,[b'gColor vTex1 s0',b'U_Material s1'])
            _,stock=make_pair(63,[b'gColor vTex1 s0 gMotion',b'U_Material s1 gMotion'],80)
        def sha(data): return hashlib.sha256(data).hexdigest()
        expected_model='eb8ae66d355ae2bf66823a16d0c92304243bf8e1a90585e2b04f8007bc6cf416'
        expected_stream='79b5b9dc37bc9689961b51300750b663bc9258674594acd4aada0710ce9f3a2d'
        mm,ww=core_model.patch_pair(m,w,stock)
        self.assertEqual((len(mm),sha(mm),len(ww),sha(ww)),(252,expected_model,640,expected_stream))
        self.assertEqual(x.patch_pair(m,w,stock),(mm,ww))
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); source=p/'source.zip'; root='Core Mod'
            attachment='docs/\u8aaa\u660e.TXT'; data=b'\xef\xbb\xbfline\r\n\x00\xff'
            with zipfile.ZipFile(source,'w') as z:
                for name,b in ((MODEL,m),(STREAM,w),(attachment,data)):
                    z.writestr(root+'/'+name,b)
            main=p/'main'; nso=bytearray(96); nso[:4]=b'NSO0'; nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID; main.write_bytes(nso)
            donor=p/LOGICAL; donor.parent.mkdir(parents=True); donor.write_bytes(stock)
            output=p/'out.zip'; report=p/'report.json'
            original={f:f.read_bytes() for f in (source,main,donor)}
            out,err=io.StringIO(),io.StringIO()
            args=['convert',str(source),'--stock-romfs',str(p),'--main',str(main),
                  '--output',str(output),'--report',str(report),'--name','Core Display']
            with redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
            self.assertEqual(rc,0); self.assertEqual(err.getvalue(),'')
            result=json.loads(out.getvalue()); self.assertEqual(result,json.loads(report.read_text(encoding='utf8')))
            # XC2-007 authorizes exactly one new donor provenance field.
            projection=dict(result,pairs=[dict(pair) for pair in result['pairs']])
            self.assertEqual(len(projection['pairs']),1)
            self.assertEqual(projection['pairs'][0].pop('stock_source_type'),'LOOSE')
            canonical=json.dumps(projection,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')
            self.assertEqual(sha(canonical),'9509e5b2d6c6413cd132b39d7cdf2de0824d20f561d52b1f22230124d5048ccb')
            self.assertEqual((result['publication_state'],result['report_state']),('PUBLISHED','PUBLISHED'))
            with zipfile.ZipFile(output) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()),rooted_entries(root)|{root+'/docs/',root+'/'+attachment})
                self.assertEqual(len(z.namelist()),9)
                self.assertEqual(z.read(root+'/'+MODEL),mm); self.assertEqual(z.read(root+'/'+STREAM),ww)
                self.assertEqual(z.read(root+'/'+attachment),data)
                self.assertEqual(json.loads(z.read(root+'/mod.json')),{'name':'Core Display','game':'3.0.1',
                    'version':'0.1.0-alpha.1','description':'Offline model shader migration; in-game verification required.'})
            for f,b in original.items(): self.assertEqual(f.read_bytes(),b)


if __name__=='__main__':unittest.main()
