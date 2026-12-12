# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only, in-memory exact-path donor catalog for one stable source."""
from pathlib import Path
import hashlib, os, stat, struct, zlib
from . import Failure, LIMIT, require
from .formats import u32, xbc1
from . import profiles


def xor4(data, key):
    mask=struct.pack('<I',key & 0xffffffff)
    out=bytearray(data)
    for i,k in enumerate(mask):
        if k: out[i::4]=bytes(v^k for v in out[i::4])
    return out


def build_arh_index(data):
    """Decode full paths (not truncated XBC1 names). Format based on upstream arh_index.py."""
    require(len(data)>=40 and data[:4]==b'arh1','invalid bf2.arh')
    so,ss,to,ts,eo,ec,key=struct.unpack_from('<7I',data,12)
    require(so>=40 and ss>=4 and to>=40 and 8<=ts<=32*1024**2 and ts%8==0 and eo>=40 and ec<=1_000_000 and so+ss<=len(data) and to+ts<=len(data) and eo+24*ec<=len(data),'invalid arh1 tables')
    strings=xor4(data[so:so+ss],key^0x0c0cacac^0xffffffff)
    trie=xor4(data[to:to+ts],key^0x0c0cacac)
    count=ts//8
    def node(i): return struct.unpack_from('<ii',trie,i*8)
    index={}
    for i in range(1,count):
        a,b=node(i)
        if b>=0 or a==0: continue
        parent=-b-1
        require(0<=parent<count,'invalid ARH parent')
        pa,_=node(parent)
        require(pa<0,'invalid ARH parent base')
        edge=(-pa-1)^i
        require(0<=edge<256,'invalid ARH edge')
        if a>0:
            nul=strings.find(b'\0',a+1,min(len(strings),a+1026))
            require(nul>=0 and nul+5<=len(strings),'invalid ARH path tail')
            tail=bytes(strings[a+1:nul]); idx=u32(strings,nul+1)
        elif edge==0 and a<0: tail=b''; idx=-a-1
        else: continue  # Non-terminal trie nodes, as in the original parser.
        require(idx<ec,'invalid ARH record index')
        cur=i; prefix=bytearray(); seen=set()
        while cur:
            require(cur not in seen and len(seen)<1024,'invalid ARH path chain')
            seen.add(cur); _,cb=node(cur); par=-cb-1
            require(cb<0 and 0<=par<count,'invalid ARH path parent')
            pval,_=node(par); ch=(-pval-1)^cur
            require(pval<0 and 0<=ch<256,'invalid ARH path edge')
            if ch: prefix.append(ch)
            cur=par
        try: path=(bytes(reversed(prefix))+tail).decode('utf8').replace('\\','/').lstrip('/').lower()
        except UnicodeError as e: raise Failure('invalid ARH path encoding') from e
        require(path,'empty ARH path')
        # Never discard duplicates or reject an unrelated record merely for its flags.
        index.setdefault(path,[]).append((idx,*struct.unpack_from('<QIIII',data,eo+24*idx)))
    return index


def arh_matches(data, logical):
    return build_arh_index(data).get(logical.lower(),[])


def _digest(data): return hashlib.sha256(data).digest()


