# NetPulse

NetPulse is a Python/FastAPI network-monitoring architecture exercise developed over three labs. It registers devices, tracks their saved status, records offline-transition alerts, and reports monitoring summaries. The current application persists devices and alerts in SQLite. Its probe is a deterministic simulation, not a real network check.

## Lab Guide

| Order | Lab | Main result |
| --- | --- | --- |
| 1 | [Day 1: Core Device API](#day-1-core-device-api) | Layered API, validation, status changes, and offline alerts |
| 2 | [Day 2: Monitoring Summary and Async Probes](#day-2-monitoring-summary-and-async-probes) | Aggregated monitoring data and a non-mutating asynchronous simulation |
| 3 | [Day 3: SQLite Persistence and Python Runtime](#day-3-sqlite-persistence-and-python-runtime) | Durable storage, request transactions, and a disposable CRUD demonstration |

The sections below expand the existing day-by-day notes and match the checked-in implementation, examples, tests, and screenshots. Separate original lab text files are not included in this repository; these steps document the available implementation rather than claiming to reproduce an unavailable handout. All run instructions target the current cumulative version, which includes Day 3 persistence.

## Setup and Run

Use a Python environment that supports the dependencies in [requirements.txt](requirements.txt). From the repository root on Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Select the `.venv` interpreter in VS Code. In another terminal, activate the same environment before running examples or tests. Stop the server with `Ctrl+C`.

| Address | Purpose |
| --- | --- |
| http://127.0.0.1:8000/docs | Interactive Swagger UI |
| http://127.0.0.1:8000/openapi.json | Generated OpenAPI contract |
| http://127.0.0.1:8000/health | Health response: `{"status":"ok"}` |

The database URL is `sqlite:///./netpulse.db`, relative to the working directory. Running from the repository root keeps the application database there. **Restarting the server does not clear devices or alerts.** Use unused device IDs when repeating the walkthrough; isolated tests and the CRUD example do not require deleting the application database.

### Libraries and Tools

| Library or tool | Role |
| --- | --- |
| Python and `venv` | Application runtime and isolated dependencies |
| FastAPI | Routing, dependency injection, response schemas, and API documentation |
| Pydantic 2 | Request validation and response models |
| Uvicorn | ASGI server for the application |
| SQLAlchemy 2 and SQLite | ORM mapping, sessions, transactions, and local persistence |
| pytest, HTTPX, and FastAPI `TestClient` | Service, repository, and HTTP API verification |
| Swagger UI and OpenAPI | Interactive requests and the generated API contract |
| VS Code and Git | Local development and version control |
| Python standard library | `ipaddress`, `asyncio`, `time`, `datetime`, `typing.Protocol`, `pathlib`, and `tempfile` |

## Day 1: Core Device API

### What Was Learned

- Separate HTTP handling, business rules, storage, validation, and event creation in a layered application.
- Validate device input with Pydantic and Python's `IPv4Address` parser.
- Translate business errors into meaningful HTTP responses and generate API documentation from typed routes.
- Detect a status transition instead of generating an alert for every status update.
- Test business logic independently of HTTP and database storage.

### What Was Implemented

The core API registers, lists, and retrieves devices; updates device status; lists alerts; and exposes a health check. Device types are restricted to `router`, `switch`, and `server`; status is `online` or `offline`, defaulting to `online`. Device IDs and names must be nonempty, and addresses must be valid IPv4 addresses.

Duplicate registration returns HTTP 409. Operations requiring an unknown device return HTTP 404. Invalid request data returns HTTP 422. An online-to-offline transition saves an alert with the device ID, a message, and a UTC timestamp. Initial offline registration and repeated offline updates do not create alerts; going online and then offline again creates another alert.

### Important Files

| File | Responsibility |
| --- | --- |
| [app/main.py](app/main.py) | Application factory, router registration, and domain exception handlers |
| [app/models.py](app/models.py) | Device, status-update, and alert schemas; IPv4 validation |
| [app/routes/devices.py](app/routes/devices.py) | HTTP operations and response declarations |
| [app/services/device_service.py](app/services/device_service.py) | Registration, lookup, and transition rules |
| [app/repositories/contracts.py](app/repositories/contracts.py) | `DeviceRepository` protocol defining storage operations |
| [app/repositories/device_repository.py](app/repositories/device_repository.py) | In-memory repository, still used by service tests |
| [app/events.py](app/events.py) | Offline-alert creation |
| [tests/test_device_service.py](tests/test_device_service.py) | Service rules and in-memory copy isolation |
| [tests/test_api.py](tests/test_api.py) | HTTP responses, validation, and endpoint behavior |

### Step-by-Step Approach

1. Establish the application structure under the `app` package, separating routes, services, repositories, and models.
2. Define request and response models, accepted device types and statuses, and IPv4 validation.
3. Define the repository contract and implement in-memory device and alert storage. Return copies so callers cannot mutate saved records accidentally.
4. Implement registration, listing, lookup, and status updates in `DeviceService`, including duplicate and missing-device errors.
5. Compare the old and updated statuses; call `create_offline_alert` only for an online-to-offline transition.
6. Expose the service through FastAPI routes and map domain exceptions to HTTP 409 or 404 in the application.
7. Exercise the API through Swagger UI and verify the same rules through service and API tests.

The current dependency wiring uses SQLAlchemy storage from Day 3. The in-memory implementation remains available for isolated service tests; the running API does not use it.

### Run and Verify

1. Start the server using [Setup and Run](#setup-and-run), then open `/docs`.
2. Execute `GET /health`; expect HTTP 200 and `{"status":"ok"}`.
3. In `POST /devices`, select **Try it out** and submit this body. Expect HTTP 201 and the registered device:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

4. Execute `GET /devices` and `GET /devices/RTR-101`; confirm the new record is present.
5. Execute `PATCH /devices/RTR-101/status` with `{"status":"offline"}`. Expect HTTP 200 and an offline device. In `GET /alerts`, find the new `Device RTR-101 went offline` alert.
6. Repeat that PATCH. The alert count must not increase. In a previously empty database, there is exactly one alert at this point; otherwise compare against the existing count.
7. Repeat registration with the same ID; expect HTTP 409. Try lookup or status update for a nonexistent ID; expect HTTP 404. An invalid IPv4 address, unsupported type, or unsupported status returns HTTP 422.
8. Run the core checks in another activated terminal:

```bash
python -m pytest -q tests/test_device_service.py tests/test_api.py
```

If `RTR-101` already exists, choose another unused ID and substitute it throughout the walkthrough. A restart is not a reset.

### Output and Result

A working layered device-management API with validated input, predictable errors, and transition-based alerts. This is the foundation for Day 2 aggregation and probing.

![Day 1 Swagger UI output](docs-day1-screenshot.png)

## Day 2: Monitoring Summary and Async Probes

### Connection to Day 1

Day 2 reuses the device records, repository contract, service layer, and validation rules. It adds a monitoring overview and an asynchronous demonstration without changing the saved status or alert rules.

### What Was Learned

- Aggregate device records with a loop, dictionary counters, a set of unique types, and sorting.
- Use `async`/`await` and `asyncio.sleep` to model asynchronous waiting.
- Compare sequential awaits with concurrent execution through `asyncio.gather` and measure elapsed time with `time.perf_counter`.
- Distinguish a simulated response from an actual reachability measurement.
- Use Swagger UI and the generated OpenAPI schema to inspect and verify the API contract.

### What Was Implemented

`GET /devices/summary` returns `total_devices`, `online_count`, `offline_count`, and sorted unique `device_types`. An empty repository produces zero counts and an empty type list.

`GET /devices/{device_id}/probe` first checks that the device exists, then awaits a 0.2-second simulated delay and returns `device_id`, `reachable: true`, and `simulated: true`. It always reports simulated reachability, even for an offline device, and does not update saved status or alerts. Unknown IDs return HTTP 404.

### Important Files

| File | Responsibility |
| --- | --- |
| [app/models.py](app/models.py) | `DeviceSummary` and `ProbeResponse` schemas |
| [app/services/device_service.py](app/services/device_service.py) | `get_device_summary` aggregation |
| [app/services/probe.py](app/services/probe.py) | Deterministic asynchronous probe simulation |
| [app/routes/devices.py](app/routes/devices.py) | Summary and async probe endpoints |
| [examples/async_probe_demo.py](examples/async_probe_demo.py) | Sequential and concurrent probe comparison |
| [tests/test_device_service.py](tests/test_device_service.py) | Empty/populated summaries and simulated probe checks |
| [tests/test_api.py](tests/test_api.py) | Summary/probe responses, non-mutation, and OpenAPI checks |

### Step-by-Step Approach

1. Extend the response models with summary counts, unique device types, and probe-result fields.
2. Read devices through the existing repository contract. Count each status, collect unique types in a set, and sort the types for the summary response.
3. Register `/devices/summary` before `/devices/{device_id}` so `summary` is handled as the static endpoint, not as a device ID.
4. Implement `simulate_device_probe` using `asyncio.sleep(0.2)` and an explicitly simulated result.
5. Add an async probe route that validates device existence through the service before awaiting the simulation.
6. Build a standalone example for three IDs: await them sequentially, then use `asyncio.gather`, and print both results and measured elapsed times.
7. Add checks for empty and populated summaries, sorted unique types, missing devices, and unchanged device/alert state after probing.
8. Inspect `/docs` and `/openapi.json` to verify the additional paths and declared responses.

### Run and Verify

1. Keep the API running. Use the Day 1 router and register a switch through `POST /devices`:

```json
{
  "device_id": "SW-102",
  "name": "Floor Switch",
  "device_type": "switch",
  "ip_address": "192.168.10.2",
  "status": "online"
}
```

2. Execute `GET /devices/summary`. If the database contains only the Day 1 router, now offline, and this online switch, expect:

```json
{
  "total_devices": 2,
  "online_count": 1,
  "offline_count": 1,
  "device_types": ["router", "switch"]
}
```

3. Execute `GET /devices/RTR-101/probe`; expect `{"device_id":"RTR-101","reachable":true,"simulated":true}`. Re-read the device and alerts to confirm its saved offline status and the alert count are unchanged.
4. If the example IDs already exist, use unused IDs consistently. Summary counts include every saved device, so additional data changes the totals above.
5. In another activated terminal, run the async demonstration and focused tests:

```bash
python -m examples.async_probe_demo
python -m pytest -q tests/test_device_service.py tests/test_api.py -k 'summary or probe or openapi'
```

The demo runs independently of the server and database. It prints sequential and concurrent result lists for `RTR-101`, `SW-102`, and `SRV-103`, followed by their elapsed times. Concurrent execution overlaps the three simulated waits; exact timing is machine-dependent, not a guaranteed performance result.

### Output and Result

The API now provides a monitoring summary and a demonstrably asynchronous simulation. Neither the demo nor the endpoint performs network I/O, discovers devices, or monitors them automatically.

![Day 2 Swagger UI output](docs-day2-screenshot.png)

## Day 3: SQLite Persistence and Python Runtime

### Connection to Days 1 and 2

Day 3 replaces the running API's in-memory storage with SQLite while retaining the `DeviceRepository` contract, `DeviceService` rules, existing response models, summaries, and simulated probe. Persistence changes storage and transaction handling rather than introducing a different public API.

### What Was Learned

- Map Python objects to SQLite tables with SQLAlchemy 2 declarative models.
- Separate database rows from Pydantic API models through repository conversions.
- Use session factories and FastAPI dependency injection to manage request-scoped transactions.
- Commit related changes together, roll back on failure, and close sessions reliably.
- Demonstrate create, read, update, and delete in a temporary database without adding a public delete endpoint.
- Distinguish the Python runtime, Uvicorn server, ASGI application, and synchronous database operations.

### What Was Implemented

The application creates `devices` and `alerts` tables at startup through `Base.metadata.create_all`. Device IDs are primary keys; alert rows have an auto-incrementing ID. Devices and alerts persist in the local database across sessions and application restarts.

`SQLAlchemyDeviceRepository` implements the same storage contract as the in-memory repository. `get_device_service` injects it using a function-scoped dependency. The session dependency commits successful requests, rolls back failures, and closes the session. A status change and its offline alert share one transaction. Alert timestamps are restored to UTC when SQLite returns a timezone-naive value.

### Important Files

| File | Responsibility |
| --- | --- |
| [app/db/database.py](app/db/database.py) | Database engine, session factories, and commit/rollback/close lifecycle |
| [app/db/models.py](app/db/models.py) | SQLAlchemy `Base`, `DeviceRow`, and `AlertRow` mappings |
| [app/repositories/sqlalchemy_device_repository.py](app/repositories/sqlalchemy_device_repository.py) | SQL-backed storage and response-model conversion |
| [app/dependencies.py](app/dependencies.py) | Request-session repository and service wiring |
| [app/main.py](app/main.py) | Database table creation during application lifespan |
| [examples/sqlite_crud_demo.py](examples/sqlite_crud_demo.py) | Disposable SQLite CRUD workflow |
| [tests/test_sqlalchemy_repository.py](tests/test_sqlalchemy_repository.py) | Cross-session persistence and joint rollback verification |
| [tests/test_api.py](tests/test_api.py) | API tests using isolated temporary SQLite files |
| [.gitignore](.gitignore) | Excludes generated local database and environment artifacts |

### Step-by-Step Approach

1. Include SQLAlchemy 2 in the dependencies and define an engine for `sqlite:///./netpulse.db`. The SQLite connection uses `check_same_thread=False` for the application's threaded request handling.
2. Define declarative device and alert tables with mapped columns and primary keys.
3. Create a repository implementing the existing protocol with SQLAlchemy selects, row updates, and inserts. Convert database rows back into the existing API models.
4. Create a session factory for the active engine. Add a dependency that yields a session, commits on success, rolls back on exceptions, and always closes it.
5. Wire `DeviceService` to the SQLAlchemy repository through FastAPI dependencies, keeping business rules independent of the database implementation.
6. Create missing tables in the application's startup lifespan. Keep runtime database files out of version control.
7. Retain the existing API and summary/probe behavior. Keep the in-memory repository for fast service tests.
8. Add temporary-database tests that verify a saved device survives a new session and that an injected failure rolls back both a status update and its alert.
9. Build a standalone CRUD example using `TemporaryDirectory`, explicit commits, and separate sessions. Delete its demo row through SQLAlchemy directly, then dispose the engine and clean up the temporary directory.
10. Run the API walkthrough, persistence check, CRUD demonstration, and complete test suite.

### Run and Verify

1. Start the server from the repository root using the shared setup. Startup creates the schema if it does not exist.
2. Complete the Day 1 and Day 2 walkthroughs with unused IDs. Confirm the saved device statuses, alert, and summary through Swagger UI.
3. Stop the server with `Ctrl+C`, start it again with `uvicorn app.main:app --reload`, and retrieve the same devices and alerts. Existing records should still be present; summary counts should reflect the saved statuses.
4. Run the isolated CRUD demonstration in another activated terminal. It does not need the server and does not modify the application database:

```bash
python -m examples.sqlite_crud_demo
```

Its printed output is:

```text
Create: registered DEMO-101
Read: found Demo Router (online)
Update: changed DEMO-101 to offline
Delete: removed DEMO-101 from the temporary database
```

5. Run the persistence and transaction checks, then the complete suite:

```bash
python -m pytest -q tests/test_sqlalchemy_repository.py
python -m pytest -q
```

API and SQLAlchemy repository tests create temporary SQLite databases, not the application database. Service tests use fresh in-memory repositories. The repository tests explicitly exercise cross-session persistence and rollback; the restart procedure above is the manual application-level persistence check.

### Runtime and Architecture Concepts

Python executes the application and example modules. Uvicorn serves the FastAPI ASGI application at `app.main:app`. ASGI supports async endpoints such as the probe; older WSGI interfaces do not provide the same native asynchronous request model.

Regular database routes use synchronous handlers so their SQLAlchemy operations run outside the async event loop. The async probe still performs one synchronous device lookup before awaiting its simulated wait, a deliberate small-lab limitation rather than fully asynchronous database access.

All layers run in one application process: this is a modular monolith, not a distributed monitoring system. Tables are created at startup; schema migrations are outside the current lab.

### Output and Final Result

The current lab delivers persistent devices and alerts, a transaction boundary shared by status updates and alert creation, and a safe standalone CRUD demonstration. The existing final-output screenshot below shows HTTP 200 from `/devices/summary` with two devices: one online, one offline, and the sorted types `router` and `switch`. It shows the summary response, not direct proof of restart persistence or the alert list; verify those with the steps above.

![Day 3 final output: HTTP 200 summary with two devices, one online, one offline, and router and switch types](docs-day3-screenshot.png)

## API Reference

| Method | Path | Purpose | Successful response |
| --- | --- | --- | --- |
| `POST` | `/devices` | Register a validated device | 201, device record |
| `GET` | `/devices` | List saved devices | 200, device list |
| `GET` | `/devices/summary` | Aggregate saved devices | 200, counts and unique types |
| `GET` | `/devices/{device_id}` | Retrieve a device | 200, device record |
| `PATCH` | `/devices/{device_id}/status` | Update status and create an alert on an online-to-offline transition | 200, updated device |
| `GET` | `/devices/{device_id}/probe` | Simulate reachability for an existing device | 200, simulated result |
| `GET` | `/alerts` | List saved offline alerts | 200, alert list |
| `GET` | `/health` | Check application health | 200, `{"status":"ok"}` |

There are eight HTTP operations. FastAPI generates `/openapi.json` from the routes and Pydantic models, and Swagger UI at `/docs` uses that contract. There is no public delete endpoint; deletion appears only in the standalone CRUD example.

![Full NetPulse Swagger UI showing API endpoints and schemas](docs-screenshot.png)

## Architecture

```text
HTTP request / Swagger UI
          |
FastAPI routes + Pydantic models
          |
DeviceService ----> offline-alert event
          |                 |
          +-----------------+
          |
DeviceRepository contract
          |
SQLAlchemyDeviceRepository
          |
Request-scoped session -> SQLite
```

The [app](app) package holds application code, [examples](examples) contains independently runnable demonstrations, and [tests](tests) covers service, API, and persistence behavior. The in-memory repository is an alternative implementation of the same contract used in service tests. The probe branches from its route to the asynchronous simulation after checking device existence.