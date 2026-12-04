# NetPulse

NetPulse is a Python/FastAPI network-monitoring architecture exercise developed through incremental labs. It registers devices, tracks their saved status, records offline-transition alerts, and reports monitoring summaries and SQL analytics. The current application persists devices, alerts, and users in SQLite. Its probe is a deterministic simulation, not a real network check.

## Lab Guide

| Order | Lab | Main result |
| --- | --- | --- |
| 1 | [Day 1: Core Device API](#day-1-core-device-api) | Layered API, validation, status changes, and offline alerts |
| 2 | [Day 2: Monitoring Summary and Async Probes](#day-2-monitoring-summary-and-async-probes) | Aggregated monitoring data and a non-mutating asynchronous simulation |
| 3 | [Day 3: SQLite Persistence and Python Runtime](#day-3-sqlite-persistence-and-python-runtime) | Durable storage, request transactions, and a disposable CRUD demonstration |
| 4 | [Day 4: Structured Logging and Request Tracing](#day-4-structured-logging-and-request-tracing) | Safe JSON events and one validated request ID across the HTTP lifecycle |
| 5 | [Day 5: Advanced Device Listing and SQLite Seeding](#day-5-advanced-device-listing-and-sqlite-seeding) | Searchable, paginated API results and repeatable demo records |
| 6 | [Day 6: React Device Registration and Filters](#day-6-react-device-registration-and-filters) | Dashboard registration plus API-backed search and filters |
| 7 | [Day 7: Advanced SQLite Analytics](#day-7-advanced-sqlite-analytics) | SQL aggregation, alert demonstrations, and dashboard analytics |
| 8 | [Hands-on 8: Django Fundamentals and Admin](Hands-on-8/README.md) | Independent Django ORM, Admin, and template-based dashboard |
| 9 | [Day 9: Authentication and Secure Coding](#day-9-authentication-and-secure-coding) | JWT login, role-based permissions, and secure local demo accounts |

The sections below expand the existing day-by-day notes and match the checked-in implementation, examples, tests, and screenshots. Earlier API walkthroughs now require an admin token for writes and a valid token for reads; see Day 9.

## Setup and Run

Use a Python environment that supports the dependencies in [requirements.txt](requirements.txt). From the repository root on Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

Select the `.venv` interpreter in VS Code. In another terminal, activate the same environment before running examples or tests. Stop the server with `Ctrl+C`.

| Address | Purpose |
| --- | --- |
| http://127.0.0.1:8001/docs | Interactive Swagger UI |
| http://127.0.0.1:8001/openapi.json | Generated OpenAPI contract |
| http://127.0.0.1:8001/health | Health response: `{"status":"ok"}` |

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
| structlog | Context-aware structured JSON application events and redaction |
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

## Day 4: Structured Logging and Request Tracing

### Connection to Days 1–3

Day 4 adds observability around the existing FastAPI lifecycle without changing its public routes, Pydantic schemas, SQLite persistence, repository contract, or transaction boundary. A request ID is validated or generated at the HTTP boundary, bound to structlog context, and returned in the `X-Request-ID` response header.

### What Was Learned

- Emit machine-readable JSON events with stable `event`, `level`, and ISO-8601 `timestamp` fields.
- Use context variables to correlate route, service, and request-completion events without passing request IDs through function parameters.
- Distinguish a `request_id`, which identifies one HTTP request, from a `device_id`, which identifies a saved business entity and can appear across many requests.
- Log expected domain failures at WARNING and unexpected failures at ERROR while keeping raw exception messages and request bodies out of event fields.
- Treat field redaction as a last-resort safety net; developers must still avoid logging complete bodies, personal data, nested sensitive structures, credentials, or connection URLs.

### What Was Implemented

Application events are emitted as one JSON object per line. Uvicorn startup and access messages remain under Uvicorn's handlers and may stay plain text. Logging configuration is idempotent and adds a handler only to the `netpulse` logger hierarchy.

The middleware accepts `X-Request-ID` only when it is 1–64 ASCII letters, digits, underscores, or hyphens; an invalid or absent value is replaced with `uuid.uuid4().hex`. It clears context before and after each request, binds the ID during handling, measures elapsed time with `time.perf_counter()`, and logs `request_completed` with method, route template, status code, and `duration_ms`. Query strings and request bodies are not included.

Successful workflow events are `device_registration_requested`, `device_registered`, `device_status_changed`, and `offline_alert_created`. A successful online-to-offline transition logs one alert event; repeating the offline update does not create another alert. Handled 404 and 409 domain errors each produce one WARNING with an error type and a validated/sanitized device ID. Unexpected errors log the exception type and stack-frame metadata, then continue through FastAPI's error handling.

Before JSON rendering, exact case-insensitive fields `password`, `token`, `api_key`, `authorization`, and `secret` are replaced with `***`. This processor does not inspect nested objects or arbitrary message text, so safe logging practices remain mandatory.

Example correlated events for one status update (timestamps and durations vary):

```json
{"device_id":"RTR-401","status":"offline","event":"device_status_changed","request_id":"lab-trace-401","level":"info","timestamp":"2026-01-01T12:00:00Z"}
{"device_id":"RTR-401","event":"offline_alert_created","request_id":"lab-trace-401","level":"info","timestamp":"2026-01-01T12:00:00Z"}
{"method":"PATCH","path":"/devices/{device_id}/status","status_code":200,"duration_ms":8.2,"event":"request_completed","request_id":"lab-trace-401","level":"info","timestamp":"2026-01-01T12:00:00Z"}
```

### Important Files

| File | Responsibility |
| --- | --- |
| [app/logging_config.py](app/logging_config.py) | Idempotent JSON logging, ISO timestamps, safe identifier handling, and sensitive-field redaction |
| [app/main.py](app/main.py) | Request-ID middleware, request completion, and safe domain/unexpected error handling |
| [app/routes/devices.py](app/routes/devices.py) | Device registration request event |
| [app/services/device_service.py](app/services/device_service.py) | Successful registration, status-change, and offline-alert events |
| [tests/test_api.py](tests/test_api.py) | Request ID, JSON fields, correlation, error logging, redaction, and isolated SQLite checks |
| [requirements.txt](requirements.txt) | structlog runtime dependency |

### Step-by-Step Approach

1. Add structlog and configure it once with standard logging integration, context-variable merging, log level, ISO timestamp, redaction, and a final JSON renderer.
2. Keep the application logger under the `netpulse` namespace so its JSON handler does not replace Uvicorn's logging handlers.
3. Validate or generate one request ID in middleware, bind it to context, and echo it in the response header. Do not generate IDs in the route, service, or repository.
4. Emit route and service events only at meaningful workflow points; retain the existing service and repository boundaries.
5. Log handled domain errors once in their existing exception handlers. Log unexpected failures without raw exception text and re-raise them for FastAPI's error handling.
6. Add temporary-database `TestClient` checks for supplied, generated, and invalid IDs; the existing `create_app(test_engine)` setup ensures these checks never use `netpulse.db`.
7. Test the final rendered JSON for required fields and masked fake credentials, then verify online-to-offline still creates exactly one persisted alert.

### Run and Verify

1. Install the declared dependencies and run the complete suite from an activated virtual environment:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

2. Start the server from the repository root and open `/docs`:

```bash
python -m uvicorn app.main:app --reload
```

3. Use a fresh device ID, such as `RTR-401`, for registration. Submit a PATCH from online to offline with `X-Request-ID: lab-trace-401`; the response must return the same header.
4. Search the console for `lab-trace-401`. Confirm that `device_status_changed`, `offline_alert_created`, and `request_completed` share the ID. Repeat the PATCH and confirm the alert count does not increase.
5. Request an unknown device with a safe request ID. Confirm HTTP 404, one `device_not_found` WARNING, and one `request_completed` event with status 404. The test suite also checks that a fake token is masked and an unexpected exception's raw message is absent.

If the shell has `python3` but not `python`, use the same commands with `python3`, or activate the project virtual environment first. Example custom-header commands for Bash and PowerShell are included in the lab walkthrough; Swagger UI may not expose arbitrary request headers.

### Runtime and Architecture Concepts

`request_id` correlates one HTTP request from middleware through route/service events and its completion record. `device_id` names a persistent device and is not a request correlation key. INFO is used for successful business events and completion, WARNING for handled 404/409 domain failures, and ERROR for unexpected exceptions.

NetPulse still uses synchronous SQLAlchemy sessions for regular database operations while running as an ASGI application. The request ID and JSON logging do not make those database calls asynchronous; the existing synchronous-session/ASGI trade-off remains unchanged. This lab does not add OpenTelemetry, cloud monitoring, or new API endpoints.

### Output and Final Result

NetPulse now has searchable, redacted JSON application events and one validated request ID per HTTP lifecycle. The existing API, SQLite data, transaction behavior, summaries, probes, and online-to-offline alert rule remain in place.

![Day 4 live health response and matching JSON request-completion event sharing one request ID](docs-day4-screenshot.png)

## Day 5: Advanced Device Listing and SQLite Seeding

### Connection to Days 1–4

Day 5 extends the existing `/devices` list operation and adds repeatable demonstration data. It retains the required `device_id` API field, repository contract, request-scoped SQLite transactions, request tracing, and all existing routes and response schemas.

### What Was Learned

- Add validated query parameters without changing a route's response model or path.
- Apply filters before deterministic sorting and pagination so pages are repeatable.
- Make a database seed safe to run more than once by checking stable unique fields and never replacing existing rows.
- Test seed behavior against a temporary SQLite database while leaving the application's persistent database intact.

### What Was Implemented

`GET /devices` continues to return a JSON list and now accepts optional `status`, `device_type`, `search`, `limit`, and `offset` query parameters. Search is case-insensitive across device ID, name, type, and IP address. Results are filtered, sorted by `device_id`, then paginated. With neither pagination parameter, all matches are returned. `limit` must be 1–100 and `offset` must be nonnegative; with an offset and no limit, the default page size is 20. Invalid pagination returns HTTP 422.

The seed script adds the lab's 15 devices using deterministic IDs because the existing API model requires `device_id` at creation. It skips records matching a seed ID, name, or IP address, reports inserted/skipped counts, and does not update or delete existing devices. The local database had two records before seeding; after the two requested runs it contained 17 devices (12 online, 5 offline). Day 6 verification then added `RTR-106`, so the current database contains 18 devices (13 online, 5 offline).

The React/Vite dashboard fetches the real `/devices` response through the Vite development proxy. It calculates total, online, and offline counts from the returned records and renders a device table with string-safe IDs. Loading, empty, API error, and refresh states are included. The starter frontend was absent from this checkout, so a minimal React + TypeScript + Vite app was added for this capstone. No sample records are hardcoded into the UI.

### Important Files

| File | Responsibility |
| --- | --- |
| [app/routes/devices.py](app/routes/devices.py) | Query parameter validation and offset-only default page size |
| [app/services/device_service.py](app/services/device_service.py) | Filtering, case-insensitive search, ID sorting, and pagination |
| [scripts/seed_devices.py](scripts/seed_devices.py) | Idempotent insertion of the 15 specified demo devices |
| [frontend/src/App.tsx](frontend/src/App.tsx) | API-backed summary cards, device inventory table, and user-visible loading/error/empty states |
| [frontend/src/api.ts](frontend/src/api.ts) | Typed device contract and `/devices` fetch helper |
| [frontend/vite.config.ts](frontend/vite.config.ts) | Development proxy from `/devices` to FastAPI on port 8001 |
| [tests/test_api.py](tests/test_api.py) | List filtering, ordering, page boundaries, and 422 checks |
| [tests/test_seed_devices.py](tests/test_seed_devices.py) | Seed idempotency and preservation of existing UUID-style records |

### Step-by-Step Approach

1. Inspect the existing request schema first: `DeviceCreate.device_id` is required and `status` can be supplied on creation.
2. Keep the existing repository methods and implement list filtering and pagination in the service. Sort matching records by `device_id` before slicing.
3. Validate `limit` and `offset` with FastAPI query constraints; retain all-results behavior when neither is supplied.
4. Run the seed script from the repository root. It uses the existing SQLite engine and SQLAlchemy models, and it checks stable IDs, names, and IP addresses before inserting:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
```

5. Confirm the first run inserts missing records and the second run inserts zero duplicates. Existing local records are never reset or overwritten.
6. Run the complete test suite. Seed tests use a temporary SQLite file, not `netpulse.db`.
7. Fetch the real `/devices` list in the React dashboard through the Vite proxy. Calculate summary totals from the API data and render the inventory table without hardcoded sample devices.
8. Run the Vite production build, start the dev server alongside FastAPI, and verify that the populated dashboard persists on refresh because it reads from SQLite through the API.

### Run and Verify

Run the backend tests and seed script from the project root (activate `.venv` first):

```bash
python -m pytest -q
python scripts/seed_devices.py
```

In a second terminal, start the React dashboard:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Keep FastAPI running at `http://127.0.0.1:8001` and open the Vite URL printed in the terminal (normally `http://localhost:5173`). The Vite proxy forwards API requests to the backend. Sign in as an admin before registering devices; see Day 9.

Start the API with `python -m uvicorn app.main:app --reload --port 8001`, then check these requests in Swagger UI at `/docs` with a valid token:

| Request | Expected result |
| --- | --- |
| `GET /devices` | All devices as a sorted JSON list |
| `GET /devices?status=offline` | Offline devices only |
| `GET /devices?device_type=router` | Routers only |
| `GET /devices?search=Cisco` | Case-insensitive matches including device names |
| `GET /devices?limit=5&offset=5` | Up to five results after the first five sorted matches |
| `GET /devices?limit=101` | HTTP 422 |

The completed dashboard shows live counts and inventory from SQLite via `GET /devices`. Verify in the browser's Network panel that the proxied `/devices` request returns HTTP 200; no fake API records or new backend endpoints are used.

### Output and Final Result

NetPulse now has searchable, filtered, stable paginated device lists, repeatable demo seeding, and a React dashboard connected to the existing FastAPI/SQLite backend. The persistent database retains its original records alongside the 15 demo entries.

![Day 5 React dashboard showing live device counts and the persisted inventory table](docs-day5-screenshot.png)

## Day 6: React Device Registration and Filters

### Connection to Days 1–5

Day 6 builds on the verified `POST /devices` and filtered `GET /devices` operations and the React/Vite dashboard from Day 5. It does not change backend routes, SQLite schema, request tracing, API response formats, or pagination behavior.

### What Was Learned

- Match React request payloads to the actual Pydantic schema instead of assuming identifiers are generated.
- Keep server-side search and filters as query parameters rather than filtering a stale client-side copy.
- Fetch full-inventory summary counts separately from the filtered table results.
- Show actionable feedback for validation, duplicate-ID, network, loading, and empty-result states.

### What Was Implemented

The Add Device form submits `device_id`, `name`, `device_type`, `ip_address`, and `status` to the existing `POST /devices` endpoint through the Vite proxy. Device ID, name, type, and IPv4 address are required in the form; status defaults to online. The form validates required values and IPv4 syntax before sending. A successful response closes and resets the form, shows a confirmation, and reloads the device list and full summary. HTTP 409 duplicate messages and HTTP 422 validation details are displayed in the form.

The inventory controls send `search`, `status`, and `device_type` together to the existing `GET /devices` endpoint. Search matches the backend's existing name, ID, type, and IP behavior. The status selector offers All/Online/Offline, and the type selector offers All/Router/Switch/Server. Clear Filters restores the complete inventory. Summary cards use the unfiltered `/devices/summary` endpoint, so counts remain global while the table is filtered. No pagination controls or status editing were added.

### Important Files

| File | Responsibility |
| --- | --- |
| [frontend/src/App.tsx](frontend/src/App.tsx) | Add Device form, client validation, inventory controls, feedback, and summary/table rendering |
| [frontend/src/api.ts](frontend/src/api.ts) | Typed POST, GET filter query, summary calls, and error parsing |
| [frontend/src/netpulse.css](frontend/src/netpulse.css) | Responsive form, modal, filters, and dashboard styling |
| [frontend/vite.config.ts](frontend/vite.config.ts) | Same-origin development proxy to FastAPI on port 8001 |
| [app/models.py](app/models.py) | Existing authoritative request schema and field validation |
| [tests/test_api.py](tests/test_api.py) | Registration, validation, duplicates, combined filters, and empty result coverage |

### Step-by-Step Approach

1. Verify the existing `POST /devices` request model: `device_id`, `name`, `device_type`, and `ip_address` are required; status defaults to `online`. Duplicate IDs return 409, and invalid payloads return 422.
2. Keep the existing Vite `/devices` proxy; use the same-origin API helper for POST, filtered GET requests, and the full-inventory summary.
3. Add a responsive Add Device dialog with client-side required-field and IPv4 validation, a submitting state, and backend error feedback.
4. Add search, status, and device-type controls that can be combined in one request. Keep summary counts independent of active table filters.
5. Run the existing backend tests and the frontend linter/build. Verify successful registration, duplicate handling, filters, Clear Filters, and persistence after refresh.

### Run and Verify

Run the backend tests and start FastAPI from the project root:

```bash
python -m pytest tests/ -q
python -m uvicorn app.main:app --reload
```

In a second terminal, start and build React:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Add a device using a fresh ID, then verify the response appears in the table and the summary updates. Search for its name, combine search with Online and Router, switch to Offline to see an empty result, and select Clear Filters to restore all records. The request payload is sent to the existing FastAPI route; the Vite proxy avoids a separate CORS configuration.

The Day 6 browser check added `RTR-106` (`Chennai-Edge-Router`, `192.168.80.10`) to this local database. The live result is 18 total, 13 online, and 5 offline. Existing original and seeded records remain present.

### Output and Final Result

NetPulse now supports dashboard-based device registration and API-backed search/status/type filtering while preserving the previous backend and dashboard behavior. Registration errors are recoverable in the form, successful registration persists in SQLite, and full-inventory summary counts do not change when the table is filtered.

![Day 6 NetPulse dashboard showing registration, search/filter controls, and live inventory](docs-day6-screenshot.png)

## Day 7: Advanced SQLite Analytics

### Connection to Days 1-6

Day 7 adds read-only SQL analytics to the existing SQLite-backed API and dashboard. Registration, filters, device status changes, logging, and request tracing remain unchanged. An offline device does not necessarily have an alert: alerts are created on online-to-offline transitions, not initial registration.

### What Was Learned

- Use `COUNT` and `GROUP BY` to summarize saved devices by type and status.
- Use a left outer join to retain devices with zero alerts, and an inner join with `HAVING COUNT(...) > 1` to identify repeated-alert devices.
- Use a correlated subquery with `AND`/`OR` comparisons to select each device's latest alert; timestamp ties are resolved by the larger alert ID.
- Inspect `EXPLAIN QUERY PLAN` and make a consistent SQLite backup before adding reversible demonstration data.

### What Was Implemented

The existing `devices` table contains `device_id`, `name`, `device_type`, `ip_address`, and `status`; `alerts` contains `id`, `device_id`, `message`, and `timestamp`. The join uses `alerts.device_id = devices.device_id`; the current schema does not declare a foreign key. Total alerts counts all alert rows, including any orphaned alerts, while per-device counts, repeated devices, and latest alerts include only matching devices. Latest alerts are one per matching device, ordered newest first.

`GET /analytics/devices` returns global `total_devices`, `online_count`, `offline_count`, `by_type`, `total_alerts`, `alerts_per_device`, `repeated_alert_devices`, and `latest_alerts`. Empty tables return zero counts and empty lists. The React dashboard fetches this response independently of inventory filters and refreshes it after registration. For example, after the local demonstration:

```json
{
  "total_devices": 18,
  "online_count": 13,
  "offline_count": 5,
  "by_type": [
    {"device_type": "router", "online": 4, "offline": 3},
    {"device_type": "server", "online": 4, "offline": 1},
    {"device_type": "switch", "online": 5, "offline": 1}
  ],
  "total_alerts": 5,
  "alerts_per_device": [{"device_id": "RTR-101", "name": "Branch Router", "alert_count": 3}],
  "repeated_alert_devices": [{"device_id": "RTR-101", "name": "Branch Router", "alert_count": 3}],
  "latest_alerts": [{"id": 3, "device_id": "RTR-101", "name": "Branch Router", "message": "[NetPulse Hands-on 7 DEMO 02] Repeated connectivity interruption", "timestamp": "2026-12-04T05:44:04.428434Z"}]
}
```

The `alerts_per_device` and `latest_alerts` lists above are abbreviated; the actual response includes every matching device and its latest alert. Counts depend on local data.

### Important Files

| File | Responsibility |
| --- | --- |
| [app/repositories/analytics_repository.py](app/repositories/analytics_repository.py) | SQLAlchemy aggregation, joins, HAVING, and latest-alert subquery |
| [app/routes/analytics.py](app/routes/analytics.py) | Typed read-only analytics endpoint |
| [app/models.py](app/models.py) | Analytics response models |
| [frontend/src/App.tsx](frontend/src/App.tsx) | API-backed device and alert analytics alongside existing inventory |
| [frontend/src/api.ts](frontend/src/api.ts) | Typed analytics response and request |
| [frontend/vite.config.ts](frontend/vite.config.ts) | Development proxy for analytics and devices |
| [scripts/seed_demo_alerts.py](scripts/seed_demo_alerts.py) | Backed-up, repeatable demo-alert seed and cleanup |
| [tests/test_analytics.py](tests/test_analytics.py) | Isolated endpoint, aggregation, join, and empty-data checks |
| [tests/test_seed_demo_alerts.py](tests/test_seed_demo_alerts.py) | Repeatability, cleanup, and data-preservation checks |

### Run and Verify

1. Start FastAPI from the project root and the Vite dashboard as described in [Setup and Run](#setup-and-run) and Day 6. Open `/docs` and execute `GET /analytics/devices`.
2. With an existing database and at least one device, run the seed twice from the project root:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
```

Each invocation creates and checks a uniquely named `netpulse.db-backup-hands-on-7-*` SQLite backup before any seed or cleanup write. The first run inserts up to four marked alerts; the second skips all four. It uses `RTR-101` when present, otherwise the first device by ID, and places two alerts on that device. Other alerts use additional existing devices where available. Do not run multiple seed processes simultaneously. The script does not add or modify devices.

3. Refresh the dashboard and check device distribution, repeated alerts, and latest alerts. To remove only this script's exact demo messages, run `python scripts/seed_demo_alerts.py --cleanup`; existing alerts remain. Restore a backup only with the application stopped and after preserving any newer data.
4. Run `python -m pytest -q`, `git diff --check`, and `npm --prefix frontend run build`. Tests use temporary databases.
5. After reviewing and committing the source, create a tracked-source archive with `git archive --format=zip -o NetPulse_HandsOn07_Source.zip HEAD`. This excludes ignored local databases, backups, dependencies, and build outputs. The original lab's PowerShell checkpoint script is not present in this checkout.

### Query Plan and Result

On the local database, `EXPLAIN QUERY PLAN` for the left join scanned the devices primary-key index and used an automatic covering index on `alerts.device_id`; the latest-alert query scanned alerts in its correlated subquery and used a temporary B-tree for ordering. No persistent index was added for this small local dataset; an index on `(device_id, timestamp, id)` should be evaluated with representative larger data and a deliberate migration.

The verified database contained 18 devices (13 online, 5 offline), one pre-existing alert, and four new demo alerts (IDs 2-5). The second seed inserted zero. The inner join and `HAVING` returned `RTR-101` with three alerts, while the latest query returned IDs 5, 4, and 3. The pre-seed backup is `netpulse.db-backup-hands-on-7-20261204-054625`; the database and backups are local and excluded from Git. SQLite `PRAGMA integrity_check` returned `ok`.

![Day 7 NetPulse dashboard showing device and alert analytics](docs-day7-screenshot.png)

## Day 8: Django Fundamentals and Admin

Hands-on 8 rebuilds the NetPulse scenario as an independent Django application with its own SQLite database, Django Admin, and server-rendered dashboard. Setup, seed results, ORM examples, and validation are documented in the [Hands-on 8 guide](Hands-on-8/README.md).

![Hands-on 8 Django dashboard showing device totals and inventory](Hands-on-8/dashboard-output.png)

## Day 9: Authentication and Secure Coding

### What Was Learned

- Argon2 hashes passwords for verification; it is not reversible encryption. JWT signing verifies token integrity and expiration, but does not encrypt token contents.
- Authentication identifies an active user; authorization checks the user's current database role for every request. React hides write controls for viewers, but FastAPI enforces access.
- Tokens and profiles live only in browser memory. Logout or a browser refresh clears the session and requires login again.

### What Was Implemented

The `users` table is added by `create_all()` without replacing existing devices or alerts. Login issues an HS256 token valid for 30 minutes. Reads require either role; device registration and status updates require admin. Missing, invalid, expired, inactive, or deleted-user credentials return 401 with `WWW-Authenticate: Bearer`; a viewer write returns 403. Health, login, and documentation remain public. The probe only simulates reachability and does not change records.

| Operation | Admin | Viewer | No valid token |
| --- | --- | --- | --- |
| Devices, alerts, analytics, profile and probe reads | Allowed | Allowed | 401 |
| Register device / update status | Allowed | 403 | 401 |

### Important Files

| File | Responsibility |
| --- | --- |
| [app/db/models.py](app/db/models.py) and [app/schemas.py](app/schemas.py) | User storage and safe authentication schemas |
| [app/security.py](app/security.py), [app/auth.py](app/auth.py) and [app/config.py](app/config.py) | Argon2, JWT verification, role checks and configuration |
| [app/routes/auth.py](app/routes/auth.py) | Login and current-user endpoints |
| [scripts/seed_users.py](scripts/seed_users.py) | Idempotent local admin and viewer setup |
| [frontend/src/AuthContext.tsx](frontend/src/AuthContext.tsx) and [frontend/src/LoginPage.tsx](frontend/src/LoginPage.tsx) | In-memory session and login screen |
| [tests/test_auth.py](tests/test_auth.py) | Isolated authentication, permission, header, CORS and seed checks |
| [SECURITY_ASSESSMENT.md](SECURITY_ASSESSMENT.md) | Baseline findings, controls and limitations |

### Run and Verify

1. Back up `netpulse.db` before schema changes. The existing local backup predates Hands-on 9; never overwrite newer learner data with it without first preserving that data.
2. Copy `.env.example` to `.env`, then set distinct `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` locally in that ignored file. Use at least 12 characters each. Do not paste passwords into chat, screenshots, Git, or shell history. Leave `JWT_SECRET_KEY` empty for a generated local secret in ignored `.jwt-secret`, or provide a random secret of at least 32 bytes. Keep the same signing secret across restarts and processes.
3. From the project root, activate the virtual environment and run:

```bash
python -m pip install -r requirements.txt
python -m scripts.seed_users
python -m scripts.seed_users
python -m pytest -q
git diff --check
npm --prefix frontend run build
```

The first seed creates missing `admin` and `viewer` users. The second skips both without changing existing passwords or roles. Existing accounts are not reset. Start the API with `python -m uvicorn app.main:app --reload --port 8001` and the frontend with `npm --prefix frontend run dev`. Open http://127.0.0.1:5173/ and log in using your locally configured credentials.

4. Verify admin controls and viewer read-only access, logout and refresh. To test writes without changing learner records, use the isolated pytest databases. Swagger's **Authorize** button accepts the access token obtained from `POST /auth/login`; do not capture or share it.

### Output and Result

The starting local database had 18 devices and 5 alerts. After local seeding it retained 18 devices and 5 alerts and contained two active users; integrity check returned `ok`. The seed command inserted two users on its first run and skipped both on its second. The backend suite passed 41 tests with one Starlette/httpx deprecation warning, and the frontend build passed. Both live logins and profiles returned 200, anonymous and invalid-token reads returned 401, and a viewer write returned 403. Admin writes were verified in isolated tests.

Browser checks with the local accounts confirmed both roles can sign in, admin write controls are present, viewer write controls are absent, logout and refresh return to login, and the mobile dashboard has no page-width overflow. The screenshots below use a separate disposable database and synthetic accounts, showing no credentials. The dev proxy defaults to port 8001; set `NETPULSE_API_TARGET` when starting Vite to use a different local test API.

![Day 9 NetPulse login screen](docs-day9-login.png)

![Day 9 admin dashboard with disposable test data](docs-day9-admin.png)

![Day 9 viewer dashboard with disposable test data](docs-day9-viewer.png)

This is a local HTTP learning application, not a production authentication system: HTTPS, managed deployment secrets, MFA, refresh tokens, token revocation, password reset and production rate limiting are not implemented. See the security assessment for the complete scope.

## API Reference

| Method | Path | Purpose | Successful response |
| --- | --- | --- | --- |
| `POST` | `/devices` | Register a validated device | 201, device record |
| `GET` | `/devices` | List devices with optional filters, search, and pagination | 200, sorted device list |
| `GET` | `/devices/summary` | Aggregate saved devices | 200, counts and unique types |
| `GET` | `/devices/{device_id}` | Retrieve a device | 200, device record |
| `PATCH` | `/devices/{device_id}/status` | Update status and create an alert on an online-to-offline transition | 200, updated device |
| `GET` | `/devices/{device_id}/probe` | Simulate reachability for an existing device | 200, simulated result |
| `GET` | `/alerts` | List saved offline alerts | 200, alert list |
| `GET` | `/analytics/devices` | Aggregate device and alert analytics | 200, analytics object |
| `GET` | `/health` | Check application health | 200, `{"status":"ok"}` |
| `POST` | `/auth/login` | Exchange credentials for an access token | 200, bearer token |
| `GET` | `/auth/me` | Retrieve the authenticated profile | 200, username and role |

There are eleven HTTP operations. Except for health and login, operations require a valid bearer token; writes additionally require admin. FastAPI generates `/openapi.json` from the routes and Pydantic models, and Swagger UI at `/docs` uses that contract. There is no public delete endpoint; deletion appears only in the standalone CRUD example and demo-alert cleanup script.

![Full NetPulse Swagger UI showing API endpoints and schemas](docs-screenshot.png)

## Architecture

```text
React + Vite dashboard
          |
Bearer-authenticated requests through Vite proxy
          |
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