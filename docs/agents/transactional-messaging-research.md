# Transactional messaging research

## Transaction boundaries and delivery

- A database write and a publish to an independent broker have separate commit points. If the second fails after the first succeeds, consumers miss an event. If publishing precedes a database rollback, consumers may observe an event for a change that never happened. Record the event in an outbox table in the producer's transaction, then relay committed rows. [AWS transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).
- A broker confirmation and a consumer acknowledgement cover different operations. A lost publisher confirmation can cause a repeat publish. A consumer that loses its connection before acknowledging can receive the same message again. Use stable application message IDs and acknowledge only after a successful transaction. [RabbitMQ reliability guide](https://www.rabbitmq.com/docs/reliability), [consumer acknowledgements and publisher confirms](https://www.rabbitmq.com/docs/confirms).
- A durable inbox marker and the consumer's business writes belong to one local transaction. On rollback, both disappear; on a successful commit followed by redelivery, the marker prevents the business operation from repeating. This provides at-most-once committed database effects for a retained `(scope, message_id)` key. External operations have their own transaction boundary and need their own idempotency strategy or another outbox. [sqlalchemy-inbox guarantees](https://github.com/modern-python/sqlalchemy-inbox#guarantees).

## Project-specific behavior

- `OutboxBroker` delivers eligible committed rows and uses leases to recover interrupted work. A handler can finish but fail to settle its row, which can later cause another delivery. Claims and retries are at-least-once; configured retry or delivery limits can terminate processing. The optional dead-letter table preserves terminal failures, whereas the default deletes those rows. Strict ordering is not generally guaranteed with concurrent workers. [faststream-outbox architecture](https://faststream-outbox.modern-python.org/introduction/how-it-works/).
- Cross-broker relay also uses at-least-once semantics. A FastStream foreign-broker publisher decorator can forward the handler result, while the outbox row remains until settlement. This requires stable application event IDs in the forwarded payload. [faststream-outbox relay tutorial](https://faststream-outbox.modern-python.org/tutorials/add-kafka-relay/).
- `Inbox(session, table).claim(scope=..., message_id=...)` requires an open caller-owned transaction and uses PostgreSQL `INSERT ... ON CONFLICT DO NOTHING RETURNING`. Under READ COMMITTED, a competing claimant waits and proceeds only if the first rolls back. Stronger isolation may instead raise a serialization failure requiring retry of the whole transaction. [Inbox implementation](https://github.com/modern-python/sqlalchemy-inbox/blob/main/sqlalchemy_inbox/inbox.py), [sqlalchemy-inbox README](https://github.com/modern-python/sqlalchemy-inbox#guarantees).
- Inbox cleanup removes deduplication history. Choose retention that covers the operational replay and redelivery window. A message received after its marker expires is processed again. [sqlalchemy-inbox cleanup](https://github.com/modern-python/sqlalchemy-inbox#cleaning-up).

## Suggested failure scenarios for the guide

| Failure point | Recovery |
| --- | --- |
| Producer aborts before commit | Neither business write nor outbox row commits. |
| Producer commits before relay can publish | Outbox row remains for the relay. |
| Relay publishes, then dies before settlement | Message can be published again. Stable event ID allows deduplication. |
| Consumer aborts before commit | Inbox marker and business changes roll back. Redelivery can perform the work. |
| Consumer commits but dies before acknowledging | Redelivery sees the committed marker and skips the business changes. |
| Retries reach configured limits | Terminal failure, inspect configured DLQ or operational logs. |
| Duplicate arrives after marker cleanup | Consumer treats the ID as new. |

These scenarios assume durable PostgreSQL commits and appropriate broker configuration. The outbox documentation explicitly qualifies failover recovery on the promoted database containing the durable row. [faststream-outbox recovery semantics](https://faststream-outbox.modern-python.org/introduction/how-it-works/#at-least-once-delivery), [sqlalchemy-inbox guarantees](https://github.com/modern-python/sqlalchemy-inbox#guarantees).
