#!/bin/sh
set -e
gcc -g -c main.c -o main_c.o
gcc -g -c c_sign_checks.c -o sign_checks_c.o
gcc -g -c c_zero_check.c -o zero_check_c.o
gcc -g -IENV_COVER -c ENV_COVER/c_cover_io.c -o c_cover_io.o
gcc -g -o c_executable main_c.o sign_checks_c.o zero_check_c.o c_cover_io.o -lm

g++ -g -c main.cpp -o main_cpp.o
g++ -g -c cpp_sign_checks.cpp -o sign_checks_cpp.o
g++ -g -c cpp_zero_check.cpp -o zero_check_cpp.o
g++ -g -o cpp_executable main_cpp.o sign_checks_cpp.o zero_check_cpp.o c_cover_io.o

mkdir -p ada_instrumented
gnatchop -w sign_checks.adb zero_check.adb ada_instrumented
cp ada_instrumented/sign_checks.adb sign_checks.adb
cp ada_instrumented/zero_check.adb zero_check.adb
gnatmake -g -IENV_COVER -Iada_instrumented ada_executable.adb
cp system_test_runner.sh system_test_runner
chmod +x system_test_runner
