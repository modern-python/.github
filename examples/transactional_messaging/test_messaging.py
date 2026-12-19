import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from aiokafka import AIOKafkaConsumer, TopicPartition
from sqlalchemy import func, select

from app import Messaging


async def eventually(check):
    async with asyncio.timeout(45):
        while not await check():
            await asyncio.sleep(0.1)


@pytest.mark.parametrize("failure", ["normal", "before_commit", "after_commit", "after_publish", "terminal"])
async def test_transactional_delivery(failure, monkeypatch):
    namespace = f"example_{uuid4().hex[:12]}"
    kafka_url = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:59092")
    service = Messaging(
        os.getenv("DATABASE_URL", "postgresql+asyncpg://messaging:messaging@localhost:55432/messaging"),
        kafka_url, namespace,
    )
    attempts = 0

    async def fail_once(_event):
        nonlocal attempts
        attempts += 1
        if attempts == 1 or failure == "terminal":
            raise RuntimeError("injected failure")

    if failure == "before_commit":
        publish = service.outbox.publish

        async def fail_before_commit(*args, **kwargs):
            result = await publish(*args, **kwargs)
            await fail_once(args[0])
            return result

        monkeypatch.setattr(service.outbox, "publish", fail_before_commit)
    elif failure == "after_commit":
        service.after_order_commit = fail_once
    elif failure in ("after_publish", "terminal"):
        service.after_relay_publish = fail_once

    async def count(table):
        async with service.engine.connect() as connection:
            return await connection.scalar(select(func.count()).select_from(table))

    try:
        async with service.app.lifespan_context(), service.app:
            await service.kafka.publish({"id": "order-1"}, topic=service.input_topic, partition=0)
            async with AIOKafkaConsumer(bootstrap_servers=kafka_url, group_id=service.input_group) as observer:
                async def input_committed():
                    return await observer.committed(TopicPartition(service.input_topic, 0)) == 1

                await eventually(input_committed)

            async def settled():
                return await count(service.fulfillments) == 1 and await count(service.outbox_table) == 0

            await eventually(settled)
            expected_records = {"normal": 1, "before_commit": 1, "after_commit": 1, "after_publish": 2, "terminal": 3}[failure]
            async with AIOKafkaConsumer(bootstrap_servers=kafka_url, group_id=service.output_group) as observer:
                async def output_committed():
                    return await observer.committed(TopicPartition(service.output_topic, 0)) == expected_records

                await eventually(output_committed)
                assert (await observer.end_offsets([TopicPartition(service.output_topic, 0)]))[TopicPartition(service.output_topic, 0)] == expected_records
            assert await count(service.orders) == 1
            assert await count(service.fulfillments) == 1
            assert await count(service.inbox) == 2
            assert await count(service.dlq) == int(failure == "terminal")
            if failure != "normal":
                assert attempts >= 2
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=service.app), base_url="http://test") as client:
                response = await client.get("/metrics")
                assert response.status_code == 200
                metrics = response.text
            assert "example_kafka_handler_healthy 1.0" in metrics
            assert "example_kafka_commit_stalled 0.0" in metrics
            assert "faststream_outbox_oldest_due_message_age_seconds" in metrics
            if failure == "terminal":
                assert "faststream_outbox_dlq_written_total{" in metrics
    finally:
        service.bootstrapper.teardown()
        async with service.engine.begin() as connection:
            await connection.run_sync(service.metadata.drop_all)
        await service.engine.dispose()
