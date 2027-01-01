#!/bin/sh
# BLOOD_CC wrapper: append Android shim objects at link time only.
for a in "$@"; do
  case "$a" in
    -c|-E|-S|--version|-v|-###|-print*|-dump*) exec "$REAL_CC" "$@" ;;
  esac
done
exec "$REAL_CC" "$@" "$SHIM_OBJ1" "$SHIM_OBJ2"
