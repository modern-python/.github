# Transactional messaging

Combine [sqlalchemy-inbox](https://github.com/modern-python/sqlalchemy-inbox) and
[faststream-outbox](https://faststream-outbox.modern-python.org/) to process Kafka
messages and publish events reliably.

## Consume and publish in one transaction

An order command carries a stable event ID. Claim that ID, save the order and
enqueue its event in the same PostgreSQL transaction.

```python
import dataclasses

from db_retry import Transaction, postgres_retry
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy_inbox import Inbox
from faststream_outbox import OutboxBroker


@dataclasses.dataclass(kw_only=True, frozen=True, slots=True)
class CreateOrderUseCase:
    session: AsyncSession
    transaction: Transaction
    inbox: Inbox
    outbox: OutboxBroker

    @postgres_retry
    async def __call__(self, *, event: dict[str, str]) -> None:
        async with self.transaction:
            if await self.inbox.claim(scope="orders", message_id=event["id"]):
                await self.session.execute(insert(orders).values(event_id=event["id"]))
                await self.outbox.publish(event, queue="created", session=self.session)
                await self.transaction.commit()
```

Here `orders` is the application's SQLAlchemy table. The use case receives its
dependencies in the same style as the
[Modern Python service templates](https://github.com/modern-python/litestar-sqlalchemy-template/blob/main/app/use_cases/create_deck.py).
Create a session per message from the application's database engine and pass
that same session to the transaction, inbox and use case.

```python
async with AsyncSession(engine) as session:
    use_case = CreateOrderUseCase(
        session=session,
        transaction=Transaction(session=session),
        inbox=Inbox(session, inbox_table),
        outbox=outbox,
    )
    await use_case(event=event)
```

In a template that uses modern-di, the equivalent is a cached request-scoped
session shared by the injected dependencies.

All three writes commit together. Kafka offsets can advance once the handler
returns successfully. If the command is redelivered after commit, the inbox
claim skips the duplicate.

With [concurrent Kafka processing](https://github.com/modern-python/faststream-concurrent-aiokafka),
use manual acknowledgment policy and raise `NackMessage` to request replay
on a recoverable failure. Define a terminal policy for permanent failures.

## Relay and deduplicate downstream

The outbox sends committed events to Kafka through the FastStream Kafka broker.

```python
@outbox.subscriber("created")
async def relay(event: dict[str, str]) -> None:
    await kafka.publish(event, topic="orders.created")
```

If publication succeeds but settlement fails, the relay can publish the same
event again. The downstream handler claims the original ID in its own inbox
scope, in the same transaction as its business changes.

| Failure | Outcome |
| --- | --- |
| Database rolls back | Inbox marker, order and outbox row roll back. |
| Order commits before offset commit | Redelivery skips the previously committed order. |
| Kafka publish succeeds before outbox settlement | The downstream inbox deduplicates possible repeat publication. |
| Retry budget is exhausted | The configured outbox dead-letter table preserves the failed row. |

Keep inbox markers for the full replay window. Once a marker is removed, an
old message can be processed again. External side effects require their own
idempotency strategy.

## Try it locally

The [example application](https://github.com/modern-python/.github/blob/main/examples/transactional_messaging/app.py)
uses PostgreSQL, Kafka and lite-bootstrap. Run the following in the
`examples/transactional_messaging` directory of the organization repository.

```bash
docker compose up -d --wait
uv run --script app.py
```

Send the same command twice from another terminal.

```bash
printf '%s\n' '{"id":"order-1"}' '{"id":"order-1"}' |
  docker compose exec -T kafka kafka-console-producer \
    --bootstrap-server localhost:59092 --topic orders
```

After processing, check the database.

```bash
docker compose exec postgres psql -U messaging -d messaging \
  -c 'SELECT * FROM orders; SELECT * FROM fulfillments;'
```

Both tables should contain one row for `order-1`. The demo creates tables on
startup. Use migrations and durable production infrastructure for deployed services.

## Observe delivery

The example uses [lite-bootstrap](https://github.com/modern-python/lite-bootstrap)
to expose Prometheus metrics at `http://localhost:8000/metrics`. The outbox
recorder provides queue lag and settlement metrics alongside FastStream's
broker middleware.

Use these PromQL queries for an operational dashboard.

| Signal | Query |
| --- | --- |
| Oldest due message age | `faststream_outbox_oldest_due_message_age_seconds` |
| Lag sample age | `time() - faststream_outbox_queue_lag_last_success_timestamp_seconds` |
| Terminal failures | `sum(rate(faststream_outbox_terminal_total[5m]))` |
| Dead-letter writes | `sum(rate(faststream_outbox_dlq_written_total[5m]))` |
| Kafka commit stall | `kafka_commit_stalled` |

Alert when due-message age exceeds your delivery objective and when lag
samples are stale. Investigate sustained commit stalls and terminal failures.
See the [outbox observability reference](https://faststream-outbox.modern-python.org/usage/observability/)
for more metrics and their interpretation.

Stop the app and run `docker compose down` when finished.
