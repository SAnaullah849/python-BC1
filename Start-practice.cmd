@echo off
rem Start two local clients against an isolated practice chain.
setlocal
cd /d "%~dp0" || exit /b 1
set "source=%~dp0"
if not exist "%source%client.py" goto missing
python --version || goto missing
set "session=%~dp0Practice-%RANDOM%-%RANDOM%"
mkdir "%session%" || goto missing
cd /d "%session%" || goto missing
echo Sanaullah Gulzar - Local blockchain practice. Your file will be here:
echo %CD%\chain.json
echo 0| python -B "%source%client.py" Miner1 >nul || goto missing
if not exist chain.json goto missing
start "Sanaullah Gulzar - Miner1" python -B "%source%client.py" Miner1
start "Sanaullah Gulzar - Miner2" python -B "%source%client.py" Miner2
echo Keep this window open to find your practice file. Type 0 in each miner window to exit.
pause
exit /b 0
:missing
echo Check your Python installation and keep client.py next to this launcher.
pause
exit /b 1
