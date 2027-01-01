# Intelligent Proactive ICT Maintenance Management System

## Overview

A REST API backend for monitoring ICT equipment, detecting
potential equipment problems, managing maintenance activities
and supporting proactive maintenance decisions.

## Technology Stack

- Python 3.14
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- Pydantic
- Pytest

## Implemented Modules

1. Authentication and authorization
2. User management
3. ICT asset management
4. Monitoring agent management
5. Telemetry and system event management
6. Incident management
7. Maintenance task management
8. Intelligent risk assessment and alerts
9. Reporting and historical records

## Architecture

Monitoring Agent
    -> FastAPI REST API
    -> PostgreSQL Database
    -> Analytics Worker
    -> Risk Assessments and Alerts
    -> REST API Responses

## Installation

Create and activate a virtual environment:

    python3 -m venv venv
    source venv/bin/activate

Install dependencies:

    python -m pip install -r requirements.txt

Provision a PostgreSQL database and application role.

Create a local .env file using .env.example as a template.
Replace CHANGE_ME with the actual database password.

Never commit the private .env file.

Apply database migrations:

    alembic upgrade head

Provision the initial administrator using the administrator
bootstrap script supplied in the scripts directory.

## Running the Backend

    uvicorn app.main:app --reload

Development API documentation:

    http://127.0.0.1:8000/docs

OpenAPI specification:

    http://127.0.0.1:8000/openapi.json

## Running the Analytics Worker

    python -m app.analytics.worker

For a single assessment cycle:

    python -m app.analytics.worker --once

## API Endpoint Inventory

| Module | Endpoints |
|---|---:|
| Authentication | 4 |
| User management | 4 |
| Asset management | 5 |
| Agent management and enrollment | 5 |
| Telemetry and events | 4 |
| Incident management | 5 |
| Maintenance tasks | 5 |
| Risk assessment and alerts | 5 |
| Dashboard summaries and reports | 4 |
| Total application endpoints | 41 |

Two additional service endpoints provide general service
information and database-aware health checks.

## Monitoring Intervals

- Fast telemetry: 30 seconds
- Health telemetry: 10 minutes
- Heartbeat: 60 seconds
- Offline queue retry: 30 seconds
- Analytics assessment: 60 seconds

## Security Controls

- Password hashing
- Cryptographically secure opaque tokens
- Hashed token storage
- Access and refresh token expiration
- Refresh token rotation
- Role-based authorization
- Single-use enrollment credentials
- Agent revocation
- Login rate limiting
- Request validation
- Audit logging

## Testing

Provision an isolated PostgreSQL database called
ict_maintenance_test, owned by the development application role.

Run automated tests:

    python -m pytest tests/ -v

Check dependencies:

    python -m pip check

Check database consistency:

    alembic check

Development verification results:

- 29 automated tests passed.
- 41 application endpoints implemented.
- Real-time telemetry delivery verified.
- Automatic risk assessment verified.
- 10 offline telemetry samples recovered during an outage test.

## Current Limitations

- Risk assessment currently uses explainable rule-based logic.
- Real-world predictive model accuracy is not yet established.
- Missing telemetry must be represented as unknown.
- Disk capacity and SMART collection require further validation.
- Automatic system event collection requires completion.
- Windows agent compatibility requires full validation.
- Production HTTPS and deployment hardening remain necessary.
- Login rate limiting currently uses process-local memory.

## Project Status

Core backend functionality implemented and verified in a local
development environment.

Frontend development and production deployment are outside
the scope of this backend development milestone.
