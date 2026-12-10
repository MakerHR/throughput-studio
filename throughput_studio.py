#!/usr/bin/env python3
"""Throughput Studio - interface gráfica para iperf3 (Tkinter, sem dependências extras).
Requer Python 3.8+ com Tkinter e iperf3 instalado (3.7+ para --bidir). Execute: python3 throughput_studio.py
Projeto independente, não afiliado ao iperf3 / ESnet."""
import csv, json, math, os, queue, re, shlex, shutil, socket, subprocess, threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

APP_DIR = os.path.join(os.path.expanduser("~"), ".throughput_studio")
OLD_DIR = os.path.join(os.path.expanduser("~"), ".iperf3_studio")  # versão anterior
HIST_FILE, CFG_FILE = (os.path.join(APP_DIR, n) for n in ("history.json", "config.json"))
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
COLORS = ("#2563eb", "#ea580c", "#16a34a")
DEFAULTS = dict(host="", port="5201", proto="TCP", time="10", streams="1", omit="0", bitrate="", window="",
                length="", reverse=False, bidir=False, extra="", srv_port="5201", srv_bind="", srv_one=False)
CLIENT_KEYS = tuple(k for k in DEFAULTS if not k.startswith("srv_"))
BASE = dict(proto="TCP", time="10", streams="1", omit="0", bitrate="", reverse=False, bidir=False)
PRESETS = {
    "Rápido (5 s)": {**BASE, "time": "5"},
    "Throughput TCP (4 streams)": {**BASE, "streams": "4", "omit": "2"},
    "Download (-R, 4 streams)": {**BASE, "streams": "4", "omit": "2", "reverse": True},
    "Bidirecional": {**BASE, "streams": "2", "omit": "2", "bidir": True},
    "UDP 100 Mbit/s": {**BASE, "proto": "UDP", "bitrate": "100M"},
    "Estabilidade (60 s)": {**BASE, "time": "60", "omit": "2"},
}
LINE = re.compile(r"^((?:\[\s*[\w-]+\])+)\s+([\d.]+)-([\d.]+)\s+sec\s+[\d.]+\s+\S+\s+([\d.]+)\s+(\w?)bits/sec(.*)$")


