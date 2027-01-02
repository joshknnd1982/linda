import sys, tkinter as tk
from tkinter import messagebox
kind = sys.argv[1]
w = tk.Tk(); w.title("" if kind == "untitled" else "News of the day")
if kind == "message":
    w.withdraw(); messagebox.showwarning("Disk trouble", "The disk is almost full. Delete some files?"); sys.exit()
tk.Label(w, text="Good morning", font=("DejaVu Sans", 12)).pack(); tk.Entry(w).pack()
for t in ("Send it", "Throw away"): tk.Button(w, text=t, font=("DejaVu Sans", 12)).pack()
bar = tk.Menu(w); m = tk.Menu(bar, tearoff=0)
for t in ("Open letter", "Print letter"): m.add_command(label=t)
bar.add_cascade(label="Letter", menu=m, underline=0); w.config(menu=bar); w.geometry("420x260"); w.mainloop()
