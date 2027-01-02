#!/usr/bin/env bash
# run.sh CASE...: each on a screen of its own, at the same time.
. ./kit; n=20
for c in "$@"; do n=$((n+1)); w=/tmp/p$n; mkdir -p -m 700 $w/run $w/home
  ( "$XVFB" :$n -screen 0 1280x900x24 -nolisten tcp >/dev/null 2>&1 & x=$!; sleep 1
  env -i HOME=$w/home USER=t LOGNAME=t LANG=C.UTF-8 WORK=$w XDG_RUNTIME_DIR=$w/run DISPLAY=:$n PATH=$TOOLS:$TESS:/usr/bin:/bin \
    XDG_DATA_DIRS=$DATA LIBGL_ALWAYS_SOFTWARE=1 GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 GSETTINGS_BACKEND=memory \
    $(grep -oE "^export [A-Z0-9_]+='[^']*'" kit | sed "s/^export //; s/'//g") \
    timeout 280 "$DBUS/bin/dbus-run-session" --config-file="$DBUS/share/dbus-1/session.conf" -- "$PY" silent.py "$c" 2>&1 | grep -v 'dbus-daemon\[\|SpiRegistry'
  kill $x ) > /tmp/out$n 2>&1 &
done; wait; cat /tmp/out*
