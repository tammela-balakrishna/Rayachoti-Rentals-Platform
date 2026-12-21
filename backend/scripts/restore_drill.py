"""Restore an authorized application-only custom-format dump in a disposable local container.

No source DB connection, bind mounts, published ports or production credentials.
Postgres 16 by default; select the source's major version if different.
"""
import argparse
from pathlib import Path
import subprocess
import time
import uuid


def docker(*args, stdin=None, input_text=None, timeout=120):
    result = subprocess.run(["docker", *args], stdin=stdin, input=input_text,
                            capture_output=True, timeout=timeout, check=True)
    return result.stdout


def drill(archive: Path, major: int):
    if not archive.is_file():
        raise ValueError("Archive must be a local file")
    with archive.open("rb") as stream:
        if stream.read(5) != b"PGDMP":
            raise ValueError("Use an application-only pg_dump custom-format archive")
    name = "rr-restore-check-" + uuid.uuid4().hex[:12]
    started = False
    try:
        # Isolated service; trust only its local Unix socket. No host ports/mounts.
        docker("run", "-d", "--rm", "--network", "none", "--name", name,
               "-e", "POSTGRES_HOST_AUTH_METHOD=trust", "-e", "POSTGRES_DB=rr_drill",
               f"postgres:{major}", timeout=300)
        started = True
        for _ in range(60):
            try:
                # TCP readiness also ensures the temporary setup server has shut down.
                docker("exec", name, "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "rr_drill", timeout=5)
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise RuntimeError("Disposable database unavailable")
        def sql(statement):
            return docker("exec",name,"psql","-X","-v","ON_ERROR_STOP=1","-At",
                          "-U","postgres","-d","rr_drill","-c",statement)
        sql("CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN;")
        with archive.open("rb") as stream:
            docker("exec","-i",name,"pg_restore","--exit-on-error","--no-owner","--no-privileges",
                   "-U","postgres","-d","rr_drill",stdin=stream,timeout=1800)
        # Verify only application presence and constraints, never print row content.
        result = sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('users','properties','payments','legal_consents','alembic_version')")
        if result.strip() != b"5":
            raise RuntimeError("Required application tables missing")
        result = sql("SELECT count(*) FROM pg_constraint WHERE connamespace='public'::regnamespace AND contype='f' AND NOT convalidated")
        if result.strip() != b"0":
            raise RuntimeError("Unvalidated foreign keys")
        print("Isolated archive restore and application table checks passed.")
    finally:
        if started:
            try:
                docker("rm","-f","-v",name,timeout=60)
            except Exception:
                # A stopped --rm container has already been removed. If it is
                # still present, alert the operator and never claim cleanup.
                try:
                    remaining=docker("ps","-a","--filter","name=^/"+name+"$","--format","{{.Names}}")
                    if remaining.strip():
                        print("Manual cleanup required for local container:",name)
                except Exception:
                    print("Check local container cleanup:",name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--postgres-major", type=int, choices=range(14,20), default=16)
    parser.add_argument("--confirm-isolated", action="store_true", required=True)
    args=parser.parse_args()
    try:
        drill(args.archive,args.postgres_major)
        return 0
    except Exception as exc:
        print("Restore drill stopped:",type(exc).__name__)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
