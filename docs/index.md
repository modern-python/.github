---
title: Modern Python
hide:
  - toc
---

<div class="mp-hero" markdown>

<h1 class="mp-wordmark">
<img class="mp-logo mp-logo--light" src="assets/wordmark.svg" alt="Modern Python">
<img class="mp-logo mp-logo--dark" src="assets/wordmark-dark.svg" alt="" aria-hidden="true">
</h1>

Open-source templates and libraries for building production-ready Python
applications: web services, microservices, and the dependency injection that
wires them together.

</div>

[Get started](getting-started.md){ .md-button .md-button--primary }
[Browse projects](projects.md){ .md-button }

## Integration guides

- [Transactional messaging with outbox and inbox](guides/transactional-messaging.md)

## The stack { #stack }

Start with a web service template, or add individual libraries to an existing application.

- [Project templates](projects.md#templates) for FastAPI or Litestar, SQLAlchemy and PostgreSQL.
- [Dependency injection](projects.md#di) for wiring application components and managing their lifetimes.
- [Microservices, HTTP and messaging](projects.md#services) for observability, service calls and reliable event delivery.
- [Utilities](projects.md#utilities) for database operations, deployment and development tooling.

Every project follows our shared [standard](standard.md) and uses [uv](https://github.com/astral-sh/uv), [Ruff](https://github.com/astral-sh/ruff) and [ty](https://github.com/astral-sh/ty).

See how the repositories are set up for [coding agents](agent-ready.md).
