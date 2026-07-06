@echo off
REM Build FormatFactory.exe with PyInstaller
pip install -r requirements.txt
pip install pyinstaller
pyinstaller pyinstaller.spec --clean --noconfirm
echo Built: dist/FormatFactory/FormatFactory.exe
pause
