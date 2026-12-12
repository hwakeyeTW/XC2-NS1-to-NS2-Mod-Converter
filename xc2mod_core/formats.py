# SPDX-License-Identifier: GPL-3.0-or-later
"""Binary format helpers for the offline converter."""
import re, struct, zlib
from . import LIMIT, STREAM0_LIMIT, require


def u32(b, o):
    require(0 <= o <= len(b)-4, 'u32 outside buffer')
    return struct.unpack_from('<I', b, o)[0]
def put(b, o, v):
    require(0 <= o <= len(b)-4 and 0 <= v <= 0xffffffff, 'u32 overflow')
    struct.pack_into('<I', b, o, v)
def align(n, a): return (n+a-1)//a*a

def inflate(data, expected, limit=LIMIT):
    require(0<expected<=limit,'invalid decompressed size')
    obj=zlib.decompressobj(); out=obj.decompress(data,expected+1)
    require(len(out)==expected and obj.eof and not obj.unconsumed_tail and not obj.unused_data,'invalid or oversized zlib stream')
    return out

def xbc1(block, expected=None, limit=LIMIT):
    require(len(block)>=48 and block[:4]==b'xbc1' and u32(block,4)==1,'invalid XBC1 header')
    unc,comp=struct.unpack_from('<II',block,8)
    require(expected is None or expected==unc,'XBC1 size disagreement')
    require(0<comp<=len(block)-48,'truncated XBC1 payload')
    return inflate(block[48:48+comp],unc,limit)

def parse_drsm(b):
    require(len(b)>=64 and b[:4]==b'DRSM' and u32(b,4)==10001,'invalid DRSM header')
    m=u32(b,12); require(16<=m<=len(b)-36 and u32(b,m)==0x1001,'invalid StreamHeader')
    flags,ec,eo,sc,so,_,idx=struct.unpack_from('<7I',b,m+4)
    require(0<ec<=65536 and 0<sc<=65536 and idx<ec,'invalid stream counts')
    end=max(eo+20*ec,so+12*sc)
    require(eo>=36 and so>=36 and (eo+20*ec<=so or so+12*sc<=eo) and m+end<=len(b),'invalid stream tables')
    streams=[struct.unpack_from('<III',b,m+so+i*12) for i in range(sc)]
    c,u,o=streams[0]
    require(o>=m+end and c>=48 and 0<u<=STREAM0_LIMIT and o+c<=len(b),'invalid stream0 bounds')
    for cs,us,off in streams[1:]:
        require(cs>0 and us>0 and off>=o+c and off+cs<=len(b),'invalid later stream bounds')
    po,ps,si=struct.unpack_from('<IIH',b,m+eo+20*idx)
    require(si==0 and ps>=16 and po+ps<=u,'invalid SPCH entry')
    raw=xbc1(b[o:o+c],u,STREAM0_LIMIT); chunk=raw[po:po+ps]
    require(chunk[:4]==b'HCPS','invalid SPCH magic')
    cnt=u32(chunk,12); require(0<cnt<=8192,'invalid shader count')
    return dict(main=m,flags=flags,entry_count=ec,entry_off=eo,stream_count=sc,stream_off=so,header_len=end,spch_idx=idx,stream0_comp=c,stream0_unc=u,stream0_off=o,spch_off=po,spch_size=ps,shader_count=cnt,raw=raw,chunk=chunk,streams=streams)

def mx_offset(m, d, w):
    require(len(m)>=64 and m[:4]==b'DMXM','invalid WIMDO magic')
    off=u32(m,0x24); size=d['header_len']; start=d['main']
    require(off>0 and off+size<=len(m),'invalid WIMDO StreamHeader bounds')
    require(m[off:off+size]==w[start:start+size],'WIMDO/WISMT StreamHeader mismatch')
    return off

# Conservative name-based SPCH matching, based on upstream wismt_patch.cpp.
# This alpha rejects different shader counts or nonmatching/unnamed slots.
SYMBOLS=re.compile(rb'(?<![A-Za-z0-9_])(?:[gv][A-Z][A-Za-z0-9_]+|U_[A-Za-z0-9_]+|s[0-9]{1,2})(?![A-Za-z0-9_])')
def shader_names(chunk, count):
    require(len(chunk)>=48,'truncated SPCH header')
    table=u32(chunk,8); base=u32(chunk,24); end=base+u32(chunk,28)
    require(48<=table and table+count*8<=base<end<=len(chunk),'invalid SPCH program table')
    offsets=[base+u32(chunk,table+i*8) for i in range(count)]+[end]
    require(all(base<=a<b<=end for a,b in zip(offsets,offsets[1:])),'invalid SPCH program offsets')
    return [set(SYMBOLS.findall(chunk[a:b])) for a,b in zip(offsets,offsets[1:])]
