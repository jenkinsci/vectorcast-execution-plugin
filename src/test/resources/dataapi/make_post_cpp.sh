#!/bin/sh
set -e
g++ -g -c main.cpp -o main.o
g++ -g -c sign_checks.cpp -o sign_checks.o
g++ -g -c zero_check.cpp -o zero_check.o
gcc -g -I ENV_COVER -c ENV_COVER/c_cover_io.c -o c_cover_io.o
g++ -g -o cpp_executable main.o sign_checks.o zero_check.o c_cover_io.o
