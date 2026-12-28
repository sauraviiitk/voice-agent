"""Tests use their own databases and a fake model, so they are free and never touch demo data."""

import os

os.environ["LANGSMITH_TRACING"] = "false"  # before the app reads .env

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from fake_model import FakeModel
from voice_agent import config
from voice_agent.channels import ScriptedChannel, load_scripts
from voice_agent.db import postgres
from voice_agent.db.mongo import LogStore
from voice_agent.db.seed import seed
from voice_agent.graph.state import Services

TEST_DB = os.getenv("TEST_DB", "voice_agent_test")  # set it to run test files side by side


@pytest.fixture(scope="session")
def db_url() -> str:
    with psycopg.connect(config.POSTGRES_URL, autocommit=True, connect_timeout=5) as conn:
        name = sql.Identifier(TEST_DB)
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(name))
    return make_conninfo(config.POSTGRES_URL, dbname=TEST_DB)


@pytest.fixture
def conn(db_url):
    """A connection to freshly seeded data."""
    with postgres.connect(db_url) as connection:
        seed(connection)
        connection.commit()
        yield connection


@pytest.fixture
def logs():
    store = LogStore(db_name=TEST_DB)
    store.clear()
    return store


@pytest.fixture
def make_services(conn, logs):
    """Services with scripted customers. Pass inputs to replace the script of a visit."""

    def make(model=None, **inputs) -> Services:
        channels = {
            visit_id: ScriptedChannel(inputs.get(visit_id, script["inputs"]), show=False)
            for visit_id, script in load_scripts().items()
        }
        return Services(conn, logs, model or FakeModel(), channels.__getitem__)

    return make
