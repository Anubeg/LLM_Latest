# LLM-Powered Smart Web Crawler

A production-ready web crawler that extracts structured product data from e-commerce websites using AI (LLM). Built for scalability with microservices architecture and Docker containerization.

## What Does This Do?

This crawler:

1. **Crawls** product pages from websites (MISUMI, NSK, etc.)
2. **Extracts** structured data (specs, prices, descriptions) using AI
3. **Saves** results to Excel files with proper categorization
4. **Runs** in Docker containers for easy deployment

Perfect for extracting product catalogs, technical specifications, and pricing data at scale.

---

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Git

### 1. Clone & Setup

```bash
git clone <https://github.com/msm-gateway-ndf-org/ndf-web-crawler-llm-api.git>
cd crawl-project

# Copy environment template
cp env/.env.example env/local.properties

# Edit env/local.properties with your API keys
nano env/local.properties  # Add AZURE_OPENAI_API_KEY, etc.
```

### 2. Start Services

Use the provided `Makefile` shortcuts for a smoother experience:

```bash
make docker-up      # Start all services (detached mode)
make docker-logs    # View logs from all services
make debug-view     # Launch VNC viewer to see the browser
```

### 3. Access the Application

- **Frontend (UI):** http://localhost:8501
- **API Docs:** http://localhost:8000/docs
- **VNC (Browser View):** Connect VNC client to `localhost:5900`

### 4. Run a Crawl

1. Open http://localhost:8501 in browser
2. Select brand (MISUMI, NSK, etc.)
3. Enter start URL and crawl depth
4. Click "START CRAWL"
5. Monitor progress in real-time
6. Download results when complete

---

## Project Structure

A detailed breakdown of the codebase organization:

```
crawl-project/
├── src/                           # Source Code
│   ├── services/                  # Microservices (Docker Containers)
│   │   ├── api/                   # Backend API Service
│   │   │   ├── main.py            # FastAPI entry point & endpoints
│   │   │   └── schemas.py         # API request/response models
│   │   ├── worker/                # Background Worker Service
│   │   │   ├── celery_app.py      # Celery app configuration
│   │   │   └── tasks.py           # Async task definitions (crawl jobs)
│   │   └── frontend/              # User Interface Service
│   │       └── app.py             # Streamlit dashboard code
│   │
│   ├── core/                      # Core Business Logic
│   │   ├── crawler/               # Crawling Engine
│   │   │   ├── crawler.py         # Main crawler logic (Playwright)
│   │   │   └── processors/        # Pagination & concurrency logic
│   │   ├── extraction/            # AI Extraction
│   │   │   ├── extractor.py       # LLM integration (Azure OpenAI)
│   │   │   └── prompt_configs.py  # Prompt management
│   │   └── storage/               # Data Persistence (Future)
│   │
│   ├── utils/                     # Shared Utilities
│   │   ├── config_loader.py       # YAML config reader
│   │   ├── excel_writer.py        # Excel report generator
│   │   └── extraction_pipeline.py # Orchestrates Crawl -> Extract -> Save
│   │
│   └── common/                    # Shared Data Structures
│       └── models.py              # Pydantic models used across services
│
├── config/                        # Configuration
│   ├── crawler/                   # Website Settings
│   │   ├── developer_config_*.yaml # Brand-specific settings (URLs, selectors)
│   │   └── logging.yaml           # Logging configuration
│   └── prompts/                   # AI Instructions
│       └── default_prompt_*.yaml  # LLM prompts for each brand
│
├── deploy/                        # Infrastructure
│   └── docker/                    # Docker Configuration
│       ├── Dockerfile.api         # API container definition
│       ├── Dockerfile.worker      # Worker container definition
│       └── Dockerfile.frontend    # Frontend container definition
│
├── scripts/                       # Operational Scripts
│   └── entrypoint-worker.sh       # Startup script for worker (VNC + Celery)
│
├── requirements/                  # Dependencies
│   ├── base.txt                   # Core libraries (FastAPI, Celery, etc.)
│   ├── development.txt            # Dev tools (pytest, debugpy)
│   └── production.txt             # Prod-specific deps
│
├── data/                          # Data Storage (Git-ignored)
│   ├── results/                   # Generated Excel/JSON files
│   └── logs/                      # Application log files
│
├── docs/                          # Documentation
│   ├── architecture.md            # System design & diagrams
│   └── development.md             # Developer setup guide
│
├── docker-compose.yml             # Main service orchestration config
├── docker-compose.override.yml    # Development overrides (hot-reload, ports)
├── Makefile                       # Shortcut commands (make up, make logs)
└── env/                           # Environment Configurations
    ├── dev.properties             # Dev settings
    ├── prod.properties            # Prod settings
    ├── stage.properties           # Staging settings
    ├── local.properties           # Local settings (git-ignored)
    └── .env.example               # Template
```

---

## Architecture

### Services

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│     API      │────▶│    Worker    │
│  (Streamlit) │     │  (FastAPI)   │     │   (Celery)   │
│ Port: 8501   │     │ Port: 8000   │     │ Port: 5900   │
└──────────────┘     └──────────────┘     └──────────────┘
                            │                     │
                            ▼                     ▼
                     ┌──────────────┐     ┌──────────────┐
                     │    Redis     │     │   Crawl4AI   │
                     │  (Message    │     │ (Playwright) │
                     │   Broker)    │     │              │
                     └──────────────┘     └──────────────┘
```

### Workflow

1. **Frontend** submits crawl job to API
2. **API** validates request and queues task
3. **Worker** picks up task from Redis queue
4. **Crawler** uses Crawl4AI (via Playwright) to navigate pages
5. **Extractor** sends HTML to LLM for data extraction
6. **Storage** saves results to Excel files
7. **Frontend** displays progress and results

---

## Common Commands

### Service Management

```bash
# Start all services
make docker-up

