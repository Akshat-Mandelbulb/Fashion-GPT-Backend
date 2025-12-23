import os
import sys
from unittest.mock import patch

import pytest

# Add src to python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))


def pytest_configure(config):
    """Configure pytest to use asyncio for async tests."""
    config.option.asyncio_mode = "auto"

from app import create_app
from config import Config
from database import close_db


@pytest.fixture
def app():
    # Use a test database URI
    test_mongo_uri = "mongodb://localhost:27017/fashion_gpt_test"

    with patch.object(Config, "MONGO_URI", test_mongo_uri):
        app = create_app()
        app.config.update(
            {
                "TESTING": True,
            }
        )

        yield app

        # Cleanup after tests
        close_db()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def runner(app):
    return app.test_cli_runner()
