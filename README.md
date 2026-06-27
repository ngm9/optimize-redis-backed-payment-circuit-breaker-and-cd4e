# Task Overview

Utkrusht runs a proof-of-skills marketplace where candidates and companies pay for assessments through external payment providers. This FastAPI service simulates those payment calls and uses Redis to store circuit breaker state and provider status information. Under realistic load, several endpoints are slow because of inefficient Redis usage: `/api/providers/{provider_id}/status` almost always misses the cache due to timestamp-based keys and a 1-second TTL, causing frequent expensive status refreshes and cache stampede, while `/api/providers/popular` scans Redis with `KEYS provider_status:*` and then issues individual `GET` calls per key on every request. Circuit breaker state for each provider is split across multiple Redis keys and updated with several non-atomic operations, leading to many round-trips and inconsistent counters under concurrency.

## Objectives

- Fix the provider status cache key design — remove timestamp-embedded keys and use stable, reusable keys with appropriate TTLs to prevent cache stampede
- Replace the `KEYS`-based scan in the popular providers endpoint with efficient bulk Redis operations such as pipelines, MGET, or hash structures
- Consolidate circuit breaker state into fewer Redis keys and use atomic operations (pipelines, Lua scripts, or HINCRBY) to reduce round-trips and prevent counter inconsistency under concurrency
- Maintain existing API behavior and business logic while reducing Redis command volume and improving response times

## How to Verify

- `GET /api/providers/provider-1/status` — call repeatedly and verify the cache is being hit; use `redis-cli MONITOR` to confirm it is not issuing a fresh status lookup on every request
- `GET /api/providers/popular` — verify it no longer issues a `KEYS` command followed by individual `GET` calls; use `redis-cli MONITOR` to confirm bulk or pipeline operations instead
- `GET /api/providers/provider-1/simulate-payment?amount=100` — call multiple times in quick succession and verify circuit breaker counters increment correctly; concurrent calls should not produce inconsistent or duplicate counts
- After repeated failures, confirm the circuit breaker opens and subsequent calls return the circuit-open response without hitting the simulated provider
- Compare Redis command volume and response times before and after your changes using `redis-cli --stat` and `INFO commandstats`
- Inspect the keyspace with `KEYS 'provider_status:*'` and `KEYS 'circuit:*'` to verify key patterns are stable and not growing with each request

## Helpful Tips

- Inspect how many Redis commands each endpoint triggers by using Redis monitoring tools while you call the API repeatedly.
- Use `redis-cli` commands such as `INFO keyspace`, `INFO stats`, and `INFO commandstats` to understand hit/miss behavior and overall Redis activity.
- `MONITOR`, `SLOWLOG GET`, and `redis-cli --stat` are useful to see which commands are called most frequently and which are slow.
- Look closely at key naming patterns. Keys that embed timestamps or request-specific data often lead to low cache hit rates and large keyspaces.
- Review TTL settings and expiration behavior; very short TTLs or missing TTLs can either cause cache stampede or stale data and memory growth.
- Examine whether the same request performs many small Redis operations (multiple `GET`/`SET`/`INCR`) that could be combined to reduce network round-trips.
- Check how circuit breaker counters and state are stored and updated; non-atomic updates can create inconsistent behavior under concurrent access.
- Evaluate data structure choices: see if related values could be grouped together more efficiently or fetched in bulk.
- After making changes, compare response times and Redis metrics before and after your optimizations using the same sequence of test calls.
