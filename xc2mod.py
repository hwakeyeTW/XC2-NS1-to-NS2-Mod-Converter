#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline XC2 model-pair migration prototype. See README and NOTICE."""
from __future__ import annotations
import argparse, ctypes as C, ctypes.util, hashlib, json, os, re, stat, struct, sys, tempfile, zipfile, zlib
from pathlib import Path, PurePosixPath

VERSION = '0.1.0-alpha.1'
BUILD_ID = bytes.fromhex('8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2')
LIMIT = 256 * 1024**2
TOTAL = 512 * 1024**2
STREAM0_LIMIT = 64 * 1024**2
MAX_FILES = 2048
class Failure(ValueError): pass

def require(ok, message):
    if not ok: raise Failure(message)

def digest(data): return hashlib.sha256(data).hexdigest()
def u32(b, o):
    require(0 <= o <= len(b)-4, 'u32 outside buffer')
    return struct.unpack_from('<I', b, o)[0]
def put(b, o, v):
    require(0 <= o <= len(b)-4 and 0 <= v <= 0xffffffff, 'u32 overflow')
    struct.pack_into('<I', b, o, v)
def align(n, a): return (n+a-1)//a*a

def read_limited(path, limit=LIMIT):
    with Path(path).open('rb') as f:
        b=f.read(limit+1)
    require(len(b)<=limit, f'file exceeds limit: {Path(path).name}')
    return b

def safe_name(n):
    n=n.replace('\\','/')
    require(n and not n.startswith('/') and '\x00' not in n, 'absolute/invalid archive path')
    parts=n.rstrip('/').split('/')
    require(all(p not in ('','.','..') and not any(c in p for c in ':*?"<>|') and not p.endswith((' ','.')) and not any(ord(c)<32 for c in p) for p in parts), f'unsafe archive path: {n!r}')
    require(all(p.split('.')[0].upper() not in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for p in parts), 'reserved Windows name')
    return '/'.join(parts)

def normalize(n):
    parts=safe_name(n).split('/')
    low=[p.lower() for p in parts]
    if 'romfs' in low:
        i=low.index('romfs')
        require(i<len(parts)-1, 'empty romfs path')
        # Keep only the actual RomFS-relative path. Do not infer loose-file destinations.
        return 'romfs/'+'/'.join(parts[i+1:])
    return '/'.join(parts)

def read_7z(path):
    # libarchive stream reader: never extract archive-controlled paths to disk.
    libname=os.environ.get('XC2_LIBARCHIVE') or ctypes.util.find_library('archive')
    require(libname, '7z requires libarchive; set XC2_LIBARCHIVE or unpack to a folder first')
    a=C.CDLL(libname); P=C.c_void_p; I=C.c_int; S=C.c_char_p
    def bind(n, r, args):
        fn=getattr(a,n); fn.restype=r; fn.argtypes=args; return fn
    new=bind('archive_read_new',P,[]); support=bind('archive_read_support_format_7zip',I,[P]);
    op=bind('archive_read_open_filename',I,[P,S,C.c_size_t]); nxt=bind('archive_read_next_header',I,[P,C.POINTER(P)]);
    name=bind('archive_entry_pathname_utf8',S,[P]); size=bind('archive_entry_size',C.c_longlong,[P]); typ=bind('archive_entry_filetype',I,[P]);
    link=bind('archive_entry_hardlink',S,[P]); read=bind('archive_read_data',C.c_ssize_t,[P,P,C.c_size_t]);
    free=bind('archive_read_free',I,[P]); skip=bind('archive_read_data_skip',I,[P]);
    h=new(); require(h,'cannot initialize libarchive'); total=0; count=0
    try:
        require(support(h)==0 and op(h,os.fsencode(path),65536)==0,'cannot open 7z')
        e=P()
        while True:
            rc=nxt(h,C.byref(e))
            if rc==1: break
            require(rc==0,'7z header/read error')
            count+=1; require(count<=MAX_FILES,'too many archive entries')
            raw=name(e); require(raw is not None,'invalid UTF-8 path'); n=safe_name(raw.decode('utf-8'))
            t=typ(e); require(t in (stat.S_IFDIR,stat.S_IFREG) and not link(e),'nonregular 7z entry')
            if t==stat.S_IFDIR:
                require(skip(h)==0,'cannot skip directory'); continue
            sz=size(e); require(0<=sz<=LIMIT and total+sz<=TOTAL,'7z size limit exceeded'); total+=sz
            out=bytearray(); buf=C.create_string_buffer(65536)
            while True:
                k=read(h,buf,len(buf)); require(k>=0,'7z decompression error')
                if k==0: break
                require(len(out)+k<=sz,'7z entry exceeds declared size'); out.extend(buf.raw[:k])
            require(len(out)==sz,'7z entry size mismatch')
            yield n,bytes(out)
    finally: free(h)

