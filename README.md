# UPLIFE (phase 1: accounts)

    cd backend
    python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")   # PowerShell: $env:SECRET_KEY="<32+ random characters>"
    alembic upgrade head
    uvicorn app.main:app

Open http://127.0.0.1:8000 (not the HTML file directly). API testing: http://127.0.0.1:8000/docs, or import /openapi.json into Postman.
Keep the same SECRET_KEY between restarts. In production use HTTPS, COOKIE_SECURE=1 and DATABASE_URL for PostgreSQL (also install psycopg).

**Before going live:** the existing Administrator button still opens the admin page without a password, and login has no rate limiting.
Accounts previously saved in a browser are not migrated; register again.
