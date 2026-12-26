# Frontend

React + TypeScript + Vite + Tailwind. `npm install`, `npm run dev`, `npm test`, `npm run build`.

`src/services` is the only place that talks to the API. `src/features/*` hold the pages, `src/components`
shared UI. The dev/preview server proxies `/api` to `http://127.0.0.1:8000`.