def _stat_key(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def _stamp(path):
    target=path.resolve(strict=True)
    s=target.stat()
    require(stat.S_ISREG(s.st_mode),'reference is not a regular file')
    return target,_stat_key(s)


def _root_id(root):
    try: s=root.stat()
    except (FileNotFoundError,NotADirectoryError): return None
    # Directory timestamps change when output is written nearby; bind identity, not timestamps.
    return s.st_dev,s.st_ino,stat.S_IFMT(s.st_mode)


class _Catalog:
    """Shared reader; legacy stock_file has no NSO parameter."""
    def __init__(self, root):
        self._anchor=Path(root).absolute()
        self._root=self._anchor.resolve()
        self._root_id=_root_id(self._root)
        self._invalid=False
        self._index=None
        self._archive=None
        self._builds=0
        self._used={}

    @property
    def index_build_count(self): return self._builds

    def _changed(self, message):
        self._invalid=True
        raise Failure(message,'REFERENCE_CHANGED')

    def _check_binding(self):
        if self._invalid: self._changed('reference context is invalid; create a new context')
        try:
            same=self._anchor.resolve()==self._root and _root_id(self._root)==self._root_id
        except (OSError,RuntimeError): same=False
        if not same: self._changed('RomFS root changed')

    def _check_stamp(self,path,expected):
        try: same=_stamp(path)==expected
        except (OSError,ValueError,RuntimeError): same=False
        if not same: self._changed('reference file changed: '+path.name)

    def _read(self,path,expected,count,offset=0):
        self._check_stamp(path,expected)
        try:
            with path.open('rb') as f:
                opened=_stat_key(os.fstat(f.fileno()))
                # Path stat and handle fstat can report different timestamp precision
                # or permission bits on Windows. Compare identity, type and size
                # across APIs, and the full stamp within each API before/after IO.
                before=expected[1]
                if opened[:2]!=before[:2] or stat.S_IFMT(opened[2])!=stat.S_IFMT(before[2]) or opened[3]!=before[3]:
                    self._changed('opened reference file changed: '+path.name)
                f.seek(offset); data=f.read(count)
                if _stat_key(os.fstat(f.fileno()))!=opened:
                    self._changed('reference file changed during read: '+path.name)
        except OSError:
            self._changed('reference file unavailable during read: '+path.name)
        self._check_stamp(path,expected)
        return data

    def _limited(self,path,expected):
        data=self._read(path,expected,LIMIT+1)
        require(len(data)<=LIMIT,'file exceeds limit: '+path.name)
        if len(data)!=expected[1][3]: self._changed('reference file size changed: '+path.name)
        return data

    def _loose_path(self,logical):
        p=self._root.joinpath(*logical.split('/'))
        require(p.resolve().is_relative_to(self._root),'stock path escapes RomFS')
        return p

    def _check_archive(self, *, content=False):
        if self._archive is None: return
        arh,ard,ah,dh,sha=self._archive
        self._check_stamp(arh,ah); self._check_stamp(ard,dh)
        if content and _digest(self._limited(arh,ah))!=sha:
            self._changed('bf2.arh content changed')
        self._check_stamp(ard,dh)

    def _ensure_archive(self,logical):
        if self._index is not None: return
        arh,ard=self._root/'bf2.arh',self._root/'bf2.ard'
        if not arh.is_file() or not ard.is_file(): raise Failure(logical,'MISSING_REFERENCE')
        require(arh.resolve().is_relative_to(self._root) and ard.resolve().is_relative_to(self._root),'archive path escapes RomFS')
        ah,dh=_stamp(arh),_stamp(ard)
        require(ah[0].is_relative_to(self._root) and dh[0].is_relative_to(self._root),'archive path escapes RomFS')
        data=self._limited(arh,ah)
        self._archive=(arh,ard,ah,dh,_digest(data))
        try:
            index=build_arh_index(data)
            self._check_archive(content=True); self._check_binding()
        except (Failure,OSError,struct.error):
            self._invalid=True
            raise
        self._index=index; self._builds+=1

    def _read_record(self,record):
        _,off,comp,unc,flags,_=record
        arh,ard,ah,dh,_=self._archive
        require(flags in (0,2),'unsupported archive record','UNSUPPORTED_FORMAT')
        require(0<comp<=LIMIT,'invalid archive record size')
        count=comp+(48 if flags==2 else 0)
        require(count<=LIMIT and off+count<=dh[1][3],'archive record outside bf2.ard')
        self._check_archive()
        data=self._read(ard,dh,count,off)
        require(len(data)==count,'short archive record')
        if flags==0:
            require(unc in (0,comp),'raw record size disagreement')
            result=data,'ARH_RAW'
        else:
            require(u32(data,12)==comp and unc>0,'archive XBC1 size disagreement')
            result=xbc1(data,unc),'ARH_XBC1'
        self._check_archive()
        return result

    def lookup(self,logical):
        """Return (actual donor bytes, source type). Retain observations until verification."""
        self._check_binding(); self._check_archive(content=True)
        p=self._loose_path(logical)
        if p.is_file():
            identity=_stamp(p)
            require(identity[0].is_relative_to(self._root),'stock path escapes RomFS')
            data,kind=self._limited(p,identity),'LOOSE'
        else:
            self._ensure_archive(logical)
            matches=self._index.get(logical.lower(),[])
            require(matches,logical,'MISSING_REFERENCE')
            require(len(matches)==1,'ambiguous exact archive path: '+logical,'AMBIGUOUS_REFERENCE')
            identity=matches[0]; data,kind=self._read_record(identity)
        self._check_binding(); self._check_archive()
        observation=kind,identity,_digest(data)
        if logical in self._used and self._used[logical]!=observation:
            self._changed('donor changed: '+logical)
        self._used[logical]=observation
        return data,kind

    def verify(self):
        """Recheck the bound source and each used donor before reuse/publication."""
        self._check_binding(); self._check_archive(content=True)
        for logical,(kind,identity,sha) in self._used.items():
            try:
                p=self._loose_path(logical)
                if kind=='LOOSE': data=self._limited(p,identity)
                else:
                    if p.is_file(): self._changed('loose donor appeared: '+logical)
                    data,actual=self._read_record(identity)
                    if actual!=kind: self._changed('donor type changed: '+logical)
                if _digest(data)!=sha: self._changed('donor content changed: '+logical)
            except (OSError,ValueError,RuntimeError,struct.error,zlib.error) as e:
                if isinstance(e,Failure) and e.code=='REFERENCE_CHANGED': raise
                self._changed('used donor no longer valid: '+logical)
        self._check_binding(); self._check_archive(content=True)


class ReferenceContext(_Catalog):
    """One verified profile, root and NSO; reuse only for the same stable source.

    No persistent cache, open handles or lock on the external dump. Call begin()
    before each conversion and verify() before publishing its output.
    """
    def __init__(self, root, main):
        super().__init__(root)
        self._main=Path(main).absolute(); self._main_stamp=_stamp(self._main)
        self._header=self._read(self._main,self._main_stamp,0x60)
        self._profile=profiles.identify(self._header)

    @property
    def profile(self): return self._profile

    def _check_binding(self):
        super()._check_binding()
        if self._profile!=profiles.TARGET: self._changed('target profile changed')
        if self._read(self._main,self._main_stamp,0x60)!=self._header:
            self._changed('target NSO header changed')

    def begin(self,root,main):
        try: same=Path(root).resolve()==self._root and Path(main).resolve()==self._main_stamp[0]
        except (OSError,RuntimeError): same=False
        require(same,'reference context belongs to another root or NSO','REFERENCE_CHANGED')
        self.verify()
        self._used.clear()


def stock_file(root,logical):
    # Legacy bytes API remains independent of NSO validation, as before.
    catalog=_Catalog(root)
    data,_=catalog.lookup(logical)
    catalog.verify()
    return data
