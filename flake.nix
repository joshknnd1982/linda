{
  description = "My fork only, a test branch: what Linda says in windows that tell her nothing";
  inputs.sona.url = "github:sona-linux/Sona/466e8a9";
  inputs.sona.inputs.linda.url = "github:joshknnd1982/linda/cc4d7dd87acaa6c523d8301fe0bf34400e29055a";
  outputs = { self, sona }:
    let
      system = "x86_64-linux";
      pkgs = import sona.inputs.nixpkgs { inherit system; config.allowUnfree = true; };
      lib = pkgs.lib;
      linda = (import "${sona}/linda-package.nix" { linda = sona.inputs.linda; }).package;
      py = pkgs.python3.withPackages (p: [ p.pygobject3 ]);
      pyqt6 = pkgs.python3.withPackages (p: [ p.pyqt6 ]);
      pyqt5 = pkgs.python3.withPackages (p: [ p.pyqt5 ]);
      pytk = pkgs.python3.withPackages (p: [ p.tkinter ]);
      typelibs = lib.makeSearchPath "lib/girepository-1.0" (map (p: p.out or p) (with pkgs; [
        gtk3 gtk4 graphene glib gdk-pixbuf pango harfbuzz at-spi2-core gobject-introspection-unwrapped ]));
      kit = {
        LINDA = "${linda}/bin/linda";
        PY = "${py}/bin/python3";
        TYPELIBS = typelibs;
        XVFB = "${pkgs.xvfb}/bin/Xvfb";
        ATSPI = "${pkgs.at-spi2-core}";
        DBUS = "${pkgs.dbus}";
        TOOLS = lib.makeBinPath (with pkgs; [ dbus dbus-broker xdotool marco coreutils bash xprop procps ]);
        DATA = lib.concatStringsSep ":" [
          "${pkgs.at-spi2-core}/share" "${pkgs.adwaita-icon-theme}/share" "${pkgs.shared-mime-info}/share"
          "${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}"
          "${pkgs.gtk4}/share/gsettings-schemas/${pkgs.gtk4.name}"
          "${pkgs.marco}/share/gsettings-schemas/${pkgs.marco.name}"
          "${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}" ];
      };
      bridge = pkgs.callPackage "${sona.inputs.linda}/nix/java-atk-wrapper.nix" { };
      more = {
        QT6PY = "${pyqt6}/bin/python3"; QT6 = "${pkgs.qt6.qtbase}/lib/qt-6/plugins";
        JAVA = "${pkgs.jdk}/bin/java"; BRIDGE = "${bridge}"; PYTK = "${pytk}/bin/python3";
        PYGAME = "${pkgs.python3.withPackages (p: [ p.pygame-ce ])}/bin/python3";
        XMESSAGE = "${pkgs.xmessage}/bin/xmessage"; ASKPASS = "${pkgs.x11_ssh_askpass}/libexec/x11-ssh-askpass";
        MAGICK = "${pkgs.imagemagick}/bin/magick";
        ZENITY = "${pkgs.zenity}/bin/zenity"; YAD = "${pkgs.yad}/bin/yad"; XCLOCK = "${pkgs.xclock}/bin/xclock";
        TESS = "${pkgs.tesseract.override { enableLanguages = [ "eng" ]; }}/bin";
        FONTCONFIG_FILE = "${pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; }}";
      };
      script = vars: pkgs.writeText "kit.sh" (lib.concatStrings (lib.mapAttrsToList (k: v: "export ${k}='${v}'\n") vars));
    in {
      packages.${system}.default = script (kit // more);
    };
}
