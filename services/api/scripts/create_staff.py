#!/usr/bin/env python
r"""Create a staff account from the command line.

The first super admin has to come from somewhere; open self-registration for
privileged accounts would be a security hole, so it comes from here.

Usage::

    docker compose run --rm api python scripts/create_staff.py \\
        --email commissioner@davanagerecity.example \\
        --role commissioner --name "Commissioner"

The password is read from ``--password-stdin`` (recommended) or ``STAFF_PASSWORD``,
never from the command line, so it does not land in shell history.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

# `python scripts/create_staff.py` puts scripts/ on sys.path, not the service root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth.staff import EmailAlreadyUsed, StaffError, create_staff_account  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import create_db_engine, create_session_factory  # noqa: E402
from app.models.enums import UserRole  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Create a Civic Nexus staff account.")
    parser.add_argument("--email", required=True, help="login email")
    parser.add_argument(
        "--role",
        required=True,
        choices=[role.value for role in sorted(UserRole.staff(), key=lambda r: r.value)],
        help="staff role",
    )
    parser.add_argument("--name", default=None, help="display name")
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="read the password from stdin instead of STAFF_PASSWORD",
    )
    return parser.parse_args(argv)


def read_password(from_stdin: bool) -> str:
    """Return the password from stdin (or STAFF_PASSWORD), never from argv."""
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    from_env = os.environ.get("STAFF_PASSWORD")
    if from_env:
        return from_env
    return getpass.getpass("password: ")


def main(argv: list[str] | None = None) -> int:
    """Create the account and return a process exit code."""
    args = parse_args(argv)
    settings = get_settings()
    password = read_password(args.password_stdin)
    if not password:
        print("error: empty password", file=sys.stderr)
        return 1

    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as session:
            user = create_staff_account(
                session,
                settings,
                email=args.email,
                password=password,
                role=UserRole(args.role),
                display_name=args.name,
            )
            session.commit()
            print(f"created {user.role.value} account id={user.id}")
    except EmailAlreadyUsed:
        print("error: that email is already registered", file=sys.stderr)
        return 1
    except StaffError as exc:
        print(f"error: {exc.code}", file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        print(f"database error: {exc}", file=sys.stderr)
        return 2
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
