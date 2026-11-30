@echo off
setlocal

rem Build an isolated Manage project and run the VectorCAST DataAPI integration test.
rem Run this file from any command prompt; it does not modify the test framework.

set "REPO_DIR=%~dp0"
set "VC_VERSION=%~1"
if not defined VC_VERSION set "VC_VERSION=2025sp8"
set "VC_DIR=D:\dev\VCAST\%VC_VERSION%"
set "VECTORCAST_DIR=%VC_DIR%"
set "WORK_DIR=%REPO_DIR%target\dataapi-integration-%VC_VERSION%"
set "FIXTURE_ROOT=%REPO_DIR%target\dataapi-cobertura-fixtures-%VC_VERSION%"
set "VECTORCAST_TEST_MANAGE_PROJECT=%WORK_DIR%\Project.vcm"
set "VECTORCAST_TEST_BRANCH_ONLY_PROJECT=%FIXTURE_ROOT%\branch-only\Project.vcm"
set "VECTORCAST_TEST_MCDC_PROJECT=%FIXTURE_ROOT%\mcdc\Project.vcm"
set "VECTORCAST_TEST_MIXED_COVERAGE_PROJECT=%FIXTURE_ROOT%\mixed\Project.vcm"
set "PATH=%VC_DIR%;%VC_DIR%\mingw\bin;%PATH%"

if not exist "%VC_DIR%\manage.exe" (
    echo ERROR: VectorCAST manage.exe not found under "%VC_DIR%".
echo Requested VectorCAST install: "%VC_DIR%"
echo Usage: run_dataapi_integration.bat [2023sp7^|2025sp8^|2026sp4]
    exit /b 1
)

if not exist "%WORK_DIR%" mkdir "%WORK_DIR%"
if errorlevel 1 goto failed

if not exist "%WORK_DIR%\Project.vcm" goto create_project
echo Reusing existing project: "%VECTORCAST_TEST_MANAGE_PROJECT%"
goto run_project

:create_project
echo Creating isolated DataAPI test project in "%WORK_DIR%"
copy /y "%REPO_DIR%src\test\resources\dataapi\metrics_starter.c" "%WORK_DIR%\metrics_starter.c" >nul
if errorlevel 1 goto failed
copy /y "%REPO_DIR%src\test\resources\dataapi\METRICS_STARTER.env" "%WORK_DIR%\METRICS_STARTER.env" >nul
if errorlevel 1 goto failed
copy /y "%REPO_DIR%src\test\resources\dataapi\METRICS_STARTER.tst" "%WORK_DIR%\METRICS_STARTER.tst" >nul
if errorlevel 1 goto failed

pushd "%WORK_DIR%"
if errorlevel 1 goto failed

"%VC_DIR%\clicast.exe" -lc options VCAST_COVERAGE_FOR_HEADERS TRUE
if errorlevel 1 goto failed_popd
"%VC_DIR%\manage.exe" -p Project --create
if errorlevel 1 goto failed_popd
"%VC_DIR%\manage.exe" -p Project --level GNU_C_49/C_SUITE --create
if errorlevel 1 goto failed_popd
"%VC_DIR%\clicast.exe" -lc TEMplate GNU_C_49
if errorlevel 1 goto failed_popd
"%VC_DIR%\clicast.exe" option VCAST_NO_LONG_DOUBLE TRUE
if errorlevel 1 goto failed_popd
"%VC_DIR%\clicast.exe" -lc environment build METRICS_STARTER.env
if errorlevel 1 goto failed_popd
"%VC_DIR%\clicast.exe" -lc -e METRICS_STARTER TOols Script Run METRICS_STARTER.tst
if errorlevel 1 goto failed_popd
"%VC_DIR%\manage.exe" -p Project --import METRICS_STARTER.vce -lc
if errorlevel 1 goto failed_popd
"%VC_DIR%\manage.exe" -p Project --level GNU_C_49/C_SUITE --add METRICS_STARTER
if errorlevel 1 goto failed_popd
"%VC_DIR%\manage.exe" -p Project --level GNU_C_49/C_SUITE -e METRICS_STARTER --migrate
if errorlevel 1 goto failed_popd
popd

:run_project
pushd "%WORK_DIR%"
if errorlevel 1 goto failed
"%VC_DIR%\manage.exe" -p Project --group ALL --list
if errorlevel 1 goto failed_popd
if /I "%VC_VERSION%"=="2023sp7" (
    "%VC_DIR%\manage.exe" -p Project --build-execute
) else (
    "%VC_DIR%\manage.exe" -p Project --build-execute --jobs=1
)
if errorlevel 1 goto failed_popd
popd

pushd "%REPO_DIR%"
if errorlevel 1 goto failed
echo Running DataAPI integration test with:
echo   VECTORCAST_TEST_MANAGE_PROJECT=%VECTORCAST_TEST_MANAGE_PROJECT%
echo   VECTORCAST_TEST_BRANCH_ONLY_PROJECT=%VECTORCAST_TEST_BRANCH_ONLY_PROJECT%
echo   VECTORCAST_TEST_MCDC_PROJECT=%VECTORCAST_TEST_MCDC_PROJECT%
echo   VECTORCAST_TEST_MIXED_COVERAGE_PROJECT=%VECTORCAST_TEST_MIXED_COVERAGE_PROJECT%
"%VC_DIR%\vpython.exe" src\test\python\integration\prepare_dataapi_cobertura_fixtures.py "%FIXTURE_ROOT%"
if errorlevel 1 goto failed_popd
"%VC_DIR%\vpython.exe" -m unittest discover -s src\test\python\integration -p test_dataapi_cobertura.py -v
if errorlevel 1 goto failed_popd
popd

echo DataAPI integration test passed.
exit /b 0

:failed_popd
popd
:failed
echo ERROR: A command failed. Review the output above; project files remain in "%WORK_DIR%".
exit /b 1
