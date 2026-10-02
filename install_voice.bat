@echo off
echo.
echo  Installation des dependances pour le generateur vocal de schemas
echo  ================================================================
echo.

python -m pip install --upgrade pip

echo  [1/2] Installation de anthropic...
pip install anthropic

echo.
echo  [2/2] Installation de SpeechRecognition et PyAudio...
pip install SpeechRecognition
pip install pyaudio

echo.
echo  ================================================================
echo  Installation terminee !
echo.
echo  Pour utiliser le generateur vocal :
echo.
echo    1. Ouvre PowerShell dans ce dossier
echo    2. Definis ta cle API :
echo       $env:ANTHROPIC_API_KEY = "sk-ant-api03-..."
echo    3. Lance :
echo       python voice_diagram.py
echo.
pause
