# NVVN Power Forecasting Platform

A production-ready, high-performance power load forecasting system built with Django, Django Ninja, Celery, and Machine Learning (Prophet & XGBoost).

## 🚀 Key Features

- **Automated Forecasting**: Daily predictions at 23:59 for all active states.
- **Dual Model Engine**:
  - **XGBoost**: High-precision short-term load forecasting.
  - **Prophet**: Robust long-term trend and seasonality analysis.
- **Lifecycle Management**:
  - **Auto-Cleanup**: 1-year prediction history pruning and 3-month model file maintenance.
  - **Health Monitoring**: Real-time service status checks (Database & Redis).
- **Enterprise Security**: JWT-based authentication with role-based access control (RBAC).
- **Production Optimized**: Dockerized orchestration with separate workers for training and high-frequency tasks.

## 🏗️ Architecture

The project follows a clean, modular architecture:

- **`/core`**: Central hub for shared utilities, base schemas, and global management commands.
- **`/power`**: Business logic for forecasting, ML models, and power data management.
- **`/accounts`**: User authentication, profile management, and administrative control.
- **`/config`**: System-wide settings, API routing, and Celery configuration.

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, Django 6.0.1, Django Ninja (FastAPI-like performance).
- **Database**: PostgreSQL (Primary), Redis (Task Broker & Caching).
- **Async Tasks**: Celery with Celery Beat for scheduling.
- **ML/DS**: Pandas, XGBoost, Prophet, Scikit-learn.
- **Deployment**: Docker, Docker Compose, Gunicorn, Whitenoise.

## 🚦 Getting Started

### Prerequisites
- Docker & Docker Compose
- `.env` file (see `.env.prod` for template)

### Quick Start (Production)
```bash
# Build and start services
docker-compose -f docker-compose.prod.yml up -d --build

# Run initial setup (if first time)
docker-compose exec web python manage.py migrate
docker-compose exec web python manage.py create_super_admin
docker-compose exec web python manage.py seed_states
```

## 📖 API Documentation

The platform provides a comprehensive Swagger UI for developer integration:
- **Interactive Docs**: `http://localhost:8000/api/docs`
- **Health Check**: `http://localhost:8000/api/health`
- **Database Admin (pgAdmin)**: `http://localhost:5050`

## ⚙️ Management Commands

Available via `python manage.py`:
- `create_super_admin`: Initializes the system with an administrative user.
- `seed_states`: Populates the database with default state configuration data.

---
© 2026 Tech Bihar Innovations | Production-Grade AI Solutions