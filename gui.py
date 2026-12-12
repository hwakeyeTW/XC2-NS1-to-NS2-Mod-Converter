#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal optional local Tkinter frontend; no network access."""
import json, queue, threading, tkinter as tk
from tkinter import filedialog, ttk
from pathlib import Path
import xc2mod

def launch():
    root=tk.Tk();root.title('XC2 Mod Converter '+xc2mod.VERSION);root.geometry('850x560');root.columnconfigure(1,weight=1);root.rowconfigure(7,weight=1)
    values={key:tk.StringVar() for key in ('source','stock','main','output')}
    def choose(key, directory=False):
        if directory: p=filedialog.askdirectory()
        elif key=='output': p=filedialog.asksaveasfilename(defaultextension='.zip',filetypes=[('ZIP','*.zip')])
        elif key=='source': p=filedialog.askopenfilename(filetypes=[('Mod archive','*.zip *.7z'),('All files','*')])
        else: p=filedialog.askopenfilename()
        if p:values[key].set(p)
    for i,(key,label) in enumerate([('source','NS1 Mod'),('stock','NS2 RomFS'),('main','NS2 exefs/main'),('output','Output ZIP')]):
        ttk.Label(root,text=label).grid(row=i,column=0,sticky='w',padx=10,pady=6)
        ttk.Entry(root,textvariable=values[key]).grid(row=i,column=1,sticky='ew',padx=4)
        ttk.Button(root,text='Browse',command=lambda k=key:choose(k,k=='stock')).grid(row=i,column=2,padx=10)
        if key=='source':ttk.Button(root,text='Folder',command=lambda:choose('source',True)).grid(row=i,column=3,padx=6)
    ttk.Label(root,text='Model pairs only | Matching 3.0.1 stock files required | Static verification only').grid(row=4,column=0,columnspan=4,sticky='w',padx=10,pady=4)
    log=tk.Text(root,wrap='word',height=20);log.grid(row=7,column=0,columnspan=4,sticky='nsew',padx=10,pady=10)
    result=queue.Queue(); busy=False
    def work(mode, data):
        try:
            files=xc2mod.intake(data['source'])
            if mode=='analyze':r=xc2mod.inspect_mod(files)
            else:r=xc2mod.convert(files,data['stock'],data['main'],data['output'],Path(data['source']).stem)
            result.put(json.dumps(r,indent=2,ensure_ascii=False))
        except Exception as e:result.put(json.dumps({'status':'FAILED','reason':str(e)},ensure_ascii=False,indent=2))
    def start(mode):
        nonlocal busy
        if busy:return
        data={k:v.get().strip() for k,v in values.items()}
        if not data['source'] or (mode=='convert' and not all(data.values())):
            log.delete('1.0','end');log.insert('end','Select the required input paths first.');return
        busy=True;btn1.configure(state='disabled');btn2.configure(state='disabled');log.delete('1.0','end');log.insert('end','Processing locally...')
        threading.Thread(target=work,args=(mode,data),daemon=True).start()
    def poll():
        nonlocal busy
        try:message=result.get_nowait()
        except queue.Empty:pass
        else:
            log.delete('1.0','end');log.insert('end',message);busy=False;btn1.configure(state='normal');btn2.configure(state='normal')
        root.after(100,poll)
    btn1=ttk.Button(root,text='Analyze',command=lambda:start('analyze'));btn1.grid(row=5,column=0,padx=10,pady=6,sticky='w')
    btn2=ttk.Button(root,text='Convert',command=lambda:start('convert'));btn2.grid(row=5,column=2,padx=10,pady=6)
    ttk.Label(root,text='Conversion uses only local files. Existing output ZIPs are never overwritten.').grid(row=6,column=0,columnspan=4,sticky='w',padx=10)
    root.after(100,poll);root.mainloop()
if __name__=='__main__':launch()
