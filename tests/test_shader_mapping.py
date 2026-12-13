# SPDX-License-Identifier: GPL-3.0-or-later
"""XC2-009 A: independent byte oracles for the existing identity path.

All data is generated here (or by the existing synthetic archive writer).
No shader executable, game asset, or semantic/remapping assertion is involved.
"""
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

from xc2mod_core import Failure, model


MAIN, ENTRY, STREAM, S0, MX = 0x20, 0x50, 0xb0, 0x100, 0x80
HEADER_END = STREAM + 3 * 12
TABLE = 0x30
LIMIT0 = 64 * 1024**2
BUILD = bytes.fromhex('8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2')
A, B, C, X, Y, Z = (b'gAa', b'gBb', b'gCc', b'gXx', b'gYy', b'gZz')


def u32(data, off):
    return struct.unpack_from('<I', data, off)[0]


def change(data, off, value, fmt='<I'):
    out = bytearray(data)
    struct.pack_into(fmt, out, off, value)
    return bytes(out)


def chunk(names, size=None, *, high=0, opaque=b'\xf1\x82\xe3\x94'):
    """Ordered physical spans, explicit pool end, opaque post-pool sentinels."""
    base = TABLE + 8 * len(names) + 16
    programs = [b'SLCT\0' + b' '.join(n) + b'\0\x91\xe2' for n in names]
    pool = b''.join(programs)
    head = bytearray([0x9d] * base)
    head[:4] = b'HCPS'
    struct.pack_into('<II', head, 8, TABLE, len(names))
    struct.pack_into('<II', head, 24, base, len(pool))
    # Only the low half is interpreted by the legacy parser. The high half
    # and other unknown fields are opaque, not proven metadata or corruption.
    off = 0
    for i, p in enumerate(programs):
        struct.pack_into('<II', head, TABLE + 8*i, off, high)
        off += len(p)
    data = bytes(head) + pool + opaque
    if size is not None:
        assert size >= len(data)
        data += bytes([0xf3]) * (size - len(data))
    return data


def wrapped(raw, level=0):
    payload = zlib.compress(raw, level)
    h = bytearray(b'\x7c' * 48)
    struct.pack_into('<4sIIII', h, 0, b'xbc1', 1, len(raw), len(payload), 0x19385746)
    h[20:48] = b'Synthetic stream name'.ljust(28, b'\0')
    out = bytes(h) + payload
    return out + bytes((-len(out)) % 16)


@dataclass(frozen=True)
class Pair:
    model: bytes
    stream: bytes
    spch: bytes
    before: bytes
    after: bytes
    first: bytes
    tail: bytes
    later: tuple


def pair(spch, flags=0x8f, *, level=0):
    """Independent DRSM/WIMDO builder; two later streams plus gaps and suffix."""
    before = bytes((flags + i) % 256 for i in range(17))
    after = bytes((flags + 40 + i) % 256 for i in range(31))
    raw = before + spch + after
    first = wrapped(raw, level)
    later1, later2 = wrapped(b'layer-one'), wrapped(b'layer-two-content')
    gap1, gap2 = b'gap-one', b'gap-two-123'
    off1 = S0 + len(first) + len(gap1)
    off2 = off1 + len(later1) + len(gap2)
    tail = gap1 + later1 + gap2 + later2 + b'opaque-tail'
    h = bytearray(b'\x72' * S0)
    struct.pack_into('<4sI', h, 0, b'DRSM', 10001)
    struct.pack_into('<I', h, 12, MAIN)
    struct.pack_into('<8I', h, MAIN, 0x1001, flags, 4, ENTRY-MAIN,
                     3, STREAM-MAIN, 0x12345678, 1)
    for i, row in enumerate(((2, 9, 0), (len(before), len(spch), 0),
                             (len(before)+len(spch)+3, 11, 0), (1, 4, 1))):
        struct.pack_into('<IIH', h, ENTRY+20*i, *row)
    for i, row in enumerate(((len(first), len(raw), S0),
                             (len(later1), 9, off1), (len(later2), 17, off2))):
        struct.pack_into('<III', h, STREAM+12*i, *row)
    w = bytes(h) + first + tail
    mx = bytearray(b'\x65' * (MX+HEADER_END-MAIN+19))
    mx[:4] = b'DMXM'
    struct.pack_into('<I', mx, 0x24, MX)
    mx[MX:MX+HEADER_END-MAIN] = h[MAIN:HEADER_END]
    return Pair(bytes(mx), w, spch, before, after, first, tail, (off1, off2))


