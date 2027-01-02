import sys, gi
v = sys.argv[1]; gi.require_version("Gtk", v)
from gi.repository import Gtk, GLib
def fill(add):
    def area():
        a = Gtk.DrawingArea(); a.set_size_request(80, 40); a.set_can_focus(True)
        if v == "4.0": a.set_focusable(True)
        return a
    def icon():
        if v == "4.0": return Gtk.Button.new_from_icon_name("document-save")
        return Gtk.Button.new_from_icon_name("document-save", Gtk.IconSize.BUTTON)
    for c in (Gtk.Button(label="First"), icon(), Gtk.Entry(), area(), Gtk.CheckButton(), Gtk.ComboBoxText(), Gtk.Button(label="Last")): add(c)
if v == "4.0":
    def go(a):
        w = Gtk.ApplicationWindow(application=a, title="Nameless controls"); b = Gtk.Box(orientation=1); w.set_child(b); fill(b.append); w.present()
    a = Gtk.Application(application_id="org.probe.Controls"); a.connect("activate", go); a.run()
else:
    w = Gtk.Window(title="Nameless controls"); b = Gtk.Box(orientation=1); w.add(b); fill(b.add); w.show_all(); Gtk.main()
