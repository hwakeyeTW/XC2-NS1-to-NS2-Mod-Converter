#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline Tk frontend. The queue, worker and settings logic need no display."""
import json
import os
import queue
import stat
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

import xc2mod


class SourceQueue:
    """Explicit order; no search, deduplication, or implicit renaming."""
    def __init__(self):
        self._paths = []

    @property
    def paths(self):
        return tuple(self._paths)

    def add(self, paths):
        self._paths.extend(str(p) for p in paths if p)

    def move(self, index, step):
        target = index + step
        if 0 <= index < len(self._paths) and 0 <= target < len(self._paths):
            self._paths[index], self._paths[target] = self._paths[target], self._paths[index]
            return target
        return index

    def remove(self, index):
        if 0 <= index < len(self._paths):
            del self._paths[index]

    def clear(self):
        self._paths.clear()


@dataclass(frozen=True)
class BatchRequest:
    inputs: tuple
    stock: str
    main: str
    output_dir: str

    @classmethod
    def capture(cls, inputs, stock, main, output_dir):
        paths = tuple(str(Path(p).absolute()) for p in inputs)
        if not paths or not all((stock, main, output_dir)):
            raise ValueError('請加入來源並指定 NS2 RomFS、main 及既存輸出目錄。')
        if not Path(output_dir).is_dir():
            raise ValueError('請選擇既存輸出目錄。')
        return cls(paths, *(str(Path(p).absolute()) for p in (stock, main, output_dir)))


@dataclass(frozen=True)
class SingleRequest:
    mode: str
    source: str
    stock: str
    main: str
    output: str


@dataclass(frozen=True)
class ExportSelection:
    """Current GUI selections, captured on the caller thread after the dialog."""
    inputs: tuple
    single_source: str | None
    stock: str | None
    main: str | None

    @classmethod
    def capture(cls, inputs, single_source, stock, main):
        def absolute(value):
            if not value:
                return None
            path = Path(value).absolute()
            if not path.is_absolute():
                raise ValueError('無法取得選定資料的絕對路徑。')
            return str(path)

        # Queue entries are explicit paths, not editable text fields.
        paths = tuple(absolute(p) for p in inputs if p)
        return cls(paths, *(absolute(p.strip()) for p in (single_source, stock, main)))


@dataclass(frozen=True)
class BatchResult:
    summary: dict
    destination: object


def run_batch_request(request, *, emit, cancel):
    destinations = []
    summary = xc2mod.batch_convert(
        request.inputs, request.stock, request.main, request.output_dir,
        on_progress=lambda event, index, row: emit(('progress', event, index, row)),
        should_cancel=cancel.is_set, on_destination=destinations.append)
    return BatchResult(summary, destinations[0] if destinations else None)


def run_single_request(request, *, emit, cancel):
    # Retain the original single-item calls, output name and JSON result.
    try:
        files = xc2mod.intake(request.source)
        if request.mode == 'analyze':
            return xc2mod.inspect_mod(files)
        return xc2mod.convert(files, request.stock, request.main,
                              request.output, Path(request.source).stem)
    except Exception as error:
        return {'status': 'FAILED', 'reason': str(error)}


def export_summary(result, filename, selection=None, *, emit=None, cancel=None):
    if result.destination is None:
        raise ValueError('原批次未取得合法輸出目錄，無法匯出摘要。')
    current = {}
    if selection is not None:
        current = dict(current_inputs=selection.inputs + (
                           (selection.single_source,) if selection.single_source else ()),
                       current_stock=selection.stock, current_main=selection.main)
    return str(result.destination.write(
        filename, result.summary, safe_name=xc2mod.safe_name,
        write_report=xc2mod.write_report, **current))


