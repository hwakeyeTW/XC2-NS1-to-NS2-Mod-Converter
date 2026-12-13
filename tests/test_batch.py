# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch CLI and orchestration contracts using only synthetic assets."""
import errno, gc, hashlib, io, json, os, subprocess, sys, tempfile, unittest, weakref, zipfile
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock
import xc2mod as x
from xc2mod_core import catalog
from test_catalog import archive, model_pair, nso, snapshot
from test_attachments import write_7z

P1='model/a/test.wismt'
P2='model/b/test.wismt'
P3='model/c/test.wismt'
ATTACH={'docs/\u8aaa\u660e.MD':b'\xef\xbb\xbfline\r\n\x00\xff','Preview.PNG':b'synthetic','README':b''}
DLC='AtMoSpHeRe/contents/0100E95004039001/RoMfS'


class TestBatch(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup); self.tmp=Path(td.name)
        self.stock=self.tmp/'stock'; self.stock.mkdir(); self.main=nso(self.tmp/'main')
        self.out=self.tmp/'results'; self.out.mkdir(); self.single=self.tmp/'single'; self.single.mkdir()
        self.model,self.stream=model_pair(15)
        _,self.raw=model_pair(63,80); _,self.wrapped=model_pair(63,96); _,self.loose=model_pair(63,112)

    def put_loose(self,logical=P1,data=None):
        p=self.stock/logical; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(self.loose if data is None else data)
        return p

    def source(self,name,logical=P1,*,root='',resource='romfs',kind='zip',extra=(),stream=None,parent=None):
        p=(parent or self.tmp)/name; prefix=root+'/' if root else ''
        rows=[(prefix+resource+'/'+logical[:-6]+'.wimdo',self.model),
              (prefix+resource+'/'+logical,self.stream if stream is None else stream),
              *((prefix+n,b) for n,b in ATTACH.items()),*extra]
        if kind=='folder':
            p.mkdir()
            for n,b in rows:
                target=p/n; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(b)
        elif kind=='7z': write_7z(p,rows)
        else:
            with zipfile.ZipFile(p,'w') as z:
                for n,b in rows: z.writestr(n,b)
        return p

    def args(self,inputs,*,stock=None,main=None,out=None):
        return ['batch',*map(str,inputs),'--stock-romfs',str(stock or self.stock),
                '--main',str(main or self.main),'--output-dir',str(out or self.out)]

    def cli(self,inputs,**kwargs):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): rc=x.main(self.args(inputs,**kwargs))
        self.assertEqual(err.getvalue(),''); report=json.loads(out.getvalue()); self.assertEqual(rc,report['rc'])
        self.assertEqual([r['input'] for r in report['items']],list(map(str,inputs)))
        self.assertEqual(report['total'],len(inputs))
        self.assertEqual(report['total'],report['completed']+report['failed']+report['not_run'])
        self.assertEqual(rc,0 if report['completed']==len(inputs) and report['error'] is None else 2)
        return report

    def counts(self,r,completed,failed,not_run):
        self.assertEqual((r['completed'],r['failed'],r['not_run']),(completed,failed,not_run))

    def not_published(self,row,reason,status='FAILED'):
        self.assertEqual((row['status'],row['rc'],row['reason_code']),
                         (status,2 if status=='FAILED' else None,reason))
        self.assertTrue(row['reason'])
        self.assertEqual((row['publication_state'],row['report_state']),('NOT_PUBLISHED','NOT_PUBLISHED'))
        self.assertNotIn('result',row); self.assertNotIn('recovery',row)

    def completed(self,row,root,logical,donor,kind):
        self.assertEqual((row['status'],row['rc'],row['mod_root']),('COMPLETED',0,root))
        self.assertIsNone(row['reason_code']); self.assertIsNone(row['reason'])
        self.assertEqual((row['publication_state'],row['report_state']),('PUBLISHED','PUBLISHED'))
        self.assertNotIn('result',row); self.assertNotIn('recovery',row)
        output=self.out/(root+'-NS2.zip'); report_path=self.out/(root+'-NS2.json')
        self.assertEqual(Path(row['output']),output.resolve()); self.assertEqual(Path(row['report_path']),report_path.resolve())
        report=json.loads(report_path.read_text(encoding='utf8'))
        self.assertEqual(report['mod_root'],root); self.assertEqual(report['unsupported'],[])
        self.assertEqual((report['publication_state'],report['report_state']),('PUBLISHED','PUBLISHED'))
        pair=report['pairs'][0]; self.assertEqual(len(report['pairs']),1)
        model='romfs/'+logical[:-6]+'.wimdo'; stream='romfs/'+logical
        self.assertEqual((pair['wimdo'],pair['wismt'],pair['status'],pair['stock_source_type']),
                         (model,stream,'CONVERTED_STATIC',kind))
        self.assertTrue(pair['reference_checked']); self.assertEqual(pair['stock_sha256'],hashlib.sha256(donor).hexdigest())
        # Independent expected manifest and actual file-byte/hash readback.
        expected={root+'/'+n for n in (*ATTACH,model,stream,'mod.json')}
        dirs={root+'/',root+'/docs/',root+'/romfs/',root+'/romfs/model/',root+'/romfs/'+logical.rsplit('/',1)[0]+'/'}
        with zipfile.ZipFile(output) as z:
            self.assertEqual(set(z.namelist()),expected|dirs); self.assertEqual(len(z.namelist()),len(expected|dirs))
            self.assertIsNone(z.testzip())
            for n,b in ATTACH.items(): self.assertEqual(z.read(root+'/'+n),b)
            self.assertEqual(json.loads(z.read(root+'/mod.json')),{'name':root,'game':'3.0.1','version':x.VERSION,
                         'description':'Offline model shader migration; in-game verification required.'})
            for n,key in ((model,'output_wimdo_sha256'),(stream,'output_wismt_sha256')):
                self.assertEqual(hashlib.sha256(z.read(root+'/'+n)).hexdigest(),pair[key])
        return report

    def single_parity(self,source,row):
        root=row['mod_root']; out=self.single/(root+'-NS2.zip'); report=self.single/(root+'-NS2.json')
        args=['convert',str(source),'--stock-romfs',str(self.stock),'--main',str(self.main),
              '--output',str(out),'--report',str(report),'--name',root]
        stdout,stderr=io.StringIO(),io.StringIO()
        with redirect_stdout(stdout),redirect_stderr(stderr): rc=x.main(args)
        self.assertEqual(rc,0); self.assertEqual(stderr.getvalue(),'')
        self.assertEqual(out.read_bytes(),Path(row['output']).read_bytes())
        self.assertEqual(report.read_bytes(),Path(row['report_path']).read_bytes())
        self.assertEqual(json.loads(stdout.getvalue()),json.loads(report.read_text(encoding='utf8')))

    def test_mixed_archive_loose_order_and_single_parity(self):
        data,_=archive(self.stock,[(P1,self.raw,0),(P2,self.wrapped,2)])
        self.put_loose(P3); sources=[self.source('Z raw.zip',P1,root='\u6a21\u7d44 A',resource=DLC),
            self.source('A folder',P2,kind='folder'),self.source('M loose.zip',P3)]
        before=snapshot(self.stock); inputs=[p.read_bytes() if p.is_file() else snapshot(p) for p in sources]
        main=self.main.read_bytes()
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build, \
             mock.patch.object(catalog.ReferenceContext,'lookup',autospec=True,side_effect=catalog.ReferenceContext.lookup) as lookup:
            r=self.cli(sources); build.assert_called_once_with(data)
            calls=[c.args for c in lookup.call_args_list]; self.assertEqual([c[1] for c in calls],[P1,P2,P3])
            self.assertTrue(all(c[0] is calls[0][0] for c in calls)); self.assertEqual(calls[0][0].index_build_count,1)
        self.counts(r,3,0,0); self.assertEqual(r['duplicate_roots'],[])
        for source,row,root,logical,donor,kind in zip(sources,r['items'],['\u6a21\u7d44 A','A folder','M loose'],
                [P1,P2,P3],[self.raw,self.wrapped,self.loose],['ARH_RAW','ARH_XBC1','LOOSE']):
            self.completed(row,root,logical,donor,kind); self.single_parity(source,row)
        self.assertEqual(snapshot(self.stock),before); self.assertEqual(self.main.read_bytes(),main)
        self.assertEqual([p.read_bytes() if p.is_file() else snapshot(p) for p in sources],inputs)

    def test_all_loose_zero_build(self):
        self.put_loose(); sources=[self.source('B.zip'),self.source('A',kind='folder')]
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build, \
             mock.patch.object(catalog.ReferenceContext,'lookup',autospec=True,side_effect=catalog.ReferenceContext.lookup) as lookup:
            r=self.cli(sources); build.assert_not_called()
            calls=[c.args for c in lookup.call_args_list]; self.assertEqual(len(calls),2)
            self.assertIs(calls[0][0],calls[1][0]); self.assertEqual(calls[0][0].index_build_count,0)
        self.counts(r,2,0,0)
        for row,root in zip(r['items'],['B','A']): self.completed(row,root,P1,self.loose,'LOOSE')

    def test_real_7z_mixed_batch(self):
        self.put_loose(); a=self.source('Seven.7z',root='Inner Seven',resource=DLC,kind='7z')
        sources=[self.source('Zip.zip'),a,self.source('Folder',kind='folder')]
        before=a.read_bytes(); r=self.cli(sources); self.counts(r,3,0,0)
        for src,row,root in zip(sources,r['items'],['Zip','Inner Seven','Folder']):
            self.completed(row,root,P1,self.loose,'LOOSE'); self.single_parity(src,row)
        self.assertEqual(a.read_bytes(),before)

    def test_ordinary_failures_continue(self):
        self.put_loose(); good=self.source('First.zip'); bad=self.tmp/'Corrupt.zip'; bad.write_bytes(b'not zip')
        unsupported=self.source('Unsupported.zip',extra=(('romfs/data.bdat',b'x'),))
        missing=self.source('MissingDonor.zip',P2); wrong=self.source('BadModel.zip',stream=b'invalid')
        absent=self.tmp/'Missing.zip'; unknown=self.source('UnknownTitle.zip',resource='contents/0100E95004039002/romfs')
        other=self.source('Last.zip',resource=DLC)
        sources=[good,bad,unsupported,missing,wrong,absent,unknown,other]; before=snapshot(self.tmp)
        r=self.cli(sources); self.counts(r,2,6,0); self.assertIsNone(r['error'])
        self.completed(r['items'][0],'First',P1,self.loose,'LOOSE')
        for row,code in zip(r['items'][1:-1],['INPUT_FAILED','UNSUPPORTED_FORMAT','MISSING_REFERENCE',
                                               'FAILED','INPUT_FAILED','INVALID_MOD_ROOT']): self.not_published(row,code)
        self.completed(r['items'][-1],'Last',P1,self.loose,'LOOSE')
        self.assertEqual(set(p.name for p in self.out.iterdir()),{'First-NS2.zip','First-NS2.json','Last-NS2.zip','Last-NS2.json'})
        for n,b in before.items(): self.assertEqual((self.tmp/n).read_bytes(),b)
        self.assertFalse(absent.exists())

    def test_ambiguous_donor_is_item_failure(self):
        data,_=archive(self.stock,[(P1,self.raw,0),(P1.upper(),self.wrapped,2),(P2,self.raw,0)])
        self.put_loose(P3); sources=[self.source('Ambiguous.zip',P1),self.source('Exact.zip',P2),self.source('Loose.zip',P3)]
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build:
            r=self.cli(sources); build.assert_called_once_with(data)
        self.counts(r,2,1,0); self.assertIsNone(r['error']); self.not_published(r['items'][0],'AMBIGUOUS_REFERENCE')
        self.completed(r['items'][1],'Exact',P2,self.raw,'ARH_RAW'); self.completed(r['items'][2],'Loose',P3,self.loose,'LOOSE')

    def test_unresolvable_input_does_not_poison_other_items(self):
        self.put_loose(); bad=self.tmp/'Loop.zip'; a=self.source('First.zip'); b=self.source('Later.zip')
        resolve=Path.resolve
        def loop(path,*args,**kwargs):
            if path==bad: raise RuntimeError('Symlink loop from '+str(path))
            return resolve(path,*args,**kwargs)
        # Python 3.12 may raise RuntimeError for a looping path; simulate that
        # resolution behavior even when the runner cannot create symlinks.
        with mock.patch.object(Path,'resolve',loop): r=self.cli([a,bad,b])
        self.counts(r,2,1,0); self.not_published(r['items'][1],'INPUT_FAILED')
        self.completed(r['items'][0],'First',P1,self.loose,'LOOSE'); self.completed(r['items'][2],'Later',P1,self.loose,'LOOSE')
        self.assertFalse(bad.exists())

    def test_duplicate_roots_and_existing_destinations(self):
        self.put_loose()
        roots=['Same','Same','same','Caf\u00e9','Cafe\u0301','Existing','Report','Last']
        sources=[self.source(f'Input{i}.zip',root=root) for i,root in enumerate(roots)]
        prior_zip=self.out/'EXISTING-NS2.ZIP'; prior_zip.write_bytes(b'prior zip')
        prior_json=self.out/'REPORT-NS2.JSON'; prior_json.write_bytes(b'prior report')
        r=self.cli(sources); self.counts(r,3,5,0)
        for i in (1,2,4,5): self.not_published(r['items'][i],'OUTPUT_CONFLICT')
        self.not_published(r['items'][6],'REPORT_CONFLICT')
        self.assertEqual([(d['items'],d['mod_roots']) for d in r['duplicate_roots']],
                         [([1,2,3],roots[:3]),([4,5],roots[3:5])])
        for i in (0,3,7): self.completed(r['items'][i],roots[i],P1,self.loose,'LOOSE')
        self.assertEqual(prior_zip.read_bytes(),b'prior zip'); self.assertEqual(prior_json.read_bytes(),b'prior report')
        self.assertEqual({p.name for p in self.out.iterdir()}, {'EXISTING-NS2.ZIP','REPORT-NS2.JSON',
             'Same-NS2.zip','Same-NS2.json','Caf\u00e9-NS2.zip','Caf\u00e9-NS2.json','Last-NS2.zip','Last-NS2.json'})

    def test_failed_first_claim_is_not_silently_reassigned(self):
        self.put_loose(); a=self.source('A.zip',root='Repeat',extra=(('Repeat/romfs/data.bdat',b'x'),))
        b=self.source('B.zip',root='Repeat'); c=self.source('C.zip')
        r=self.cli([a,b,c]); self.counts(r,1,2,0)
        self.not_published(r['items'][0],'UNSUPPORTED_FORMAT'); self.not_published(r['items'][1],'OUTPUT_CONFLICT')
        self.assertEqual(r['duplicate_roots'][0]['items'],[1,2]); self.completed(r['items'][2],'C',P1,self.loose,'LOOSE')
        self.assertFalse((self.out/'Repeat-NS2.zip').exists())

    def test_protect_all_source_folders_and_target_data(self):
        self.put_loose(); a=self.source('First.zip'); b=self.source('Later',kind='folder')
        nested=b/'nested'; nested.mkdir(); stock_output=self.stock/'results'; stock_output.mkdir()
        dump=self.tmp/'dump'; exefs=dump/'exefs'; exefs.mkdir(parents=True); target=nso(exefs/'main')
        dump_output=dump/'results'; dump_output.mkdir(); before=snapshot(self.tmp)
        for directory,main in ((b,self.main),(nested,self.main),(self.stock,self.main),(stock_output,self.main),(dump_output,target),(exefs,target)):
            with self.subTest(directory=directory),mock.patch.object(x,'intake',wraps=x.intake) as intake:
                r=self.cli([a,b],out=directory,main=main); self.counts(r,0,0,2)
                self.assertEqual(r['error']['reason_code'],'OUTPUT_CONFLICT'); intake.assert_not_called()
                for row in r['items']: self.not_published(row,'OUTPUT_CONFLICT','NOT_RUN')
        self.assertEqual(snapshot(self.tmp),before)

    def test_protect_future_input_names_even_if_missing(self):
        self.put_loose(); a=self.source('Future.zip'); future=self.out/'Future-NS2.zip'
        b=self.source('Target.zip'); later=self.source('Target-NS2.zip',root='Later',parent=self.out)
        last=self.source('Last.zip'); original=later.read_bytes()
        r=self.cli([a,future,b,later,last]); self.counts(r,2,3,0)
        for i,code in ((0,'OUTPUT_CONFLICT'),(1,'INPUT_FAILED'),(2,'OUTPUT_CONFLICT')): self.not_published(r['items'][i],code)
        self.assertFalse(future.exists()); self.assertEqual(later.read_bytes(),original)
        self.completed(r['items'][3],'Later',P1,self.loose,'LOOSE'); self.completed(r['items'][4],'Last',P1,self.loose,'LOOSE')

    def test_common_initialization_errors_no_artifacts(self):
        self.put_loose(); sources=[self.source('A.zip'),self.source('B.zip')]
        bad=nso(self.tmp/'wrong',bytes(20)); missing=self.tmp/'no directory'; before=snapshot(self.tmp)
        for kwargs,code in (({'main':bad},'FAILED'),({'out':missing},'OUTPUT_CONFLICT'),
                            ({'stock':missing},'MISSING_REFERENCE')):
            with self.subTest(kwargs=kwargs),mock.patch.object(x,'intake',wraps=x.intake) as intake:
                r=self.cli(sources,**kwargs); self.counts(r,0,0,2); self.assertEqual(r['error']['reason_code'],code)
                intake.assert_not_called()
                for row in r['items']: self.not_published(row,code,'NOT_RUN')
        self.assertEqual(snapshot(self.tmp),before); self.assertFalse(missing.exists()); self.assertEqual(list(self.out.iterdir()),[])

    def test_output_component_limit_no_rename(self):
        self.put_loose(); name='a'*252; a=self.source('Long.zip',root=name); b=self.source('Good.zip')
        r=self.cli([a,b]); self.counts(r,1,1,0); self.not_published(r['items'][0],'PATH_COMPONENT_TOO_LONG')
        self.assertEqual(r['items'][0]['mod_root'],name); self.assertTrue(r['items'][0]['output'].endswith(name+'-NS2.zip'))
        self.completed(r['items'][1],'Good',P1,self.loose,'LOOSE')
        self.assertEqual({p.name for p in self.out.iterdir()},{'Good-NS2.zip','Good-NS2.json'})

    def test_report_failure_recovery_and_continue(self):
        self.put_loose(); a=self.source('First.zip',resource=DLC); b=self.source('Later.zip'); before=snapshot(self.tmp)
        link=os.link
        def fail(src,dst):
            if Path(dst).name=='First-NS2.json': raise OSError(errno.EOPNOTSUPP,'synthetic report failure')
            return link(src,dst)
        with mock.patch.object(x.os,'link',fail): r=self.cli([a,b])
        self.counts(r,1,1,0); row=r['items'][0]
        self.assertEqual((row['status'],row['rc'],row['reason_code']),('FAILED',2,'REPORT_PUBLICATION_FAILED'))
        self.assertEqual((row['publication_state'],row['report_state']),('PUBLISHED','NOT_PUBLISHED'))
        self.assertIn('recovery',row); self.assertFalse(Path(row['report_path']).exists())
        self.assertEqual(row['result']['report_state'],'NOT_PUBLISHED')
        zip_bytes=Path(row['output']).read_bytes()
        # Recover the exact ordinary per-item report and compare independent conversion.
        recovered=dict(row['result'],report_state='PUBLISHED'); x.write_report(row['report_path'],json.dumps(recovered,indent=2,ensure_ascii=False))
        self.single_parity(a,row); self.assertEqual(Path(row['output']).read_bytes(),zip_bytes)
        self.completed(r['items'][1],'Later',P1,self.loose,'LOOSE')
        for n,data in before.items(): self.assertEqual((self.tmp/n).read_bytes(),data)
        retry=self.cli([a]); self.not_published(retry['items'][0],'OUTPUT_CONFLICT'); self.assertEqual(Path(row['output']).read_bytes(),zip_bytes)

    def test_zip_link_failure_and_late_report_conflict(self):
        self.put_loose(); sources=[self.source(n+'.zip') for n in ('BadZip','LateReport','Last')]
        link=os.link
        def fail_or_create(src,dst):
            if Path(dst).name=='BadZip-NS2.zip': raise OSError(errno.EOPNOTSUPP,'synthetic ZIP failure')
            result=link(src,dst)
            if Path(dst).name=='LateReport-NS2.zip': (self.out/'LateReport-NS2.json').write_bytes(b'prior report')
            return result
        with mock.patch.object(x.os,'link',fail_or_create): r=self.cli(sources)
        self.counts(r,1,2,0); self.not_published(r['items'][0],'ZIP_PUBLICATION_FAILED')
        row=r['items'][1]; self.assertEqual((row['rc'],row['reason_code']), (2,'REPORT_CONFLICT'))
        self.assertEqual((row['publication_state'],row['report_state']),('PUBLISHED','NOT_PUBLISHED'))
        self.assertIn('recovery',row); self.assertEqual(row['result']['report_state'],'NOT_PUBLISHED')
        self.assertEqual(Path(row['report_path']).read_bytes(),b'prior report')
        with zipfile.ZipFile(row['output']) as z: self.assertIsNone(z.testzip())
        self.completed(r['items'][2],'Last',P1,self.loose,'LOOSE')
        self.assertEqual({p.name for p in self.out.iterdir()}, {'LateReport-NS2.zip','LateReport-NS2.json','Last-NS2.zip','Last-NS2.json'})

    def test_post_link_cleanup_failure_states(self):
        self.put_loose(); original=tempfile.TemporaryDirectory
        for after,code,report_state in ((1,'ZIP_PUBLICATION_FAILED','NOT_PUBLISHED'),(2,'REPORT_PUBLICATION_FAILED','PUBLISHED')):
            with self.subTest(after=after):
                a=self.source(f'First{after}.zip'); b=self.source(f'Later{after}.zip')
                calls=[]
                class Cleanup(original):
                    def __exit__(self,*args):
                        super().__exit__(*args); calls.append(1)
                        if len(calls)==after: raise OSError('synthetic cleanup failure')
                with mock.patch.object(x.tempfile,'TemporaryDirectory',Cleanup): r=self.cli([a,b])
                self.counts(r,1,1,0); row=r['items'][0]
                self.assertEqual((row['rc'],row['reason_code']),(2,code))
                self.assertEqual((row['publication_state'],row['report_state']),('PUBLISHED',report_state))
                self.assertEqual((row['result']['publication_state'],row['result']['report_state']),('PUBLISHED',report_state))
                self.assertIn('recovery',row); self.assertEqual(Path(row['report_path']).exists(),report_state=='PUBLISHED')
                with zipfile.ZipFile(row['output']) as z: self.assertIsNone(z.testzip())
                self.completed(r['items'][1],f'Later{after}',P1,self.loose,'LOOSE')

    def test_changed_nso_between_items_stops_before_intake(self):
        self.put_loose(); sources=[self.source(n+'.zip') for n in ('First','Second','Third')]
        original=x.write_report
        def change(path,text):
            original(path,text); nso(self.main,bytes(20))
        with mock.patch.object(x,'write_report',side_effect=change),mock.patch.object(x,'intake',wraps=x.intake) as intake:
            r=self.cli(sources); intake.assert_called_once_with(str(sources[0]))
        self.counts(r,1,0,2); self.assertEqual(r['error']['reason_code'],'REFERENCE_CHANGED')
        self.completed(r['items'][0],'First',P1,self.loose,'LOOSE')
        for row in r['items'][1:]: self.not_published(row,'REFERENCE_CHANGED','NOT_RUN')
        self.assertEqual({p.name for p in self.out.iterdir()},{'First-NS2.zip','First-NS2.json'})

    def test_reference_changed_during_conversion_stops_without_new_zip(self):
        data,_=archive(self.stock,[(P1,self.raw,0),(P2,self.wrapped,2)])
        sources=[self.source('First.zip',P1),self.source('Second.zip',P2),self.source('Third.zip',P1)]
        patch=x.patch_pair; calls=[]
        def change(*args):
            result=patch(*args); calls.append(1)
            if len(calls)==2: (self.stock/'bf2.arh').write_bytes(data+b'x')
            return result
        with mock.patch.object(x,'patch_pair',side_effect=change),mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build:
            r=self.cli(sources); build.assert_called_once_with(data)
        self.counts(r,1,1,1); self.assertEqual(len(calls),2); self.assertEqual(r['error']['reason_code'],'REFERENCE_CHANGED')
        self.completed(r['items'][0],'First',P1,self.raw,'ARH_RAW'); self.not_published(r['items'][1],'REFERENCE_CHANGED')
        self.not_published(r['items'][2],'REFERENCE_CHANGED','NOT_RUN')
        self.assertEqual({p.name for p in self.out.iterdir()},{'First-NS2.zip','First-NS2.json'})

    def test_malformed_archive_global_invalidation_stops(self):
        self.put_loose(); (self.stock/'bf2.arh').write_bytes(b'invalid'); (self.stock/'bf2.ard').write_bytes(b'x')
        sources=[self.source('First.zip'),self.source('Second.zip',P2),self.source('Third.zip')]
        with mock.patch.object(catalog,'build_arh_index',wraps=catalog.build_arh_index) as build: r=self.cli(sources); build.assert_called_once()
        self.counts(r,1,1,1); self.completed(r['items'][0],'First',P1,self.loose,'LOOSE')
        self.not_published(r['items'][1],'FAILED'); self.assertEqual(r['error']['reason_code'],'REFERENCE_CHANGED')
        self.not_published(r['items'][2],'REFERENCE_CHANGED','NOT_RUN')
        self.assertEqual({p.name for p in self.out.iterdir()},{'First-NS2.zip','First-NS2.json'})

    def test_gui_callable_releases_packages_and_success_reports(self):
        self.put_loose(); sources=[self.source(n+'.zip') for n in ('A','B','C')]; refs=[]
        intake=x.intake; convert=x.convert
        class Report(dict): pass
        def track_intake(path):
            gc.collect(); self.assertTrue(all(ref() is None for ref in refs))
            package=intake(path); refs.append(weakref.ref(package)); return package
        def track_convert(*args,**kwargs):
            report=Report(convert(*args,**kwargs)); refs.append(weakref.ref(report)); return report
        stdout=io.StringIO()
        with redirect_stdout(stdout),mock.patch.object(x,'intake',new=track_intake),mock.patch.object(x,'convert',new=track_convert):
            r=x.batch_convert(sources,self.stock,self.main,self.out)
        self.assertEqual(stdout.getvalue(),''); self.counts(r,3,0,0); self.assertEqual(len(refs),6)
        gc.collect(); self.assertTrue(all(ref() is None for ref in refs))
        self.assertTrue(all('result' not in row for row in r['items']))

    def test_actual_process_ascii_stdout_summary(self):
        self.put_loose(); a=self.source('Unicode.zip',root='\u6a21\u7d44 Name',resource=DLC); missing=self.tmp/'Absent.zip'
        cmd=[sys.executable,str(Path(x.__file__).resolve()),*self.args([a,missing])]
        result=subprocess.run(cmd,capture_output=True,env={**os.environ,'PYTHONIOENCODING':'ascii:strict'},timeout=60)
        self.assertEqual(result.returncode,2); self.assertEqual(result.stderr,b'')
        r=json.loads(result.stdout.decode('ascii')); self.counts(r,1,1,0)
        self.completed(r['items'][0],'\u6a21\u7d44 Name',P1,self.loose,'LOOSE')
        self.not_published(r['items'][1],'INPUT_FAILED')


if __name__=='__main__': unittest.main()
