"""Local group reader. A single worker owns the provider for the window lifetime."""
import json
import queue
import threading
import time
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from connect import start, LocalClient
from messages import browse, TYPES
from resources import resources


def open_reader(app):
    if app.busy:
        return
    try:
        config = json.loads(app.config.read_text(encoding="utf-8-sig"))
        groups = config["groups"]
        if not isinstance(groups,dict) or not groups or "reader" not in config:
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError):
        messagebox.showinfo("消息阅读","请先选择有效的本地配置。")
        return
    win = tk.Toplevel(app.root)
    win.title("微信记忆 · 消息阅读")
    win.geometry("960x650")
    win.minsize(780,500)
    win.transient(app.root)
    win.grab_set()
    wrap = ttk.Frame(win,padding=14)
    wrap.pack(fill="both",expand=True)
    bar = ttk.Frame(wrap)
    bar.pack(fill="x")
    def selector(values,width):
        field = ttk.Combobox(bar,values=values,width=width,state="readonly")
        field.current(0)
        field.pack(side="left",padx=3)
        return field
    group = selector(list(groups),16)
    if app.group.get() in groups:
        group.set(app.group.get())
    span = selector(["24 小时","3 天","7 天","30 天","90 天","365 天"],9)
    kind = selector(list(TYPES),9)
    keyword = ttk.Entry(bar)
    keyword.pack(side="left",fill="x",expand=True,padx=5)
    status = tk.StringVar(value="选择群与时间范围，关键词留空可浏览消息。双击消息查看上下文。")
    ttk.Label(wrap,textvariable=status).pack(anchor="w",pady=10)
    panes = ttk.Panedwindow(wrap,orient="vertical")
    panes.pack(fill="both",expand=True)
    upper = ttk.Frame(panes)
    tree = ttk.Treeview(upper,columns=("time","type","sender","body"),show="headings",selectmode="browse")
    for col, label, width in zip(tree["columns"],("时间","类型","发送人","内容"),(145,90,135,410)):
        tree.heading(col,text=label)
        tree.column(col,width=width,stretch=col=="body")
    scroll = ttk.Scrollbar(upper,command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    tree.pack(fill="both",expand=True)
    panes.add(upper,weight=3)
    detail = ScrolledText(panes,wrap="word",height=8,padx=10,pady=10,state="disabled")
    panes.add(detail,weight=2)
    bottom = ttk.Frame(wrap)
    bottom.pack(fill="x",pady=8)
    jobs, replies = queue.Queue(), queue.Queue()
    state = dict(busy=False, rows=[], scope=None, more=None, next=None, closed=False)

    def show(text):
        detail.configure(state="normal")
        detail.delete("1.0","end")
        detail.insert("end",text)
        detail.configure(state="disabled")

    def selected():
        ids = tree.selection()
        return state["rows"][int(ids[0])] if ids else None

    def select(event):
        row = selected()
        state["next"] = None
        if row:
            show(row[4])
    tree.bind("<<TreeviewSelect>>",select)

    def worker():
        client = None
        try:
            while True:
                job = jobs.get()
                if job is None:
                    break
                op, scope, row, offset = job
                chat, begin, end, category, query = scope
                try:
                    if client is None:
                        client = LocalClient(start(config["reader"]),set(groups.values()),90)
                        client.__enter__()
                    if op == "file":
                        result = resources(client,chat,begin,end,"file",f"{row[0]}-{row[1]}",
                                           config.get("attachmentRoot"),offset)
                    else:
                        result = browse(client,chat,begin,end,category,query,offset,
                                        row[:2] if op=="context" else None,op=="voice")
                    replies.put((op,scope,row,result))
                except Exception:
                    if client:
                        client.close()
                    client = None
                    replies.put(("error",scope,row,None))
        finally:
            if client:
                client.close()

    def request(op):
        if state["busy"]:
            return
        row = selected()
        offset = 0
        if op in ("read","voice"):
            end = int(time.time())
            days = (1,3,7,30,90,365)[span.current()]
            if op=="voice":
                kind.set("语音")
                keyword.delete(0,"end")
            reset(None)
            scope = (groups[group.get()],end-days*86400,end,TYPES[kind.get()],keyword.get().strip())
        else:
            scope = state["scope"]
            if not scope or (scope[0],scope[3],scope[4]) != (groups[group.get()],TYPES[kind.get()],keyword.get().strip()) or scope[2]-scope[1] != (1,3,7,30,90,365)[span.current()]*86400:
                status.set("筛选条件已变化，请先读取。")
                return
            if op=="older":
                offset = state["more"]
                if offset is None:
                    status.set("没有下一页。关键词搜索最多显示上游返回的 30 条结果。")
                    return
            elif not row:
                status.set("先选择一条消息。")
                return
            elif op=="file":
                if row[2]!="file":
                    status.set("请选择文件消息。")
                    return
                offset = state["next"] or 0
        state["busy"] = True
        status.set("正在读取本机服务…")
        jobs.put((op,scope,row,offset))

    def poll():
        if not replies.empty():
            op,scope,row,result = replies.get()
            state["busy"] = False
            if scope[0] != groups[group.get()] or scope[3] != TYPES[kind.get()] or scope[2]-scope[1] != (1,3,7,30,90,365)[span.current()]*86400:
                reset(None)
            elif op=="error":
                status.set("读取失败。请检查连接、群授权、工具支持及时间范围。文件预览还需授权附件目录。")
            elif op=="file":
                if row == selected():
                    state["next"] = result.get("next_offset")
                    show(result.get("text") or str(result))
                    status.set("继续点击文件预览读取下一段" if state["next"] else "文件预览结束")
            else:
                rows,more = result
                state.update(rows=rows,scope=scope,more=more,next=None)
                tree.delete(*tree.get_children())
                show("")
                for i,(ts,ident,typ,sender,body) in enumerate(rows):
                    tree.insert("","end",iid=str(i),values=(
                        datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M"),typ,sender,body.split("\n")[0][:90]))
                status.set(f"本页 {len(rows)} 条 · 新到旧" + (" · 可继续向前翻页" if more else ""))
        win.after(100,poll)

    def reset(event):
        state.update(scope=None,rows=[],more=None,next=None)
        tree.delete(*tree.get_children())
        show("")
        status.set("筛选已更新，请点击读取。")
    for field in (group,span,kind):
        field.bind("<<ComboboxSelected>>",reset)

    def close():
        jobs.put(None)
        win.destroy()
    win.protocol("WM_DELETE_WINDOW",close)
    ttk.Button(bar,text="读取 / 搜索",command=lambda:request("read")).pack(side="left")
    for label,op in [("更早消息","older"),("查看上下文","context"),("文件预览","file"),("读取并转写语音","voice")]:
        ttk.Button(bottom,text=label,command=lambda c=op:request(c)).pack(side="left",padx=3)
    ttk.Button(bottom,text="关闭",command=close).pack(side="right")
    keyword.bind("<Return>",lambda _:request("read"))
    tree.bind("<Double-1>",lambda _:request("context"))
    threading.Thread(target=worker,daemon=True).start()
    poll()
    return win
