# Ping server

The server behind `https://ping.gigamail.ai`, the address the app's
anonymous daily ping goes to (`src/gigamail/core/telemetry.py`).

## What it receives and keeps

Once a day per install GigaMail posts `{"id", "version", "os"}`: a random
install id (uuid4, made on the first run), the GigaMail version, and
`windows` / `macos` / `linux`. That is all the server keeps about an
install: the day it pinged, and the first and last time it was seen. No IP
address is stored; the rate limit keeps addresses in memory for one minute.

It may answer with a notice (a message or a short survey) the maintainer
wrote, sent to each install once while it is on. Survey answers come back
to `/answers` with the same id, one set per install.

## Routes

| Route | Who | What |
|---|---|---|
| `POST /ping` | GigaMail | counts the day; `204`, or `200 {"notice": {...}}` |
| `POST /answers` | GigaMail | the answers to a survey that install received |
| `GET /health` | Render | `{"ok": true}` |
| `/admin` | maintainer | actives per day, last 7 and 30 days, new installs, versions, systems |
| `/admin/notices` | maintainer | write a message or a survey, start/stop it, read the answers |

`/admin` asks for `ADMIN_TOKEN` (an environment variable) and keeps a
session cookie for 30 days.

## Run it

Locally (SQLite in `ping.db`):

    pip install -r requirements.txt
    ADMIN_TOKEN=dev uvicorn app:app --reload

and point a GigaMail at it with
`GIGAMAIL_TELEMETRY_URL=http://127.0.0.1:8000`.

On Render: the blueprint in `render.yaml` (a web service and a Postgres),
or by hand: root directory `services/ping`, build
`pip install -r requirements.txt`, start
`uvicorn app:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips '*'`,
environment `ADMIN_TOKEN` and `DATABASE_URL`. Then the custom domain
`ping.gigamail.ai` (a CNAME for `ping` to the service's onrender.com name).

## Tests

    pytest -q services/ping/tests

`PING_TEST_DATABASE_URL=postgresql://...` runs the same tests on Postgres.
