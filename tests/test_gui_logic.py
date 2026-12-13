# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless GUI and real synthetic Batch API integration; no Tk window required."""
import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

import gui
import xc2mod as x
from xc2mod_core import Failure
from test_catalog import archive, model_pair, nso, snapshot
from test_attachments import write_7z


LOGICAL = 'model/a/test.wismt'
ATTACHMENT = 'docs/說明 檔.MD'
ATTACH_BYTES = b'\xef\xbb\xbfsynthetic\r\n\x00\xff'


def result_without_destination_paths(summary):
    # Different output directories, same input paths and all other summary fields.
    result = json.loads(json.dumps(summary))
    for row in result['items']:
        for key in ('output', 'report_path'):
            if row[key] is not None:
                row[key] = Path(row[key]).name
    return result


class TestGuiLogic(unittest.TestCase):
    def test_queue_order_and_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a, b, c = (root/n for n in ('模組 A.zip', 'B.7z', '資料 夾'))
            q = gui.SourceQueue()
            q.add([a, b])
            q.add([c, a])  # explicit duplicate is not silently removed or renamed
            self.assertEqual(q.paths, tuple(map(str, (a,b,c,a))))
            self.assertEqual(q.move(0,-1),0)
            self.assertEqual(q.move(3,1),3)
            self.assertEqual(q.move(2,-1),1)
            q.remove(3)
            self.assertEqual(q.paths, tuple(map(str, (a,c,b))))
            request = gui.BatchRequest.capture(q.paths, str(root/'stock'), str(root/'main'), str(root))
            q.clear()
            self.assertEqual(q.paths, ())
            self.assertEqual(request.inputs, tuple(map(str,(a,c,b))))
            self.assertEqual((request.stock,request.main,request.output_dir),
                             tuple(map(str,(root/'stock',root/'main',root))))
            for inputs,stock,main,out in (
                ([], 's','m',str(root)), ([a],'','m',str(root)),
                ([a],'s','',''), ([a],'s','m',str(root/'absent'))):
                with self.assertRaises(ValueError):
                    gui.BatchRequest.capture(inputs,stock,main,out)

    def test_settings_paths_and_only_two_keys(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(gui.settings_path({},root,'nt'),
                             root/'AppData'/'Local'/'XC2-Mod-Converter'/'settings.json')
            self.assertEqual(gui.settings_path({},root,'posix'),
                             root/'.config'/'XC2-Mod-Converter'/'settings.json')
            for platform,key in (('nt','LOCALAPPDATA'),('posix','XDG_CONFIG_HOME')):
                p = gui.settings_path({key:str(root/'設定 目錄')},root,platform)
                self.assertEqual(p,root/'設定 目錄'/'XC2-Mod-Converter'/'settings.json')
                stock, main = str(root/'目標 RomFS'), str(root/'主 程式')
                gui.save_settings(p,stock,main,[str(root/'Mod folder')])
                self.assertEqual(gui.load_settings(p),{'stock':stock,'main':main})
                self.assertEqual(set(json.loads(p.read_bytes())),{'stock','main'})
                self.assertEqual(list(p.parent.iterdir()),[p])
                gui.save_settings(p,'other','next')
                self.assertEqual(gui.load_settings(p),{'stock':'other','main':'next'})
            self.assertEqual(gui.load_settings(root/'absent.json'),{'stock':'','main':''})

    def test_settings_corruption_and_unwritable_destination(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root/'settings.json'
            for data in (b'not json', b'{"stock":1,"main":"m"}',
                         b'{"stock":"s","main":"m","sources":[]}', b'\xff', b' '*65537):
                p.write_bytes(data)
                with self.assertRaises(ValueError):
                    gui.load_settings(p)
                with self.assertRaises(ValueError):
                    gui.save_settings(p,'s','m')
                self.assertEqual(p.read_bytes(),data)
            p.unlink()  # synthetic corrupt fixture only; GUI never deletes it
            parent = root/'not-directory'
            parent.write_bytes(b'unchanged')
            with self.assertRaises((OSError,ValueError)):
                gui.save_settings(parent/'settings.json','s','m')
            self.assertEqual(parent.read_bytes(),b'unchanged')
            # A failed atomic replace must preserve the old config and clean its temp.
            gui.save_settings(p,'old stock','old main')
            before = p.read_bytes()
            with mock.patch.object(gui.os,'replace',side_effect=PermissionError('synthetic')):
                with self.assertRaises(PermissionError):
                    gui.save_settings(p,'new stock','new main')
            self.assertEqual(p.read_bytes(),before)
            self.assertEqual(set(root.iterdir()),{p,parent})

    def test_settings_never_replaces_existing_summary_or_late_file(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'settings.json'
            previous=b'{"total":1,"items":[],"rc":0}'
            p.write_bytes(previous)
            with self.assertRaises(ValueError):
                gui.save_settings(p,'stock','main')
            self.assertEqual(p.read_bytes(),previous)
            p.unlink()
            real=os.link
            def late(src,dst,*args,**kw):
                p.write_bytes(previous)
                return real(src,dst,*args,**kw)
            with mock.patch.object(gui.os,'link',side_effect=late):
                with self.assertRaises(FileExistsError):
                    gui.save_settings(p,'stock','main')
            self.assertEqual(p.read_bytes(),previous)
            self.assertEqual(list(root.iterdir()),[p])

    def test_settings_refuses_source_stock_dump_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, stock, exefs, out = (root/'source',root/'dump'/'romfs',
                                         root/'dump'/'exefs',root/'out')
            for path in (source,stock,exefs,out):
                path.mkdir(parents=True)
            main = nso(exefs/'main')
            before = snapshot(root)
            for protected in (source,stock,exefs,root/'dump',out):
                with self.subTest(protected=protected):
                    path = protected/'new-settings'/'settings.json'
                    with self.assertRaises(ValueError):
                        gui.save_settings(path,str(stock),str(main),[str(source),str(out)])
                    self.assertFalse(path.parent.exists())
            self.assertEqual(snapshot(root),before)

    def test_worker_mutual_exclusion_cancel_close_and_event_thread(self):
        worker = gui.Worker()
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        owner = threading.get_ident()
        observed = []

        def action(request, *, emit, cancel):
            observed.append(threading.get_ident())
            emit(('entered',request))
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test timed out')
            return (request,cancel.is_set())

        self.assertTrue(worker.start('batch',action,'snapshot'))
        self.assertTrue(entered.wait(5))
        self.assertTrue(worker.busy)
        self.assertFalse(worker.start('single',action,'not admitted'))
        self.assertFalse(worker.start('export',action,'not admitted'))
        self.assertEqual(worker.poll(),[('entered','snapshot')])
        self.assertNotEqual(observed,[owner])
        self.assertFalse(worker.request_close(False))
        self.assertFalse(worker.cancel.is_set())
        self.assertFalse(worker.closing)
        self.assertFalse(worker.request_close(True))
        self.assertTrue(worker.closing)
        self.assertTrue(worker.cancel.is_set())
        self.assertEqual(worker.poll(),[])
        self.assertTrue(worker.busy)
        release.set()
        worker.thread.join(10)
        self.assertFalse(worker.thread.is_alive())
        self.assertTrue(worker.busy)  # terminal has not been consumed by caller yet
        self.assertEqual(worker.poll(),[('done','batch',('snapshot',True))])
        self.assertFalse(worker.busy)
        self.assertFalse(worker.start('single',action,'closing'))
        self.assertTrue(worker.request_close(True))

    def test_worker_single_wait_and_declined_close_after_completion(self):
        worker = gui.Worker()
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def action(*, emit, cancel):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test timed out')
            return cancel.is_set()

        self.assertTrue(worker.start('single',action))
        self.assertTrue(entered.wait(5))
        worker.request_cancel()
        self.assertFalse(worker.cancel.is_set())
        self.assertFalse(worker.request_close(False))
        release.set()
        worker.thread.join(10)
        self.assertEqual(worker.poll(),[('done','single',False)])
        # The worker can finish during the modal close-confirmation dialog.
        self.assertFalse(worker.request_close(False))
        self.assertFalse(worker.closing)
        self.assertTrue(worker.start('single',action))
        worker.thread.join(10)
        self.assertEqual(worker.poll(),[('done','single',False)])


class TestGuiBatchIntegration(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix='xc2 gui ')
        self.addCleanup(td.cleanup)
        # Windows CI TEMP may be an 8.3 alias (RUNNER~1). The batch
        # destination is intentionally canonical, so fixtures and simulated
        # redirects must use the same physical directory representation.
        self.root = Path(td.name).resolve(strict=True)
        self.stock = self.root/'目標 Dump'/'romfs'
        self.stock.mkdir(parents=True)
        exefs = self.stock.parent/'exefs'
        exefs.mkdir()
        self.main = nso(exefs/'main')
        self.model,self.stream = model_pair(15)
        _,self.donor = model_pair(63,80)
        p = self.stock/LOGICAL
        p.parent.mkdir(parents=True)
        p.write_bytes(self.donor)
        self.out, self.cli_out = self.root/'GUI output', self.root/'CLI output'
        self.out.mkdir()
        self.cli_out.mkdir()

    def source(self,name,*,kind='zip',wrapper=''):
        p = self.root/name
        prefix = wrapper+'/' if wrapper else ''
        rows = [(prefix+'romfs/'+LOGICAL[:-6]+'.wimdo',self.model),
                (prefix+'romfs/'+LOGICAL,self.stream),
                (prefix+ATTACHMENT,ATTACH_BYTES)]
        if kind=='folder':
            for n,b in rows:
                path=p/n
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(b)
        elif kind=='7z':
            write_7z(p,rows)
        else:
            with zipfile.ZipFile(p,'w') as z:
                for n,b in rows: z.writestr(n,b)
        return p

    def request(self,inputs,out=None):
        return gui.BatchRequest.capture(inputs,str(self.stock),str(self.main),str(out or self.out))

    def run_gui(self,inputs,*,event=None,cancel=None):
        events=[]
        cancel = threading.Event() if cancel is None else cancel

        def emit(value):
            events.append(value)
            if event is not None:
                event(value,cancel)

        result = gui.run_batch_request(self.request(inputs),emit=emit,cancel=cancel)
        self.assertEqual([r['input'] for r in result.summary['items']],list(map(str,inputs)))
        self.assertEqual(result.summary['total'],sum(result.summary[k] for k in ('completed','failed','not_run')))
        return result,events

    def cli(self,inputs):
        out,err = io.StringIO(),io.StringIO()
        args = ['batch',*map(str,inputs),'--stock-romfs',str(self.stock),
                '--main',str(self.main),'--output-dir',str(self.cli_out)]
        with redirect_stdout(out),redirect_stderr(err):
            rc = x.main(args)
        self.assertEqual(err.getvalue(),'')
        summary=json.loads(out.getvalue())
        self.assertEqual(rc,summary['rc'])
        return summary

    def counts(self,result,completed,failed,not_run):
        s=result.summary
        self.assertEqual((s['completed'],s['failed'],s['not_run']),(completed,failed,not_run))
        self.assertEqual(s['rc'],2 if failed or not_run or s['error'] else 0)

    def compare_gui_cli(self,inputs):
        before = snapshot(self.root)
        cli = self.cli(inputs)
        worker = gui.Worker()
        self.assertTrue(worker.start('batch',gui.run_batch_request,self.request(inputs)))
        worker.thread.join(20)
        self.assertFalse(worker.thread.is_alive())
        events = worker.poll()
        self.assertFalse(worker.busy)
        self.assertEqual(events[-1][:2],('done','batch'))
        result = events[-1][2]
        self.assertEqual(result_without_destination_paths(result.summary),
                         result_without_destination_paths(cli))
        self.assertEqual(snapshot(self.out),snapshot(self.cli_out))
        self.assertEqual([(e[1],e[2]) for e in events[:-1]],
                         [(phase,i) for i in range(len(inputs)) for phase in ('STARTED','FINISHED')])
        self.assertEqual([e[3]['status'] for e in events[:-1] if e[1]=='FINISHED'],
                         [r['status'] for r in cli['items']])
        for path,data in before.items():
            self.assertEqual((self.root/path).read_bytes(),data)
        return result

    def test_gui_cli_real_zip_folder_mixed_failure_and_duplicate_roots(self):
        # Also exercise shared archive context rather than only loose donors.
        (self.stock/LOGICAL).unlink()
        archive(self.stock,[(LOGICAL,self.donor,2)])
        a = self.source('先 轉.zip',wrapper='相同 根')
        bad = self.root/'invalid.zip'
        bad.write_bytes(b'not a zip')
        b = self.source('後 轉 folder',kind='folder')
        duplicate = self.source('another.zip',wrapper='相同 根')
        result = self.compare_gui_cli([a,bad,b,duplicate])
        self.counts(result,2,2,0)
        self.assertEqual(result.summary['items'][1]['reason_code'],'INPUT_FAILED')
        self.assertEqual(result.summary['items'][3]['reason_code'],'OUTPUT_CONFLICT')
        self.assertEqual(result.summary['duplicate_roots'][0]['items'],[1,4])
        with zipfile.ZipFile(self.out/'相同 根-NS2.zip') as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read('相同 根/'+ATTACHMENT),ATTACH_BYTES)

    def test_gui_cli_real_7z(self):
        a = self.source('七.zip')
        b = self.source('Archive.7z',kind='7z',wrapper='Seven')
        result = self.compare_gui_cli([a,b])
        self.counts(result,2,0,0)

    def test_single_api_unchanged(self):
        source = self.source('單件 A.zip')
        analyze=gui.SingleRequest('analyze',str(source),'','','')
        self.assertEqual(gui.run_single_request(analyze,emit=lambda _:None,cancel=threading.Event()),
                         x.inspect_mod(x.intake(source)))
        a,b = self.out/'a.zip',self.cli_out/'b.zip'
        request=gui.SingleRequest('convert',str(source),str(self.stock),str(self.main),str(a))
        report=gui.run_single_request(request,emit=lambda _:None,cancel=threading.Event())
        expected=x.convert(x.intake(source),self.stock,self.main,b,source.stem)
        self.assertEqual(report,expected)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        result=gui.run_single_request(request,emit=lambda _:None,cancel=threading.Event())
        self.assertEqual(result['status'],'FAILED')
        self.assertIn('OUTPUT_CONFLICT',result['reason'])
        self.assertEqual(a.read_bytes(),b.read_bytes())

    def test_cancel_before_first_no_intake_no_artifacts(self):
        inputs=[self.source('A.zip'),self.source('B.zip')]
        before=snapshot(self.root)
        cancel=threading.Event()
        cancel.set()
        with mock.patch.object(x,'intake',wraps=x.intake) as intake:
            result,events=self.run_gui(inputs,cancel=cancel)
            intake.assert_not_called()
        self.assertEqual(events,[])
        self.counts(result,0,0,2)
        self.assertEqual(result.summary['error']['reason_code'],'CANCELLED')
        for row in result.summary['items']:
            self.assertEqual((row['status'],row['reason_code'],row['rc'],
                              row['publication_state'],row['report_state']),
                             ('NOT_RUN','CANCELLED',None,'NOT_PUBLISHED','NOT_PUBLISHED'))
        self.assertEqual(snapshot(self.root),before)

    def test_cancel_between_items_preserves_complete_zip_and_report(self):
        inputs=[self.source('A.zip'),self.source('B.zip'),self.source('C.zip')]
        before=snapshot(self.root)
        published=[]

        def cancel_after_first(event,cancel):
            if event[1]=='FINISHED':
                self.assertEqual(event[2],0)
                published.append(snapshot(self.out))
                self.assertEqual(set(published[0]),{'A-NS2.zip','A-NS2.json'})
                cancel.set()

        with mock.patch.object(x,'intake',wraps=x.intake) as intake:
            result,events=self.run_gui(inputs,event=cancel_after_first)
            intake.assert_called_once_with(str(inputs[0]))
        self.counts(result,1,0,2)
        self.assertEqual([(e[1],e[2]) for e in events],[('STARTED',0),('FINISHED',0)])
        self.assertEqual([r['reason_code'] for r in result.summary['items']],[None,'CANCELLED','CANCELLED'])
        self.assertEqual(snapshot(self.out),published[0])
        for path,data in before.items(): self.assertEqual((self.root/path).read_bytes(),data)

    def test_close_while_report_in_progress_finishes_item(self):
        inputs=[self.source('A.zip'),self.source('B.zip')]
        worker=gui.Worker()
        entered,release=threading.Event(),threading.Event()
        self.addCleanup(release.set)
        real=x.write_report

        def paused(path,text):
            entered.set()
            if not release.wait(15):
                raise RuntimeError('test timed out')
            return real(path,text)

        with mock.patch.object(x,'write_report',side_effect=paused):
            self.assertTrue(worker.start('batch',gui.run_batch_request,self.request(inputs)))
            try:
                self.assertTrue(entered.wait(10))
                self.assertTrue((self.out/'A-NS2.zip').is_file())
                self.assertFalse((self.out/'A-NS2.json').exists())
                self.assertFalse(worker.request_close(True))
                self.assertTrue(worker.busy and worker.closing and worker.cancel.is_set())
                self.assertFalse(worker.start('single',gui.run_single_request,None))
                self.assertEqual([(e[1],e[2]) for e in worker.poll()],[('STARTED',0)])
            finally:
                release.set()
                worker.thread.join(20)
            events=worker.poll()
        self.assertEqual([(e[1],e[2]) for e in events[:-1]],[('FINISHED',0)])
        self.assertEqual(events[-1][:2],('done','batch'))
        result=events[-1][2]
        self.counts(result,1,0,1)
        self.assertEqual(result.summary['error']['reason_code'],'CANCELLED')
        self.assertFalse(worker.busy)
        self.assertEqual(set(snapshot(self.out)),{'A-NS2.zip','A-NS2.json'})

    def test_cancel_on_last_finished_not_false_cancel(self):
        inputs=[self.source('A.zip'),self.source('B.zip')]

        def cancel_last(event,cancel):
            if event[1]=='FINISHED' and event[2]==1:
                cancel.set()

        result,events=self.run_gui(inputs,event=cancel_last)
        self.counts(result,2,0,0)
        self.assertIsNone(result.summary['error'])
        self.assertEqual(len(events),4)

    def test_real_reference_failure_precedes_cancel(self):
        inputs=[self.source('A.zip'),self.source('B.zip')]

        def invalidate(event,cancel):
            if event[1]=='FINISHED':
                nso(self.main,bytes(20))  # controlled mutation of synthetic reference
                cancel.set()

        result,events=self.run_gui(inputs,event=invalidate)
        self.counts(result,1,0,1)
        self.assertEqual(result.summary['error']['reason_code'],'REFERENCE_CHANGED')
        self.assertEqual(result.summary['items'][1]['reason_code'],'REFERENCE_CHANGED')
        self.assertEqual(len(events),2)
        self.assertEqual(set(snapshot(self.out)),{'A-NS2.zip','A-NS2.json'})

    def test_invalid_reference_before_first_not_hidden_by_cancel(self):
        inputs=[self.source('A.zip')]
        nso(self.main,bytes(20))
        cancel=threading.Event()
        cancel.set()
        result,events=self.run_gui(inputs,cancel=cancel)
        self.counts(result,0,0,1)
        self.assertEqual(result.summary['error']['reason_code'],'FAILED')
        self.assertIn('Build ID',result.summary['error']['reason'])
        self.assertEqual(events,[])
        self.assertEqual(snapshot(self.out),{})

    def test_published_failure_recovery_survives_cancel(self):
        inputs=[self.source('A.zip'),self.source('B.zip')]

        def stop(event,cancel):
            if event[1]=='FINISHED': cancel.set()

        with mock.patch.object(x,'write_report',side_effect=Failure('synthetic report failure','REPORT_PUBLICATION_FAILED')):
            result,events=self.run_gui(inputs,event=stop)
        self.counts(result,0,1,1)
        row=result.summary['items'][0]
        self.assertEqual((row['status'],row['reason_code'],row['publication_state'],row['report_state']),
                         ('FAILED','REPORT_PUBLICATION_FAILED','PUBLISHED','NOT_PUBLISHED'))
        self.assertIn('recovery',row)
        self.assertIn('result',row)
        self.assertNotIn('result',events[-1][3])  # progress need not retain full metadata
        self.assertEqual(result.summary['items'][1]['reason_code'],'CANCELLED')
        self.assertEqual(set(snapshot(self.out)),{'A-NS2.zip'})
        with zipfile.ZipFile(self.out/'A-NS2.zip') as z:
            self.assertIsNone(z.testzip())
        gui.export_summary(result,'Recovery.json')
        self.assertEqual(json.loads((self.out/'Recovery.json').read_bytes()),result.summary)

    def test_summary_export_exact_bytes_and_no_replace(self):
        inputs=[self.source('A.zip')]
        result,_=self.run_gui(inputs)
        self.assertEqual(result.destination.directory,self.out.resolve())
        before=snapshot(self.root)
        path=Path(gui.export_summary(result,'批次 摘要.json'))
        self.assertEqual(path,self.out.resolve()/'批次 摘要.json')
        self.assertTrue(path.samefile(self.out/'批次 摘要.json'))
        expected=(json.dumps(result.summary,indent=2,ensure_ascii=False)+'\n').replace('\n',os.linesep).encode('utf8')
        self.assertEqual(path.read_bytes(),expected)
        self.assertEqual(json.loads(path.read_bytes()),result.summary)
        for name in ('批次 摘要.json','A-NS2.json','a-ns2.JSON','../outside.json',
                     str(self.root/'outside.json'),'nested\\new.json','not-json.txt'):
            with self.subTest(name=name), self.assertRaises(Failure):
                gui.export_summary(result,name)
        self.assertEqual(snapshot(self.root),dict(before,**{path.relative_to(self.root).as_posix():expected}))

    def test_summary_export_protects_future_input_filename(self):
        inputs=[self.source('A.zip'),self.out/'Future.json']
        result,_=self.run_gui(inputs)
        self.counts(result,1,1,0)
        before=snapshot(self.root)
        with self.assertRaises(Failure):
            gui.export_summary(result,'future.JSON')
        self.assertEqual(snapshot(self.root),before)
        self.assertFalse(inputs[-1].exists())

    def test_summary_export_rejects_changed_output_identity(self):
        result,_=self.run_gui([self.source('A.zip')])
        backup=self.root/'old output'
        self.out.rename(backup)
        self.out.mkdir()
        before=snapshot(self.root)
        with self.assertRaisesRegex(Failure,'identity changed'):
            gui.export_summary(result,'summary.json')
        self.assertEqual(snapshot(self.root),before)

    def test_summary_export_rechecks_stock_and_dump_relationships(self):
        inputs=[self.source('A.zip')]
        request=self.request(inputs)
        result,_=self.run_gui(inputs)
        before=snapshot(self.root)
        real=Path.resolve
        # Model a resolved stock/dump alias to the real output directory.
        # Check that the patch hits the original request anchor, not merely
        # some alternate spelling that Windows may resolve differently.
        target=self.out.resolve(strict=True)
        for alias in (Path(request.stock).absolute(),Path(request.main).absolute().parent.parent):
            hits=[]
            def redirected(path,*args,**kw):
                if path==alias:
                    hits.append(path)
                    return target
                return real(path,*args,**kw)
            with self.subTest(alias=alias), mock.patch.object(Path,'resolve',redirected):
                with self.assertRaisesRegex(Failure,'outside all source Mod folders and stock data'):
                    gui.export_summary(result,'summary.json')
                self.assertTrue(hits,'redirect must reach the destination protection check')
            self.assertEqual(snapshot(self.root),before)

    def test_summary_export_rechecks_immediately_before_link(self):
        result,_=self.run_gui([self.source('A.zip')])
        before=snapshot(self.root)
        real=Path.write_text
        conflict=self.out/'SUMMARY.JSON'

        def late_conflict(path,*args,**kw):
            count=real(path,*args,**kw)
            if path.name=='artifact':
                conflict.write_bytes(b'created concurrently')
            return count

        with mock.patch.object(Path,'write_text',late_conflict), mock.patch.object(x.os,'link',wraps=os.link) as link:
            with self.assertRaises(Failure):
                gui.export_summary(result,'summary.json')
            link.assert_not_called()
        self.assertEqual(snapshot(self.root),dict(before,**{conflict.relative_to(self.root).as_posix():b'created concurrently'}))

    def test_no_export_capability_for_unsafe_destination(self):
        source=self.source('Folder',kind='folder')
        out=source/'inside'
        out.mkdir()
        before=snapshot(self.root)
        result=gui.run_batch_request(self.request([source],out),emit=lambda _:None,cancel=threading.Event())
        self.counts(result,0,0,1)
        self.assertEqual(result.summary['error']['reason_code'],'OUTPUT_CONFLICT')
        self.assertIsNone(result.destination)
        with self.assertRaises(ValueError):
            gui.export_summary(result,'summary.json')
        self.assertEqual(snapshot(self.root),before)


if __name__=='__main__':
    unittest.main()
