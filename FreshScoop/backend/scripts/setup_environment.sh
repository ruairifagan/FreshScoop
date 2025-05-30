#!/bin/bash

echo "Creating a virtual environment with uv..."
pip install uv
python -m uv venv

echo "Activating the virtual environment..."
source .venv/bin/activate

echo "Installing dependencies with uv..."
uv pip install -r requirements.txt

echo "Environment setup complete!"
echo
echo "To activate the environment, run: source .venv/bin/activate"
echo "To start the backend server, run: python user_test.py" 