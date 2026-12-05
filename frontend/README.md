# Maker–Checker Validation Workbench — React + TypeScript Frontend

Parallel React 18 + TypeScript + Vite + Tailwind CSS migration of the Maker–Checker Validation Workbench.

## Parallel Coexistence & Rollback Guarantee
- The existing Python FastAPI application and HTML workbench (`GET /` on port `8080`) remain **100% untouched and active**.
- Zero backend, database, authentication, session-cookie (`HttpOnly; SameSite=Strict`), RBAC, or API contract changes are required.
- Session tokens are **never** stored in `localStorage` or `sessionStorage`; all requests use `credentials: 'same-origin'` over Vite's dev/preview proxy.

## Local Development (Parallel Run)
1. Start the FastAPI backend on port `8080` (serves existing HTML workbench at `http://127.0.0.1:8080`):
   ```powershell
   $env:PYTHONPATH = "code/src"
   $env:DEMO_PASSWORD = "demo"
   python -m uvicorn mcv.api.main:app --host 127.0.0.1 --port 8080
   ```
2. Start the React + Vite frontend on port `5173` (`http://127.0.0.1:5173`):
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

## Build & Automated Tests
```powershell
cd frontend
npm test
npm run build
```
