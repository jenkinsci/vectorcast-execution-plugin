#!/bin/sh
set -e
gcc -g -c main.c -o main.o
gcc -g -c sign_checks.c -o sign_checks.o
gcc -g -c zero_check.c -o zero_check.o
gcc -g -I ENV_COVER -c ENV_COVER/c_cover_io.c -o c_cover_io.o
gcc -g -o c_executable main.o sign_checks.o zero_check.o c_cover_io.o -lm
