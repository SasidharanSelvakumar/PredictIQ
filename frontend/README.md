# PredictIQ — Frontend

React 19 + Vite frontend for the PredictIQ fraud detection dashboard.

For full project documentation, see the **[root README](../README.md)**.

## Local development

```bash
npm install
npm run dev
```

The Vite dev server runs on `http://localhost:5173` and proxies `/api/*` requests
to the FastAPI backend at `http://localhost:8000` automatically (configured in `vite.config.js`).

## Build for production

```bash
npm run build
# Output: dist/
```

The `dist/` folder is served by nginx in the Docker deployment.
