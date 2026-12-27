# Tomato Live

**A scalable food-ordering and real-time delivery tracking backend.**

Tomato Live is a backend application built with FastAPI, PostgreSQL, and Redis. It provides APIs for managing food orders, authentication, order lifecycle transitions, rider assignment, and delivery tracking.

The system is designed with reliability, concurrency safety, idempotency, and scalability in mind.

---

## Key Features

- **Authentication & Authorization:** JWT-based authentication and role-based access control.
- **Order Management:** Create, retrieve, and manage food orders.
- **Order State Machine:** Controlled order lifecycle with validated state transitions.
- **Idempotency:** Prevent duplicate order creation during repeated client requests.
- **PostgreSQL Integration:** Reliable persistent data storage.
- **Redis Integration:** Fast access to temporary and frequently changing data.
- **Background Processing:** Independent execution of asynchronous operations.
- **Sweeper Processes:** Detection and handling of expired or stale operations.
- **Automated Testing:** API and business logic testing with Pytest.

---

## System Architecture

Tomato Live follows a component-based backend architecture.

```mermaid
flowchart TB
    CLIENT["Client Applications<br/>API Endpoints"]

    API["FastAPI Server"]

    REDIS[("Redis")]
    DB[("PostgreSQL")]

    WORKERS["Background Workers"]
    SWEEPERS["Sweepers"]

    CLIENT --> API
    API <--> REDIS
    API <--> DB

    WORKERS -.-> REDIS
    WORKERS -.-> DB

    SWEEPERS -.-> REDIS
    SWEEPERS -.-> DB
```

### Architecture Components

| Component | Responsibility |
|---|---|
| Client | Communicates through REST API endpoints |
| FastAPI | Handles requests, validation, and business logic |
| PostgreSQL | Persistent storage and transactional operations |
| Redis | Temporary state and frequently changing data |
| Background Workers | Execute asynchronous tasks |
| Sweepers | Handle expired, stale, and incomplete operations |

For more details, see [architecture.md](architecture.md).

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API framework |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and database interaction |
| Alembic | Database migrations |
| Redis | In-memory data store |
| Pydantic | Data validation |
| JWT | Authentication |
| Pytest | Automated testing |
| Render | Deployment infrastructure |

---

##  Project Structure

```text
tomato-live/
│
├── app/
│   ├── api/
│   │   └── endpoints/
│   │
│   ├── core/
│   │
│   ├── db/
│   │   └── models/
│   │
│   ├── services/
│   │
│   ├── config.py
│   └── main.py
│
├── tests/
│
├── alembic/
│
├── architecture.md
├── README.md
├── alembic.ini
├── requirements.txt
└── .env.example
```

*Note: This is a high-level illustrative structure. Adjust it to match the actual repository.*

---

## Getting Started

### Prerequisites

Install the following before running the application:

- Python 3.10+
- PostgreSQL
- Redis
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Gitanuj993/tomato-live
cd tomato-live
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it:

**Windows PowerShell**

```powershell
.\venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root.
Copy the snippet from `.env.example`

```env
DATABASE_URL=your_postgresql_database_url
REDIS_URL=your_redis_connection_url
SECRET_KEY=your_secret_key
```

Add any additional variables required by the application configuration.

Never commit actual credentials or secret keys to GitHub.

### 5. Run Database Migrations

```bash
alembic upgrade head
```

### 6. Start the Development Server

```bash
python -m uvicorn app.main:app --reload
```

The API should be available at:

```text
http://localhost:8000
```

---

## API Documentation

Tomato Live uses FastAPI's automatic OpenAPI documentation.
Once the application is running:
Use Swagger UI to explore endpoints, inspect request schemas, and test API operations.

---

## Testing

The project uses Pytest for automated testing.

Run the complete test suite:

```bash
pytest
```

Run tests with verbose output:

```bash
pytest -v
```

Run a specific test file:

```bash
pytest tests/test_orders.py -v
```

---

## Suggested Deployment

The backend is deployed using Render.

The deployment architecture uses:

- Render Web Service for the FastAPI application.
- PostgreSQL for persistent storage.
- Redis for temporary operational data.
- Background workers and sweepers where configured.

Application configuration and credentials are supplied through environment variables.

---

**Built with Python, FastAPI, PostgreSQL, and Redis.**