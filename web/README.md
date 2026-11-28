# RASSAD web

React + Vite + TypeScript frontend for RASSAD. How the whole project runs is in the [root README](../README.md).

```bash
npm install
npm run dev      # http://localhost:5173, proxies /api to the FastAPI server on http://127.0.0.1:8000
npm run build    # type-check and build static files into dist/
```

Start the API first (`uv run uvicorn tunihack_ti.api.main:app` from the repo root). The views are the ranked list with its explanation panel, the Time Machine, the Live Threat Map (react-force-graph), the AI-stack view, What-if and the mascot.

All UI text lives in `src/i18n/en.json` and `src/i18n/fr.json`, never in components. Reasons arrive from the API as codes and values and are rendered here from templates. Source texts (CVE descriptions, advisories) stay in their original language.
