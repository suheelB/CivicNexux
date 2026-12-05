# Infra

Infrastructure lives in three places:

- `docker-compose.yml` at the repository root: the local development stack
  (PostGIS, Redis, MinIO, API, AI service, admin).
- `infra/data/`: ward boundary GeoJSON. `davanagere_wards.geojson` currently
  holds **three sample wards** so tests and local development work; the real
  45-ward file comes from Davanagere City Corporation (see
  [data/README.md](data/README.md) for how to obtain and convert it). The
  compose file mounts this folder read-only into the api container at `/data`.
- `.github/workflows/ci.yml`: lint and tests for all four apps, with a PostGIS
  service for the schema tests.

Planned for later chunks:

- `infra/prod/` - production compose/Kubernetes manifests, backups, TLS.
- MinIO bucket bootstrap (media bucket + lifecycle rules).

No credentials live in this directory. Everything is supplied through environment
variables documented in `.env.example`.
