# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic profile, full-path catalog and freshness contracts; no game data."""
import hashlib, io, json, os, struct, tempfile, unittest, zipfile, zlib
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock
import xc2mod as x
from xc2mod_core import Failure, catalog, profiles

BUILD=bytes.fromhex('8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2')
P1='model/a/test.wismt'
P2='model/b/test.wismt'
ATTACH='docs/\u8aaa\u660e.MD'
ATTACH_BYTES=b'\xef\xbb\xbfline\r\n\x00\xff'


def nso(path,build=BUILD):
    data=bytearray(96); data[:4]=b'NSO0'; data[64:64+len(build)]=build
    path.write_bytes(data)
    return path


def wrapped(raw):
    comp=zlib.compress(raw); header=bytearray(48)
    struct.pack_into('<4sIII',header,0,b'xbc1',1,len(raw),len(comp))
    return bytes(header)+comp


def model_pair(flags,padding=0):
    programs=[b'SLCT\0gColor vTex1 s0\0'+b'x'*padding,b'SLCT\0U_Material s1\0'+b'x'*padding]
    spch=bytearray(80); spch[:4]=b'HCPS'
    struct.pack_into('<II',spch,8,48,len(programs)); struct.pack_into('<II',spch,24,80,sum(map(len,programs)))
    struct.pack_into('<I',spch,56,len(programs[0])); chunk=bytes(spch)+b''.join(programs)
    raw=b'ABCD'+chunk+b'TAIL'
    first=wrapped(raw); first+=bytes((-len(first))%16)
    second=wrapped(b'other-stream'); second+=bytes((-len(second))%16)
    h=bytearray(192); struct.pack_into('<4sI',h,0,b'DRSM',10001); struct.pack_into('<I',h,12,16)
    struct.pack_into('<8I',h,16,0x1001,flags,3,40,2,100,0,1)
    for i,(off,size) in enumerate(((0,4),(4,len(chunk)),(4+len(chunk),4))):
        struct.pack_into('<IIH',h,56+20*i,off,size,0)
    struct.pack_into('<III',h,116,len(first),len(raw),len(h)); struct.pack_into('<III',h,128,len(second),12,len(h)+len(first))
    m=bytearray(252); m[:4]=b'DMXM'; struct.pack_into('<I',m,36,128); m[128:]=h[16:140]
    return bytes(m),bytes(h)+first+second


def archive(root,rows):
    """Independent compressed trie writer, including real internal and terminal nodes.

    Each row is (path, decoded bytes, flags). Record order/offsets come from the
    writer, not the catalog decoder. Deliberately unsupported flags are allowed.
    """
    strings=bytearray(b'\0'*4); nodes={}; records=[]; expected={}; ard=bytearray(b'pad')
    items=[]; key=0x12345678
    for i,(name,raw,flags) in enumerate(rows):
        if flags==2: payload=wrapped(raw); comp=len(payload)-48; unc=len(raw)
        else: payload=raw; comp=len(payload); unc=0
        record=(i,len(ard),comp,unc,flags,0); records.append(record)
        expected.setdefault(name.replace('\\','/').lstrip('/').lower(),[]).append(record)
        ard.extend(payload); items.append((name.encode('utf8'),i))
    next_base=256
    def branch(parent,parent_ref,entries):
        nonlocal next_base
        base=next_base; next_base+=256
        nodes[parent]=(-base-1,parent_ref)
        groups={}
        for tail,i in entries:
            edge=tail[0] if tail else 0
            groups.setdefault(edge,[]).append((tail[1:] if tail else b'',i))
        for edge,group in groups.items():
            node=base^edge
            if len(group)>1: branch(node,-parent-1,group)
            else:
                tail,i=group[0]
                if edge==0: value=-i-1
                else:
                    value=len(strings); strings.extend(b'\0'+tail+b'\0'+struct.pack('<I',i))
                nodes[node]=(value,-parent-1)
    branch(0,0,items)
    trie=bytearray(next_base*8)
    for i,(a,b) in nodes.items(): struct.pack_into('<ii',trie,i*8,a,b)
    def masked(data,mask):
        key_bytes=struct.pack('<I',mask)
        return bytes(v^key_bytes[i%4] for i,v in enumerate(data))
    header=bytearray(40); header[:4]=b'arh1'; so=40; to=so+len(strings); eo=to+len(trie)
    struct.pack_into('<7I',header,12,so,len(strings),to,len(trie),eo,len(records),key)
    data=bytes(header)+masked(strings,key^0x0c0cacac^0xffffffff)+masked(trie,key^0x0c0cacac)
    data+=b''.join(struct.pack('<QIIII',*r[1:]) for r in records)
    (root/'bf2.arh').write_bytes(data); (root/'bf2.ard').write_bytes(ard)
    return data,expected