def start_summary_export(worker, get_result, ask_name, read_selection, start_worker, notify):
    """Shared headless admission path; dialog and selection reads stay in Tk's caller."""
    result = get_result()
    if worker.busy or worker.closing or result is None or result.destination is None:
        return False
    name = ask_name(result.destination.directory)
    # The modal dialog can dispatch other callbacks. Never export a different
    # batch than the one whose original directory was shown in the dialog.
    if (name is None or worker.busy or worker.closing or get_result() is not result):
        return False
    try:
        selection = ExportSelection.capture(*read_selection())
    except (OSError, ValueError, RuntimeError) as error:
        notify('無法匯出摘要：無法確認選定資料的路徑。' + str(error))
        return False
    return start_worker('export', export_summary, result, name, selection)


def export_error_message(value):
    if value['published']:
        prefix = '摘要已發布，請保留且勿覆蓋：'
    elif value['reason_code'] == 'REPORT_CONFLICT':
        prefix = '摘要檔名衝突，請改用新的檔名：'
    elif value['reason_code'] == 'OUTPUT_CONFLICT':
        prefix = '摘要匯出遭路徑保護拒絕，請確認選定資料與原輸出目錄：'
    else:
        prefix = '摘要匯出失敗（' + value['reason_code'] + '）：'
    return prefix + value['reason']


class Worker:
    """One non-daemon worker. Only the caller's poll() consumes UI events."""
    def __init__(self):
        self.thread = None
        self.mode = None
        self.closing = False
        self.cancel = threading.Event()
        self.events = queue.Queue()
        self._terminal = None

    @property
    def busy(self):
        return self.thread is not None

    def start(self, mode, work, *args):
        if self.busy or self.closing:
            return False
        self.mode = mode
        self.cancel = threading.Event()
        self.events = queue.Queue()
        self._terminal = None
        # Capture queue/event objects, never widgets or Tk variables.
        events, cancel = self.events, self.cancel

        def target():
            try:
                value = work(*args, emit=events.put, cancel=cancel)
                events.put(('done', mode, value))
            except Exception as error:
                events.put(('error', mode, {
                    'status': 'FAILED', 'reason': str(error),
                    'reason_code': getattr(error, 'code', 'FAILED'),
                    'published': bool(getattr(error, 'published', False))}))

        self.thread = threading.Thread(target=target, daemon=False)
        try:
            self.thread.start()
        except Exception:
            self.thread = None
            self.mode = None
            raise
        return True

    def request_cancel(self):
        if self.busy and self.mode == 'batch':
            self.cancel.set()

    def request_close(self, confirmed):
        if not self.busy:
            return bool(confirmed)
        if confirmed:
            self.closing = True
            self.request_cancel()
        return False

    def poll(self):
        messages = []
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0] in ('done', 'error'):
                self._terminal = event
            else:
                messages.append(event)
        # A terminal event is not permission to start another worker until
        # the old thread actually returned. Never join a live thread in Tk.
        if self._terminal is not None and self.thread is not None and not self.thread.is_alive():
            self.thread.join()
            self.thread = None
            self.mode = None
            messages.append(self._terminal)
            self._terminal = None
        return messages


def settings_path(environ=None, home=None, platform=None):
    env = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    platform = os.name if platform is None else platform
    key = 'LOCALAPPDATA' if platform == 'nt' else 'XDG_CONFIG_HOME'
    fallback = home/'AppData'/'Local' if platform == 'nt' else home/'.config'
    root = Path(env[key]) if env.get(key) else fallback
    if not root.is_absolute():
        root = fallback
    return root/'XC2-Mod-Converter'/'settings.json'


def load_settings(path):
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return {'stock': '', 'main': ''}
    if path.is_symlink() or not path.is_file():
        raise ValueError('設定不是一般檔案。')
    with path.open('rb') as f:
        data = f.read(65537)
    if len(data) > 65536:
        raise ValueError('設定檔過大。')
    value = json.loads(data.decode('utf-8'))
    if (not isinstance(value, dict) or set(value) != {'stock', 'main'} or
            any(not isinstance(v, str) or '\0' in v for v in value.values())):
        raise ValueError('設定格式錯誤。')
    return value


