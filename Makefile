# Common Makefile Commands for Development

.PHONY: help install test lint format docker-build docker-up docker-down clean docs docs-clean docs-help

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install development dependencies
	pip install -r requirements/development.txt
	playwright install
	playwright install-deps

test:  ## Run all tests
	pytest tests/ -v --cov=src --cov-report=html

test-unit:  ## Run unit tests only
	pytest tests/unit/ -v

test-integration:  ## Run integration tests only
	pytest tests/integration/ -v

lint:  ## Run linting
	flake8 src/
	mypy src/

format:  ## Format code with black
	black src/ tests/

docker-build:  ## Build all Docker images
	docker compose build

docker-up:  ## Start all services
	docker compose up -d

docker-down:  ## Stop all services
	docker compose down

docker-logs:  ## Tail logs from all services
	docker compose logs -f

docker-test:  ## Run all tests inside Docker container
	docker compose exec api pytest tests/ -v

docker-test-unit:  ## Run unit tests inside Docker container
	docker compose exec api pytest tests/unit/ -v

docker-test-integration:  ## Run integration tests inside Docker container
	docker compose exec api pytest tests/integration/ -v

debug-view: docker-up  ## Launch VNC viewer (auto-starts containers)
	@echo "Waiting for worker service to be ready..."
	@sleep 3
	@echo "Launching VNC viewer in background..."
	@(xdg-open vnc://localhost:5900 > /dev/null 2>&1 &) || echo "Could not launch VNC viewer. Please open vnc://localhost:5900 manually."
	@echo "✅ VNC viewer launched. You can continue using this terminal."

clean:  ## Clean up temporary files
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache .coverage htmlcov/ dist/ build/

# Sphinx Documentation
SPHINXOPTS    ?=
SPHINXBUILD   ?= sphinx-build
SOURCEDIR     = docs/source
BUILDDIR      = docs/build

docs:  ## Build HTML documentation
	@$(SPHINXBUILD) -M html "$(SOURCEDIR)" "$(BUILDDIR)" $(SPHINXOPTS) $(O)
	@echo "Documentation built in $(BUILDDIR)/html/index.html"

docs-clean:  ## Clean documentation build
	@$(SPHINXBUILD) -M clean "$(SOURCEDIR)" "$(BUILDDIR)" $(SPHINXOPTS) $(O)

docs-help:  ## Show Sphinx help
	@$(SPHINXBUILD) -M help "$(SOURCEDIR)" "$(BUILDDIR)" $(SPHINXOPTS) $(O)
