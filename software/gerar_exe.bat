@echo off
REM Gera o executavel do Aprumo em dist\Aprumo.exe
REM Requer o ambiente virtual com as dependencias: pip install -r requirements.txt pyinstaller
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name Aprumo ^
  --icon assets\aprumo.ico ^
  --add-data "assets;assets" ^
  --collect-data customtkinter ^
  main.py
echo.
echo Pronto: dist\Aprumo.exe