def sync_model(p, stream):
    """Keep the original model header copy consistent for isolated DRSM negatives."""
    return p.model[:MX] + stream[MAIN:HEADER_END] + p.model[MX+HEADER_END-MAIN:]


def expected_bytes(src, donor, slot):
    """Construct expected bytes from known fixture layout, not product parser.

    slot is supplied by each case's literal independent oracle. Standard zlib
    is used directly for the existing stored-DEFLATE output contract.
    """
    raw = src.before + donor.spch + bytes(slot-len(donor.spch)) + src.after
    payload = zlib.compress(raw, 0)
    x = bytearray(src.first[:48])
    struct.pack_into('<III', x, 8, len(raw), len(payload), 0)
    x.extend(payload)
    x.extend(bytes((-len(x)) % 16))
    h = bytearray(src.stream[:S0])
    struct.pack_into('<I', h, MAIN+4, 0xbf)  # source 0x8f, donor 0x73
    struct.pack_into('<I', h, ENTRY+24, len(donor.spch))
    struct.pack_into('<I', h, ENTRY+40, len(src.before)+slot+3)
    struct.pack_into('<II', h, STREAM, len(x), len(raw))
    for i, offset in enumerate(src.later, 1):
        struct.pack_into('<I', h, STREAM+12*i+8, offset+len(x)-len(src.first))
    expected_m = sync_model(src, bytes(h))
    return expected_m, bytes(h)+bytes(x)+src.tail, raw


