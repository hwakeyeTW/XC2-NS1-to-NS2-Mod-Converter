# SPDX-License-Identifier: GPL-3.0-or-later
"""Sequential batch coordination; the single-item converter owns asset processing."""
from pathlib import Path
import errno, json, struct, zipfile, zlib
from . import Failure, require, catalog

_ERRORS=(OSError,ValueError,RuntimeError,struct.error,zlib.error,zipfile.BadZipFile,zipfile.LargeZipFile)


def _reason(error,stage):
    return dict(reason=str(error),reason_code=getattr(error,'code',
                'UNSUPPORTED_FORMAT' if isinstance(error,NotImplementedError) else stage+'_FAILED'))


class _Destinations:
    """Protect every explicit source, even items not yet reached by the loop."""
    def __init__(self,inputs,root,main,output_dir,path_key):
        self.inputs=tuple(Path(p).absolute() for p in inputs)
        self.root=Path(root).absolute()
        self.main=Path(main).absolute()
        self.anchor=Path(output_dir).absolute()
        self.key=path_key
        require(self.anchor.is_dir(),'output directory must already exist','OUTPUT_CONFLICT')
        self.directory=self.anchor.resolve(strict=True)
        s=self.directory.stat(); self.identity=(s.st_dev,s.st_ino)
        self.check()

    def _key(self,p): return self.key(p.as_posix())

    def _inside(self,path,root):
        a,b=self._key(path),self._key(root)
        return a==b or a.startswith(b.rstrip('/')+'/')

    def _source_locations(self,path):
        # Invalid input names or symlink loops cannot designate a usable source
        # directory. Preserve their lexical name for collision checks, but let
        # intake report that item's error. Other resolution failures remain
        # fail-closed because the source/destination relation is not established.
        try: return (path,path.resolve())
        except RuntimeError as error:
            if 'symlink loop' not in str(error).lower(): raise
        except OSError as error:
            if error.errno not in (errno.ELOOP,errno.ENOENT,errno.ENOTDIR,errno.ENAMETOOLONG,errno.EINVAL) and getattr(error,'winerror',None) not in (123,206): raise
        except ValueError:
            if '\x00' not in str(path): raise
        return (path,)

    def check(self):
        require(self.anchor.resolve()==self.directory and self.directory.is_dir(),
                'output directory changed','OUTPUT_CONFLICT')
        s=self.directory.stat()
        require((s.st_dev,s.st_ino)==self.identity,'output directory identity changed','OUTPUT_CONFLICT')
        stock=self.root.resolve(); main=self.main.resolve()
        protected=[stock]
        # Recognize the documented dump layout without assuming an arbitrary
        # common ancestor is a dump (loose exports and standalone NSOs are valid).
        # A stable NSO or exefs alias can erase the supplied dump layout.
        # Resolve its root independently, and retain the resolved layout too.
        if self.main.parent.name.lower()=='exefs':
            protected.append(self.main.parent.parent.resolve(strict=True))
        if main.parent.name.lower()=='exefs':
            protected.append(main.parent.parent)
        for source in self.inputs:
            protected.extend(self._source_locations(source))
        require(not any(self._inside(self.directory,p) for p in protected),
                'output directory must be outside all source Mod folders and stock data','OUTPUT_CONFLICT')

    def target(self,path,code):
        self.check()
        # Also protect an explicitly requested input which does not yet exist:
        # an earlier result must not manufacture a later input.
        key=self._key(path)
        protected=[self.main,self.main.resolve()]
        for source in self.inputs: protected.extend(self._source_locations(source))
        require(not any(key==self._key(p) for p in protected),
                'destination conflicts with a batch input or target NSO',code)
        require(not (path.exists() or path.is_symlink()),'destination already exists',code)
        require(not any(self.key(p.name)==self.key(path.name) for p in self.directory.iterdir()),
                'Windows-equivalent destination already exists',code)


def _summary_resolve(path):
    """Resolve aliases strictly, allowing only a genuinely absent suffix.

    A future input name still needs protection. Do not suppress permission
    errors, loops, broken aliases or an ambiguous existing ancestor.
    """
    tail=[]
    candidate=path
    while True:
        try:
            resolved=candidate.resolve(strict=True)
        except FileNotFoundError:
            try:
                candidate.lstat()
            except FileNotFoundError:
                pass
            else:
                raise  # an existing entry with an unresolvable target
            if candidate==candidate.parent or candidate.name in ('','..'):
                raise
            # Missing names with trailing dots/spaces are ambiguous on Windows.
            if candidate.name.endswith(('.', ' ')):
                raise ValueError('ambiguous missing path component')
            tail.append(candidate.name)
            candidate=candidate.parent
        else:
            return resolved.joinpath(*reversed(tail))