def save_settings(path, stock, main, protected=()):
    """Write only the local settings file, never inside selected data/output."""
    path = Path(path).absolute()
    data = json.dumps({'stock': stock, 'main': main}, ensure_ascii=False, indent=2) + '\n'
    if len(data.encode('utf-8')) > 65536 or '\0' in stock or '\0' in main:
        raise ValueError('設定路徑無效或過長。')

    def check():
        if path.is_symlink():
            raise ValueError('設定檔不可為連結。')
        stamp = None
        if path.exists():
            s = path.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError('設定檔不是獨立的一般檔案。')
            # A prior export or an unrelated/corrupt file is not ours to replace.
            load_settings(path)
            stamp = (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        locations = []
        for value in (stock, main, *protected):
            if value:
                p = Path(value).absolute()
                locations.extend((p, p.resolve()))
        if main:
            p = Path(main).absolute()
            for candidate in (p, p.resolve()):
                if candidate.parent.name.lower() == 'exefs':
                    locations.append(candidate.parent.parent.resolve())
        for candidate in (path, path.resolve()):
            key = xc2mod.path_key(candidate.as_posix())
            for location in locations:
                root = xc2mod.path_key(location.as_posix())
                if key == root or key.startswith(root.rstrip('/') + '/'):
                    raise ValueError('本機設定與來源、目標參照或輸出路徑衝突。')
        return stamp

    original = check()

    def unchanged():
        if check() != original:
            raise ValueError('本機設定檔已變更，請重新操作。')

    path.parent.mkdir(parents=True, exist_ok=True)
    unchanged()
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.settings-', suffix='.tmp')
    tmp = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write(data)
        unchanged()
        if original is None:
            # Do not overwrite a file created after the initial check.
            os.link(tmp, path)
        else:
            os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


STATUS = {'NOT_RUN': '未執行', 'STARTED': '處理中',
          'COMPLETED': '完成', 'FAILED': '失敗'}


def launch():
    # Lazy import keeps headless logic tests usable without a Tk installation.
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk

    root = tk.Tk()
    root.title('XC2 Mod Converter ' + xc2mod.VERSION)
    root.geometry('1000x760')
    root.minsize(760, 580)
    outer = ttk.Frame(root, padding=10)
    outer.pack(fill='both', expand=True)
    worker, sources = Worker(), SourceQueue()
    last_batch = None
    locked = []
    config = None
    warning = tk.StringVar()
    try:
        config = settings_path()
        remembered = load_settings(config)
    except (OSError, ValueError, RuntimeError) as error:
        remembered = {'stock': '', 'main': ''}
        warning.set('無法讀取本機設定，可繼續操作：' + str(error))
    refs = {k: tk.StringVar(value=remembered[k]) for k in ('stock', 'main')}
    single_values = {k: tk.StringVar() for k in ('source', 'output')}
    batch_dir = tk.StringVar()
    notice = tk.StringVar(value='僅限本機靜態轉換；遊戲內效果仍須驗證。')
    counts = tk.StringVar(value='完成 0／失敗 0／未執行 0')
    completed, failed = 0, 0

    def remember():
        try:
            path = settings_path() if config is None else config
            save_settings(path, refs['stock'].get().strip(), refs['main'].get().strip(),
                          (*sources.paths, single_values['source'].get().strip(),
                           single_values['output'].get().strip(), batch_dir.get().strip()))
            warning.set('')
        except (OSError, ValueError, RuntimeError) as error:
            warning.set('無法儲存本機設定，可繼續操作：' + str(error))

    def button(parent, text, command, **kw):
        widget = ttk.Button(parent, text=text, command=command, **kw)
        locked.append(widget)
        return widget

    def choose(var, kind, remember_ref=False):
        if worker.busy or worker.closing:
            return
        if kind == 'folder':
            path = filedialog.askdirectory(parent=root, mustexist=True)
        elif kind == 'output':
            path = filedialog.asksaveasfilename(parent=root, defaultextension='.zip',
                                               filetypes=[('ZIP', '*.zip')])
        elif kind == 'archive':
            path = filedialog.askopenfilename(parent=root,
                        filetypes=[('Mod 壓縮檔', '*.zip *.7z'), ('所有檔案', '*')])
        else:
            path = filedialog.askopenfilename(parent=root)
        if path and not worker.busy and not worker.closing:
            var.set(path)
            if remember_ref:
                remember()

    def field(parent, row, label, var, kind, *, remember_ref=False, folder=False):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', padx=5, pady=4)
        entry = ttk.Entry(parent, textvariable=var)
        entry.grid(row=row, column=1, sticky='ew', padx=4)
        locked.append(entry)
        button(parent, '瀏覽', lambda: choose(var, kind, remember_ref)).grid(
            row=row, column=2, padx=4)
        if folder:
            button(parent, '資料夾', lambda: choose(var, 'folder')).grid(row=row, column=3, padx=4)

    common = ttk.LabelFrame(outer, text='共用目標參照（NS2 Recomp 3.0.1）', padding=4)
    common.pack(fill='x')
    common.columnconfigure(1, weight=1)
    field(common, 0, 'NS2 RomFS', refs['stock'], 'folder', remember_ref=True)
    field(common, 1, 'NS2 exefs/main', refs['main'], 'file', remember_ref=True)
    ttk.Label(outer, textvariable=warning, wraplength=900).pack(fill='x')
    book = ttk.Notebook(outer)
    book.pack(fill='both', expand=True, pady=5)
    single = ttk.Frame(book, padding=6)
    batch = ttk.Frame(book, padding=6)
    book.add(single, text='單件')
    book.add(batch, text='批次')

    def text_area(parent, row, height):
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=0, columnspan=4, sticky='nsew', pady=4)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        text = tk.Text(frame, wrap='word', height=height, state='disabled')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.grid(row=0, column=0, sticky='nsew')
        scroll.grid(row=0, column=1, sticky='ns')
        return text

    def show(text, value):
        text.configure(state='normal')
        text.delete('1.0', 'end')
        text.insert('end', value if isinstance(value, str) else
                    json.dumps(value, ensure_ascii=False, indent=2))
        text.configure(state='disabled')

    single.columnconfigure(1, weight=1)
    single.rowconfigure(3, weight=1)
    field(single, 0, 'NS1 Mod', single_values['source'], 'archive', folder=True)
    field(single, 1, '新輸出 ZIP', single_values['output'], 'output')
    single_log = text_area(single, 3, 14)

    def start_single(mode):
        if worker.busy or worker.closing:
            return
        request = SingleRequest(mode, single_values['source'].get().strip(),
                                refs['stock'].get().strip(), refs['main'].get().strip(),
                                single_values['output'].get().strip())
        if not request.source or (mode == 'convert' and
                                  not all((request.stock, request.main, request.output))):
            show(single_log, '請先選擇必要路徑。')
            return
        remember()
        if start_worker('single', run_single_request, request):
            show(single_log, '本機處理中…')

    button(single, '分析（Analyze）', lambda: start_single('analyze')).grid(row=2, column=0, pady=5)
    button(single, '轉換（Convert）', lambda: start_single('convert')).grid(row=2, column=2, pady=5)

    batch.columnconfigure(1, weight=1)
    batch.rowconfigure(1, weight=1)
    batch.rowconfigure(5, weight=1)
    tools = ttk.Frame(batch)
    tools.grid(row=0, column=0, columnspan=4, sticky='ew')
    listing = ttk.Frame(batch)
    listing.grid(row=1, column=0, columnspan=4, sticky='nsew')
    listing.columnconfigure(0, weight=1)
    listing.rowconfigure(0, weight=1)
    tree = ttk.Treeview(listing, columns=('order', 'path', 'state', 'reason'),
                        show='headings', selectmode='browse', height=7)
    for key, label, width, stretch in (
        ('order', '順序', 50, False), ('path', '來源', 510, True),
        ('state', '狀態', 90, False), ('reason', 'reason_code', 185, False)):
        tree.heading(key, text=label)
        tree.column(key, width=width, stretch=stretch)
    vs = ttk.Scrollbar(listing, orient='vertical', command=tree.yview)
    hs = ttk.Scrollbar(listing, orient='horizontal', command=tree.xview)
    tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    tree.grid(row=0, column=0, sticky='nsew')
    vs.grid(row=0, column=1, sticky='ns')
    hs.grid(row=1, column=0, sticky='ew')

    def set_row(index, state, reason=''):
        tree.item(str(index), values=(index+1, sources.paths[index], STATUS[state], reason or ''))

    def reset_rows(selected=None):
        for item in tree.get_children():
            tree.delete(item)
        for i, path in enumerate(sources.paths):
            tree.insert('', 'end', iid=str(i), values=(i+1, path, STATUS['NOT_RUN'], ''))
        if selected is not None and 0 <= selected < len(sources.paths):
            tree.selection_set(str(selected))
            tree.see(str(selected))

    def invalidate_result(selected=None):
        nonlocal last_batch
        # An edited queue is a new prospective run, not the prior result.
        # Keep the previous summary/export capability until another run starts.
        reset_rows(selected)
        counts.set(f'完成 0／失敗 0／未執行 {len(sources.paths)}')
        progress.configure(maximum=max(1, len(sources.paths)), value=0)
        if last_batch is not None:
            notice.set('佇列已調整；下方摘要與匯出仍屬於上一次批次。')

    def add_files(folder=False):
        if worker.busy or worker.closing:
            return
        if folder:
            path = filedialog.askdirectory(parent=root, mustexist=True)
            paths = (path,) if path else ()
        else:
            paths = filedialog.askopenfilenames(parent=root,
                    filetypes=[('Mod 壓縮檔', '*.zip *.7z')])
        if paths and not worker.busy and not worker.closing:
            start = len(sources.paths)
            sources.add(paths)
            invalidate_result(start)

    def mutate(action):
        if worker.busy or worker.closing:
            return
        selection = tree.selection()
        if action == 'clear':
            sources.clear()
            invalidate_result()
        elif selection:
            index = int(selection[0])
            if action == 'remove':
                sources.remove(index)
                index = min(index, len(sources.paths)-1)
            else:
                index = sources.move(index, -1 if action == 'up' else 1)
            invalidate_result(index)

    for label, callback in (
        ('加入 ZIP／7z', add_files), ('加入資料夾', lambda: add_files(True)),
        ('上移', lambda: mutate('up')), ('下移', lambda: mutate('down')),
        ('移除', lambda: mutate('remove')), ('清空', lambda: mutate('clear'))):
        button(tools, label, callback).pack(side='left', padx=2, pady=2)

    field(batch, 2, '既存輸出目錄', batch_dir, 'folder')
    controls = ttk.Frame(batch)
    controls.grid(row=3, column=0, columnspan=4, sticky='ew', pady=3)
    progress = ttk.Progressbar(batch, mode='determinate', maximum=1)
    progress.grid(row=4, column=0, columnspan=2, sticky='ew', padx=4)
    ttk.Label(batch, textvariable=counts).grid(row=4, column=2, columnspan=2, sticky='w')
    batch_log = text_area(batch, 5, 9)

    def start_batch():
        nonlocal last_batch, completed, failed
        if worker.busy or worker.closing:
            return
        try:
            request = BatchRequest.capture(sources.paths, refs['stock'].get().strip(),
                                           refs['main'].get().strip(), batch_dir.get().strip())
        except (OSError, ValueError, RuntimeError) as error:
            notice.set('無法開始：' + str(error))
            return
        remember()
        if start_worker('batch', run_batch_request, request):
            last_batch = None
            completed = failed = 0
            reset_rows()
            counts.set(f'完成 0／失敗 0／未執行 {len(request.inputs)}')
            progress.configure(maximum=len(request.inputs), value=0)
            show(batch_log, '依佇列順序處理，當前項目完整結束後才可取消。')

    def cancel_batch():
        worker.request_cancel()
        notice.set('已要求取消，當前項目完成後停止。')
        refresh_controls()

    def start_export():
        start_summary_export(
            worker, lambda: last_batch,
            lambda directory: simpledialog.askstring(
                '匯出批次摘要', f'原輸出目錄：\n{directory}\n請輸入新的 JSON 檔名：',
                initialvalue='batch-summary.json', parent=root),
            lambda: (sources.paths, single_values['source'].get(),
                     refs['stock'].get(), refs['main'].get()),
            start_worker, notice.set)

    button(controls, '開始批次', start_batch).pack(side='left', padx=3)
    cancel_button = ttk.Button(controls, text='安全取消', command=cancel_batch)
    cancel_button.pack(side='left', padx=3)
    export_button = ttk.Button(controls, text='匯出摘要', command=start_export)
    export_button.pack(side='left', padx=3)

    def refresh_controls():
        busy = worker.busy or worker.closing
        for widget in locked:
            widget.configure(state='disabled' if busy else 'normal')
        tree.state(['disabled'] if busy else ['!disabled'])
        cancel_button.configure(state='normal' if worker.busy and worker.mode == 'batch'
                                and not worker.cancel.is_set() and not worker.closing else 'disabled')
        export_button.configure(state='normal' if not busy and last_batch is not None
                                and last_batch.destination is not None else 'disabled')

    def start_worker(mode, action, *args):
        try:
            started = worker.start(mode, action, *args)
        except Exception as error:
            notice.set('無法啟動工作：' + str(error))
            return False
        if started:
            notice.set('本機處理中…')
            refresh_controls()
        return started

    def handle(event):
        nonlocal completed, failed, last_batch
        if event[0] == 'progress':
            _, phase, index, row = event
            if phase == 'STARTED':
                set_row(index, 'STARTED')
                tree.see(str(index))
                if not worker.cancel.is_set():
                    notice.set(f'目前項目 {index+1}/{len(sources.paths)}：{row["input"]}')
                remaining = len(sources.paths)-completed-failed-1
            else:
                set_row(index, row['status'], row['reason_code'])
                completed += row['status'] == 'COMPLETED'
                failed += row['status'] == 'FAILED'
                remaining = len(sources.paths)-completed-failed
                progress.configure(value=completed+failed)
            counts.set(f'完成 {completed}／失敗 {failed}／未執行 {remaining}')
            return
        kind, mode, value = event
        if kind == 'error':
            if mode == 'single':
                show(single_log, value)
            elif mode == 'batch':
                show(batch_log, value)
            notice.set(export_error_message(value) if mode == 'export' else
                       '操作失敗：' + value['reason'])
        elif mode == 'single':
            show(single_log, value)
            notice.set('單件處理結束；請查看結果。')
        elif mode == 'batch':
            last_batch = value
            summary = value.summary
            for i, row in enumerate(summary['items']):
                set_row(i, row['status'], row['reason_code'])
            completed, failed = summary['completed'], summary['failed']
            counts.set(f'完成 {completed}／失敗 {failed}／未執行 {summary["not_run"]}')
            progress.configure(value=completed+failed)
            error = summary['error']
            message = ('批次結束' if error is None else
                       '批次停止：' + error['reason_code'])
            if summary['duplicate_roots']:
                message += '；警告：相同 Mod 根解壓時可能衝突。'
            notice.set(message + '。請查看完整摘要及必要復原資訊。')
            show(batch_log, summary)
        else:
            notice.set('摘要已匯出：' + value)
        refresh_controls()

    def poll():
        for event in worker.poll():
            handle(event)
        if worker.closing and not worker.busy:
            root.destroy()
            return
        root.after(80, poll)

    def close():
        if worker.closing:
            return
        if not worker.busy:
            root.destroy()
            return
        confirmed = messagebox.askyesno('工作進行中', '等待當前項目完整結束，安全停止後關閉？',
                                        parent=root)
        if worker.request_close(confirmed):
            root.destroy()
        elif confirmed:
            notice.set('已要求關閉；等待目前工作完整結束。')
            refresh_controls()

    ttk.Label(outer, textvariable=notice, wraplength=900).pack(fill='x')
    ttk.Label(outer, text='僅限模型配對與必要資源；不覆蓋既有成品，未驗證遊戲內效果。').pack(fill='x')
    root.protocol('WM_DELETE_WINDOW', close)
    refresh_controls()
    root.after(80, poll)
    root.mainloop()


if __name__ == '__main__':
    launch()
