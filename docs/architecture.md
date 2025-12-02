# Architecture Overview

## System Design

This web crawler service follows a microservices architecture with three main services:

```mermaid
graph TB
    User[User] --> Frontend[Streamlit Frontend]
    Frontend --> API[FastAPI Backend]
    API --> Redis[(Redis)]
    Redis --> Worker[Celery Worker]
    Worker --> S3[AWS S3]
    Worker --> Playwright[Playwright Browser]
    
    subgraph "AWS ECS/Fargate"
        API
        Worker
        Frontend
    end
```

## Components

### Frontend (Streamlit)
- **Port:** 8501
- **Purpose:** User interface for submitting crawl jobs and monitoring status
- **Technology:** Streamlit
- **Dependencies:** Calls API service

### API (FastAPI)
- **Port:** 8000
- **Purpose:** REST API for job management
- **Technology:** FastAPI + Uvicorn
- **Dependencies:** Redis for task queue

### Worker (Celery)
- **Purpose:** Asynchronous task execution
- **Technology:** Celery + Playwright + Crawl4AI
- **Dependencies:** Redis, S3 (optional)
- **Features:**
  - VNC server (development only)
  - Browser automation
  - LLM-based extraction

### Broker (Redis)
- **Port:** 6379
- **Purpose:** Message broker and metadata storage
- **Technology:** Redis

## Data Flow

1. User submits crawl request via Frontend
2. Frontend calls API `/jobs/start` endpoint
3. API queues task in Redis
4. Worker picks up task from Redis
5. Worker executes crawl using Playwright
6. Results saved to S3 (production) or local storage (development)
7. Status updated in Redis
8. Frontend polls API for status updates
9. User downloads results when complete

## Deployment Architecture (AWS ECS)

### Production Setup

```
┌─────────────────────────────────────────────────┐
│                Application Load Balancer         │
└────────────┬──────────────────┬─────────────────┘
             │                  │
    ┌────────▼────────┐  ┌─────▼──────────┐
    │  API Service    │  │ Frontend Service│
    │  (ECS Fargate)  │  │  (ECS Fargate)  │
    └────────┬────────┘  └─────┬───────────┘
             │                  │
    ┌────────▼──────────────────▼─────┐
    │         Redis (ElastiCache)      │
    └────────┬─────────────────────────┘
             │
    ┌────────▼────────┐
    │  Worker Service │
    │  (ECS Fargate)  │
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │   S3 Bucket     │
    │   (Results)     │
    └─────────────────┘
```

## Security Considerations

1. **API Authentication:** Implement JWT or API keys
2. **Network Isolation:** Use VPC for all services
3. **Secrets Management:** AWS Secrets Manager for credentials
4. **VNC Access:** Disabled in production, SSH tunnel for debugging
5. **S3 Access:** Pre-signed URLs for secure downloads

## Scaling Strategy

### Horizontal Scaling
- **API:** Scale based on request count
- **Worker:** Scale based on queue depth
- **Frontend:** Scale based on concurrent users

### Resource Allocation (ECS)
- **API:** 512 CPU, 1GB RAM
- **Worker:** 1024 CPU, 2GB RAM (browser automation)
- **Frontend:** 256 CPU, 512MB RAM

## Monitoring

- **Health Checks:** `/health` endpoint on all services
- **Metrics:** Prometheus metrics exposed
- **Logging:** Structured JSON logs to CloudWatch
- **Alerts:** CloudWatch alarms for errors and performance
