import os
import typing
import uuid
from pathlib import Path

from celery import Celery
from modern_di import Container, Group, Scope, providers

from modern_di_celery import FromDI, inject, setup_di


def record(event: str, resource_id: str) -> None:
    with Path(os.environ["CELERY_TEST_EVENTS"]).open("a") as output:
        output.write(f"{event} {resource_id}\n")


class Root:
    def __init__(self) -> None:
        self.id = uuid.uuid4().hex

    def close(self) -> None:
        record("root_closed", self.id)


class Resource:
    def __init__(self, root: Root) -> None:
        self.root = root
        self.id = uuid.uuid4().hex
        record("created", self.id)

    def close(self) -> None:
        record("closed", self.id)


class Dependencies(Group):
    root = providers.Factory(Root, scope=Scope.APP, cache=providers.CacheSettings(finalizer=Root.close))
    resource = providers.Factory(
        Resource,
        scope=Scope.REQUEST,
        cache=providers.CacheSettings(finalizer=Resource.close),
    )


url = os.environ["CELERY_TEST_REDIS_URL"]
app = Celery("integration-worker", broker=url, backend=url)
container = Container(groups=[Dependencies])
container.close_sync()
setup_di(app, container)


@app.task(name="integration.work")
@inject
def work(label: str, resource: typing.Annotated[Resource, FromDI(Resource)]) -> tuple[str, str]:
    if label == "fail":
        msg = "task failure"
        raise ValueError(msg)
    return resource.root.id, resource.id
