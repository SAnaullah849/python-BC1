@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "source=%~dp0"
if not exist "%source%client.py" goto missing
python --version || goto missing
set "session=%~dp0Practice-%RANDOM%-%RANDOM%"
mkdir "%session%" || goto missing
cd /d "%session%" || goto missing
echo Your practice files will be here:
echo %CD%
echo 14| python -B "%source%client.py" Client1 >nul || goto missing
if not exist chain2.json goto missing
start "Client1" cmd /k python -B "%source%client.py" Client1
start "Client2" cmd /k python -B "%source%client.py" Client2
echo Both windows use the same chain2.json. Type 14 in each window to exit.
pause
exit /b 0
:missing
echo Check your Python installation and keep client.py next to this launcher.
pause
exit /b 1
