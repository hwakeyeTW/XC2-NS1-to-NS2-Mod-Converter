# SPDX-License-Identifier: GPL-3.0-or-later
"""Model-pair conversion, independent of filesystem and CLI."""
import struct, zlib
from . import STREAM0_LIMIT, require
from .formats import align, mx_offset, parse_drsm, put, shader_names, u32


def patch_pair(model, mod, stock):
    a,b=parse_drsm(mod),parse_drsm(stock)
    require(a['flags']&0x30==0 and b['flags']&0x30==0x30,'expected NS1 input and NS2 stock flags','UNSUPPORTED_FORMAT')
    mo=mx_offset(model,a,mod)
    require(a['shader_count']==b['shader_count'],'different shader counts: this alpha does not remap slots','UNSUPPORTED_FORMAT')
    an=shader_names(a['chunk'],a['shader_count']); bn=shader_names(b['chunk'],b['shader_count'])
    require(all(x and x<=y for x,y in zip(an,bn)),'shader interfaces do not match index by index','UNSUPPORTED_FORMAT')
    p=a['spch_off']; old=a['spch_size']; new=b['spch_size']; slot=align(new,4096) if old%4096==0 else new
    old_end=p+old; delta=slot-old
    raw=a['raw'][:p]+b['chunk']+bytes(slot-new)+a['raw'][old_end:]
    require(len(raw)<=STREAM0_LIMIT,'converted stream0 exceeds limit')
    offset=a['stream0_off']; hdr=bytearray(mod[:offset]); old_header=mod[offset:offset+48]
    compressed=zlib.compress(raw,level=0); x=bytearray(old_header); put(x,8,len(raw)); put(x,12,len(compressed)); put(x,16,0)
    x.extend(compressed); x.extend(bytes(align(len(x),16)-len(x)))
    m=a['main']; put(hdr,m+4,(a['flags']&~0x30)|(b['flags']&0x30))
    for i in range(a['entry_count']):
        at=m+a['entry_off']+i*20; off,sz,si=struct.unpack_from('<IIH',hdr,at)
        if i==a['spch_idx']: put(hdr,at+4,new)
        elif si==0:
            require(off+sz<=len(a['raw']) and (off+sz<=p or off>=old_end),'overlapping SPCH entry')
            if off>=old_end: put(hdr,at,off+delta)
    s=m+a['stream_off']; put(hdr,s,len(x)); put(hdr,s+4,len(raw)); diff=len(x)-a['stream0_comp']
    for i in range(1,a['stream_count']):
        at=s+i*12+8; put(hdr,at,u32(hdr,at)+diff)
    old_tail=mod[offset+a['stream0_comp']:]; patched=bytes(hdr)+bytes(x)+old_tail
    d=parse_drsm(patched)
    require(d['chunk']==b['chunk'] and d['raw']==raw and d['flags']&0x30==0x30,'output verification failed')
    require(patched[d['stream0_off']+d['stream0_comp']:]==old_tail,'nonshader stream tail changed')
    mm=bytearray(model); mm[mo:mo+d['header_len']]=patched[d['main']:d['main']+d['header_len']]; mm=bytes(mm)
    mx_offset(mm,d,patched)
    return mm,patched
