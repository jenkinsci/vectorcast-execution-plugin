@echo off
setlocal
set "test_case=%~1"
if /I "%test_case:~0,4%"=="cpp-" (
    cpp_executable.exe "%test_case:~4%"
    exit /b %errorlevel%
)
if /I "%test_case:~0,4%"=="ada-" (
    ada_executable.exe "%test_case:~4%"
    exit /b %errorlevel%
)
if /I "%test_case:~0,2%"=="c-" (
    c_executable.exe "%test_case:~2%"
    exit /b %errorlevel%
)
exit /b 2
