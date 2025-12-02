# Development Guide

## Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- Make (optional, for convenience commands)

### Quick Start

1. **Clone and setup:**
   ```bash
   git clone <repository>
   cd crawl-project
   cp env/.env.example env/local.properties
   # Edit env/local.properties with your configuration
   ```

2. **Start services:**
   ```bash
   make docker-up
   # Or: docker compose up -d
   ```

3. **Access services:**
   - Frontend: http://localhost:8501
   - API: http://localhost:8000/docs
   - VNC: localhost:5900

## Project Structure

```
crawl-project/
├── src/                    # Source code
│   ├── common/            # Shared code
│   ├── core/              # Business logic
│   ├── services/          # API, Worker, Frontend
│   └── utils/             # Utilities
├── tests/                 # All tests
├── config/                # Configuration files
├── deploy/                # Deployment configs
├── scripts/               # Operational scripts
├── requirements/          # Dependencies
└── data/                  # Local data
```

## Development Workflow

### Running Services Locally

**API:**
```bash
conda run -n CrawlerMode uvicorn src.services.api.main:app --reload
```

**Worker:**
```bash
conda run -n CrawlerMode celery -A src.services.worker.celery_app worker --loglevel=info
```

**Frontend:**
```bash
conda run -n CrawlerMode streamlit run src/services/frontend/app.py
```

### Testing

```bash
# Run all tests
make test

# Run specific test types
make test-unit
make test-integration

# With coverage report
pytest --cov=src --cov-report=html
```

### Code Quality

```bash
# Format code
make format

# Run linters
make lint

# Type checking
mypy src/
```

## Debugging

### With VNC (Visual Browser Debugging)

1. Ensure `ENABLE_VNC=true` in env/local.properties
2. Start worker service
3. Connect VNC viewer to localhost:5900
4. Watch Playwright automation in real-time

### With debugpy (Python Debugging)

1. Attach debugger to port 5679 (worker) or 5678 (API)
2. Set breakpoints in your IDE
3. Trigger requests to hit breakpoints

### Logs

```bash
# View all logs
make docker-logs

# View specific service
docker compose logs -f worker
```

## Common Tasks

### Add New Dependency

1. Add to appropriate requirements file:
   - `requirements/base.txt` - core dependency
   - `requirements/development.txt` - dev tool
   - `requirements/production.txt` - prod optimization

2. Rebuild Docker images:
   ```bash
   make docker-build
   ```

### Create New Service Endpoint

1. Add route in `src/services/api/routers/`
2. Define schema in `src/services/api/schemas/`
3. Update tests in `tests/integration/`

### Add New Crawler Feature

1. Implement in `src/core/crawler/`
2. Add tests in `tests/unit/`
3. Update configuration in `config/crawler/`

## Environment Variables

See `env/.env.example` for all available configuration options.

### Key Variables

- `ENV`: development, staging, or production
- `ENABLE_VNC`: Enable VNC server (development only)
- `REDIS_HOST`: Redis connection
- `S3_BUCKET_NAME`: S3 bucket for results (production)

## Troubleshooting

### Docker Issues

**Container won't start:**
```bash
docker compose down
docker compose up --build
```

**Port conflicts:**
- Check ports 6379, 8000, 8501, 5900
- Update docker-compose.yml if needed

### Import Errors

Ensure `PYTHONPATH=/app` is set:
```bash
export PYTHONPATH=/app
```

### VNC Not Connecting

See [VNC Fix Walkthrough](../walkthrough.md)

## Code Style

- Follow PEP 8
- Use type hints
- Write docstrings for public functions
- Keep functions small and focused
- Use meaningful variable names

## Git Workflow

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes and commit
3. Run tests: `make test`
4. Format code: `make format`
5. Push and create PR
