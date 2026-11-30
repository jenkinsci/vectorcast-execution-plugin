@echo off
g++ -g -c main.cpp -o main.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -c sign_checks.cpp -o sign_checks.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -c zero_check.cpp -o zero_check.o
if errorlevel 1 exit /b %errorlevel%
gcc -g -I ENV_COVER -c ENV_COVER/c_cover_io.c -o c_cover_io.o
if errorlevel 1 exit /b %errorlevel%
g++ -g -o cpp_executable.exe main.o sign_checks.o zero_check.o c_cover_io.o
exit /b %errorlevel%