# Stop all services
make docker-down

# View logs
make docker-logs

# Rebuild after code changes
make docker-build
```

### Documentation

```bash
# Build HTML documentation
make docs

# Clean build artifacts
make docs-clean

# Show Sphinx help
make docs-help
```

### Testing
```bash
# Run all tests locally (requires venv)
make test

# Run all tests inside Docker container
make docker-test

# Run unit tests inside Docker container
make docker-test-unit

# Run integration tests inside Docker container
make docker-test-integration
```

### Development

```bash
# Enter a running container
docker compose exec worker bash
docker compose exec api bash

# Run tests
make test           # Run locally (requires venv)
make docker-test    # Run inside Docker container

# Format code
make format

# Check API health
curl http://localhost:8000/health
```

### Debugging

```bash
# Connect to VNC to see browser
# Use VNC client: localhost:5900

# Enable debug mode in env/local.properties
ENABLE_VNC=true

# Check worker is processing
docker compose logs worker | grep -i "celery\|ready"
```

---

## Configuration

### Environment Variables

We store environment templates in the `env/` directory:

1. **`env/dev.properties`**: For local testing. Enables VNC and debug logging.
2. **`env/prod.properties`**: For deployment. Disables VNC, optimizes performance.
3. **`env/stage.properties`**: For staging environment. Balanced settings for testing.

**To use:**

```bash
# For Development
cp env/dev.properties env/local.properties

# For Production
cp env/prod.properties env/local.properties

# For Staging
cp env/stage.properties env/local.properties
```

**Key Variables:**

```bash
# Required
AZURE_OPENAI_API_KEY=your-key-here
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/

# Optional
USE_REDIS=true
ENABLE_VNC=true              # Set false in production
```

### Crawler Configuration (config/crawler/)

Each website has its own YAML config:

- `developer_config_misumi.yaml` - MISUMI website
- `developer_config_nsk.yaml` - NSK website

Example:

```yaml
system:
  results_dir: /app/data/results
  s3_bucket_name: my-bucket  # Optional

crawler:
  max_concurrent_pages: 5
  page_timeout: 30000
  
browser:
  headless: true
  user_agent: "Mozilla/5.0..."
```

### LLM Prompts (config/prompts/)

Customize data extraction:

- `default_prompt_misumi.yaml` - MISUMI extraction
- `default_prompt_nsk.yaml` - NSK extraction

---

## Output

### Results Location

- **Docker:** `/app/data/results/`
- **Host:** `data/results/`

### File Structure

```
data/results/
├── Ball_Bearings/
│   ├── Deep_Groove/
│   │   ├── product_series_1.xlsx     # Excel with specs
│   │   └── extraction_log.xlsx       # Processing log
│   └── ...
├── Machine_Keys/
│   └── ...
```

### Excel Format

Each Excel file contains:

- **Sheet 1:** Product specifications (SKUs, dimensions, materials, etc.)
- **Columns:** Auto-detected from extracted data
- **Images:** Embedded product images (if available)

---

## Troubleshooting

### Services Won't Start

```bash
# Check logs
docker compose logs

# Rebuild images
docker compose down
docker compose build --no-cache
docker compose up -d
```

### Worker Not Processing Jobs

```bash
# Check worker logs
docker compose logs worker --tail=50

# Verify Celery is ready
docker compose logs worker | grep "ready"

# Check Redis connection
docker compose exec worker redis-cli -h redis ping
```

### VNC Not Connecting

```bash
# Verify VNC is enabled
docker compose exec worker env | grep ENABLE_VNC

# Check port is exposed
docker compose ps | grep 5900

# View VNC logs
docker compose logs worker | grep vnc
```

### Import Errors

```bash
# Restart services after code changes
docker compose restart worker api

# If persistent, rebuild
docker compose up --build -d
```

---

## Production Deployment

### AWS ECS/Fargate (Recommended)

1. Use `deploy/docker/` Dockerfiles
2. Push images to ECR
3. Create ECS task definitions
4. Deploy services to ECS cluster
5. Use EFS for shared storage
6. Set environment variables in ECS

### Security Checklist

- [ ] Set `ENABLE_VNC=false`
- [ ] Use IAM roles for AWS credentials
- [ ] Store secrets in AWS Secrets Manager
- [ ] Enable HTTPS on API
- [ ] Use VPC with private subnets
- [ ] Enable CloudWatch logging

---

## Team Guide

### For Developers

- **Code:** All source in `src/`
- **Tests:** Add to `tests/`
- **Docs:** Update in `docs/`
- **Hot Reload:** Code changes auto-reload in dev mode
- **Prompts:** Edit in `config/prompts/`
- **Test Extraction:** Use frontend to run single URLs
- **Results:** Check `data/results/` for Excel files

### For DevOps

- **Docker:** All configs in `deploy/docker/`
- **Orchestration:** `docker-compose.yml`
- **Scripts:** Operational scripts in `scripts/`
- **Monitoring:** Check logs with `docker compose logs`

---

## Additional Documentation

- **Architecture Guide:** `docs/architecture.md`
- **Development Setup:** `docs/development.md`
- **Task Tracking:** `.gemini/antigravity/brain/.../task.md`

---

## Contributing

1. Create feature branch
2. Make changes
3. Test locally with `docker compose up --build`
4. Submit pull request

---

## License

[Your License Here]

---

## Support

For issues or questions:

- Check troubleshooting section above
- Review `docs/` for detailed guides
- Check existing issues
- Create new issue with logs

---

**Built with:** Python, FastAPI, Celery, Playwright, Streamlit, Docker, Redis, Azure OpenAI
