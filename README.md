# Secure Messenger — Stage 1

This project is a small authenticated messaging API built with FastAPI, SQLAlchemy, AES-GCM encryption, JWT auth, and Server-Sent Events (SSE).

## Design decisions

### Authentication
- Uses JWT tokens signed with `HS256` and a shared `SECRET_KEY`.
- `bcrypt` is used to hash user passwords (`bcrypt.hashpw(..., bcrypt.gensalt())`) because it is intentionally slow and protects stored password hashes against offline brute-force attacks.
- Passwords are never stored in plain text; only the bcrypt hash is persisted in the database.

### Message storage and encryption
- Messages are encrypted before storage with AES-256-GCM.
- Each message uses a fresh 12-byte nonce from `os.urandom(12)`.
- The stored blob is base64-encoded and contains `nonce + ciphertext + auth_tag`.
- The database stores only `ciphertext`; the API decrypts before sending messages back to authenticated clients.
- This protects sensitive message content at rest.

### API schema separation
- SQLAlchemy ORM models describe how data is stored in the database.
- Pydantic schemas describe what the API accepts and returns.
- This avoids exposing internals like `password_hash` or `ciphertext` to clients.
- Responses use `MessageResponse` with decrypted `content` only.

### Real-time updates
- SSE is used for real-time fan-out.
- Each connected client gets its own `asyncio.Queue`.
- `broadcaster.publish()` pushes a message into each subscriber queue.
- This keeps broadcasting non-blocking and avoids one slow client from blocking others.

### FastAPI route structure
- `register`, `login`, and `get_messages` are plain `def` routes because they perform synchronous SQLAlchemy operations.
- `send_message` and `/stream` are `async def` because they use `await` and async SSE streaming.
- Authentication is enforced via a reusable dependency: `Depends(require_auth)`.

## Known trade-offs and production issues

### Key management
- Current code hardcodes `SECRET_KEY` in `server/auth.py` and generates the AES key at startup in `server/crypto.py`.
- In production, both should come from environment variables or a secrets manager.
- The current AES key is regenerated on every restart, which would make previously stored messages unreadable and invalidate existing JWTs.

### JWT and SSE authentication
- SSE uses the same `Authorization: Bearer` header path as other routes.
- Browser `EventSource` cannot send custom headers, so the current SSE approach is CLI-compatible but not browser-friendly.
- A production browser client would need a cookie/session-based approach or explicit token-in-query-string handling with proper security considerations.
- The current SSE implementation sends default events, not named events. A browser client can still use `onmessage`, but named SSE events would be a better choice for richer event semantics.

### Logging
- The app now uses Python `logging` instead of `print()` for broadcaster and route events.
- In production, logs should be routed to a file, log aggregator, or system logger rather than relying on stdout alone.

### Testing
- Tests isolate database state by overriding `get_db` with a test database and recreating tables before each test.
- SSE behavior is partially covered by testing the `Broadcaster` helper directly, but live SSE delivery through HTTP is not fully tested.

### What a production version would fix
- Use environment variables for `SECRET_KEY` and AES key.
- Persist a stable AES key across restarts or use a proper key management service.
- Add browser-compatible SSE auth or migrate to a token/session mechanism.
- Add CORS configuration so browser-based clients are not blocked by same-origin policy.
- Configure Alembic migrations instead of relying on `create_tables()` and `drop_all()` so schema changes can be applied and rolled back safely.
- Use named SSE events and explicit event names instead of only default `message` events for richer client-side handling.
- Add rate limiting around `POST /login` and `POST /register` to mitigate brute-force and enumeration attacks.
- Add more robust logging and error handling for production.
- Strengthen security around token lifecycle and refresh.
- Add end-to-end SSE tests using a live server fixture.

## Running locally

```bash
pip install -r requirements.txt
uvicorn server.main:app --reload
```

Then open: `http://localhost:8000/docs`
