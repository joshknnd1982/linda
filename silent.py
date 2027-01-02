"""Which of Tesseract's page segmentation modes reads a program's window, and the part a key changed."""
import os, subprocess, sys, time
case = sys.argv[1]; here = os.path.dirname(os.path.abspath(__file__)); work, E = os.environ["WORK"], os.environ
env = dict(E, GI_TYPELIB_PATH=E["TYPELIBS"], QT_PLUGIN_PATH=E["QT6"], NO_AT_BRIDGE="1"); A = here + "/apps/"
cmd, title = {"tk": ([E["PYTK"], A + "tk.py", "plain"], "News"), "java": ([E["JAVA"], A + "App.java"], "News"), "game": ([E["PYGAME"], A + "game.py"], "Space game"),
  "gtk": ([E["PY"], A + "gtk.py", "3.0"], "Readable"), "xmessage": ([E["XMESSAGE"], "-buttons", "Okay,Cancel", "The printer is out of paper"], "xmessage"), "yad": ([E["YAD"], "--title", "System change", "--text", "Restart the computer now?", "--button", "Yes", "--button", "No"], "System change")}[case]
if case == "game": env.update(SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="x11")
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, timeout=60, **k).stdout.strip()
q = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
wm = subprocess.Popen(["marco", "--no-composite"], **q); time.sleep(1); p = subprocess.Popen(cmd, env=env, cwd=work, **q)
end = time.time() + 50; w = ""
while time.time() < end and not w: w = sh("xdotool", "search", "--onlyvisible", "--name", title); time.sleep(0.5)
w = w.split()[-1]; sh("xdotool", "windowactivate", "--sync", w); time.sleep(3)
def shot(n): sh(E["MAGICK"], "import", "-window", w, f"{work}/{n}.png")
def ocr(n, crop=None):
    out = []
    for psm in ("3", "6", "11", "12"):
        t = time.time(); g = ["-crop", crop, "+repage"] if crop else []
        sh(E["MAGICK"], f"{work}/{n}.png", *g, "-colorspace", "Gray", *(["-negate"] if case == "game" else []), "-resize", "300%", f"{work}/x.png")
        text = sh("tesseract", f"{work}/x.png", "stdout", "-l", "eng", "--dpi", "288", "--psm", psm, env=dict(E, OMP_THREAD_LIMIT="1"))
        out.append(f"   psm {psm} {time.time()-t:.1f}s: " + " / ".join(x for x in text.splitlines() if x.strip()))
    print("\n".join(out))
shot("a0"); print(f"CASE {case} whole", sh(E["MAGICK"], "identify", "-format", "%wx%h", f"{work}/a0.png")); ocr("a0")
for i, k in enumerate(("Tab", "Tab", "Down"), 1):
    sh("xdotool", "key", k); time.sleep(0.8); shot(f"a{i}")
    box = sh(E["MAGICK"], f"{work}/a{i-1}.png", f"{work}/a{i}.png", "-compose", "difference", "-composite", "-colorspace", "Gray", "-threshold", "0", "-format", "%@", "info:")
    print(f"CASE {case} {k} changed {box}")
    if box and not box.startswith("0x0"):
        size, x, y = box.split("+"); cw, ch = map(int, size.split("x")); x, y = int(x), int(y)
        for m in (0, 8, 16): print(f"  margin {m}"); ocr(f"a{i}", f"{cw+2*m}x{ch+2*m}+{max(x-m,0)}+{max(y-m,0)}")
for x in (p, wm): os.killpg(x.pid, 9)
