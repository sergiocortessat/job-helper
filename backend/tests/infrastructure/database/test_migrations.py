from alembic import command


def test_migrations_match_the_tables_in_the_code(engine, alembic_config):
    with engine.connect() as connection:
        alembic_config.attributes["connection"] = connection
        try:
            command.check(alembic_config)
        finally:
            del alembic_config.attributes["connection"]