class TestShaderMapping(unittest.TestCase):
    def assert_identity(self, src, donor, slot):
        m, w = model.patch_pair(src.model, src.stream, donor.stream)
        em, ew, raw = expected_bytes(src, donor, slot)
        self.assertEqual(m, em)
        self.assertEqual(w, ew)
        comp, unc, off = struct.unpack_from('<III', w, STREAM)
        self.assertEqual(off, S0)
        self.assertEqual(comp % 16, 0)
        self.assertEqual(unc, len(raw))
        magic, codec, xunc, zlen, checksum = struct.unpack_from('<4sIIII', w, off)
        self.assertEqual((magic, codec, xunc, checksum), (b'xbc1', 1, unc, 0))
        self.assertEqual(w[off+20:off+48], src.first[20:48])
        decoder = zlib.decompressobj()
        decoded = decoder.decompress(w[off+48:off+48+zlen]) + decoder.flush()
        self.assertTrue(decoder.eof)
        self.assertEqual((decoder.unused_data, decoder.unconsumed_tail), (b'', b''))
        self.assertEqual(decoded, raw)
        self.assertEqual(w[off+48+zlen:off+comp], bytes(comp-48-zlen))
        p, n = struct.unpack_from('<II', w, ENTRY+20)
        self.assertEqual((p, n), (len(src.before), len(donor.spch)))
        self.assertEqual(decoded[p:p+n], donor.spch)
        self.assertEqual(decoded[:p], src.before)
        self.assertEqual(decoded[p+n:p+slot], bytes(slot-n))
        self.assertEqual(decoded[p+slot:], src.after)
        self.assertEqual(w[off+comp:], src.tail)
        self.assertEqual(m[:MX], src.model[:MX])
        self.assertEqual(m[MX+HEADER_END-MAIN:], src.model[MX+HEADER_END-MAIN:])
        self.assertEqual(m[MX:MX+HEADER_END-MAIN], w[MAIN:HEADER_END])
        return m, w

    def reject(self, src, donor, reason, code='FAILED', *, stream=None, mx=None):
        w = src.stream if stream is None else stream
        m = sync_model(src, w) if mx is None else mx
        with self.assertRaisesRegex(Failure, reason) as caught:
            model.patch_pair(m, w, donor.stream)
        self.assertEqual(caught.exception.code, code)
        self.assertFalse(caught.exception.published)

    def test_s08_four_delta_alignment_oracles(self):
        for old, new, slot, delta in ((4096, 4111, 8192, 4096),
                                      (8192, 4096, 4096, -4096),
                                      (501, 777, 777, 276), (777, 501, 501, -276)):
            with self.subTest(old=old, new=new):
                src = pair(chunk([(A, b'vPos', b's0'), (B,)], old))
                donor = pair(chunk([(A, X, b'vPos', b's0'), (B, X)], new,
                                   high=0x87654321), 0x73)
                _, w = self.assert_identity(src, donor, slot)
                self.assertEqual(slot-old, delta)
                self.assertEqual(u32(w, STREAM+4)-u32(src.stream, STREAM+4), delta)
                self.assertEqual(u32(w, ENTRY+40)-u32(src.stream, ENTRY+40), delta)
                self.assertEqual((u32(w, STREAM) > len(src.first)), delta > 0)

    def test_m01_and_m06_legacy_subset_repeated_signatures(self):
        for names, stock in (([(A,), (B,)], [(A, X), (B, X)]),
                             ([(A, A), (A,)], [(A, X), (A, Y)])):
            with self.subTest(names=names):
                src = pair(chunk(names, 501, high=0xaabbccdd), level=6)
                donor = pair(chunk(stock, 777, high=0x12345678), 0x73, level=6)
                self.assert_identity(src, donor, 777)

    def test_m02_m05_m07_m13_and_s01_no_new_mapping(self):
        cases = [
            ('M02', [(A,), (C,)], [(A,X), (B,X), (C,X)]),
            ('M03', [(B,), (A,)], [(A,X), (B,X)]),
            ('M04', [(C,), (A,)], [(A,X), (B,X), (C,X)]),
            ('M05', [(A,)], [(A,X), (A,Y)]),
            ('M07', [(A,), (B,)], [(A,B), (A,X)]),
            ('M08', [(A,), (A,B)], [(A,B), (A,C)]),
            ('M09', [(A,), (B,)], [(B,X), (A,B), (A,X)]),
            ('M10', [(A,), (A,)], [(A,X), (B,X)]),
            ('M11', [(A,), (Z,)], [(A,X), (B,X), (C,X)]),
            ('M12', [()], [(A,X)]),
            ('M13', [(A,), (B,), (C,)], [(A,B), (C,X)]),
            ('S01', [(A,b'vTex1'), (B,b's2')],
             [(A,b'vTex0'), (A,b'vTex1'), (B,b's1'), (B,b's2')]),
        ]
        for cid, names, stock in cases:
            with self.subTest(case=cid):
                reason = 'different shader counts' if len(names)!=len(stock) else 'interfaces'
                self.reject(pair(chunk(names)), pair(chunk(stock), 0x73),
                            reason, 'UNSUPPORTED_FORMAT')

    def test_empty_case_and_post_pool_names_not_witnesses(self):
        for names, stock, opaque in (([(A,)], [()], A),
                                      ([()], [(A,)], b'\x99'),
                                      ([(A,)], [(b'gAA',)], b'\x99'),
                                      ([(A,)], [(B,)], b'\0'+A+b'\0')):
            with self.subTest(names=names, stock=stock):
                self.reject(pair(chunk(names)), pair(chunk(stock, opaque=opaque), 0x73),
                            'interfaces', 'UNSUPPORTED_FORMAT')

    def test_s04_s05_invalid_spch_on_either_side(self):
        good = chunk([(A,), (B,)])
        base, length = u32(good,24), u32(good,28)
        cases = [(b'NOPE'+good[4:], 'SPCH magic'),
                 (good[:40], 'truncated SPCH header'),
                 (change(good,12,0), 'shader count'),
                 (change(good,12,8193), 'shader count'),
                 (change(good,8,47), 'program table'),
                 (change(good,8,base-8), 'program table'),
                 (change(good,8,0xffffffff), 'program table'),
                 (change(good,24,len(good)), 'program table'),
                 (change(good,28,0), 'program table'),
                 (change(good,28,0xffffffff), 'program table'),
                 (change(good,TABLE+8,0), 'program offsets'),
                 (change(change(good,TABLE,1),TABLE+8,0), 'program offsets'),
                 (change(good,TABLE+8,length), 'program offsets'),
                 (change(good,TABLE+8,0xffffffff), 'program offsets')]
        for i, (bad, reason) in enumerate(cases):
            for mod_side in (True, False):
                with self.subTest(case=i, mod_side=mod_side):
                    self.reject(pair(bad if mod_side else good),
                                pair(good if mod_side else bad, 0x73), reason)

    def test_shader_count_upper_boundary(self):
        src = pair(chunk([(A,)]*8192))
        donor = pair(chunk([(A,X)]*8192), 0x73)
        self.assert_identity(src, donor, len(donor.spch))
        self.reject(pair(chunk([(A,)]*8193)), donor, 'shader count')

    def test_s09_drsm_and_xbc1_bounds(self):
        src, donor = pair(chunk([(A,)])), pair(chunk([(A,X)], 501), 0x73)
        w = src.stream
        cases = [(b'NOPE'+w[4:], 'DRSM header'),
                 (change(w,4,10002), 'DRSM header'),
                 (change(w,12,0xffffffff), 'StreamHeader'),
                 (change(w,MAIN,0), 'StreamHeader'),
                 (change(w,MAIN+8,65537), 'stream counts'),
                 (change(w,MAIN+16,65537), 'stream counts'),
                 (change(w,MAIN+28,4), 'stream counts'),
                 (change(w,MAIN+20,ENTRY-MAIN), 'stream tables'),
                 (change(w,STREAM,47), 'stream0 bounds'),
                 (change(w,STREAM+4,LIMIT0+1), 'stream0 bounds'),
                 (change(w,STREAM+8,HEADER_END-1), 'stream0 bounds'),
                 (change(w,STREAM+20,S0), 'later stream bounds'),
                 (change(w,STREAM+32,0xffffffff), 'later stream bounds'),
                 (change(w,ENTRY+28,1,'<H'), 'SPCH entry'),
                 (change(w,ENTRY+24,0xffffffff), 'SPCH entry'),
                 (change(w,S0+4,2), 'XBC1 header'),
                 (change(w,S0+8,1), 'XBC1 size disagreement'),
                 (change(w,S0+12,0xffffffff), 'truncated XBC1 payload'),
                 (w[:S0+len(src.first)-1], 'stream0 bounds')]
        for i, (bad, reason) in enumerate(cases):
            with self.subTest(case=i):
                self.reject(src, donor, reason, stream=bad)
        corrupted = bytearray(w)
        corrupted[S0+48+u32(w,S0+12)-1] ^= 1
        with self.assertRaises(zlib.error):
            model.patch_pair(src.model, bytes(corrupted), donor.stream)

    def test_s09_nonshader_entry_overlap_and_outside_raw(self):
        src = pair(chunk([(A,)], 501))
        donor = pair(chunk([(A,X)], 777), 0x73)
        for off, size in ((16,2), (17,1), (517,2), (0xffffffff,4)):
            with self.subTest(off=off, size=size):
                bad = change(change(src.stream,ENTRY,off),ENTRY+4,size)
                self.reject(src, donor, 'overlapping SPCH entry', stream=bad)

    def test_s09_wimdo_and_flags(self):
        src = pair(chunk([(A,)]))
        donor = pair(chunk([(A,X)], 501), 0x73)
        for bad, reason in ((b'NOPE'+src.model[4:], 'WIMDO magic'),
                            (change(src.model,0x24,0), 'WIMDO StreamHeader bounds'),
                            (change(src.model,0x24,0xffffffff), 'WIMDO StreamHeader bounds'),
                            (change(src.model,MX+4,0), 'StreamHeader mismatch'),
                            (src.model[:MX+HEADER_END-MAIN-1], 'WIMDO StreamHeader bounds')):
            with self.subTest(reason=reason):
                self.reject(src, donor, reason, mx=bad)
        for flags in (0x10,0x20,0x30):
            self.reject(pair(src.spch, flags), donor, 'NS1 input', 'UNSUPPORTED_FORMAT')
        for flags in (0,0x10,0x20):
            self.reject(src, pair(donor.spch, flags), 'NS2 stock', 'UNSUPPORTED_FORMAT')

    def test_s09_converted_stream_limit_exact_and_one_over(self):
        src, donor = pair(chunk([(A,)],501)), pair(chunk([(A,X)],777),0x73)
        expected = 17+777+31
        # Exercise the exact output guard at a small injected limit; the real
        # 64 MiB input declaration boundary is tested separately above.
        with mock.patch.object(model,'STREAM0_LIMIT',expected):
            self.assert_identity(src,donor,777)
        with mock.patch.object(model,'STREAM0_LIMIT',expected-1):
            self.reject(src,donor,'converted stream0 exceeds limit')


