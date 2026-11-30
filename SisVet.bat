@echo off
cd /d "%~dp0"
echo Iniciando SisVet...
start "" http://127.0.0.1:8000
python manage.py runserver 0.0.0.0:8000