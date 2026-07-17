@echo off
REM Active l'environnement virtuel et démarre Daphne
if exist ".venv\Scripts\activate" (
    call .venv\Scripts\activate
) else (
    echo Virtual environment not found. Create it with: python -m venv .venv
    pause
    exit /b 1
)
echo Starting Daphne on port %PORT% (default 8000)
daphne -b 0.0.0.0 -p %PORT% config.asgi:application
