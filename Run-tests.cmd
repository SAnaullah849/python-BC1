@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python --version || goto failed
python -B -m unittest discover -s tests -p "test_*.py" || goto failed
python -B rsa_demo.py || goto failed
python -B demo.py || goto failed
echo.
echo All tests and the demonstration finished. Use Start-practice.cmd to open two clients.
pause
exit /b 0
:failed
echo Check the error above.
pause
exit /b 1
