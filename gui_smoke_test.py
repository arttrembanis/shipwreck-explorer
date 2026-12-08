"""Headless smoke test: stubs tkinter so the GUI *logic* (callbacks, compute, MC, exports) -- Explorer GUI can run without a display."""
import sys, types, os, tempfile
class W:
    def __init__(s,*a,**k): s._v=k.get("value","")
    def __getattr__(s,n): return lambda *a,**k: W()
    def get(s): return s._v
    def set(s,v): s._v=v
    def get_children(s): return ()
class Var(W):
    def __init__(s,*a,value="",**k): s._v=value
class Tk(W): pass
tk=types.ModuleType("tkinter"); ttk=types.ModuleType("tkinter.ttk"); fd=types.ModuleType("tkinter.filedialog"); mb=types.ModuleType("tkinter.messagebox")
tk.Tk=Tk; tk.StringVar=Var; tk.BooleanVar=Var; tk.ttk=ttk
for n in ("Style","Label","Button","Entry","Frame","LabelFrame","Combobox","Checkbutton","Treeview","Scrollbar"): setattr(ttk,n,W)
ERR=[]; mb.showerror=lambda t,m: ERR.append((t,m))
tmp=tempfile.mkdtemp(); PATHS=iter([])
fd.asksaveasfilename=lambda **k: next(PATHS); fd.askopenfilename=lambda **k: next(PATHS)
tk.filedialog=fd; tk.messagebox=mb
sys.modules.update({"tkinter":tk,"tkinter.ttk":ttk,"tkinter.filedialog":fd,"tkinter.messagebox":mb})
be=types.ModuleType("matplotlib.backends.backend_tkagg")
class Cv(W):
    def __init__(s,fig,master=None): s.fig=fig
be.FigureCanvasTkAgg=Cv; be.NavigationToolbar2Tk=W; sys.modules["matplotlib.backends.backend_tkagg"]=be
import matplotlib; matplotlib.use("Agg")

import shipwreck_explorer_gui as G
app=G.App.__new__(G.App)
# bypass Tk init quirks: run __init__ body manually
G.App.__init__(app)
assert not ERR, ERR
# explorer: defaults compute
import numpy as np
assert np.isclose(app.R["values"][7,1],288000)
# edit a nominal & bounds, mode changes, MC, exports
app.pv[0][1].set("0.9"); app.pv[0][2].set("0.99"); app.edit(); assert not ERR, ERR
assert np.isclose(app.S["parameters"][0,1],.9)
app.pv[0][1].set("2"); app.edit(); assert ERR and "robabilit" in ERR[-1][1] or "Order" in ERR[-1][1] or ERR, ERR   # rejected
ERR.clear(); app.commit(G.default_scenario())
app.mode.set("Inverse from K"); app.change_mode(); assert np.isclose(app.R["values"][3,1],979166.6666666666)
app.mode.set("Centered on L"); app.change_mode()
for d in app.dv: d.set("triangular")
app.nsamp.set("5000"); app.run_mc(); assert app.MC is not None and not ERR, ERR
app.hstage.set("B"); app.refresh()
app.rel(); assert app.MC is None
app.run_mc(); p=os.path.join(tmp,"x.csv"); PATHS=iter([p]); app.export_csv()
print(open(p).read().splitlines()[1][:120]); assert os.path.exists(os.path.join(tmp,"x_parameters.csv"))
j=os.path.join(tmp,"s.json"); PATHS=iter([j]); app.save(); PATHS=iter([j]); app.load(); assert not ERR, ERR
png=os.path.join(tmp,"p.png"); PATHS=iter([png]); app.export_plot(); assert os.path.getsize(png)>5000
pdf=os.path.join(tmp,"p.pdf"); PATHS=iter([pdf]); app.export_plot(); assert os.path.getsize(pdf)>2000
print("explorer GUI logic OK")


