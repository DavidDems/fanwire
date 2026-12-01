"""Owner-only cutover step. Read credentials in memory over an approved RDS path."""

import argparse
import json
from pathlib import Path

import boto3
import psycopg
from psycopg import sql

_RUNTIME = "fanwire_runtime"
_GRANTS = Path(__file__).resolve().parents[1] / "alembic" / "runtime_grants_50.sql"


def provision(conn: psycopg.Connection, password: str) -> None:
    """Stage the login and grants together, without sending a plaintext password in SQL."""
    with conn.transaction():
        # The deployment's migration advisory lock also covers this one-off change.
        conn.execute("SELECT pg_advisory_xact_lock(8315402771001)")
        if not conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname=%s", (_RUNTIME,)
        ).fetchone():
            conn.execute("CREATE ROLE fanwire_runtime NOLOGIN")
        conn.execute(_GRANTS.read_text(encoding="utf-8"))
        verifier = conn.pgconn.encrypt_password(password.encode(), _RUNTIME.encode(), b"scram-sha-256")
        conn.execute(sql.SQL("ALTER ROLE fanwire_runtime LOGIN PASSWORD {}").format(
            sql.Literal(verifier.decode("ascii"))
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--migration-secret", required=True, help="RDS-generated migration secret ARN")
    parser.add_argument("--ca-file", required=True, help="Trusted RDS CA bundle for verify-full")
    parser.add_argument("--forward-port", type=int, help="Local port of an approved RDS tunnel")
    args = parser.parse_args()

    secrets = boto3.client("secretsmanager", region_name="ca-central-1")
    owner = json.loads(secrets.get_secret_value(SecretId=args.migration_secret)["SecretString"])
    runtime = json.loads(secrets.get_secret_value(SecretId="fanwire/database/runtime")["SecretString"])
    if owner["username"] != "fanwire_admin" or runtime["username"] != _RUNTIME:
        raise ValueError("Unexpected database principal")
    endpoint = {
        "host": owner["host"],
        "port": args.forward_port or owner["port"],
        "dbname": "fanwire",
        "sslmode": "verify-full",
        "sslrootcert": args.ca_file,
        "connect_timeout": 10,
    }
    if args.forward_port:
        endpoint["hostaddr"] = "127.0.0.1"

    try:
        with psycopg.connect(**endpoint, user=owner["username"], password=owner["password"]) as conn:
            provision(conn, runtime["password"])
        with psycopg.connect(**endpoint, user=_RUNTIME, password=runtime["password"]) as conn:
            row = conn.execute(
                "SELECT current_user, has_table_privilege(current_user, 'public.users', 'INSERT'), "
                "has_schema_privilege(current_user, 'public', 'CREATE'), "
                "has_database_privilege(current_user, current_database(), 'CREATE')"
            ).fetchone()
            if row != (_RUNTIME, True, False, False):
                raise RuntimeError("Runtime privilege verification failed")
    except psycopg.Error as error:
        # The driver can include the SQL or connection data in diagnostics.
        raise SystemExit(f"Database provisioning failed (SQLSTATE {error.sqlstate})") from None
    print("Runtime login and privileges verified.")


if __name__ == "__main__":
    main()
