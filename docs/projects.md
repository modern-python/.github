# Project catalog

Find a template or library by the problem you want to solve. Project names link to the source repository and its README. If a separate documentation site exists, it is linked alongside the project.

## Project templates { #templates }

- [`fastapi-sqlalchemy-template`](https://github.com/modern-python/fastapi-sqlalchemy-template): Dockerized FastAPI + SQLAlchemy 2 + PostgreSQL app template with DI
- [`litestar-sqlalchemy-template`](https://github.com/modern-python/litestar-sqlalchemy-template): Dockerized Litestar + SQLAlchemy 2 + PostgreSQL app template with DI

## Dependency injection { #di }

!!! tip "Which one should I use?"

    Start new projects on [`modern-di`](https://github.com/modern-python/modern-di).
    It has a minimal core plus framework integrations, listed in
    [its docs](https://modern-di.modern-python.org/).

    [`that-depends`](https://github.com/modern-python/that-depends) is the earlier,
    async-first sibling and stays maintained. `modern-di` has migration guides
    [from `that-depends`](https://modern-di.modern-python.org/migration/from-that-depends/)
    and
    [from `dependency-injector`](https://modern-di.modern-python.org/migration/from-dependency-injector/).

- [`modern-di`](https://github.com/modern-python/modern-di): Powerful dependency-injection framework with IoC container and scopes ([Documentation](https://modern-di.modern-python.org/))
- [`that-depends`](https://github.com/modern-python/that-depends): Simple, typed dependency-injection framework for Python ([Documentation](https://that-depends.modern-python.org/))

## Microservices, HTTP & messaging { #services }

See the [transactional messaging guide](guides/transactional-messaging.md) for using faststream-outbox with sqlalchemy-inbox.

- [`lite-bootstrap`](https://github.com/modern-python/lite-bootstrap): Lightweight bootstrap for production-ready Python microservices ([Documentation](https://lite-bootstrap.modern-python.org/))
- [`httpware`](https://github.com/modern-python/httpware): Typed, resilient HTTP clients for Python, sync and async ([Documentation](https://httpware.modern-python.org/))
- [`jwks-client`](https://github.com/modern-python/jwks-client): Async JWKS client for verifying JWTs, with key caching, resilient fetching, and Litestar and FastAPI integrations
- [`faststream-redis-timers`](https://github.com/modern-python/faststream-redis-timers): FastStream integration for Redis-backed distributed timer scheduling ([Documentation](https://faststream-redis-timers.modern-python.org/))
- [`faststream-concurrent-aiokafka`](https://github.com/modern-python/faststream-concurrent-aiokafka): Concurrent message-processing middleware for FastStream + aiokafka
- [`faststream-outbox`](https://github.com/modern-python/faststream-outbox): FastStream transactional-outbox integration backed by a Postgres table ([Documentation](https://faststream-outbox.modern-python.org/))

## Utilities { #utilities }

- [`compose2pod`](https://github.com/modern-python/compose2pod): Convert a Docker Compose file into a script that runs its services as a single Podman pod
- [`db-retry`](https://github.com/modern-python/db-retry): Retry helpers for PostgreSQL / SQLAlchemy database operations
- [`eof-fixer`](https://github.com/modern-python/eof-fixer): CLI tool that ensures text files end with exactly one newline
- [`release-scope`](https://github.com/modern-python/release-scope): Collect what sits between production and the default branch across GitLab services: tags, MRs, Jira keys, failed jobs
- [`sqlalchemy-inbox`](https://github.com/modern-python/sqlalchemy-inbox): Transactional inbox ledger for SQLAlchemy asyncio on PostgreSQL
- [`semvertag`](https://github.com/modern-python/semvertag): Auto-tag GitHub & GitLab repos with semantic version tags from CI ([Documentation](https://semvertag.modern-python.org/))