def read_zip(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist(); require(len(infos)<=MAX_FILES,'too many archive entries'); total=0
        for i in infos:
            n=safe_name(i.filename); mode=(i.external_attr>>16)&0xffff
            require(stat.S_IFMT(mode) in (0,stat.S_IFREG,stat.S_IFDIR),'nonregular ZIP entry')
            if i.is_dir(): continue
            require(i.file_size<=LIMIT and total+i.file_size<=TOTAL,'ZIP size limit exceeded'); total+=i.file_size
            with z.open(i) as f: b=f.read(i.file_size+1)
            require(len(b)==i.file_size,'ZIP size mismatch'); yield n,b

def read_folder(path):
    total=0; count=0
    for root,dirs,files in os.walk(path,followlinks=False):
        for n in dirs+files:
            count+=1; require(count<=MAX_FILES,'too many folder entries')
            p=Path(root)/n; require(not p.is_symlink() and not getattr(p,'is_junction',lambda:False)(),'links/junctions not supported')
        for n in sorted(files):
            p=Path(root)/n; require(p.is_file(),'nonregular file')
            b=read_limited(p); total+=len(b); require(total<=TOTAL,'folder size limit exceeded')
            yield p.relative_to(path).as_posix(),b

def intake(path):
    p=Path(path); require(not p.is_symlink(),'source link not supported')
    if p.is_dir(): rows=read_folder(p)
    elif p.suffix.lower()=='.zip': rows=read_zip(p)
    elif p.suffix.lower()=='.7z': rows=read_7z(p)
    else: raise Failure('input must be ZIP, 7z or folder')
    out={}
    for n,b in rows:
        key=normalize(n).lower(); require(key not in out,'duplicate normalized path: '+key); out[key]=b
    require(out,'empty package')
    return out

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

def patch_pair(model, mod, stock):
    a,b=parse_drsm(mod),parse_drsm(stock)
    require(a['flags']&0x30==0 and b['flags']&0x30==0x30,'expected NS1 input and NS2 stock flags')
    mo=mx_offset(model,a,mod)
    require(a['shader_count']==b['shader_count'],'different shader counts: this alpha does not remap slots')
    an=shader_names(a['chunk'],a['shader_count']); bn=shader_names(b['chunk'],b['shader_count'])
    require(all(x and x<=y for x,y in zip(an,bn)),'shader interfaces do not match index by index')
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

def version_check(main):
    with Path(main).open('rb') as f: h=f.read(0x60)
    require(len(h)>=0x60 and h[:4]==b'NSO0' and h[0x40:0x40+len(BUILD_ID)]==BUILD_ID,'target NSO Build ID is not XC2 3.0.1')

def xor4(data, key):
    mask=struct.pack('<I',key & 0xffffffff)
    out=bytearray(data)
    for i,k in enumerate(mask):
        if k: out[i::4]=bytes(v^k for v in out[i::4])
    return out

def arh_matches(data, logical):
    """Decode full paths (not truncated XBC1 names). Format based on upstream arh_index.py."""
    require(len(data)>=40 and data[:4]==b'arh1','invalid bf2.arh')
    so,ss,to,ts,eo,ec,key=struct.unpack_from('<7I',data,12)
    require(so>=40 and ss>=4 and to>=40 and 8<=ts<=32*1024**2 and ts%8==0 and eo>=40 and ec<=1_000_000 and so+ss<=len(data) and to+ts<=len(data) and eo+24*ec<=len(data),'invalid arh1 tables')
    strings=xor4(data[so:so+ss],key^0x0c0cacac^0xffffffff)
    trie=xor4(data[to:to+ts],key^0x0c0cacac)
    count=ts//8
    def node(i): return struct.unpack_from('<ii',trie,i*8)
    wanted=logical.lower(); matches=[]
    for i in range(1,count):
        a,b=node(i)
        if b>=0: continue
        parent=-b-1
        if not 0<=parent<count: continue
        pa,_=node(parent)
        if pa>=0: continue
        edge=(-pa-1)^i
        if not 0<=edge<256: continue
        if a>0:
            nul=strings.find(b'\0',a+1,min(len(strings),a+1026))
            if nul<0 or nul+5>len(strings): continue
            tail=bytes(strings[a+1:nul]); idx=u32(strings,nul+1)
        elif edge==0 and a<0: tail=b''; idx=-a-1
        else: continue
        if idx>=ec: continue
        cur=i; prefix=bytearray(); seen=set(); valid=True
        while cur:
            if cur in seen or len(seen)>=1024: valid=False; break
            seen.add(cur); _,cb=node(cur); par=-cb-1
            if cb>=0 or not 0<=par<count: valid=False; break
            pval,_=node(par); ch=(-pval-1)^cur
            if pval>=0 or not 0<=ch<256: valid=False; break
            if ch: prefix.append(ch)
            cur=par
        if not valid: continue
        try: path=(bytes(reversed(prefix))+tail).decode('utf8').replace('\\','/').lstrip('/').lower()
        except UnicodeError: continue
        if path==wanted: matches.append((idx,*struct.unpack_from('<QIIII',data,eo+24*idx)))
    return matches

def stock_file(root, logical):
    # Exact logical path only, loose file takes precedence over archive.
    root=Path(root).resolve(); p=root.joinpath(*logical.split('/'))
    require(p.resolve().is_relative_to(root),'stock path escapes RomFS')
    if p.is_file(): return read_limited(p)
    arh,ard=root/'bf2.arh',root/'bf2.ard'
    if not arh.is_file() or not ard.is_file(): raise Failure('MISSING_REFERENCE: '+logical)
    require(arh.resolve().is_relative_to(root) and ard.resolve().is_relative_to(root),'archive path escapes RomFS')
    matches=arh_matches(read_limited(arh),logical)
    require(len(matches)==1,'MISSING_REFERENCE or ambiguous exact archive path: '+logical)
    _,off,comp,unc,flags,_=matches[0]
    require(flags in (0,2) and 0<comp<=LIMIT,'unsupported archive record')
    count=comp+(48 if flags==2 else 0)
    require(count<=LIMIT and off+count<=ard.stat().st_size,'archive record outside bf2.ard')
    with ard.open('rb') as f:
        f.seek(off); data=f.read(count)
    require(len(data)==count,'short archive record')
    if flags==0:
        require(unc in (0,comp),'raw record size disagreement'); return data
    require(u32(data,12)==comp and unc>0,'archive XBC1 size disagreement')
    return xbc1(data,unc)

def inspect_mod(files):
    report={'tool':VERSION,'target':'3.0.1','target_build_id':BUILD_ID.hex().upper(),'files':[],'pairs':[]}
    for n,b in sorted(files.items()): report['files'].append({'path':n,'bytes':len(b),'sha256':digest(b)})
    for n,w in sorted(files.items()):
        if not n.endswith('.wismt'): continue
        model=n[:-6]+'.wimdo'; entry={'wismt':n,'wimdo':model}
        try:
            d=parse_drsm(w); require(model in files,'missing paired WIMDO'); mx_offset(files[model],d,w)
            entry.update({k:d[k] for k in ('flags','entry_count','stream_count','shader_count','stream0_comp','stream0_unc','spch_size')})
            entry.update({'header_match':True,'status':'MISSING_REFERENCE' if not d['flags']&0x30 else 'UNVERIFIED','source_format':'NS1' if not d['flags']&0x30 else 'NS2-like'})
        except (Failure,struct.error,zlib.error) as e: entry.update(status='FAILED',reason=str(e))
        report['pairs'].append(entry)
    paired={p[k] for p in report['pairs'] for k in ('wimdo','wismt')}
    for n in sorted(set(files)-paired):
        report['pairs'].append({'path':n,'status':'FAILED' if n.endswith('.wimdo') else 'UNSUPPORTED','reason':'missing paired WISMT' if n.endswith('.wimdo') else 'unsupported asset in this alpha'})
    report['scope']='Model-pair analysis only; neither runtime nor target compatibility verified.'
    return report

def write_zip(path, files):
    p=Path(path); require(not p.exists(),'output already exists'); require(p.parent.is_dir(),'output parent must exist')
    # Publish only once all entries have converted and validated. Never replace an existing file.
    with tempfile.TemporaryDirectory(dir=p.parent) as td:
        tmp=Path(td)/'result.zip'
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,b in sorted(files.items()):
                i=zipfile.ZipInfo(name,(1980,1,1,0,0,0)); i.compress_type=zipfile.ZIP_DEFLATED; z.writestr(i,b)
        with zipfile.ZipFile(tmp) as z: require(z.testzip() is None,'output ZIP CRC failure')
        # hard link is atomic and fails if the destination already exists; same volume.
        os.link(tmp,p)

def convert(files, root, main, output, name):
    version_check(main); report=inspect_mod(files); pairs=report['pairs']; require(pairs,'no supported model pairs')
    require(all('wimdo' in p and 'wismt' in p for p in pairs),'unsupported or incomplete extra files; only model pairs accepted in this alpha')
    allowed={p[k] for p in pairs for k in ('wismt','wimdo')}
    require(allowed==set(files),'unsupported extra files; only model pairs accepted in this alpha')
    require(all(p['status']=='MISSING_REFERENCE' and p['wismt'].startswith('romfs/') for p in pairs),'not all pairs are valid NS1 RomFS assets')
    out={}
    for p in pairs:
        w,m=p['wismt'],p['wimdo']; donor=stock_file(root,w[6:]); mm,ww=patch_pair(files[m],files[w],donor)
        out[m]=mm;out[w]=ww;p.update(status='CONVERTED_STATIC',stock_sha256=digest(donor),output_wismt_sha256=digest(ww),output_wimdo_sha256=digest(mm))
    out['mod.json']=json.dumps({'name':name,'game':'3.0.1','version':VERSION,'description':'Offline model shader migration; in-game verification required.'},ensure_ascii=False,indent=2).encode('utf-8')
    report['scope']='Static conversion completed; in-game validation is required.'
    write_zip(output,out); return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--version',action='version',version=VERSION);sp=p.add_subparsers(dest='command',required=True)
    a=sp.add_parser('analyze');a.add_argument('input');a.add_argument('--report')
    a=sp.add_parser('convert');a.add_argument('input');a.add_argument('--stock-romfs',required=True);a.add_argument('--main',required=True);a.add_argument('--output',required=True);a.add_argument('--name',default='XC2 Model Mod');a.add_argument('--report')
    args=p.parse_args(argv)
    try:
        if args.report:
            require(not Path(args.report).exists() and Path(args.report).parent.is_dir(),'report exists or parent directory missing')
            if args.command=='convert': require(Path(args.report).resolve()!=Path(args.output).resolve(),'output and report must differ')
        files=intake(args.input)
        r=inspect_mod(files) if args.command=='analyze' else convert(files,args.stock_romfs,args.main,args.output,args.name)
        text=json.dumps(r,indent=2,ensure_ascii=False)
        if args.report:
            with open(args.report,'x',encoding='utf8') as f:f.write(text+'\n')
        print(text); return 1 if any(x['status'] in ('FAILED','UNSUPPORTED') for x in r['pairs']) else 0
    except (Failure,OSError,ValueError,RuntimeError,struct.error,zlib.error,zipfile.BadZipFile) as e:
        print(json.dumps({'status':'FAILED','reason':str(e)},ensure_ascii=False),file=sys.stderr);return 2
if __name__=='__main__': raise SystemExit(main())
