from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# ── App imports ───────────────────────────────────────────────────────────────
# Import models so their tables are registered with Base.metadata before
# autogenerate inspects it.
import app.domain.models  # noqa: F401
from app.core.database import Base
from app.core.config import get_settings

# ── Alembic config ────────────────────────────────────────────────────────────
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Point autogenerate at our ORM metadata
target_metadata = Base.metadata

# Override sqlalchemy.url from app settings so the single source of truth
# is app/core/config.py / .env — not alembic.ini
config.set_main_option("sqlalchemy.url", get_settings().database_url)


# ── Migration runners ─────────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """Emit SQL to stdout without a live DB connection (useful for review)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live DB connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
