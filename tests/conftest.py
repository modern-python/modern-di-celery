import sys
import sysconfig
import typing

import pytest
from celery import Celery, current_app
from modern_di import Container

from modern_di_celery import setup_di
from tests.dependencies import Dependencies


@pytest.fixture(autouse=True)
def _restore_current_app() -> typing.Iterator[None]:
    previous = current_app._get_current_object()  # noqa: SLF001
    yield
    previous.set_current()


@pytest.fixture
def app() -> Celery:
    app_ = Celery("test", broker="memory://", backend="cache+memory://")
    app_.conf.task_always_eager = True
    app_.conf.task_store_eager_result = True
    container = setup_di(app_, container=Container(groups=[Dependencies]))
    # worker_process_init (which opens the container in production) doesn't fire
    # under task_always_eager; open it here so the suite exercises the real path.
    container.open()
    return app_


@pytest.fixture(scope="session", autouse=True)
def _check_gil_after_tests() -> typing.Iterator[None]:
    yield
    assert (
        sys.version_info < (3, 13) or not sysconfig.get_config_var("Py_GIL_DISABLED") or not sys._is_gil_enabled()  # noqa: SLF001
    ), "GIL was enabled during the test session"
