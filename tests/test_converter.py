# SPDX-License-Identifier: GPL-3.0-or-later
import io, json, os, struct, tempfile, unittest, zipfile, zlib
from pathlib import Path
import xc2mod as x

LOGICAL='model/bl/test.wismt'
MODEL='romfs/model/bl/test.wimdo'
STREAM='romfs/'+LOGICAL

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
            with zipfile.ZipFile(p,'w') as z:z.writestr('A/romfs/foo',b'x');z.writestr('B/romfs/FOO',b'y')
            self.assertRaisesRegex(x.Failure,'duplicate',x.intake,p)
    def test_zip_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'x.zip';i=zipfile.ZipInfo('romfs/a');i.create_system=3;i.external_attr=(0o120777<<16)
            with zipfile.ZipFile(p,'w') as z:z.writestr(i,'/tmp/a')
            self.assertRaisesRegex(x.Failure,'nonregular',x.intake,p)
    def test_unsupported(self):
        r=x.inspect_mod({'romfs/common.bdat':b'not game data'});self.assertEqual(r['pairs'][0]['status'],'UNSUPPORTED')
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
            with zipfile.ZipFile(o) as z:self.assertEqual(json.loads(z.read('mod.json'))['game'],'3.0.1');self.assertEqual(set(z.namelist()),{MODEL,STREAM,'mod.json'})
            before=o.read_bytes();self.assertRaises(x.Failure,x.convert,{MODEL:self.model,STREAM:self.mod},p,p/'main',o,'Synthetic');self.assertEqual(o.read_bytes(),before)
    def test_no_partial_on_missing_reference(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);nso=bytearray(96);nso[:4]=b'NSO0';nso[64:64+len(x.BUILD_ID)]=x.BUILD_ID;(p/'main').write_bytes(nso);out=p/'result.zip'
            self.assertRaisesRegex(x.Failure,'MISSING_REFERENCE',x.convert,{MODEL:self.model,STREAM:self.mod},p,p/'main',out,'Synthetic');self.assertFalse(out.exists())
if __name__=='__main__':unittest.main()
