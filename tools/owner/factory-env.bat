@echo off
rem Environment of the owner for work on a project of the AI Software Factory.
rem
rem Run it once in every new window of the command prompt:
rem
rem     call <factory repository>\tools\owner\factory-env.bat
rem
rem It puts the GitHub CLI on the PATH, activates the Python environment of the
rem factory and sets the variables the guide uses (docs\04-engineering-process\
rem integration-setup.md). It reads no key: REC and HUM are paths only, and
rem nothing here opens, prints or copies the files they name.
rem
rem It refuses, and sets nothing, unless the factory checkout it lies in is on
rem the branch main with nothing uncommitted. The scripts it leads to run the
rem code of that checkout, some with your human key.

rem ---------------------------------------------------------------- paths
rem Change these five lines if your folders differ.
set "FACTORY_GH_DIR=C:\Program Files\GitHub CLI"
set "FACTORY_VENV=C:\Mazen\venvs\factory"
set "FACTORY_REPO=%~dp0..\.."
set "FACTORY_INTEGRATION_REPO=%~dp0..\..\..\factory-stage-a-integration"
set "FACTORY_KEYS=%USERPROFILE%\.ssh"

rem ------------------------------------------------------------ variables
rem In this window a program named without a folder is looked for on the PATH
rem only, not first in the current folder, which may be a project (issue 184).
set "NoDefaultCurrentDirectoryInExePath=1"
for %%I in ("%FACTORY_REPO%") do set "FACTORY_REPO=%%~fI"
for %%I in ("%FACTORY_INTEGRATION_REPO%") do set "FACTORY_INTEGRATION_REPO=%%~fI"
set "REC=%FACTORY_KEYS%\factory_recorder"
set "HUM=%FACTORY_KEYS%\factory_human"
set "FACTORY_RECORDING_KEY=%REC%"
set "S=%FACTORY_REPO%\tools\owner"

rem ---------------------------------------------------------------- guard
rem Only from the released state: the branch main, no file changed or new.
rem A detached HEAD has no branch and is refused. The name of the branch is
rem text that someone else may have chosen: it is compared inside the loop,
rem never put into a variable and never printed.
set "FACTORY_BRANCH="
set "FACTORY_ON_MAIN="
for /f "usebackq delims=" %%I in (`git -C "%FACTORY_REPO%" symbolic-ref --short -q HEAD 2^>nul`) do (
    set "FACTORY_BRANCH=yes"
    if "%%I"=="main" set "FACTORY_ON_MAIN=yes"
)
set "FACTORY_CHANGED=unknown"
git -C "%FACTORY_REPO%" status --porcelain --untracked-files=all >nul 2>&1 && set "FACTORY_CHANGED="
for /f "usebackq delims=" %%I in (`git -C "%FACTORY_REPO%" status --porcelain --untracked-files^=all 2^>nul`) do set "FACTORY_CHANGED=yes"
set "FACTORY_REFUSED="
if not defined FACTORY_BRANCH set "FACTORY_REFUSED=it is on no branch, detached HEAD, or git cannot read it"
if defined FACTORY_BRANCH if not defined FACTORY_ON_MAIN set "FACTORY_REFUSED=it is on another branch than main"
if not defined FACTORY_REFUSED if defined FACTORY_CHANGED set "FACTORY_REFUSED=it has changes that are not committed, see git status"
set "FACTORY_BRANCH="
set "FACTORY_ON_MAIN="
set "FACTORY_CHANGED="
if not defined FACTORY_REFUSED goto :released
echo REFUSED  the factory checkout %FACTORY_REPO%: %FACTORY_REFUSED%
echo          The scripts of the owner run only from a clean checkout of main. Nothing was set.
set "FACTORY_REFUSED="
set "NoDefaultCurrentDirectoryInExePath="
set "S="
set "R="
set "REC="
set "HUM="
set "FACTORY_RECORDING_KEY="
set "FACTORY_REPO="
set "FACTORY_INTEGRATION_REPO="
exit /b 1
:released
echo ok       factory checkout on main, nothing uncommitted

if exist "%FACTORY_VENV%\Scripts\activate.bat" (
    call "%FACTORY_VENV%\Scripts\activate.bat"
    echo ok       Python environment %FACTORY_VENV%
) else (
    echo MISSING  Python environment %FACTORY_VENV%
)
rem After activate.bat: in a window where the environment is already active,
rem activate.bat restores the PATH from before its first activation, and an
rem entry added before the call would be lost.
set "PATH=%FACTORY_GH_DIR%;%PATH%"

rem R is the name of the integration repository on GitHub, read from its remote.
set "R="
for /f "usebackq delims=" %%I in (`git -C "%FACTORY_INTEGRATION_REPO%" remote get-url origin 2^>nul`) do set "R=%%I"
rem Without a remote the three lines below are not valid commands; they are skipped.
if not defined R goto :named
set "R=%R:https://github.com/=%"
set "R=%R:git@github.com:=%"
if /i "%R:~-4%"==".git" set "R=%R:~0,-4%"
:named

rem --------------------------------------------------------------- checks
where git >nul 2>&1 && (echo ok       git) || (echo MISSING  git)
where gh >nul 2>&1 && (echo ok       gh) || (echo MISSING  gh, expected in %FACTORY_GH_DIR%)
where gitleaks >nul 2>&1 && (echo ok       gitleaks) || (echo MISSING  gitleaks, expected in %FACTORY_VENV%\Scripts)
if exist "%FACTORY_INTEGRATION_REPO%\.git" (echo ok       integration repository %FACTORY_INTEGRATION_REPO%) else (echo MISSING  integration repository %FACTORY_INTEGRATION_REPO%)
if defined R (echo ok       R=%R%) else (echo MISSING  R: the integration repository has no remote origin on GitHub)
if exist "%REC%.pub" (echo ok       recording key %REC%) else (echo MISSING  recording key %REC%)
echo set      HUM=%HUM% (a path only; used by the commands you type yourself)
echo set      S=%S%
