# NetPulse

A small FastAPI network-monitoring architecture exercise. Device and alert records are stored in a local SQLite database. The probe endpoint remains a deterministic simulation and does not contact devices.

## Project Progress

### Day 1: Core device API

- Set up the FastAPI application with a layered structure for routes, services, repositories, models, and events.
- Added device registration, listing, and lookup, with validation for device fields and IPv4 addresses.
- Added status updates and offline alerts. An alert is created only when a device changes from online to offline, and duplicate device IDs or unknown devices return clear errors.
- Added health and alert endpoints, plus tests for the core API and service behavior.

![Day 1 Swagger output showing device registration, lookup, status, alerts, and health endpoints](docs-day1-screenshot.png)

### Day 2: Monitoring summary and probe simulation

- Added a device summary endpoint with total and per-status counts, plus the sorted set of device types.
- Added an asynchronous simulated probe endpoint and demo. The probe is illustrative only: it does not contact a device or change its saved status or alerts.
- Expanded API and service tests for summaries, probes, and their non-mutating behavior.
- Documented the Swagger walkthrough and OpenAPI contract so the API can be explored locally.

![Day 2 Swagger output showing the device summary and simulated probe endpoints](docs-day2-screenshot.png)

### Day 3: SQLite persistence and Python runtime

- Replaced the in-memory API storage with a SQLAlchemy 2.x repository while keeping the `DeviceRepository` contract and `DeviceService` rules.
- Device status changes and their offline alerts use one request-scoped session and commit or roll back together.
- API tests use isolated temporary SQLite files. `netpulse.db` is created in the project root and ignored by Git.
- Run `python -m examples.sqlite_crud_demo` to demonstrate create, read, update, and delete against a disposable database.

![Day 3 Swagger output showing persisted devices, summary counts, and the offline alert](docs-day3-screenshot.png)

## API

The full interactive API documentation is available at `/docs`; the generated OpenAPI contract is available at `/openapi.json`.

![Full NetPulse Swagger UI showing all API endpoints and schemas](docs-screenshot.png)

## Start

From the project root, create and activate a Python virtual environment, then install and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv` interpreter in VS Code. Open http://127.0.0.1:8000/docs for Swagger UI or http://127.0.0.1:8000/openapi.json for the generated contract.

Device and alert data are stored in `netpulse.db` and survive application restarts. The probe endpoint is a deterministic asynchronous simulation; it does not contact devices or change their saved status.

## Swagger walkthrough

Restart the server for a clean state. In `POST /devices`, select **Try it out**, enter the following and execute; expect HTTP 201:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}`. Expect HTTP 200 and an offline device. Run `GET /alerts` to see one alert. Repeat the same PATCH and GET; the alert count remains one. Registering `RTR-101` again returns HTTP 409. If it already exists, restart or use `RTR-102`.

Register a router and a switch to try `GET /devices/summary`; it reports device and status counts plus sorted unique device types. `GET /devices/{device_id}/probe` returns a simulated reachability response for a registered device without changing status or alerts. Run `python -m examples.async_probe_demo` from the project root to compare sequential and concurrent simulated waits.

To demonstrate all four CRUD actions without exposing a public delete endpoint or touching the application database, run `python -m examples.sqlite_crud_demo` from the project root.

## Tests

With the virtual environment activated, run `python -m pytest -q` from the project root. API and SQLAlchemy tests use temporary SQLite files; they do not modify `netpulse.db`.

## Architecture

- Models validate request data and define response schemas; IPv4 addresses are checked with Python's `ipaddress` module.
- Routes expose HTTP endpoints; application-level exception handlers translate domain errors into HTTP responses.
- The service enforces duplicate and missing-device rules and detects online-to-offline transitions.
- The SQLAlchemy repository implements the `DeviceRepository` protocol and converts database rows to the existing Pydantic response models. A request-scoped session owns the transaction.
- The event function creates a UTC-stamped offline alert and saves it through the repository.

FastAPI generates `/openapi.json` from the routes, response declarations, and Pydantic models; Swagger UI uses that contract. Uvicorn is the ASGI server that runs the FastAPI ASGI application. ASGI supports asynchronous endpoints such as the simulated probe. The regular database routes use synchronous handlers so SQLAlchemy lookups do not block an async event loop; the async probe currently performs one synchronous lookup before awaiting its simulation, a small-lab trade-off. Older WSGI interfaces are synchronous and do not provide the same native async request model.

All layers run in one application process, so NetPulse is one deployable modular monolith. The SQLite schema is created at application startup for this lab; migrations are intentionally out of scope.