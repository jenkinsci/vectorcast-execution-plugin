@echo off
setlocal
gcc -g -c main.c -o main_c.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -c c_sign_checks.c -o sign_checks_c.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -c c_zero_check.c -o zero_check_c.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -IENV_COVER -c ENV_COVER\c_cover_io.c -o c_cover_io.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -o c_executable.exe main_c.o sign_checks_c.o zero_check_c.o c_cover_io.o -lm
if errorlevel 1 exit /b %errorlevel%

g++ -g -c main.cpp -o main_cpp.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -c cpp_sign_checks.cpp -o sign_checks_cpp.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -c cpp_zero_check.cpp -o zero_check_cpp.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -o cpp_executable.exe main_cpp.o sign_checks_cpp.o zero_check_cpp.o c_cover_io.o
if errorlevel 1 exit /b %errorlevel%

if not exist ada_instrumented mkdir ada_instrumented
gnatchop -w sign_checks.adb zero_check.adb ada_instrumented
if errorlevel 1 exit /b %errorlevel%
copy /y ada_instrumented\sign_checks.adb sign_checks.adb >nul
if errorlevel 1 exit /b %errorlevel%
copy /y ada_instrumented\zero_check.adb zero_check.adb >nul
if errorlevel 1 exit /b %errorlevel%
gnatmake -g -IENV_COVER -Iada_instrumented ada_executable.adb
exit /b %errorlevel%
