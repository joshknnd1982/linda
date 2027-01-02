"""One window that tells a screen reader little or nothing: all that Linda says from before it opens."""
import os, re, subprocess, sys, time
case = sys.argv[1]; here = os.path.dirname(os.path.abspath(__file__)); work, E = os.environ["WORK"], os.environ
env = dict(E, GI_TYPELIB_PATH=E["TYPELIBS"], QT_PLUGIN_PATH=E["QT6"], ACCESSIBILITY_ENABLED="1", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1")
A, py = here + "/apps/", E["PY"]
bridge = " ".join(["-Djavax.accessibility.assistive_technologies=org.GNOME.Accessibility.AtkWrapper",
    "-Xbootclasspath/a:" + E["BRIDGE"] + "/share/java/java-atk-wrapper.jar", "-Dsun.boot.library.path=" + E["BRIDGE"] + "/lib"])
deaf = {"GTK_A11Y": "none", "NO_AT_BRIDGE": "1", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nowhere", "AT_SPI_BUS_ADDRESS": "unix:path=/nowhere"}
N, D = "News of the day", ["Tab", "Tab", "Tab", "Down"]
cases = {
 "tk": ([E["PYTK"], A + "tk.py", "plain"], N, D + ["alt+l", "Down", "Escape"], {}),
 "tk-untitled": ([E["PYTK"], A + "tk.py", "untitled"], None, D, {}),
 "tk-message": ([E["PYTK"], A + "tk.py", "message"], "Disk trouble", ["Tab"], {}),
 "java": ([E["JAVA"], A + "App.java"], N, D, {}),
 "java-bridge": ([E["JAVA"], A + "App.java"], N, D, {"JAVA_TOOL_OPTIONS": bridge}),
 "java-ask": ([E["JAVA"], A + "Ask.java"], "Please decide", ["Tab"], {}),
 "java-ask-bridge": ([E["JAVA"], A + "Ask.java"], "Please decide", ["Tab"], {"JAVA_TOOL_OPTIONS": bridge}),
 "game": ([E["PYGAME"], A + "game.py"], "Space game", ["Down", "Down"], {"SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "x11"}),
 "xmessage": ([E["XMESSAGE"], "-buttons", "Okay,Cancel", "The printer is out of paper"], "xmessage", ["Tab"], {}),
 "askpass": ([E["ASKPASS"], "Password for the server"], ".", ["a"], {}),
 "fixture-controls": ([py, A + "silentWindow.py", "controls", "Silent program"], "Silent program", ["Tab", "Tab", "Tab"], {"NO_AT_BRIDGE": "1"}),
 "fixture-menu": ([py, A + "silentWindow.py", "menu", "Silent program"], "Silent program", ["Down", "Down", "Up"], {"NO_AT_BRIDGE": "1"}),
 "xclock": ([E["XCLOCK"], "-digital"], "xclock", ["Tab"], {}),
 "zenity": ([E["ZENITY"], "--question", "--title", "System change", "--text", "Restart the computer now?"], "System change", ["Tab"], {}),
 "zenity-deaf": ([E["ZENITY"], "--question", "--title", "System change", "--text", "Restart the computer now?"], "System change", ["Tab"], deaf),
 "yad-deaf": ([E["YAD"], "--title", "System change", "--text", "Restart the computer now?", "--button", "Yes", "--button", "No"], "System change", ["Tab"], deaf),
 "controls-gtk3": ([py, A + "controls.py", "3.0"], "Nameless", ["Tab"] * 7, {}),
 "controls-gtk4": ([py, A + "controls.py", "4.0"], "Nameless", ["Tab"] * 7, {}),
 "controls-qt6": ([E["QT6PY"], A + "controls_qt.py"], "Nameless", ["Tab"] * 7, {}),
}
cmd, title, keys, more = cases[case]; env.update(more); log = work + "/linda.log"
quiet = dict(stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
def sh(*a, t=15):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=t).stdout.strip()
    except subprocess.TimeoutExpired: return ""
def read(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
def until(f, t):
    end = time.time() + t
    while time.time() < end:
        if r := f(): return r
        time.sleep(0.2)
def size(): return len(read(log))
def heard(mark):
    out = []
    for line in re.findall(r"Speaking \[(.*)\]", read(log)[mark:]):
        out.append(" ".join(a or b for a, b in re.findall(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"", re.sub(r"(LangChange|CharacterMode|Cancellable)\w*Command? ?\([^)]*\)", "", line))))
    return " / ".join(out) or "NOTHING"
os.makedirs(work + "/conf", exist_ok=True)
open(work + "/conf/nvda.ini", "w").write("schemaVersion = 25\n[general]\n\tlanguage = en\n\tshowWelcomeDialogAtStartup = False\n\tplayStartAndExitSounds = False\n[speech]\n\tsynth = silence\n[update]\n\tautoCheck = False\n")
wm = subprocess.Popen(["marco", "--no-composite"], stdout=subprocess.DEVNULL, **quiet); time.sleep(1)
sh("dbus-send", "--session", "--print-reply", "--dest=org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus.GetAddress")
r = subprocess.Popen([E["LINDA"], "-c", work + "/conf", "-f", log, "--debug-logging"], stdout=open(work + "/linda.out", "w"), **quiet)
up = until(lambda: "NVDA initialized" in read(log), 90); time.sleep(2)
g = subprocess.Popen([py, A + "gtk.py", "3.0"], env=env, stdout=subprocess.DEVNULL, **quiet)
first = until(lambda: sh("xdotool", "search", "--onlyvisible", "--name", "Readable window").split(), 40) or []
time.sleep(3); mark = size()
p = subprocess.Popen(cmd, env=env, cwd=work, stdout=open(work + "/app.out", "w"), **quiet)
def found():
    have = [w for w in sh("xdotool", "search", "--onlyvisible", "--name", title or "").split() if w not in first]
    active = sh("xdotool", "getactivewindow")
    return active if active and active not in first and (not title or active in have) else None if time.time() < asked else (have[-1] if have and title else None)
asked = time.time() + 12
win = until(found, 50)
if win and sh("xdotool", "getactivewindow") != win: sh("xdotool", "windowactivate", "--sync", win)
time.sleep(5)
out = [f"CASE {case} | Linda up {bool(up)} | window {win} called '{sh('xdotool', 'getwindowname', win) if win else ''}' class {sh('xprop', '-id', win, 'WM_CLASS', '_NET_WM_PID') if win else ''!r}", "  opens: " + heard(mark)]
shots = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots"); os.makedirs(shots, exist_ok=True)
def shot(n): sh(E["MAGICK"], "import", "-window", "root", f"{shots}/{case}_{n}.png")
open(f"{shots}/{case}.txt", "w").write(" ".join(sh("xdotool", "getwindowgeometry", "--shell", win).split()) if win else "")
shot(0)
for i, k in enumerate(keys, 1): mark = size(); sh("xdotool", "key", k); time.sleep(1.8); out.append(f"  {k}: " + heard(mark)); shot(i)
mark = size(); sh("xdotool", "key", "Insert+t"); time.sleep(2); out.append("  title key: " + heard(mark))
mark = size(); sh("xdotool", "key", "Insert+r"); until(lambda: re.search("Result|failed|not installed|not visible|unavailable", heard(mark)), 40); time.sleep(1.5); out.append("  Linda+R: " + heard(mark))
mark = size(); sh("xdotool", "key", "Insert+Down"); time.sleep(5); out.append("  read all: " + heard(mark))
if not win or not up: out.append("  app: " + read(work + "/app.out")[-500:] + " linda: " + (read(work + "/linda.out") + read(log))[-700:])
out.append("  errors: " + str([l[:160] for l in re.findall(r"^(?:ERROR|CRITICAL).*(?:\n.*)?", read(log), re.M)][:4]))
print("\n".join(l[:900] for l in out))
for q in (p, g, r, wm):
    try: os.killpg(q.pid, 9)
    except ProcessLookupError: pass