def _current_summary_locations(inputs, stock, main):
    """GUI-only lexical/resolved roots and exact protected filenames."""
    roots=[]
    names=[]
    def locations(value):
        path=Path(value).absolute()
        return (path,_summary_resolve(path))

    try:
        for source in inputs:
            if source:
                both=locations(source)
                roots.extend(both)
                names.extend(both)
        if stock:
            roots.extend(locations(stock))
        if main:
            both=locations(main)
            names.extend(both)
            for path in both:
                if path.parent.name.lower()=='exefs':
                    dump=path.parent.parent
                    roots.extend((dump,_summary_resolve(dump)))
    except (OSError,ValueError,RuntimeError) as error:
        raise Failure('無法確認目前選定資料與原輸出目錄的安全關係：'+str(error),
                      'OUTPUT_CONFLICT') from error
    return roots,names


class SummaryDestination:
    """GUI-only export capability bound to the batch's original destination.

    Retain paths/identity, not asset payloads. Check both original and current
    source names, including future inputs, and recheck just before publication.
    """
    def __init__(self, dest):
        self._dest=dest
        original=[dest.main,dest.main.resolve()]
        for source in dest.inputs:
            original.extend(dest._source_locations(source))
        self._original_keys=frozenset(dest._key(p) for p in original)

    @property
    def directory(self):
        return self._dest.directory

    def write(self, filename, summary, *, safe_name, write_report,
              current_inputs=(), current_stock=None, current_main=None):
        require(isinstance(filename,str) and filename and
                '/' not in filename and '\\' not in filename and
                safe_name(filename)==filename and Path(filename).suffix.lower()=='.json',
                'summary requires a new JSON filename in the original output directory',
                'REPORT_CONFLICT')
        dest=self._dest
        path=dest.directory/filename
        # The selection itself is immutable; retain every location seen by
        # either check, rather than letting a later alias resolution replace it.
        current_inputs=tuple(current_inputs)
        current_roots=set()
        current_keys=set()

        def verify():
            require(dest._key(path) not in self._original_keys,
                    'summary conflicts with an original batch input or target NSO',
                    'REPORT_CONFLICT')
            dest.target(path,'REPORT_CONFLICT')
            roots,names=_current_summary_locations(current_inputs,current_stock,current_main)
            current_roots.update(roots)
            current_keys.update(dest._key(p) for p in names)
            require(not any(dest._inside(dest.directory,p) for p in current_roots),
                    '原輸出目錄位於目前選定的來源或目標資料範圍內',
                    'OUTPUT_CONFLICT')
            require(dest._key(path) not in current_keys,
                    '摘要檔名與目前選定的來源或 main 路徑衝突',
                    'REPORT_CONFLICT')

        verify()
        write_report(path,json.dumps(summary,indent=2,ensure_ascii=False),
                     verify_reference=verify)
        return path


def _row(source):
    return dict(input=str(source),mod_root=None,output=None,report_path=None,
                status='NOT_RUN',rc=None,reason=None,reason_code=None,
                publication_state='NOT_PUBLISHED',report_state='NOT_PUBLISHED')


