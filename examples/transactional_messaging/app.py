import os
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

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
    is_kafka_handler_healthy,
    stop_concurrent_processing,
)
from faststream_outbox import ConstantRetry, OutboxBroker, make_dlq_table, make_outbox_table
from faststream_outbox.metrics.prometheus import PrometheusRecorder
from faststream_outbox.prometheus import OutboxPrometheusMiddleware
from lite_bootstrap import FastStreamBootstrapper, FastStreamConfig
from prometheus_client import CollectorRegistry, Gauge
from sqlalchemy import Column, Integer, MetaData, String, Table, insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy_inbox import Inbox, make_inbox_table


class Messaging:
    def __init__(self, database_url: str, kafka_url: str, namespace: str) -> None:
        self.metadata = MetaData()
        self.inbox = make_inbox_table(self.metadata, table_name=f"{namespace}_inbox")
        self.outbox_table = make_outbox_table(self.metadata, table_name=f"{namespace}_outbox")
        self.dlq = make_dlq_table(self.metadata, table_name=f"{namespace}_dlq")
        self.orders = Table(
            f"{namespace}_orders", self.metadata,
            Column("id", Integer, primary_key=True, autoincrement=True),
            Column("event_id", String, nullable=False),
        )
        self.fulfillments = Table(
            f"{namespace}_fulfillments", self.metadata,
            Column("id", Integer, primary_key=True, autoincrement=True),
            Column("event_id", String, nullable=False),
        )
        self.engine = create_async_engine(database_url)
        self.sessions = async_sessionmaker(self.engine)
        self.input_topic = f"{namespace}.orders"
        self.output_topic = f"{namespace}.created"
        self.input_group = f"{namespace}.order-service"
        self.output_group = f"{namespace}.fulfillment-service"
        self.registry = CollectorRegistry()
        self.kafka = KafkaBroker(kafka_url, middlewares=[KafkaConcurrentProcessingMiddleware])
        self.outbox = OutboxBroker(
            self.engine, outbox_table=self.outbox_table, dlq_table=self.dlq,
            metrics_recorder=PrometheusRecorder(
                app_name="messaging", registry=self.registry, queue_lag_interval_seconds=2, include_bus_metrics=False,
            ),
        )
        self.after_order_commit: Callable[[dict[str, str]], Awaitable[None]] | None = None
        self.after_relay_publish: Callable[[dict[str, str]], Awaitable[None]] | None = None

        @self.kafka.subscriber(
            self.input_topic, group_id=self.input_group,
            auto_offset_reset="earliest", ack_policy=AckPolicy.MANUAL,
        )
        async def create_order(event: dict[str, str]) -> None:
            try:
                await self.create_order(event)
                if self.after_order_commit:
                    await self.after_order_commit(event)
            except Exception as exc:
                raise NackMessage from exc

        @self.outbox.subscriber(
            "order-created", retry_strategy=ConstantRetry(delay_seconds=1, max_attempts=3),
        )
        async def relay(event: dict[str, str]) -> None:
            await self.kafka.publish(event, topic=self.output_topic)
            if self.after_relay_publish:
                await self.after_relay_publish(event)

        @self.kafka.subscriber(
            self.output_topic, group_id=self.output_group,
            auto_offset_reset="earliest", ack_policy=AckPolicy.MANUAL,
        )
        async def fulfill(event: dict[str, str]) -> None:
            try:
                await self.fulfill(event)
            except Exception as exc:
                raise NackMessage from exc

        Gauge("example_kafka_handler_healthy", "Kafka processing health", registry=self.registry).set_function(
            lambda: int(is_kafka_handler_healthy(self.kafka.context)),
        )
        Gauge("example_kafka_commit_stalled", "Kafka commits stalled over 30 seconds", registry=self.registry).set_function(
            lambda: int(is_kafka_commit_stalled(self.kafka.context)),
        )

        @asynccontextmanager
        async def lifespan():
            async with self.engine.begin() as connection:
                await connection.run_sync(self.metadata.create_all)
            await initialize_concurrent_processing(
                self.kafka.context, concurrency_limit=4, commit_batch_size=1,
            )
            try:
                yield
            finally:
                await stop_concurrent_processing(self.kafka.context)
                await self.engine.dispose()

        asgi = AsgiFastStream(self.kafka, self.outbox, lifespan=lifespan)
        self.bootstrapper = FastStreamBootstrapper(FastStreamConfig(
            application=asgi, service_name="messaging",
            prometheus_metrics_path="/metrics",
            prometheus_collector_registry=self.registry,
            prometheus_middleware_cls={KafkaBroker: KafkaPrometheusMiddleware, OutboxBroker: OutboxPrometheusMiddleware},
        ))
        self.app = self.bootstrapper.bootstrap()

    @postgres_retry
    async def create_order(self, event: dict[str, str]) -> None:
        async with self.sessions() as session, session.begin():
            if not await Inbox(session, self.inbox).claim(scope="create-order", message_id=event["id"]):
                return
            await session.execute(insert(self.orders).values(event_id=event["id"]))
            await self.outbox.publish(event, queue="order-created", session=session)

    @postgres_retry
    async def fulfill(self, event: dict[str, str]) -> None:
        async with self.sessions() as session, session.begin():
            if await Inbox(session, self.inbox).claim(scope="fulfill-order", message_id=event["id"]):
                await session.execute(insert(self.fulfillments).values(event_id=event["id"]))


def create_app() -> AsgiFastStream:
    return Messaging(
        os.getenv("DATABASE_URL", "postgresql+asyncpg://messaging:messaging@localhost:55432/messaging"),
        os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:59092"),
        "demo",
    ).app
