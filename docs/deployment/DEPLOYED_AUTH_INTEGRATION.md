# Deployed Auth Integration

**Version:** 1.0.0-beta.11
**Date:** 2026-12-09

## Root Cause Fixed (Phase C)

`WorkflowPage.tsx` contained a local `getAuthHeaders()` function that called
`JSON.parse()` on the raw JWT token stored by `apiClient.ts`. Since the canonical
auth stores the token as a **raw string** (not JSON-encoded), `JSON.parse('eyJ...')`
threw a `SyntaxError`. The `catch {}` block returned `{}`, so the
`Authorization: Bearer <token>` header was never sent — every API call returned 401.

## Fix Applied

- Removed local `getAuthHeaders()`, `apiPost()`, `apiGet()` from `WorkflowPage.tsx`
- Replaced with canonical `api()` from `../services/apiClient`
- `downloadExport()` uses `getStoredAuth().token` (raw string) directly
- All `/api/workflow/...` calls now carry the correct `Authorization: Bearer` header

## Auth Error UX (Phase D)

When a 401 is received (session expired), the UI shows:

> "Session expired or authentication required. Please sign in again."

instead of the raw `{"detail":{"error_code":"UNAUTHENTICATED"}}` JSON.

## Canonical Auth Mechanism

| File | Role |
|------|------|
| `frontend/app/src/services/apiClient.ts` | Token storage and injection |
| `sessionStorage['machiningpro_token']` | Raw JWT string (no JSON wrapper) |
| `api<T>(path, options)` | All authenticated requests |
| `getStoredAuth().token` | Raw token for custom fetch (export downloads) |
