# Credit Approval System

A Django REST Framework application for credit approval based on historical loan data.

## Tech Stack

- **Django 4.2** + Django REST Framework
- **PostgreSQL 15** — primary database
- **Celery + Redis** — background task processing for data ingestion
- **Docker & Docker Compose** — containerized deployment

## Quick Start

Run the entire application with a single command:

```bash
docker-compose up --build
```

This starts 4 services:
- `db` — PostgreSQL database
- `redis` — Celery message broker
- `web` — Django server on http://localhost:8000
- `celery_worker` — Background worker for data ingestion

On first startup, the system automatically:
1. Runs database migrations
2. Dispatches Celery tasks to ingest `customer_data.xlsx` and `loan_data.xlsx`

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/register/` | POST | Register a new customer |
| `/api/check-eligibility/` | POST | Check loan eligibility based on credit score |
| `/api/create-loan/` | POST | Process a new loan |
| `/api/view-loan/<loan_id>/` | GET | View specific loan details |
| `/api/view-loans/<customer_id>/` | GET | View all current loans for a customer |

### Register Customer

```bash
curl -X POST http://localhost:8000/api/register/ \
  -H "Content-Type: application/json" \
  -d '{"first_name":"John","last_name":"Doe","age":30,"monthly_income":50000,"phone_number":9876543210}'
```

### Check Eligibility

```bash
curl -X POST http://localhost:8000/api/check-eligibility/ \
  -H "Content-Type: application/json" \
  -d '{"customer_id":1,"loan_amount":500000,"interest_rate":15,"tenure":24}'
```

### Create Loan

```bash
curl -X POST http://localhost:8000/api/create-loan/ \
  -H "Content-Type: application/json" \
  -d '{"customer_id":1,"loan_amount":500000,"interest_rate":15,"tenure":24}'
```

### View Loan

```bash
curl http://localhost:8000/api/view-loan/1/
```

### View All Loans for Customer

```bash
curl http://localhost:8000/api/view-loans/1/
```

## Running Tests

```bash
docker-compose exec web python manage.py test loans -v2
```

## Project Structure

```
├── docker-compose.yml
├── Dockerfile
├── entrypoint.sh
├── requirements.txt
├── manage.py
├── credit_approval/        # Django project settings
│   ├── settings.py
│   ├── celery.py
│   ├── urls.py
│   └── wsgi.py
├── loans/                  # Main application
│   ├── models.py           # Customer & Loan models
│   ├── views.py            # API views
│   ├── serializers.py      # Request/response serializers
│   ├── utils.py            # Credit score & EMI logic
│   ├── tasks.py            # Celery data ingestion tasks
│   ├── urls.py             # URL routing
│   └── tests.py            # Unit tests
├── customer_data.xlsx
└── loan_data.xlsx
```
