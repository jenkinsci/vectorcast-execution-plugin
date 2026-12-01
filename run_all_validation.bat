@echo off
setlocal EnableExtensions

rem Run the plugin's complete local validation from a clean build through the
rem real VectorCAST integration tests. This does not run the Test Framework.
rem Usage: run_all_validation.bat [VectorCAST install version, default 2026sp4]

set "REPO_DIR=%~dp0"
pushd "%REPO_DIR%"
if errorlevel 1 exit /b 1

if not defined JAVA_HOME set "JAVA_HOME=D:\dev\java\jdk-21.0.10"
set "MAVEN_HOME=D:\vector\tools\apache-maven-3.9.12"
if not defined PYTHON_EXE set "PYTHON_EXE=C:\Python311\python.exe"
set "VECTORCAST_VERSION=%~1"
if not defined VECTORCAST_VERSION set "VECTORCAST_VERSION=2026sp4"
set "VECTORCAST_DIR=D:\dev\VCAST\%VECTORCAST_VERSION%"
set "PATH=%JAVA_HOME%\bin;%MAVEN_HOME%\bin;%VECTORCAST_DIR%;%VECTORCAST_DIR%\mingw\bin;%PATH%"

if not exist "%JAVA_HOME%\bin\java.exe" (
    echo ERROR: Java was not found at "%JAVA_HOME%\bin\java.exe".
    goto failed
)
if not exist "%MAVEN_HOME%\bin\mvn.cmd" (
    echo ERROR: Maven was not found at "%MAVEN_HOME%\bin\mvn.cmd".
    goto failed
)
if not exist "%PYTHON_EXE%" (
    echo ERROR: Python was not found at "%PYTHON_EXE%".
    echo Set PYTHON_EXE to a Python 3.11 executable and retry.
    goto failed
)
if not exist "%VECTORCAST_DIR%\vpython.exe" (
    echo ERROR: VectorCAST vpython was not found at "%VECTORCAST_DIR%\vpython.exe".
    echo Usage: run_all_validation.bat 2026sp4
    goto failed
)

rem This avoids malformed Git auth overrides inherited by some local shells.
rem It is scoped to this batch process and does not alter global Git settings.
set "GIT_CONFIG_COUNT=0"
set "JENKINS_HOME="

echo.
echo ================================================================
echo 1/5 - Clean Maven build, Java tests, packaging, and SpotBugs
echo ================================================================
call "%MAVEN_HOME%\bin\mvn.cmd" -B -ntp clean verify
if errorlevel 1 goto failed

echo.
echo ================================================================
echo 2/5 - Python syntax and GitHub Actions Python coverage tests
echo ================================================================
"%PYTHON_EXE%" -m compileall -q src\main\resources\scripts src\test\python
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage --version >nul 2>&1
if errorlevel 1 (
    echo Installing the pinned GitHub Actions coverage dependency...
    "%PYTHON_EXE%" -m pip install coverage==7.17.2
    if errorlevel 1 goto failed
)
"%PYTHON_EXE%" -m coverage erase
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_report_xml_writer.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --append --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_parse_console_for_cbt.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --append --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_getjobs.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --append --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_archive_extract_reports.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --append --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_patch_rgw_directory.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage run --append --branch --source=src/main/resources/scripts -m unittest discover -s src/test/python -p test_pclp_gitlab_report.py -v
if errorlevel 1 goto failed
"%PYTHON_EXE%" -m coverage report
if errorlevel 1 goto failed
if not exist target mkdir target
"%PYTHON_EXE%" -m coverage xml -o target\python-script-coverage.xml
if errorlevel 1 goto failed
if exist .coverage del /q .coverage

echo.
echo ================================================================
echo 3/5 - Full plugin Python unit suite under VectorCAST vpython
echo ================================================================
"%VECTORCAST_DIR%\vpython.exe" -m unittest discover -s src\test\python -p test_*.py -v
if errorlevel 1 goto failed

echo.
echo ================================================================
echo 4/5 - Real VectorCAST DataAPI and Cobertura integration tests
echo ================================================================
call run_dataapi_integration.bat %VECTORCAST_VERSION%
if errorlevel 1 goto failed

echo.
echo ================================================================
echo 5/5 - Real VectorCAST serial CBT and Cover CBT integration tests
echo ================================================================
set "VECTORCAST_TEST_RUN_CBT=1"
"%VECTORCAST_DIR%\vpython.exe" -m unittest discover -s src\test\python\integration -p test_dataapi_cbt.py -v
if errorlevel 1 goto failed
set "VECTORCAST_TEST_RUN_CBT="

set "VECTORCAST_TEST_RUN_COVER_CBT=1"
"%VECTORCAST_DIR%\vpython.exe" -m unittest discover -s src\test\python\integration -p test_dataapi_cover_cbt.py -v
if errorlevel 1 goto failed
set "VECTORCAST_TEST_RUN_COVER_CBT="

echo.
echo ================================================================
echo ALL PLUGIN VALIDATION PASSED
echo HPI: %REPO_DIR%target\vectorcast-execution.hpi
echo Python coverage: %REPO_DIR%target\python-script-coverage.xml
echo ================================================================
popd
exit /b 0

:failed
echo.
echo VALIDATION FAILED. Check the failing command output above.
if exist .coverage del /q .coverage
set "VECTORCAST_TEST_RUN_CBT="
set "VECTORCAST_TEST_RUN_COVER_CBT="
popd
exit /b 1