def snapshot(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file()}


class TestCatalog(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup); self.tmp=Path(td.name)
        self.root=self.tmp/'stock'; self.root.mkdir(); self.main=nso(self.tmp/'main')
        self.model,self.stream=model_pair(15); _,self.donor=model_pair(63,80)
        _,self.donor2=model_pair(63,96)
        self.source=self.tmp/'source.zip'; self.output=self.tmp/'output.zip'; self.report=self.tmp/'report.json'
        self.files={**{ 'romfs/'+p: self.stream for p in (P1,P2)},
                    **{ 'romfs/'+p[:-6]+'.wimdo':self.model for p in (P1,P2)}, ATTACH:ATTACH_BYTES}

    def context(self): return catalog.ReferenceContext(self.root,self.main)

    def loose(self,logical,data):
        p=self.root/logical; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data); return p

    def assert_rejected(self,code,fn,*args,**kwargs):
        with self.assertRaises(Failure) as caught: fn(*args,**kwargs)
        self.assertEqual(caught.exception.code,code); self.assertFalse(caught.exception.published)
        return caught.exception

    def write_source(self):
        with zipfile.ZipFile(self.source,'w') as z:
            for name,data in self.files.items(): z.writestr('Mod/'+name,data)

    def cli(self):
        out,err=io.StringIO(),io.StringIO()
        args=['convert',str(self.source),'--stock-romfs',str(self.root),'--main',str(self.main),
              '--output',str(self.output),'--report',str(self.report)]
        with redirect_stdout(out),redirect_stderr(err): rc=x.main(args)
        if rc==0: self.assertEqual(err.getvalue(),''); return rc,json.loads(out.getvalue())
        self.assertEqual(out.getvalue(),''); return rc,json.loads(err.getvalue())

    def check_no_publish(self,code):
        rc,r=self.cli(); self.assertEqual(rc,2); self.assertEqual(r['reason_code'],code)
        self.assertEqual((r['publication_state'],r['report_state']),('NOT_PUBLISHED','NOT_PUBLISHED'))
        self.assertFalse(self.output.exists()); self.assertFalse(self.report.exists())

    def test_path_handle_metadata_api_differences(self):
        from types import SimpleNamespace
        p=self.loose(P1,self.donor); c=self.context(); stamp=catalog._stamp(p)
        fstat=os.fstat
        def observation(fd,*,inode_delta=0,time_delta=100):
            s=fstat(fd)
            return SimpleNamespace(st_dev=s.st_dev,st_ino=s.st_ino+inode_delta,
                st_mode=s.st_mode^0o200,st_size=s.st_size,
                st_mtime_ns=s.st_mtime_ns+time_delta,st_ctime_ns=s.st_ctime_ns+time_delta)
        # Stable fstat observation with representation differing from path stat.
        with mock.patch.object(catalog.os,'fstat',side_effect=observation):
            self.assertEqual(c._read(p,stamp,len(self.donor)),self.donor)
        with mock.patch.object(catalog.os,'fstat',side_effect=lambda fd:observation(fd,inode_delta=1)):
            self.assert_rejected('REFERENCE_CHANGED',c._read,p,stamp,len(self.donor))
        c=self.context(); calls=iter((100,200))
        with mock.patch.object(catalog.os,'fstat',side_effect=lambda fd:observation(fd,time_delta=next(calls))):
            self.assert_rejected('REFERENCE_CHANGED',c._read,p,stamp,len(self.donor))

    def test_profile_full_id_and_legacy_api(self):
        c=self.context(); self.assertIs(c.profile,profiles.TARGET)
        self.assertEqual((c.profile.title_id,c.profile.version,c.profile.build_id),('0100E95004038000','3.0.1',BUILD))
        self.assertEqual(x.BUILD_ID,BUILD); self.assertIsNone(x.version_check(self.main))
        good=self.main.read_bytes()
        for data in (good[:80],b'BAD0'+good[4:],good[:64+len(BUILD)-1]+bytes([BUILD[-1]^1])+good[64+len(BUILD):]):
            self.main.write_bytes(data)
            with self.subTest(data=data[:4]):
                self.assert_rejected('FAILED',x.version_check,self.main)
                self.assert_rejected('FAILED',self.context)
        self.main.write_bytes(good); self.assertIs(self.context().profile,profiles.TARGET)

    def test_full_index_exact_paths_and_record_oracle(self):
        data,expected=archive(self.root,[(P1,self.donor,0),(P2,self.donor2,2),
            ('objects/test.wismt',b'other',0),('model/a/test.wismt.extra',b'not selected',7)])
        actual=catalog.build_arh_index(data)
        self.assertEqual(set(actual),set(expected))
        for key,records in expected.items(): self.assertCountEqual(actual[key],records)
        self.assertEqual(x.arh_matches(data,P1.upper()),expected[P1]); self.assertEqual(x.arh_matches(data,'test.wismt'),[])
        c=self.context(); self.assertEqual(c.index_build_count,0)
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build:
            self.assertEqual(c.lookup(P1),(self.donor,'ARH_RAW')); self.assertEqual(c.lookup(P2),(self.donor2,'ARH_XBC1'))
            self.assertEqual(c.lookup('objects/test.wismt'),(b'other','ARH_RAW'))
            self.assert_rejected('MISSING_REFERENCE',c.lookup,'test.wismt'); self.assert_rejected('UNSUPPORTED_FORMAT',c.lookup,'model/a/test.wismt.extra')
            c.verify(); c.begin(self.root,self.main); self.assertEqual(c.lookup(P1),(self.donor,'ARH_RAW'))
            build.assert_called_once_with(data)
        self.assertEqual(c.index_build_count,1)
        self.assertEqual(x.stock_file(self.root,P1),self.donor); self.assertEqual(x.stock_file(self.root,P2),self.donor2)

    def test_duplicates_and_loose_priority(self):
        data,expected=archive(self.root,[(P1,self.donor,0),(P1.upper(),self.donor2,2),(P2,self.donor2,0)])
        self.assertCountEqual(x.arh_matches(data,P1),expected[P1]); self.assertEqual(len(expected[P1]),2)
        c=self.context(); self.assert_rejected('AMBIGUOUS_REFERENCE',c.lookup,P1)
        self.loose(P1,self.donor); fresh=self.context()
        self.assertEqual(fresh.lookup(P1),(self.donor,'LOOSE')); self.assertEqual(fresh.index_build_count,0)
        self.assertEqual(fresh.lookup(P2),(self.donor2,'ARH_RAW')); fresh.verify(); self.assertEqual(fresh.index_build_count,1)
        self.assertEqual(x.stock_file(self.root,P1),self.donor)

    def test_loose_only_no_archive(self):
        self.loose(P1,self.donor); c=self.context()
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build:
            self.assertEqual(c.lookup(P1),(self.donor,'LOOSE')); c.verify(); c.begin(self.root,self.main)
            self.assertEqual(c.lookup(P1),(self.donor,'LOOSE')); build.assert_not_called()
        self.assertEqual(c.index_build_count,0); self.assert_rejected('MISSING_REFERENCE',c.lookup,P2)
        (self.root/'bf2.arh').write_bytes(b'invalid'); (self.root/'bf2.ard').write_bytes(b'invalid')
        self.assertEqual(self.context().lookup(P1),(self.donor,'LOOSE'))

    def test_invalid_index_and_selected_records(self):
        data,_=archive(self.root,[(P1,self.donor,0),(P2,self.donor2,2)])
        invalid=bytearray(data); struct.pack_into('<I',invalid,24,3)
        self.assert_rejected('FAILED',catalog.build_arh_index,bytes(invalid))
        invalid=bytearray(data); eo=struct.unpack_from('<I',invalid,28)[0]; struct.pack_into('<Q',invalid,eo,2**63)
        (self.root/'bf2.arh').write_bytes(invalid); c=self.context()
        self.assert_rejected('FAILED',c.lookup,P1); self.assertEqual(c.lookup(P2),(self.donor2,'ARH_XBC1'))
        # A valid table with an invalid active terminal index must not silently lose a path.
        invalid=bytearray(data); to,ts=struct.unpack_from('<II',invalid,20)
        trie=bytearray(catalog.xor4(invalid[to:to+ts],0x12345678^0x0c0cacac))
        for pos in range(8,len(trie),8):
            a,b=struct.unpack_from('<ii',trie,pos)
            if a>0 and b<0: struct.pack_into('<i',trie,pos,2**30); break
        invalid[to:to+ts]=catalog.xor4(trie,0x12345678^0x0c0cacac)
        self.assert_rejected('FAILED',catalog.build_arh_index,bytes(invalid))
        (self.root/'bf2.arh').write_bytes(invalid); c=self.context()
        self.assert_rejected('FAILED',c.lookup,P1); self.assert_rejected('REFERENCE_CHANGED',c.lookup,P2)

    def test_isolation_and_wrong_context(self):
        archive(self.root,[(P1,b'first',0)]); other=self.tmp/'other'; other.mkdir()
        archive(other,[(P1,b'other',0)]); other_main=nso(self.tmp/'other-main')
        c=self.context(); d=catalog.ReferenceContext(other,other_main)
        self.assertEqual(c.lookup(P1),(b'first','ARH_RAW')); self.assertEqual(d.lookup(P1),(b'other','ARH_RAW'))
        self.assert_rejected('REFERENCE_CHANGED',c.begin,other,other_main); self.assert_rejected('REFERENCE_CHANGED',c.begin,self.root,other_main)
        self.output.write_bytes(b'prior')
        self.assert_rejected('REFERENCE_CHANGED',x.convert,self.files,other,other_main,self.output,'name',context=c)
        self.assertEqual(self.output.read_bytes(),b'prior'); self.assertFalse(self.report.exists())
        c.begin(self.root,self.main); self.assertEqual(c.lookup(P1),(b'first','ARH_RAW'))
        self.assertEqual((c.index_build_count,d.index_build_count),(1,1))

    def test_same_size_time_arh_content_change(self):
        archive(self.root,[(P1,self.donor,0)]); arh=self.root/'bf2.arh'; original=arh.read_bytes()
        key=catalog._stat_key
        # Model an FS with no observable ctime update. Real bytes, size and mtime
        # are checked; stripping ctime only proves the independent SHA guard.
        with mock.patch.object(catalog,'_stat_key',side_effect=lambda s:key(s)[:-1]+(0,)):
            c=self.context(); c.lookup(P1); stamp=catalog._stamp(arh); st=arh.stat()
            changed=bytearray(original); changed[4]^=1; arh.write_bytes(changed)
            os.utime(arh,ns=(st.st_atime_ns,st.st_mtime_ns))
            self.assertEqual(catalog._stamp(arh),stamp); self.assertNotEqual(arh.read_bytes(),original)
            e=self.assert_rejected('REFERENCE_CHANGED',c.begin,self.root,self.main); self.assertIn('bf2.arh content changed',str(e))
            arh.write_bytes(original); os.utime(arh,ns=(st.st_atime_ns,st.st_mtime_ns))
            self.assert_rejected('REFERENCE_CHANGED',c.lookup,P1); self.assertEqual(c.index_build_count,1)
            fresh=self.context(); self.assertEqual(fresh.lookup(P1),(self.donor,'ARH_RAW'))

    def test_change_during_first_index_build(self):
        archive(self.root,[(P1,self.donor,0)]); arh=self.root/'bf2.arh'
        build=catalog.build_arh_index; key=catalog._stat_key
        def change(data):
            index=build(data); st=arh.stat(); modified=bytearray(data); modified[4]^=1
            arh.write_bytes(modified); os.utime(arh,ns=(st.st_atime_ns,st.st_mtime_ns))
            return index
        with mock.patch.object(catalog,'_stat_key',side_effect=lambda s:key(s)[:-1]+(0,)):
            c=self.context()
            with mock.patch.object(catalog,'build_arh_index',side_effect=change) as builder:
                e=self.assert_rejected('REFERENCE_CHANGED',c.lookup,P1); self.assertIn('bf2.arh content changed',str(e))
                builder.assert_called_once()
            self.assertEqual(c.index_build_count,0); self.assert_rejected('REFERENCE_CHANGED',c.lookup,P1)

    def test_ard_identity_size_and_donor_content(self):
        archive(self.root,[(P1,self.donor,0)]); ard=self.root/'bf2.ard'; original=ard.read_bytes()
        c=self.context(); c.lookup(P1); ard.write_bytes(original+b'x')
        self.assert_rejected('REFERENCE_CHANGED',c.lookup,P1)
        ard.write_bytes(original); c=self.context(); c.lookup(P1)
        replacement=self.root/'replacement'; replacement.write_bytes(original); st=ard.stat()
        os.utime(replacement,ns=(st.st_atime_ns,st.st_mtime_ns)); os.replace(replacement,ard)
        self.assert_rejected('REFERENCE_CHANGED',c.begin,self.root,self.main)
        key=catalog._stat_key
        with mock.patch.object(catalog,'_stat_key',side_effect=lambda s:key(s)[:-1]+(0,)):
            c=self.context(); c.lookup(P1); stamp=catalog._stamp(ard); st=ard.stat()
            changed=bytearray(original); changed[-1]^=1; ard.write_bytes(changed); os.utime(ard,ns=(st.st_atime_ns,st.st_mtime_ns))
            self.assertEqual(catalog._stamp(ard),stamp)
            e=self.assert_rejected('REFERENCE_CHANGED',c.verify); self.assertIn('donor content changed',str(e))

    def test_nso_and_root_identity_change(self):
        self.loose(P1,self.donor); c=self.context(); c.lookup(P1)
        nso(self.main,bytes(20)); self.assert_rejected('REFERENCE_CHANGED',c.verify)
        nso(self.main); c=self.context(); c.lookup(P1)
        old=self.tmp/'old-stock'; self.root.rename(old); self.root.mkdir(); self.loose(P1,self.donor)
        self.assert_rejected('REFERENCE_CHANGED',c.begin,self.root,self.main)
        self.assertEqual(self.context().lookup(P1),(self.donor,'LOOSE'))

    def test_multipair_convert_reuse_report_and_zip(self):
        archive(self.root,[(P1,self.donor,0),(P2,self.donor2,2)]); self.write_source()
        before=snapshot(self.root); source=self.source.read_bytes(); main=self.main.read_bytes()
        analysis=x.inspect_mod(x.intake(self.source))
        self.assertTrue(all('stock_source_type' not in p and not p['reference_checked'] for p in analysis['pairs']))
        c=self.context(); outputs=[]; reports=[]
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build:
            for i in range(2):
                out=self.tmp/f'out{i}.zip'
                report=x.convert(x.intake(self.source),self.root,self.main,out,'name',context=c)
                outputs.append(out.read_bytes()); reports.append(report)
                self.assertEqual([p['stock_source_type'] for p in report['pairs']],['ARH_RAW','ARH_XBC1'])
                self.assertEqual([p['stock_sha256'] for p in report['pairs']],
                                 [hashlib.sha256(d).hexdigest() for d in (self.donor,self.donor2)])
                self.assertTrue(all(p['reference_checked'] and p['status']=='CONVERTED_STATIC' for p in report['pairs']))
                self.assertTrue(all('stock_source_type' not in a for a in report['attachments']))
                with zipfile.ZipFile(out) as z:
                    expected={'Mod/'+n for n in self.files}|{'Mod/mod.json','Mod/','Mod/docs/','Mod/romfs/','Mod/romfs/model/','Mod/romfs/model/a/','Mod/romfs/model/b/'}
                    self.assertEqual(set(z.namelist()),expected); self.assertEqual(len(z.namelist()),len(expected)); self.assertIsNone(z.testzip())
                    self.assertEqual(z.read('Mod/'+ATTACH),ATTACH_BYTES)
                    for logical,donor in ((P1,self.donor),(P2,self.donor2)):
                        m,w=x.patch_pair(self.model,self.stream,donor)
                        self.assertEqual(z.read('Mod/romfs/'+logical),w)
                        self.assertEqual(z.read('Mod/romfs/'+logical[:-6]+'.wimdo'),m)
            build.assert_called_once()
        self.assertEqual(c.index_build_count,1); self.assertEqual(outputs[0],outputs[1]); self.assertEqual(reports[0],reports[1])
        self.assertEqual(snapshot(self.root),before); self.assertEqual(self.source.read_bytes(),source); self.assertEqual(self.main.read_bytes(),main)
        self.loose(P1,self.donor); self.loose(P2,self.donor2); fresh=self.context()
        report=x.convert(x.intake(self.source),self.root,self.main,self.output,'name',context=fresh)
        self.assertEqual(fresh.index_build_count,0); self.assertEqual(self.output.read_bytes(),outputs[0])
        for p in report['pairs']: self.assertEqual(p.pop('stock_source_type'),'LOOSE')
        for p in reports[0]['pairs']: p.pop('stock_source_type')
        self.assertEqual(report,reports[0])

    def test_prelink_arh_change_and_no_publish(self):
        archive(self.root,[(P1,self.donor,0),(P2,self.donor2,2)]); self.write_source()
        before=self.source.read_bytes(); main=self.main.read_bytes(); ard=(self.root/'bf2.ard').read_bytes()
        arh=self.root/'bf2.arh'; original=arh.read_bytes(); testzip=zipfile.ZipFile.testzip
        def change(z):
            result=testzip(z); modified=bytearray(original); modified[4]^=1; arh.write_bytes(modified)
            return result
        with mock.patch.object(zipfile.ZipFile,'testzip',change),mock.patch.object(x.os,'link',wraps=os.link) as link:
            self.check_no_publish('REFERENCE_CHANGED'); link.assert_not_called()
        self.assertEqual(self.source.read_bytes(),before); self.assertEqual(self.main.read_bytes(),main); self.assertEqual((self.root/'bf2.ard').read_bytes(),ard)
        self.assertEqual(set(p.name for p in self.tmp.iterdir()),{'main','stock','source.zip'})

    def test_prelink_loose_change_and_shadow(self):
        archive(self.root,[(P1,self.donor,0),(P2,self.donor2,2)]); self.write_source(); p=self.loose(P1,self.donor)
        patch=x.patch_pair
        def change(*args):
            result=patch(*args); p.write_bytes(self.donor2); return result
        with mock.patch.object(x,'patch_pair',side_effect=change): self.check_no_publish('REFERENCE_CHANGED')
        p.unlink(); c=self.context(); c.lookup(P1); self.loose(P1,self.donor)
        self.assert_rejected('REFERENCE_CHANGED',c.verify)

    def test_invalid_version_and_no_reference_cli(self):
        self.write_source(); before=self.source.read_bytes(); nso(self.main,bytes(20))
        self.check_no_publish('FAILED'); nso(self.main)
        self.check_no_publish('MISSING_REFERENCE')
        self.assertEqual(self.source.read_bytes(),before)


if __name__=='__main__': unittest.main()
