@echo off
gcc -g -c main.c -o main.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -c sign_checks.c -o sign_checks.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -c zero_check.c -o zero_check.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -I ENV_COVER -c ENV_COVER/c_cover_io.c -o c_cover_io.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -o c_executable.exe main.o sign_checks.o zero_check.o c_cover_io.o -lm
exit /b %errorlevel%
