import pytest
from django.db import connections


@pytest.fixture(scope="session")
def django_db_modify_db_settings(tmp_path_factory) -> None:
    # LiveServer handles parallel browser requests on separate connections.
    connections["default"].settings_dict["TEST"]["NAME"] = str(
        tmp_path_factory.mktemp("sqlite") / "tests.sqlite3"
    )
