#!/bin/sh
set -e
case "$1" in
    cpp-*) exec ./cpp_executable "${1#cpp-}" ;;
    ada-*) exec ./ada_executable "${1#ada-}" ;;
    c-*)   exec ./c_executable "${1#c-}" ;;
    *)     exit 2 ;;
esac