def _one(row,root,main,context,dest,claimed,*,intake,convert,write_report,safe_name,outside_source):
    # Keep the package, converted assets and full successful report within this
    # call. The outer loop retains only rows, not payloads or exceptions.
    stage='INPUT'; report=None
    try:
        package=intake(row['input']); mod_root=package.mod_root
        row['mod_root']=mod_root
        output=dest.directory/(mod_root+'-NS2.zip'); report_path=dest.directory/(mod_root+'-NS2.json')
        row.update(output=str(output),report_path=str(report_path))
        stage='CONVERT'
        safe_name(output.name); safe_name(report_path.name)
        keys={dest.key(output.name),dest.key(report_path.name)}
        require(not claimed.intersection(keys),'duplicate batch destination / Mod root','OUTPUT_CONFLICT')
        # Reserve a confirmed name even if the first item's conversion fails.
        claimed.update(keys)
        outside_source(package,output); outside_source(package,report_path)
        dest.target(output,'OUTPUT_CONFLICT'); dest.target(report_path,'REPORT_CONFLICT')
        report=convert(package,root,main,output,mod_root,context=context)
        row['publication_state']=report['publication_state']
        stage='REPORT'
        dest.target(report_path,'REPORT_CONFLICT')
        report.update(publication_state=row['publication_state'],report_state='PUBLISHED')
        write_report(report_path,json.dumps(report,indent=2,ensure_ascii=False))
        row.update(status='COMPLETED',rc=0,report_state='PUBLISHED')
    except _ERRORS as error:
        if isinstance(error,Failure) and error.published:
            if stage=='CONVERT':
                row['publication_state']='PUBLISHED'; report=error.result
            elif stage=='REPORT': row['report_state']='PUBLISHED'
        row.update(status='FAILED',rc=2,**_reason(error,stage))
        if row['publication_state']=='PUBLISHED':
            row['recovery']='ZIP already published; retain it and do not overwrite it. Recover the report from result or use a new destination.'
            if report is not None:
                report.update(publication_state=row['publication_state'],report_state=row['report_state'])
                # Full report metadata is retained only for published failures.
                row['result']=report


def _summary(rows,error,path_key):
    groups={}
    for i,row in enumerate(rows,1):
        if row['mod_root'] is not None:
            groups.setdefault(path_key(row['mod_root']),[]).append((i,row['mod_root']))
    duplicates=[dict(items=[i for i,_ in group],mod_roots=[name for _,name in group],
                     warning='Mod roots may conflict when extracted together')
                for group in groups.values() if len(group)>1]
    completed=sum(row['status']=='COMPLETED' for row in rows)
    failed=sum(row['status']=='FAILED' for row in rows)
    not_run=len(rows)-completed-failed
    return dict(total=len(rows),completed=completed,failed=failed,not_run=not_run,
                rc=2 if error or failed or not_run else 0,error=error,
                duplicate_roots=duplicates,items=rows)


def run_batch(inputs,root,main,output_dir,*,intake,convert,write_report,safe_name,path_key,outside_source,
              on_progress=None,should_cancel=None,on_destination=None):
    """Return an ordered JSON-compatible summary without printing or retaining assets.

    The facade supplies the existing operations; this module does not import the
    facade or create another parser/converter. One reference context per batch.
    Optional GUI observers receive (event, zero-based index, scalar row copy)
    and the export capability. Cancellation is cooperative at item admission.
    """
    rows=[_row(p) for p in inputs]; error=None
    try:
        require(rows,'batch requires at least one input','FAILED')
        require(Path(root).is_dir(),'stock RomFS directory is missing','MISSING_REFERENCE')
        dest=_Destinations([row['input'] for row in rows],root,main,output_dir,path_key)
        if on_destination is not None: on_destination(SummaryDestination(dest))
        context=catalog.ReferenceContext(root,main)
        context.verify()
    except _ERRORS as exc:
        error=_reason(exc,'BATCH_INIT')
    if error is None:
        claimed=set()
        for index,row in enumerate(rows):
            try: context.verify()
            except _ERRORS as exc:
                error=_reason(exc,'REFERENCE'); break
            # Verify first: cancellation must not hide an actual reference error.
            # Once admitted, finish the entire item's ZIP and report processing.
            if should_cancel is not None and should_cancel():
                error=dict(reason='Batch cancelled before next item',reason_code='CANCELLED')
                break
            if on_progress is not None:
                on_progress('STARTED',index,dict(row))
            _one(row,root,main,context,dest,claimed,intake=intake,convert=convert,
                 write_report=write_report,safe_name=safe_name,outside_source=outside_source)
            if on_progress is not None:
                on_progress('FINISHED',index,{k:v for k,v in row.items() if k!='result'})
            if row['reason_code']=='REFERENCE_CHANGED':
                error={k:row[k] for k in ('reason','reason_code')}; break
            if row['status']=='FAILED':
                # A malformed first archive index can invalidate the context
                # while raising its original non-REFERENCE_CHANGED error.
                try: context.verify()
                except _ERRORS as exc:
                    error=_reason(exc,'REFERENCE'); break
    if error is not None:
        for row in rows:
            if row['status']=='NOT_RUN': row.update(error)
    return _summary(rows,error,path_key)
