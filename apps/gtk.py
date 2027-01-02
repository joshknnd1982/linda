import sys, gi
v = sys.argv[1]
gi.require_version("Gtk", v)
from gi.repository import Gtk, GLib
def fill(w):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    e, b = Gtk.Entry(), Gtk.Button(label="Send it")
    for c in (Gtk.Label(label="Good morning"), e, b):
        box.append(c) if v == "4.0" else box.add(c)
    w.set_child(box) if v == "4.0" else w.add(box)
if v == "4.0":
    a = Gtk.Application(application_id="org.probe.Four")
    def on(a):
        w = Gtk.ApplicationWindow(application=a, title="Readable window"); fill(w); w.present()
    a.connect("activate", on); a.run()
else:
    w = Gtk.Window(title="Readable window"); fill(w); w.show_all(); Gtk.main()
