# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "faststream[kafka]==0.7.9",
#     "faststream-outbox[prometheus]==1.1.0",
#     "faststream-concurrent-aiokafka==0.8.2",
#     "sqlalchemy-inbox==0.2.0",
#     "db-retry==0.9.1",
#     "sqlalchemy[asyncio]==2.1.10",
#     "asyncpg==0.32.0",
#     "lite-bootstrap[faststream-metrics,faststream-logging]==2.1.0",
#     "uvicorn==0.58.0",
# ]
# ///
import os
from contextlib import asynccontextmanager

import uvicorn
from db_retry import postgres_retry
from faststream.asgi import AsgiFastStream
from faststream.exceptions import NackMessage
from faststream.kafka import KafkaBroker
from faststream.kafka.prometheus import KafkaPrometheusMiddleware
from faststream.middlewares import AckPolicy
from faststream_concurrent_aiokafka import (
    KafkaConcurrentProcessingMiddleware,
    initialize_concurrent_processing,
    is_kafka_commit_stalled,
    stop_concurrent_processing,
)
from faststream_outbox import OutboxBroker, make_dlq_table, make_outbox_table
from faststream_outbox.metrics.prometheus import PrometheusRecorder
from faststream_outbox.prometheus import OutboxPrometheusMiddleware
from lite_bootstrap import FastStreamBootstrapper, FastStreamConfig
from prometheus_client import REGISTRY, Gauge
from sqlalchemy import Column, Integer, MetaData, String, Table, insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy_inbox import Inbox, make_inbox_table

metadata = MetaData()
inbox = make_inbox_table(metadata)
outbox_table = make_outbox_table(metadata)
dlq = make_dlq_table(metadata)
orders = Table(
    "orders", metadata, Column("id", Integer, primary_key=True),
    Column("event_id", String, nullable=False),
)
fulfillments = Table(
    "fulfillments", metadata, Column("id", Integer, primary_key=True),
    Column("event_id", String, nullable=False),
)

engine = create_async_engine(
    os.getenv("DATABASE_URL", "postgresql+asyncpg://messaging:messaging@localhost:55432/messaging"),
)
sessions = async_sessionmaker(engine)
kafka = KafkaBroker(
    os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:59092"),
    middlewares=[KafkaConcurrentProcessingMiddleware],
)
outbox = OutboxBroker(
    engine,
    outbox_table=outbox_table,
    dlq_table=dlq,
    metrics_recorder=PrometheusRecorder(
        app_name="orders", registry=REGISTRY, include_bus_metrics=False, queue_lag_interval_seconds=10,
    ),
)


@postgres_retry
async def save_order(event: dict[str, str]) -> None:
    async with sessions() as session, session.begin():
        if await Inbox(session, inbox).claim(scope="orders", message_id=event["id"]):
            await session.execute(insert(orders).values(event_id=event["id"]))
            await outbox.publish(event, queue="created", session=session)


@kafka.subscriber(
    "orders", group_id="orders", auto_offset_reset="earliest", ack_policy=AckPolicy.MANUAL,
)
async def create_order(event: dict[str, str]) -> None:
    try:
        await save_order(event)
    except Exception as exc:
        raise NackMessage from exc


@outbox.subscriber("created")
async def relay(event: dict[str, str]) -> None:
    await kafka.publish(event, topic="orders.created")


@postgres_retry
async def save_fulfillment(event: dict[str, str]) -> None:
    async with sessions() as session, session.begin():
        if await Inbox(session, inbox).claim(scope="fulfillment", message_id=event["id"]):
            await session.execute(insert(fulfillments).values(event_id=event["id"]))


@kafka.subscriber(
    "orders.created", group_id="fulfillment", auto_offset_reset="earliest", ack_policy=AckPolicy.MANUAL,
)
async def fulfill(event: dict[str, str]) -> None:
    try:
        await save_fulfillment(event)
    except Exception as exc:
        raise NackMessage from exc


@asynccontextmanager
async def lifespan():
    async with engine.begin() as connection:
        await connection.run_sync(metadata.create_all)
    await initialize_concurrent_processing(kafka.context, commit_batch_size=1)
    try:
        yield
    finally:
        await stop_concurrent_processing(kafka.context)
        await engine.dispose()


Gauge("kafka_commit_stalled", "Kafka commits stalled over 30 seconds").set_function(
    lambda: int(is_kafka_commit_stalled(kafka.context)),
)

app = FastStreamBootstrapper(
    FastStreamConfig(
        application=AsgiFastStream(kafka, outbox, lifespan=lifespan),
        service_name="orders",
        prometheus_metrics_path="/metrics",
        prometheus_middleware_cls={
            KafkaBroker: KafkaPrometheusMiddleware,
            OutboxBroker: OutboxPrometheusMiddleware,
        },
    ),
).bootstrap()

if __name__ == "__main__":
    uvicorn.run(app, port=8000)
