# Broker integration tests

Start a dedicated Redis 8 instance, then run from the repository root. CI starts its own service.

```bash
CELERY_TEST_REDIS_URL=redis://127.0.0.1:6379/0 uv run --group integration pytest integration_tests
```
