@echo off
echo Creating a virtual environment with uv...
python -m pip install uv
python -m uv venv

echo Activating the virtual environment...
call .venv\Scripts\activate

echo Installing dependencies with uv...
uv pip install -r requirements.txt

echo Environment setup complete!
echo.
echo To activate the environment, run: .venv\Scripts\activate
echo To start the backend server, run: python user_test.py 