from sqlalchemy import inspect, text

from backend.database import engine


def add_column_if_missing(connection, table, column, definition):
    inspector = inspect(connection)

    existing = {
        item["name"]
        for item in inspector.get_columns(table)
    }

    if column not in existing:
        connection.execute(
            text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        )
        print(f"Added {table}.{column}")
    else:
        print(f"Already exists: {table}.{column}")


with engine.begin() as connection:
    add_column_if_missing(
        connection, "carts", "version", "INTEGER NOT NULL DEFAULT 1"
    )

    add_column_if_missing(
        connection,
        "order_confirmations",
        "cart_version",
        "INTEGER NOT NULL DEFAULT 1",
    )

    add_column_if_missing(
        connection,
        "order_confirmations",
        "requires_extra_confirmation",
        "BOOLEAN NOT NULL DEFAULT 0",
    )

    add_column_if_missing(
        connection,
        "order_confirmations",
        "extra_confirmed",
        "BOOLEAN NOT NULL DEFAULT 0",
    )

print("Migration completed.")