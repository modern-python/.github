# Getting started

Run a Python web service with PostgreSQL and make your first API request. Both Modern Python templates include database migrations, dependency injection, observability and tests.

## Choose a template

| Template | Choose it if you use |
| --- | --- |
| [fastapi-sqlalchemy-template](https://github.com/modern-python/fastapi-sqlalchemy-template) | FastAPI |
| [litestar-sqlalchemy-template](https://github.com/modern-python/litestar-sqlalchemy-template) | Litestar |

Both use SQLAlchemy 2, PostgreSQL, modern-di and lite-bootstrap. The steps below work with either template.

## Prerequisites

- [Git](https://git-scm.com/)
- [Docker with Docker Compose](https://docs.docker.com/compose/install/)
- [just](https://just.systems/)

Start Docker before running the commands. The application and database run in containers.

## Run the service

1. Clone the FastAPI template.

   ```bash
   git clone https://github.com/modern-python/fastapi-sqlalchemy-template.git
   cd fastapi-sqlalchemy-template
   ```

   If you chose Litestar, use these commands instead.

   ```bash
   git clone https://github.com/modern-python/litestar-sqlalchemy-template.git
   cd litestar-sqlalchemy-template
   ```

2. Build the application image and start the service.

   ```bash
   just build
   just run
   ```

   The run command starts PostgreSQL, applies Alembic migrations and starts the web application on port 8000.

3. In a second terminal, request the list of flashcard decks.

   ```bash
   curl -i http://localhost:8000/api/decks/
   ```

   You should see HTTP 200 and a JSON response with an empty `items` array on a fresh database.

4. Stop the application with Ctrl+C. From the template directory, run the tests.

   ```bash
   just test
   ```

   The test command runs the migrations and pytest inside Docker, then stops the containers. Each test case rolls back its database changes.

   To stop the containers manually, run `just down`.

## Where to go next

- Read [modern-di](https://modern-di.modern-python.org/) for containers, providers and framework integration.
- Read [lite-bootstrap](https://lite-bootstrap.modern-python.org/) to configure logging, metrics and tracing.
- Browse the [project catalog](projects.md) for messaging, HTTP clients and other libraries.

The templates contain example deck and card endpoints. Replace these with your own domain models and routes when starting your service. Authentication is intentionally omitted so you can choose the scheme your application needs.