class TestShaderPackage(unittest.TestCase):
    P1, P2 = 'model/a/test.wismt', 'model/b/test.wismt'
    ATTACH = 'docs/\u8aaa\u660e.MD'
    DATA = b'\xef\xbb\xbfsynthetic\r\n\0\xff'

    def setup_case(self, root, paths):
        self.src = pair(chunk([(A,), (B,)],501))
        self.donor = pair(chunk([(A,X), (B,X)],777,high=7),0x73)
        self.bad = pair(chunk([(B,), (A,)],777),0x73)
        self.stock = root/'stock'
        self.stock.mkdir()
        self.nso = root/'main'
        self.nso.write_bytes(b'NSO0'+bytes(60)+BUILD+bytes(12))
        self.source = root/'source.zip'
        self.output, self.report = root/'out.zip', root/'report.json'
        with zipfile.ZipFile(self.source,'w') as z:
            for p in paths:
                z.writestr('Mod/romfs/'+p,self.src.stream)
                z.writestr('Mod/romfs/'+p[:-6]+'.wimdo',self.src.model)
            z.writestr('Mod/'+self.ATTACH,self.DATA)

    def loose(self, path, stream):
        dest = self.stock/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(stream)

    def cli(self):
        import xc2mod as x
        out,err = io.StringIO(),io.StringIO()
        args = ['convert',str(self.source),'--stock-romfs',str(self.stock),
                '--main',str(self.nso),'--output',str(self.output),'--report',str(self.report)]
        with redirect_stdout(out),redirect_stderr(err):
            rc = x.main(args)
        return rc,out.getvalue(),err.getvalue()

    def test_exact_donor_kinds_and_independent_zip_oracle(self):
        import xc2mod as x
        from xc2mod_core.catalog import ReferenceContext
        from test_catalog import archive, snapshot
        for kind, flag in (('LOOSE',None),('ARH_RAW',0),('ARH_XBC1',2)):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                self.setup_case(root,[self.P1])
                if flag is None:
                    self.loose(self.P1,self.donor.stream)
                    self.loose(self.P2,self.bad.stream)
                else:
                    archive(self.stock,[(self.P1,self.donor.stream,flag),
                                        (self.P2,self.bad.stream,flag)])
                before = snapshot(root)
                context = ReferenceContext(self.stock,self.nso)
                report = x.convert(x.intake(self.source),self.stock,self.nso,self.output,
                                   'Synthetic',context=context)
                row, = report['pairs']
                self.assertEqual((row['status'],row['reference_checked'],row['stock_source_type']),
                                 ('CONVERTED_STATIC',True,kind))
                self.assertEqual(row['stock_sha256'],hashlib.sha256(self.donor.stream).hexdigest())
                self.assertEqual(report['publication_state'],'PUBLISHED')
                em,ew,_ = expected_bytes(self.src,self.donor,777)
                self.assertEqual(row['output_wimdo_sha256'],hashlib.sha256(em).hexdigest())
                self.assertEqual(row['output_wismt_sha256'],hashlib.sha256(ew).hexdigest())
                with zipfile.ZipFile(self.output) as z:
                    self.assertIsNone(z.testzip())
                    self.assertEqual({n for n in z.namelist() if not n.endswith('/')},
                                     {'Mod/romfs/'+self.P1,'Mod/romfs/'+self.P1[:-6]+'.wimdo',
                                      'Mod/'+self.ATTACH,'Mod/mod.json'})
                    self.assertEqual(z.read('Mod/romfs/'+self.P1),ew)
                    self.assertEqual(z.read('Mod/romfs/'+self.P1[:-6]+'.wimdo'),em)
                    self.assertEqual(z.read('Mod/'+self.ATTACH),self.DATA)
                    self.assertEqual(json.loads(z.read('Mod/mod.json'))['game'],'3.0.1')
                self.assertEqual({k:v for k,v in snapshot(root).items() if k!='out.zip'},before)
                self.assertEqual(context.index_build_count,0 if flag is None else 1)

    def test_s10_s11_second_pair_failure_never_publishes(self):
        import xc2mod as x
        from test_catalog import archive, snapshot
        for reason, code in (('mapping','UNSUPPORTED_FORMAT'),('missing','MISSING_REFERENCE'),
                             ('ambiguous','AMBIGUOUS_REFERENCE'),('version','FAILED'),
                             ('flags','UNSUPPORTED_FORMAT')):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                self.setup_case(root,[self.P1,self.P2])
                self.loose(self.P1,self.donor.stream)
                if reason=='mapping': self.loose(self.P2,self.bad.stream)
                elif reason=='ambiguous':
                    archive(self.stock,[(self.P2,self.donor.stream,0),(self.P2.upper(),self.donor.stream,2)])
                elif reason=='version': self.nso.write_bytes(b'NSO0'+bytes(92))
                elif reason=='flags': self.loose(self.P2,self.src.stream)
                before = snapshot(root)
                with mock.patch.object(x,'patch_pair',wraps=x.patch_pair) as patched:
                    rc,out,err = self.cli()
                    self.assertEqual(patched.call_count,{'mapping':2,'missing':1,'ambiguous':1,
                                                         'version':0,'flags':2}[reason])
                self.assertEqual((rc,out),(2,''))
                result = json.loads(err)
                self.assertEqual((result['reason_code'],result['publication_state'],result['report_state']),
                                 (code,'NOT_PUBLISHED','NOT_PUBLISHED'))
                self.assertEqual(snapshot(root),before)
                self.assertFalse(self.output.exists())
                self.assertFalse(self.report.exists())
                if reason=='mapping':
                    self.output.write_bytes(b'existing output')
                    before = snapshot(root)
                    rc,out,err = self.cli()
                    self.assertEqual((rc,out,json.loads(err)['reason_code']),(2,'',code))
                    self.assertEqual(snapshot(root),before)
                    self.report.write_bytes(b'existing report')
                    before = snapshot(root)
                    rc,out,err = self.cli()
                    self.assertEqual((rc,out,json.loads(err)['reason_code']),(2,'','REPORT_CONFLICT'))
                    self.assertEqual(snapshot(root),before)

    def test_cli_version_command(self):
        result = subprocess.run([sys.executable,'xc2mod.py','--version'],
                                cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
        self.assertEqual((result.returncode,result.stdout.strip(),result.stderr),
                         (0,'0.1.0-alpha.1',''))


if __name__ == '__main__':
    unittest.main()
