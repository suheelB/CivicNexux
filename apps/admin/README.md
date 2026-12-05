# Civic Nexus admin (`apps/admin`)

Authority dashboard: React + TypeScript + Vite, TanStack Query, MapLibre GL
(OpenStreetMap tiles) added with the complaint map chunk.

Chunk 0 ships the shell: providers, typed en/kn message catalog and an inert
sign-in page. No API calls are made yet.

```bash
npm ci
npm run dev          # http://127.0.0.1:5173
npm run lint
npm run typecheck
npm run test
npm run build
```

Or run it in the stack from the repository root: `make up` (http://localhost:5173).

The dashboard is internal: it is served on loopback in development and must sit
behind the authority authentication layer in production.
