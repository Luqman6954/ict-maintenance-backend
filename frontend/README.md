# ICT Maintenance Frontend v1.0.0

A React + TypeScript single-page application for the Intelligent Proactive ICT Maintenance Management System. It uses persistent navigation and feature components rather than traditional whole-page reloads.

## Development setup

Requirements: Node.js 20 or newer and npm, plus the existing FastAPI backend (for live mode).

1. Start the backend in its own terminal:

    cd ~/Projects/ict-maintenance-backend
    source venv/bin/activate
    uvicorn app.main:app --reload

2. Extract this project into ~/Projects/ict-maintenance-frontend and open its directory:

    cd ~/Projects/ict-maintenance-frontend
    npm ci
    npm run dev

3. Open http://127.0.0.1:5173 in your browser.

Sign in using your existing backend administrator/technician account. Do not create a frontend password or enter secrets into source files. The default Vite proxy sends /api and /health requests to http://127.0.0.1:8000, so development does not require a CORS change or a public backend.

To change the local backend address, copy .env.example to .env and edit BACKEND_URL. Restart Vite after configuration changes.

## Demo mode

"Explore demo workspace" starts an explicitly simulated, in-memory dataset to review the design and workflows without the backend. Demo actions are never sent to FastAPI. Refreshing the browser resets demo data. Real mode does not substitute mock measurements when API data is missing.

## Included features

- Staff login, current profile, logout, automatic refresh-token rotation and session expiration handling.
- Persistent responsive navigation, hash-based routes, and browser back/forward support.
- Overview, risk distribution, CPU/RAM charts and recent alerts.
- Inventory, asset create/edit/retire, enrollment-code generation, per-asset condition, risk, events and history.
- Device listing and revocation.
- Alert review, acknowledgement and dismissal; creation links to incident/task forms.
- Incident create/edit/start/resolve workflow.
- Maintenance task create/edit/start/complete/cancel workflow.
- Maintenance, monitoring and analytics reports, JSON exports.
- Administrator staff creation and account updates.
- Loading states, empty states, API errors, list pagination, filters and confirmation dialogs.

The frontend uses the human-facing API operations. Device registration, heartbeat and telemetry ingestion remain the monitoring agent's responsibility.

## Development checks

    npm run typecheck
    npm run build

Optional locally proxied production build preview:

    npm run preview

## API and security notes

The paths use the actual backend v1 routes established in the development conversation. Live responses from the local backend have not been exercised in the isolated frontend build environment; verify each form / report against Swagger, especially optional fields, filters and response wrappers. Some optional dashboard metrics have alternate response-key adapters and may need adjustment to the actual report schema. Unknown metrics render as unavailable rather than inventing values.

Tokens are kept in memory and refreshed automatically, not stored in localStorage. Reloading the browser requires a new login. Backend permissions remain authoritative; UI controls are not a security boundary. Report filters must be supported by their API routes. This is an initial source baseline, not a production deployment. Serve the compiled SPA and reverse-proxy /api over HTTPS in production, or configure an explicit HTTPS VITE_API_BASE_URL and approved CORS policy. Never put backend credentials in Vite environment variables.

## Source structure

- src/App.tsx: application shell and hash navigation
- src/views.tsx: feature views and workflow forms
- src/ui.tsx: reusable controls and data components
- src/api.ts: authenticated JSON API client
- src/demo.ts: isolated demonstration fixtures
- src/style.css: responsive design system

The app uses a neutral slate/teal design, React, TypeScript, Vite, Recharts and Lucide icons. CSS is maintained directly so the layout can be customized easily; Tailwind is not required for this initial build.
