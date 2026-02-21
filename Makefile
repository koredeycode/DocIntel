# Default environment variables
PORT ?= 8000
HOST ?= localhost
PYTHON = ./venv/bin/python
PIP = ./venv/bin/pip
UVICORN = ./venv/bin/uvicorn
PYTEST = ./venv/bin/pytest

.PHONY: run test install clean all

install:
	@echo "Setting up virtual environment and installing dependencies..."
	python3 -m venv venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example"; fi

run:
	@echo "Starting the application on http://$(HOST):$(PORT)..."
	$(UVICORN) app.main:app --host $(HOST) --port $(PORT) --reload

test:
	@echo "Running tests..."
	$(PYTEST) tests/ -v

clean:
	@echo "Cleaning up temporary files..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	rm -rf logs/*.log

all: install test run
