# AI Account Manager

Internal web system for managing AI tools, accounts, subscriptions, employees, devices, assignments, and lifecycle work.

## Development

Copy `.env.example` to `.env`, then start the API, React/Vite web shell, and PostgreSQL services:

```bash
docker compose -f infra/docker-compose.yml up
```

The web shell is available at `http://localhost:5173` and the API health endpoint is available at `http://localhost:8000/api/health`.

Run the API health test locally after installing the optional test dependencies:

```bash
pip install -e 'apps/api[test]'
pytest apps/api/tests/test_health.py -v
```

The first release deliberately stores account identifiers and management metadata without storing AI account passwords, verification codes, API keys, or payment card information. PostgreSQL data is kept in the `postgres_data` Docker volume.
