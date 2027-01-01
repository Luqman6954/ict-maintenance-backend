# Cloud deployment

The root Dockerfile compiles this SPA with Vite base `/app/` and copies its output into `app/web_dist/`. FastAPI mounts that directory at `/app/`. Requests to `/api/v1`, `/health`, and `/openapi.json` use the same origin; no CORS changes or browser-side database credentials are needed. All API authentication remains enforced by the backend. The root API endpoint remains unchanged.

For local frontend development, run `npm ci` and `npm run dev` in this directory; Vite proxies to the local FastAPI backend. On Render, deploy the existing Docker web service and visit `/app/`. No database migrations are required by this change.
