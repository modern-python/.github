# Transactional messaging with outbox and inbox

Suppose an order service stores an order and publishes an event for another service to process. If the database commit succeeds and the publish fails, the other service never hears about the order. Reversing the operations can leave an event for an order that never committed.

A transactional outbox records the event in the same transaction as the order. A worker delivers it later. Delivery may happen more than once, so the consumer uses a transactional inbox to ensure its database changes happen only once for a given event ID.

This guide uses [faststream-outbox](https://faststream-outbox.modern-python.org/) and [sqlalchemy-inbox](https://github.com/modern-python/sqlalchemy-inbox). You'll run a small example with PostgreSQL, send the same event twice, and see the inbox skip the duplicate.

## Transaction boundaries

| Stage | What happens |
| --- | --- |
| Producer transaction | Insert the order and enqueue its event. Commit both together. |
| Delivery | The outbox worker reads committed rows and delivers them to a handler or relays them to a broker. |
| Consumer transaction | Claim the event ID in the inbox and apply the database changes. Commit both together. |
| Settlement | Return success to acknowledge the delivery after the consumer commit. |

Each event needs a stable application-generated ID. Carry it in the payload so retries and broker relays preserve it. Generate it once for the logical event, and reuse it if the producer retries the transaction.

## Run the example

You need Python 3.11 or newer, [uv](https://docs.astral.sh/uv/) and Docker running locally. This example uses PostgreSQL as the queue, so you can test both patterns without setting up a second broker.

Create a project.

```bash
mkdir messaging-example
cd messaging-example
uv init
uv add 'faststream-outbox[asyncpg]' sqlalchemy-inbox
```

Start a disposable PostgreSQL instance.

```bash
docker run --rm -d --name messaging-postgres \
  -e POSTGRES_USER=demo -e POSTGRES_PASSWORD=demo -e POSTGRES_DB=demo \
  -p 127.0.0.1:55432:5432 postgres:17
```

Wait until PostgreSQL is ready. Repeat this command until it reports that it is accepting connections.

```bash
docker exec messaging-postgres pg_isready -U demo -d demo
```

Save the following as `app.py`. The `orders` table represents the producer's state, and `processed_orders` records a consumer's work. The latter deliberately allows multiple rows per order so the inbox is responsible for preventing duplicate effects.

```python
import asyncio
from uuid import uuid4

from faststream_outbox import OutboxBroker, make_outbox_table
from sqlalchemy import Column, Integer, MetaData, Table, func, insert, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy_inbox import Inbox, make_inbox_table

metadata = MetaData()
orders = Table("orders", metadata, Column("id", Integer, primary_key=True))
processed_orders = Table(
    "processed_orders",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("order_id", Integer, nullable=False),
)
outbox = make_outbox_table(metadata, table_name="outbox")
inbox = make_inbox_table(metadata, table_name="inbox")

engine = create_async_engine(
    "postgresql+asyncpg://demo:demo@localhost:55432/demo"
)
sessions = async_sessionmaker(engine)
broker = OutboxBroker(engine, outbox_table=outbox)


@broker.subscriber("orders")
async def process_order(event: dict) -> None:
    async with sessions() as session, session.begin():
        claimed = await Inbox(session, inbox).claim(
            scope="orders.process.v1",
            message_id=event["event_id"],
        )
        if claimed:
            await session.execute(
                insert(processed_orders).values(order_id=event["order_id"])
            )
    print("Processed" if claimed else "Skipped duplicate", event["event_id"])


async def main() -> None:
    try:
        async with engine.begin() as conn:
            await conn.run_sync(metadata.create_all)

        async with broker:
            async with sessions() as session, session.begin():
                order_id = (
                    await session.execute(insert(orders).returning(orders.c.id))
                ).scalar_one()
                event = {"event_id": str(uuid4()), "order_id": order_id}
                await broker.publish(event, queue="orders", session=session)

            # Simulate redelivery of the same event.
            async with sessions() as session, session.begin():
                await broker.publish(event, queue="orders", session=session)

            async with asyncio.timeout(15):
                while True:
                    async with sessions() as session:
                        pending = await session.scalar(
                            select(func.count()).select_from(outbox)
                        )
                        if pending == 0:
                            count = await session.scalar(
                                select(func.count())
                                .select_from(processed_orders)
                                .where(processed_orders.c.order_id == order_id)
                            )
                            assert count == 1
                            print(f"Consumer rows for order: {count}")
                            break
                    await asyncio.sleep(0.1)
    finally:
        await engine.dispose()


asyncio.run(main())
```

Run it.

```bash
uv run python app.py
```

Alongside the worker logs, expect a `Processed` message, a `Skipped duplicate` message with the same event ID, and `Consumer rows for order: 1`.

The order and first event commit together. The second publish simulates another delivery using the same event ID. The consumer transaction commits its marker and processing row together, and the duplicate sees the marker already in the inbox.

Use Alembic migrations for these tables in an application. The example uses `metadata.create_all` so it can start from an empty database.

Stop the disposable database when you're done.

```bash
docker stop messaging-postgres
```

## Relay events to another service

For separate services, keep the producer's outbox in its database and the consumer's inbox in the consumer's database. The relay can publish to Kafka, RabbitMQ or another FastStream-supported broker.

For example, the following replaces the local subscriber with a Kafka relay. Install the Kafka integration with `uv add 'faststream[kafka]'` and start the application with both brokers connected.

```python
from faststream import FastStream
from faststream.kafka import KafkaBroker

kafka = KafkaBroker("localhost:9092")
publisher = kafka.publisher("orders")


@publisher
@broker.subscriber("orders")
async def relay(event: dict) -> dict:
    return event


app = FastStream(broker, on_startup=[kafka.connect])
```

In the consumer service, register the `process_order` handler from the example on the Kafka subscriber, using its own session factory and inbox table. Let failures propagate so the broker's configured failure policy can act on them. Configure acknowledgements or offset commits so successfully processed events are acknowledged after the database transaction commits.

See the [Kafka relay tutorial](https://faststream-outbox.modern-python.org/tutorials/add-kafka-relay/) for a complete broker setup and the [relay reference](https://faststream-outbox.modern-python.org/usage/relay/) for lifecycle and header propagation.

## What happens when something fails?

| Failure | Result |
| --- | --- |
| Producer rolls back | Neither the order nor the outbox row commits. |
| Producer commits, then crashes | The committed outbox row waits for the worker. |
| Relay publishes, then crashes before settling the row | The worker can publish the same event again. |
| Consumer fails before committing | Both the inbox marker and the business writes roll back. Redelivery can perform the work again. |
| Consumer commits, then crashes before acknowledgement | Redelivery finds the marker and skips the business writes. |
| Retries reach their limit | Processing ends. A configured dead-letter table preserves the failed outbox row for inspection. |
| Duplicate arrives after inbox cleanup | The consumer treats the ID as a new event. |

The outbox uses at-least-once delivery attempts, subject to retry and delivery limits. The inbox gives at-most-once committed database effects for a retained `(scope, message_id)` key. Together they handle the failure windows above. External HTTP calls, emails and payments have their own transaction boundaries and need their own idempotency strategy.

## Production checklist

- Keep the producer write and outbox publish in the same transaction. Use a single session for the consumer claim and business writes as well.
- Use a stable scope for each logical consumer, such as `orders.process.v1`. Independent consumers need different scopes.
- Set inbox retention to cover your longest redelivery, dead-letter replay and manual backfill window. At stronger PostgreSQL isolation levels, retry the whole consumer transaction on serialization failure.
- Configure retries and dead-letter handling on both the relay and consumer. The inbox makes redelivery safe; the broker's failure policy determines whether redelivery happens. Outbox terminal failures are deleted by default unless you configure its [dead-letter table](https://faststream-outbox.modern-python.org/usage/dlq/).
- Monitor pending outbox rows, queue lag, retry counts and dead-letter growth. Decide how operators will replay failed events while preserving their IDs.
- If order matters, define ordering and concurrency requirements explicitly. Concurrent workers and retries can reorder deliveries.

## Further reading

- [Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html), AWS
- [How faststream-outbox works](https://faststream-outbox.modern-python.org/introduction/how-it-works/)
- [Outbox operations checklist](https://faststream-outbox.modern-python.org/operations/checklist/)
- [sqlalchemy-inbox guarantees and retention](https://github.com/modern-python/sqlalchemy-inbox#guarantees)
- [Consumer acknowledgements and publisher confirms](https://www.rabbitmq.com/docs/confirms), RabbitMQ
