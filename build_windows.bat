@echo off
setlocal
python -m pip install --upgrade pip
if errorlevel 1 goto failed
pip install -r requirements.txt pyinstaller pytest
if errorlevel 1 goto failed
python -m pytest -q
if errorlevel 1 goto failed
pyinstaller --noconfirm --clean AwaveSQ.spec
if errorlevel 1 goto failed
echo Install Inno Setup 6, then run: iscc installer\AwaveSQ.iss
pause
exit /b 0
:failed
echo Build or tests failed. See the error above.
pause
exit /b 1