def load(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def save(p, o):
    try:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def nice(x):
    e = 10 ** math.floor(math.log10(x)) if x > 0 else 1
    return next((m * e for m in (1, 2, 2.5, 5, 10) if x <= m * e), 10 * e)


def local_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80)); ips.add(s.getsockname()[0]); s.close()
    except Exception:
        pass
    try:
        ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except Exception:
        pass
    return sorted(i for i in ips if not i.startswith("127.")) or ["127.0.0.1"]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Throughput Studio"); self.geometry("1000x800"); self.minsize(880, 680)
        os.makedirs(APP_DIR, exist_ok=True)
        for n in ("history.json", "config.json"):  # migra dados da versão anterior
            old, new = os.path.join(OLD_DIR, n), os.path.join(APP_DIR, n)
            if os.path.isfile(old) and not os.path.exists(new):
                try: shutil.copy2(old, new)
                except OSError: pass
        self.cfg, self.hist = load(CFG_FILE, {}), load(HIST_FILE, [])
        self.q = queue.Queue()
        self.procs, self.running, self.stopped, self.logs = {}, {"c": False, "s": False}, {}, {}
        self.iperf = self.cfg.get("bin") or shutil.which("iperf3") or ""
        self.series, self.summary, self.dur, self.nstreams = {}, {}, 10, 1
        last = {**DEFAULTS, **self.cfg.get("last", {})}
        self.v = {k: (tk.BooleanVar if isinstance(d, bool) else tk.StringVar)(value=last.get(k, d)) for k, d in DEFAULTS.items()}
        self.preview, self.status, self.ver = tk.StringVar(), tk.StringVar(value="Pronto"), tk.StringVar()
        self._ui()
        for var in self.v.values():
            var.trace_add("write", lambda *a: self.update_preview())
        self.v["reverse"].trace_add("write", lambda *a: self.v["reverse"].get() and self.v["bidir"].set(False))
        self.v["bidir"].trace_add("write", lambda *a: self.v["bidir"].get() and self.v["reverse"].set(False))
        self.update_preview(); self.refresh_hist()
        self.bind("<Control-Return>", lambda e: self.start_client())
        self.bind("<Escape>", lambda e: self.stop("c"))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll); self.after(200, self.check_bin)

    # ---------- interface ----------
    def _ui(self):
        self.nb = nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        for name, fn in (("  Cliente  ", self._client), ("  Servidor  ", self._server), ("  Histórico  ", self._history)):
            f = ttk.Frame(nb, padding=8); nb.add(f, text=name); fn(f)
        bar = ttk.Frame(self, padding=(8, 4)); bar.pack(fill="x")
        ttk.Label(bar, textvariable=self.status).pack(side="left")
        ttk.Button(bar, text="Localizar iperf3…", command=self.pick_bin).pack(side="right")
        ttk.Label(bar, textvariable=self.ver, foreground="#666").pack(side="right", padx=8)
        ttk.Label(self, text="Projeto independente, não afiliado ao iperf3 / ESnet.", foreground="#888").pack(pady=(0, 4))

    def _client(self, f):
        top = ttk.LabelFrame(f, text="Conexão", padding=8); top.pack(fill="x")
        ttk.Label(top, text="Servidor").grid(row=0, column=0)
        self.host_cb = ttk.Combobox(top, textvariable=self.v["host"], values=self.cfg.get("hosts", []), width=26)
        self.host_cb.grid(row=0, column=1, padx=6)
        ttk.Button(top, text="localhost", width=9, command=lambda: self.v["host"].set("127.0.0.1")).grid(row=0, column=2)
        ttk.Label(top, text="Porta").grid(row=0, column=3, padx=(10, 0))
        ttk.Entry(top, textvariable=self.v["port"], width=7).grid(row=0, column=4, padx=6)
        ttk.Label(top, text="Perfil").grid(row=0, column=5, padx=(10, 0))
        cb = ttk.Combobox(top, values=list(PRESETS), state="readonly", width=24); cb.grid(row=0, column=6, padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self.apply(PRESETS[cb.get()]))

        op = ttk.LabelFrame(f, text="Teste", padding=8); op.pack(fill="x", pady=6)
        ttk.Label(op, text="Protocolo").grid(row=0, column=0, sticky="w")
        for i, p in enumerate(("TCP", "UDP")):
            ttk.Radiobutton(op, text=p, value=p, variable=self.v["proto"]).grid(row=0, column=1 + i, sticky="w")
        flds = (("Duração (s)", "time"), ("Streams (-P)", "streams"), ("Omitir (s, -O)", "omit"),
                ("Banda (-b)", "bitrate"), ("Janela (-w)", "window"), ("Buffer (-l)", "length"))
        for i, (lbl, k) in enumerate(flds):
            r, c = 1 + i // 3, (i % 3) * 2
            ttk.Label(op, text=lbl).grid(row=r, column=c, sticky="w", pady=3)
            ttk.Entry(op, textvariable=self.v[k], width=10).grid(row=r, column=c + 1, sticky="w", padx=(4, 18))
        ttk.Checkbutton(op, text="Reverso / download (-R)", variable=self.v["reverse"]).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(op, text="Bidirecional (--bidir)", variable=self.v["bidir"]).grid(row=3, column=2, columnspan=2, sticky="w")
        ttk.Label(op, text="Extras").grid(row=3, column=4, sticky="e")
        ttk.Entry(op, textvariable=self.v["extra"], width=22).grid(row=3, column=5, sticky="w", padx=4)

        pv = ttk.Frame(f); pv.pack(fill="x", pady=2)
        ttk.Entry(pv, textvariable=self.preview, state="readonly").pack(side="left", fill="x", expand=True)
        ttk.Button(pv, text="Copiar comando", command=self.copy_cmd).pack(side="left", padx=4)

        act = ttk.Frame(f); act.pack(fill="x", pady=6)
        self.btn_start = ttk.Button(act, text="▶ Iniciar (Ctrl+Enter)", command=self.start_client)
        self.btn_stop = ttk.Button(act, text="■ Parar (Esc)", command=lambda: self.stop("c"), state="disabled")
        self.btn_start.pack(side="left"); self.btn_stop.pack(side="left", padx=6)
        ttk.Button(act, text="Limpar", command=self.clear).pack(side="left")
        self.pb = ttk.Progressbar(act, maximum=100); self.pb.pack(side="left", fill="x", expand=True, padx=10)

        cards = ttk.Frame(f); cards.pack(fill="x")
        self.m = {}
        for i, t in enumerate(("Atual (Mbit/s)", "Média", "Máximo", "Retransmissões / Perda")):
            box = ttk.LabelFrame(cards, text=t, padding=6); box.grid(row=0, column=i, sticky="ew", padx=3)
            cards.columnconfigure(i, weight=1)
            self.m[i] = tk.StringVar(value="—"); ttk.Label(box, textvariable=self.m[i], font=("Helvetica", 16, "bold")).pack()
        self.cv = tk.Canvas(f, height=230, bg="white", highlightthickness=1, highlightbackground="#ccc")
        self.cv.pack(fill="both", expand=True, pady=6); self.cv.bind("<Configure>", lambda e: self.draw())
        self.mklog("c", f, 7).pack(fill="x")

    def _server(self, f):
        p = ttk.LabelFrame(f, text="Servidor iperf3", padding=8); p.pack(fill="x")
        ttk.Label(p, text="Porta").grid(row=0, column=0)
        ttk.Entry(p, textvariable=self.v["srv_port"], width=8).grid(row=0, column=1, padx=6)
        ttk.Label(p, text="Bind (-B)").grid(row=0, column=2, padx=(12, 0))
        ttk.Entry(p, textvariable=self.v["srv_bind"], width=16).grid(row=0, column=3, padx=6)
        ttk.Checkbutton(p, text="Atender um teste e encerrar (-1)", variable=self.v["srv_one"]).grid(row=0, column=4, padx=12)
        ip = ttk.LabelFrame(f, text="Endereços deste computador (use no cliente)", padding=8); ip.pack(fill="x", pady=6)
        self._ipvar = tk.StringVar(value="    ".join(local_ips()))
        ttk.Entry(ip, textvariable=self._ipvar, state="readonly").pack(fill="x")
        act = ttk.Frame(f); act.pack(fill="x", pady=4)
        self.sb_start = ttk.Button(act, text="▶ Iniciar servidor", command=self.start_server)
        self.sb_stop = ttk.Button(act, text="■ Parar servidor", command=lambda: self.stop("s"), state="disabled")
        self.sb_start.pack(side="left"); self.sb_stop.pack(side="left", padx=6)
        ttk.Button(act, text="Limpar", command=lambda: self.logs["s"].delete("1.0", "end")).pack(side="left")
        self.mklog("s", f, 20).pack(fill="both", expand=True)

    def _history(self, f):
        cols = ("ts", "host", "proto", "desc", "res", "extra")
        heads = ("Data", "Servidor", "Proto", "Parâmetros", "Mbit/s (média)", "Extras")
        self.tree = ttk.Treeview(f, columns=cols, show="headings")
        for c, h, w in zip(cols, heads, (140, 150, 60, 230, 130, 140)):
            self.tree.heading(c, text=h); self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True); self.tree.bind("<Double-1>", self.load_hist)
        b = ttk.Frame(f); b.pack(fill="x", pady=6)
        ttk.Button(b, text="Reusar parâmetros (duplo clique)", command=self.load_hist).pack(side="left")
        ttk.Button(b, text="Exportar CSV", command=self.export).pack(side="left", padx=6)
        ttk.Button(b, text="Limpar histórico", command=self.clear_hist).pack(side="left")

    def mklog(self, key, parent, h):
        fr = ttk.Frame(parent)
        t = tk.Text(fr, height=h, font=("Courier", 9), wrap="none")
        sb = ttk.Scrollbar(fr, command=t.yview); t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); t.pack(side="left", fill="both", expand=True)
        self.logs[key] = t
        return fr

    def log(self, key, s):
        t = self.logs[key]; t.insert("end", s + "\n"); t.see("end")

    # ---------- comandos ----------
    def num(self, k, label, lo=0):
        s = self.v[k].get().strip()
        if not re.fullmatch(r"\d+", s) or int(s) < lo:
            raise ValueError(f"{label} inválido(a).")
        return int(s)

    def build_cmd(self):
        g = lambda k: self.v[k].get().strip()
        if not g("host"):
            raise ValueError("Informe o servidor (IP ou nome).")
        c = [self.iperf or "iperf3", "-c", g("host"), "-p", str(self.num("port", "Porta", 1)),
             "-t", str(self.num("time", "Duração", 1)), "-i", "1", "-f", "m", "--forceflush"]
        n, o = self.num("streams", "Streams", 1), self.num("omit", "Omitir", 0)
        if g("proto") == "UDP": c.append("-u")
        if n > 1: c += ["-P", str(n)]
        if o: c += ["-O", str(o)]
        for k, fl in (("bitrate", "-b"), ("window", "-w"), ("length", "-l")):
            if g(k): c += [fl, g(k)]
        if self.v["reverse"].get(): c.append("-R")
        if self.v["bidir"].get(): c.append("--bidir")
        if g("extra"):
            try: c += shlex.split(g("extra"))
            except ValueError: raise ValueError("Argumentos extras com aspas inválidas.")
        return c

    def update_preview(self):
        try: self.preview.set(shlex.join(self.build_cmd()))
        except ValueError as e: self.preview.set("⚠ " + str(e))

    def copy_cmd(self):
        self.clipboard_clear(); self.clipboard_append(self.preview.get()); self.status.set("Comando copiado")

    def apply(self, d):
        for k, x in d.items():
            if k in self.v: self.v[k].set(x)

    def run(self, key, cmd):
        self.running[key] = True; self.log(key, "$ " + shlex.join(cmd))
        def work():
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, creationflags=NOWIN)
                self.procs[key] = p
                for ln in p.stdout: self.q.put((key, "line", ln.rstrip()))
                rc = p.wait()
            except Exception as e:
                self.q.put((key, "line", f"Erro: {e}")); rc = -1
            self.q.put((key, "done", rc))
        threading.Thread(target=work, daemon=True).start()

    def stop(self, key):
        p = self.procs.get(key)
        if p and p.poll() is None:
            self.stopped[key] = True; p.terminate()

    def start_client(self):
        if self.running["c"] or not self.ensure_bin(): return
        try: cmd = self.build_cmd()
        except ValueError as e: return messagebox.showerror("Parâmetros inválidos", str(e))
        cmd[0] = self.iperf
        self.series, self.summary = {}, {}
        self.dur, self.nstreams = self.num("time", "Duração", 1), self.num("streams", "Streams", 1)
        for i in self.m: self.m[i].set("—")
        self.pb["value"] = 0; self.draw()
        self.btn_start.config(state="disabled"); self.btn_stop.config(state="normal")
        h = self.v["host"].get().strip(); self.status.set(f"Testando {h} …")
        hs = [h] + [x for x in self.cfg.get("hosts", []) if x != h]
        self.cfg["hosts"] = hs[:10]; self.host_cb["values"] = self.cfg["hosts"]
        self.run("c", cmd)

    def start_server(self):
        if self.running["s"] or not self.ensure_bin(): return
        try: port = self.num("srv_port", "Porta", 1)
        except ValueError as e: return messagebox.showerror("Parâmetros inválidos", str(e))
        cmd = [self.iperf, "-s", "-p", str(port), "-i", "1", "-f", "m", "--forceflush"]
        if self.v["srv_one"].get(): cmd.append("-1")
        if self.v["srv_bind"].get().strip(): cmd += ["-B", self.v["srv_bind"].get().strip()]
        self.sb_start.config(state="disabled"); self.sb_stop.config(state="normal")
        self.status.set(f"Servidor ouvindo na porta {port}")
        self.run("s", cmd)

    # ---------- saída do iperf3 ----------
    def poll(self):
        try:
            while True:
                key, kind, data = self.q.get_nowait()
                try:
                    if kind == "line":
                        self.log(key, data)
                        if key == "c": self.parse(data)
                    else:
                        self.on_done(key, data)
                except Exception as e:
                    self.log(key, f"[erro interno] {e}")
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def parse(self, ln):
        m = LINE.match(ln)
        if not m: return
        tag, t0, t1, val, unit, tail = m.groups()
        mbps = float(val) * {"": 1e-6, "K": .001, "M": 1, "G": 1000}.get(unit.upper(), 1)
        tot = "SUM" in tag
        if self.nstreams > 1 and not tot: return
        d = "TX" if "TX" in tag else "RX" if "RX" in tag else ""
        if "sender" in tail or "receiver" in tail:
            self.summary[("sender" if "sender" in tail else "receiver", d)] = (mbps, tail.strip()); return
        if "omitted" in tail: return
        name = {"TX": "Envio (TX)", "RX": "Recebimento (RX)"}.get(d, "Vazão")
        self.series.setdefault(name, []).append((float(t1), mbps))
        self.pb["value"] = min(100, float(t1) / self.dur * 100)
        ss = list(self.series.values())
        fmt = lambda fn: " | ".join(f"{fn(s):.1f}" for s in ss)
        self.m[0].set(fmt(lambda s: s[-1][1]))
        self.m[1].set(fmt(lambda s: sum(p[1] for p in s) / len(s)))
        self.m[2].set(fmt(lambda s: max(p[1] for p in s)))
        self.draw()

    def on_done(self, key, rc):
        self.running[key] = False
        was = self.stopped.pop(key, False)
        if key == "s":
            self.sb_start.config(state="normal"); self.sb_stop.config(state="disabled")
            self.status.set("Servidor parado"); return
        self.btn_start.config(state="normal"); self.btn_stop.config(state="disabled")
        if not self.series:
            self.status.set("Interrompido" if was else f"Falhou (código {rc}) - veja o log"); return
        names = {"Envio (TX)": "TX", "Recebimento (RX)": "RX", "Vazão": ""}
        res = {}
        for n, s in self.series.items():
            sm = self.summary.get(("receiver", names[n])) or self.summary.get(("sender", names[n]))
            res[n] = sm[0] if sm else sum(p[1] for p in s) / len(s)
        avg = " | ".join(f"{v:.1f}" for v in res.values())
        snd = next((v[1] for k, v in self.summary.items() if k[0] == "sender"), "")
        rcv = next((v[1] for k, v in self.summary.items() if k[0] == "receiver"), "")
        if self.v["proto"].get() == "UDP":
            m = re.search(r"([\d.]+) ms\s+(\d+)/(\d+) \(([^)]+)\)", rcv)
            extra = f"{m.group(4)} perda · {m.group(1)} ms" if m else "—"
        else:
            m = re.search(r"(\d+)\s+sender", snd)
            extra = f"{m.group(1)} retr." if m else "—"
        self.m[1].set(avg); self.m[3].set(extra)
        if not was and rc == 0: self.pb["value"] = 100
        g = lambda k: self.v[k].get().strip()
        desc = [f"{g('time')}s", f"P{g('streams')}"] + (["-R"] if self.v["reverse"].get() else []) + \
               (["bidir"] if self.v["bidir"].get() else []) + ([f"-b {g('bitrate')}"] if g("bitrate") else []) + (["parcial"] if was else [])
        self.hist.append(dict(ts=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), host=g("host"), proto=g("proto"),
                              desc=" · ".join(desc), res=avg, extra=extra, args={k: self.v[k].get() for k in CLIENT_KEYS}))
        self.hist = self.hist[-500:]; save(HIST_FILE, self.hist); self.refresh_hist()
        self.status.set(("Interrompido (parcial)" if was else "Concluído") + f" - média {avg} Mbit/s")

    def clear(self):
        self.series, self.summary = {}, {}
        self.logs["c"].delete("1.0", "end"); self.pb["value"] = 0
        for i in self.m: self.m[i].set("—")
        self.draw()

    # ---------- gráfico ----------
    def draw(self):
        c = self.cv; c.delete("all"); w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 60: return
        l, r, t, b = 56, 12, 16, 24
        pts = [p for s in self.series.values() for p in s]
        if not pts:
            c.create_text(w / 2, h / 2, text="O gráfico em tempo real aparece aqui durante o teste", fill="#888"); return
        ymax, xmax = nice(max(p[1] for p in pts) * 1.08), max(self.dur, 1)
        X = lambda x: l + (w - l - r) * min(x / xmax, 1)
        Y = lambda y: h - b - (h - b - t) * y / ymax
        small = ("Helvetica", 8)
        for i in range(5):
            v = ymax * i / 4
            c.create_line(l, Y(v), w - r, Y(v), fill="#e5e7eb")
            c.create_text(l - 6, Y(v), text=f"{v:g}", anchor="e", fill="#555", font=small)
        c.create_text(4, 4, text="Mbit/s", anchor="nw", fill="#555", font=small)
        c.create_text(l, h - 8, text="0 s", anchor="w", fill="#555", font=small)
        c.create_text(w - r, h - 8, text=f"{xmax} s", anchor="e", fill="#555", font=small)
        for i, (n, s) in enumerate(self.series.items()):
            col = COLORS[i % 3]
            xy = [v for p in s for v in (X(p[0]), Y(p[1]))]
            if len(xy) >= 4: c.create_line(*xy, fill=col, width=2)
            else: c.create_oval(xy[0] - 3, xy[1] - 3, xy[0] + 3, xy[1] + 3, fill=col, outline=col)
            c.create_text(w - r - 4, t + 14 * i, text="● " + n, anchor="e", fill=col)

    # ---------- histórico ----------
    def refresh_hist(self):
        self.tree.delete(*self.tree.get_children())
        for i in range(len(self.hist) - 1, -1, -1):
            r = self.hist[i]
            self.tree.insert("", "end", iid=str(i), values=(r["ts"], r["host"], r["proto"], r["desc"], r["res"], r["extra"]))

    def load_hist(self, e=None):
        sel = self.tree.selection()
        if sel:
            self.apply(self.hist[int(sel[0])]["args"]); self.nb.select(0); self.status.set("Parâmetros carregados do histórico")

    def export(self):
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="iperf3_historico.csv")
        if not p: return
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh); w.writerow(["data", "servidor", "proto", "parametros", "mbit_s", "extras"])
            for r in self.hist: w.writerow([r["ts"], r["host"], r["proto"], r["desc"], r["res"], r["extra"]])

    def clear_hist(self):
        if messagebox.askyesno("Histórico", "Apagar todo o histórico?"):
            self.hist = []; save(HIST_FILE, self.hist); self.refresh_hist()

    # ---------- binário / saída ----------
    def check_bin(self):
        if not (self.iperf and (os.path.isfile(self.iperf) or shutil.which(self.iperf))):
            self.ver.set("iperf3 não encontrado"); return False
        try:
            out = subprocess.run([self.iperf, "--version"], capture_output=True, text=True, timeout=5, creationflags=NOWIN).stdout.splitlines()
            self.ver.set(out[0] if out else "iperf3")
        except Exception:
            self.ver.set("iperf3")
        return True

    def pick_bin(self):
        p = filedialog.askopenfilename(title="Selecione o executável do iperf3")
        if p: self.iperf = p; self.check_bin()

    def ensure_bin(self):
        if self.check_bin(): return True
        messagebox.showwarning("iperf3", "Não encontrei o iperf3. Instale-o (ex.: sudo apt install iperf3) ou selecione o executável.")
        self.pick_bin(); return self.check_bin()

    def on_close(self):
        for p in self.procs.values():
            if p and p.poll() is None: p.terminate()
        self.cfg["last"] = {k: v.get() for k, v in self.v.items()}; self.cfg["bin"] = self.iperf
        save(CFG_FILE, self.cfg); self.destroy()


if __name__ == "__main__":
    App().mainloop()
