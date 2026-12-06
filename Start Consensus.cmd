@echo off
setlocal
pushd "%~dp0" || exit /b 1
docker compose version >nul 2>&1 || goto :docker
docker info >nul 2>&1 || goto :docker
echo Starting Consensus. The first run downloads Docker images and the configured model (808 MB by default).
echo For live download progress, run docker compose logs -f app in another terminal.
docker compose up --build -d --wait --wait-timeout 750 || goto :failed
docker compose logs --no-color app | findstr /C:"Consensus ready"
echo Consensus is running at http://127.0.0.1:8000
echo To stop it, run docker compose down from the project folder.
if not "%CONSENSUS_NO_OPEN%"=="1" start "" "http://127.0.0.1:8000"
popd
exit /b 0

:docker
echo Start Docker Desktop with Linux containers and Compose v2, then try again.
goto :error

:failed
docker compose logs --tail=15 app ollama db
:error
popd
if not "%CONSENSUS_NO_OPEN%"=="1" pause
exit /b 1
