"""Authentication: staff credentials, OTP challenges, refresh tokens, consents.

Three changes to existing tables plus three new ones:

- ``users`` gains ``email``, ``password_hash``, ``phone_encrypted``,
  ``totp_secret_encrypted`` and ``totp_enabled``. ``phone_hash`` becomes nullable
  because staff accounts are created from an email address, not a phone number.
- ``users.role`` grows from (citizen, officer, admin) to the six product roles;
  existing ``officer`` rows become ``ward_engineer`` and ``admin`` rows become
  ``super_admin``. ``events.actor_role`` is migrated the same way.
- New tables: ``otp_challenges`` (also the rate-limit ledger), ``refresh_tokens``
  and ``consents``.

Revision ID: 0004_auth_schema
Revises: 0003_seed_departments
Create Date: 2026-12-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_auth_schema"
down_revision: str | None = "0003_seed_departments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_ROLES = (
    "citizen",
    "ward_engineer",
    "sanitation_officer",
    "drainage_officer",
    "commissioner",
    "super_admin",
)
OLD_ROLES = ("citizen", "officer", "admin")
ROLE_UP = {"officer": "ward_engineer", "admin": "super_admin"}
ROLE_DOWN = {new: old for old, new in ROLE_UP.items()}


def _role_check(column: str, roles: Sequence[str]) -> str:
    """Return the SQL of a role CHECK constraint with a sortable value list."""
    values = ", ".join(f"'{role}'" for role in sorted(roles))
    return f"{column} IN ({values})"


def upgrade() -> None:
    """Add credentials, OTP/refresh/consent tables and the six-role vocabulary."""
    # --- users: staff credentials and the reversible phone copy ---------------
    op.alter_column("users", "phone_hash", existing_type=sa.String(length=64), nullable=True)
    op.add_column("users", sa.Column("phone_encrypted", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("email", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("password_hash", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("totp_secret_encrypted", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_unique_constraint("uq_users_email", "users", ["email"])

    op.drop_constraint("phone_hash_is_sha256", "users", type_="check")
    op.create_check_constraint(
        "phone_hash_is_sha256",
        "users",
        "phone_hash IS NULL OR length(phone_hash) = 64",
    )
    op.create_check_constraint(
        "identity_present", "users", "phone_hash IS NOT NULL OR email IS NOT NULL"
    )

    # --- role vocabulary -----------------------------------------------------
    op.drop_constraint("user_role", "users", type_="check")
    op.drop_constraint("event_actor_role", "events", type_="check")
    for old_role, new_role in ROLE_UP.items():
        op.execute(
            sa.text("UPDATE users SET role = :new WHERE role = :old").bindparams(
                new=new_role, old=old_role
            )
        )
        op.execute(
            sa.text("UPDATE events SET actor_role = :new WHERE actor_role = :old").bindparams(
                new=new_role, old=old_role
            )
        )
    op.create_check_constraint("user_role", "users", _role_check("role", NEW_ROLES))
    op.create_check_constraint("event_actor_role", "events", _role_check("actor_role", NEW_ROLES))

    # --- otp_challenges ------------------------------------------------------
    op.create_table(
        "otp_challenges",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("phone_hash", sa.String(length=64), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False, server_default="login"),
        sa.Column("attempts", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_otp_challenges"),
        sa.CheckConstraint("attempts >= 0", name="attempts_non_negative"),
    )
    op.create_index(
        "ix_otp_challenges_phone_hash_created_at", "otp_challenges", ["phone_hash", "created_at"]
    )

    # --- refresh_tokens ------------------------------------------------------
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rotated_from_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_refresh_tokens_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["rotated_from_id"],
            ["refresh_tokens.id"],
            name="fk_refresh_tokens_rotated_from_id_refresh_tokens",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_refresh_tokens_user_id_expires_at", "refresh_tokens", ["user_id", "expires_at"]
    )

    # --- consents ------------------------------------------------------------
    op.create_table(
        "consents",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("consent_version", sa.String(length=40), nullable=False),
        sa.Column("locale", sa.String(length=5), nullable=False, server_default="en"),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_consents"),
        sa.UniqueConstraint(
            "user_id", "consent_version", name="uq_consents_user_id_consent_version"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_consents_user_id_users", ondelete="CASCADE"
        ),
        sa.CheckConstraint("locale IN ('en', 'kn')", name="locale_supported"),
    )


def downgrade() -> None:
    """Remove the auth schema and fold the six roles back into three.

    Password-only (staff) accounts cannot be represented by the old schema, which
    required a phone hash, so they are deleted. That is what "undo chunk 2" means
    for account data; complaint history is untouched.
    """
    op.drop_table("consents")
    op.drop_table("refresh_tokens")
    op.drop_table("otp_challenges")

    op.drop_constraint("user_role", "users", type_="check")
    op.drop_constraint("event_actor_role", "events", type_="check")
    op.execute(sa.text("DELETE FROM users WHERE phone_hash IS NULL"))
    for new_role, old_role in ROLE_DOWN.items():
        op.execute(
            sa.text("UPDATE users SET role = :old WHERE role = :new").bindparams(
                new=new_role, old=old_role
            )
        )
        op.execute(
            sa.text("UPDATE events SET actor_role = :old WHERE actor_role = :new").bindparams(
                new=new_role, old=old_role
            )
        )
    op.create_check_constraint("user_role", "users", _role_check("role", OLD_ROLES))
    op.create_check_constraint("event_actor_role", "events", _role_check("actor_role", OLD_ROLES))

    op.drop_constraint("identity_present", "users", type_="check")
    op.drop_constraint("phone_hash_is_sha256", "users", type_="check")
    op.create_check_constraint("phone_hash_is_sha256", "users", "length(phone_hash) = 64")
    op.drop_constraint("uq_users_email", "users", type_="unique")
    op.drop_column("users", "totp_enabled")
    op.drop_column("users", "totp_secret_encrypted")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "email")
    op.drop_column("users", "phone_encrypted")
    op.alter_column("users", "phone_hash", existing_type=sa.String(length=64), nullable=False)
