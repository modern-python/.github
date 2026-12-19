# Transactional messaging

Use a transactional inbox to deduplicate consumed messages, and a transactional outbox to send events from committed database changes. This guide combines the two patterns with Kafka, PostgreSQL and FastStream.

## Run the example

The [complete application and integration tests](https://github.com/modern-python/.github/tree/main/examples/transactional_messaging) use a local PostgreSQL database and Kafka broker. Install Docker Compose and uv, then run these commands from a checkout of the organization repository.

```bash
cd examples/transactional_messaging
docker compose up -d --wait
uv run --python 3.11 pytest -v
```

The tests send an order command, persist an order and an outgoing event, relay that event to Kafka and persist a fulfillment. They also inject failures before the order commits, after the order commits, and after the relay publishes. A terminal retry scenario verifies dead-letter archival. These are controlled exceptions at the transaction and publish boundaries. They inspect the database, Kafka offsets and the actual metrics registry.

## Processing an incoming command

Use an application-level event ID that remains stable throughout redelivery and replay. Give each independent consumer operation its own inbox scope.

```python
@postgres_retry
async def create_order(self, event):
    async with self.sessions() as session, session.begin():
        if not await Inbox(session, self.inbox).claim(
            scope="create-order", message_id=event["id"],
        ):
            return
        await session.execute(insert(self.orders).values(event_id=event["id"]))
        await self.outbox.publish(event, queue="order-created", session=session)
```

The inbox marker, order and outbox row commit together. A rollback removes all three. The retry decorator surrounds the whole transaction, so each retriable failure starts with a fresh session.

The Kafka subscriber returns after the transaction commits. With the concurrent processing middleware, use manual acknowledgment policy and allow the middleware to manage offsets. On a recoverable processing failure, raise `NackMessage` to request partition replay. For permanent failures, choose a terminal handling policy before allowing the offset to advance. The example uses replay for its controlled transient failures.

## Relaying and deduplicating

The outbox subscriber publishes the stored event to Kafka. Its row is settled after the publish completes. If Kafka accepted the event but the process failed before outbox settlement, the relay can publish the same event again.

```python
@postgres_retry
async def fulfill(self, event):
    async with self.sessions() as session, session.begin():
        if await Inbox(session, self.inbox).claim(
            scope="fulfill-order", message_id=event["id"],
        ):
            await session.execute(insert(self.fulfillments).values(event_id=event["id"]))
```

The downstream transaction uses a distinct scope and the original stable ID. A duplicate Kafka record therefore leaves a single fulfillment. This applies to committed database effects while the corresponding inbox marker is retained. External effects require their own idempotency strategy.

## Failure and recovery

| Failure | Recovery |
| --- | --- |
| Order transaction rolls back | Inbox marker, order and outgoing event roll back together. |
| Order commits before offset commit | Kafka can redeliver the command; the committed marker prevents a repeated order. |
| Relay publishes before settlement | The outgoing event can appear again on Kafka; the downstream inbox deduplicates it. |
| Downstream transaction rolls back | Its marker and fulfillment roll back together; replay can perform the work. |
| Relay exhausts retry attempts | The configured dead-letter table records the terminal failure. A publish accepted before a failure can still have reached the consumer. |
| Inbox retention expires | A replay with that ID can produce a new committed effect. |

Keep inbox retention at least as long as your operational replay window. Use durable database commits and production Kafka replication settings. The example uses one broker for local development. Apply schema migrations through your service's migration tooling in production.

## Observability

Start the example application and publish an event using another terminal.

```bash
uv run --python 3.11 uvicorn app:create_app --factory --port 8000
```

```bash
echo '{"id":"order-1"}' | docker compose exec -T kafka kafka-console-producer \
  --bootstrap-server localhost:59092 --topic demo.orders
curl http://localhost:8000/metrics
```

The application shares a Prometheus registry between lite-bootstrap, the Kafka middleware, the outbox recorder and Kafka commit health gauges. The outbox recorder samples due-message age every two seconds for demonstration. Use an interval appropriate to database load in production.

Import the [example Grafana dashboard](https://github.com/modern-python/.github/blob/main/examples/transactional_messaging/dashboard.json) and select a Prometheus data source that scrapes the application's `/metrics` endpoint. For Prometheus running on the same host as the application, add this scrape configuration.

```yaml
scrape_configs:
  - job_name: transactional-messaging
    static_configs:
      - targets: ["localhost:8000"]
```

| Signal | Operational meaning |
| --- | --- |
| Oldest due message age | Claimable outbox work is waiting; excludes active leases and future retries. |
| Lag sample age | Detect stale or missing database samples separately from delivery delay. |
| Terminal failures and DLQ writes | Investigate exhausted retries and any divergence between failures and archived rows. |
| Lease losses | Investigate slow handlers or interruptions in settlement. |
| Kafka handler healthy | Processing infrastructure is running. |
| Kafka commit stalled | Commits have continuously failed for over 30 seconds; investigate broker or coordinator reachability. |

Set queue-age alert thresholds from the delivery objective. Alert separately on scrape availability and stale samples. Kafka commit stalls belong in readiness or operational alerts, since restarting healthy workers during a broker outage adds rebalances.

Stop the application and clean up the demo services with `docker compose down`.

## Library references

- [Transactional outbox](https://faststream-outbox.modern-python.org/introduction/how-it-works/)
- [Outbox observability](https://faststream-outbox.modern-python.org/usage/observability/)
- [Inbox guarantees and retention](https://github.com/modern-python/sqlalchemy-inbox#guarantees)
- [Concurrent Kafka processing](https://github.com/modern-python/faststream-concurrent-aiokafka)
- [Database retries](https://github.com/modern-python/db-retry)
- [lite-bootstrap](https://github.com/modern-python/lite-bootstrap)
