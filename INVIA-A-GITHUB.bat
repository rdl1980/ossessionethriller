@echo off
cd /d "%~dp0"
where git >nul 2>nul || (echo Git non trovato. Installalo da https://git-scm.com e riprova. & pause & exit /b 1)
git pull --rebase --autostash origin main
if errorlevel 1 (echo Aggiornamento non riuscito. & pause & exit /b 1)
git push origin main
if errorlevel 1 (echo Invio non riuscito. & pause & exit /b 1)
echo Fatto: sito e contenuti sono su GitHub.
pause
