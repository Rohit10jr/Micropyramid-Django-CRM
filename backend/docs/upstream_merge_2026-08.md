# Upstream merge — `origin/master` → local (Aug 2026)

Record of the large upstream update pulled into local `master` and the plan built on top of it.
Companion docs: [`bug_list.md`](bug_list.md) · [`api_test_log.md`](api_test_log.md) · [`../../frontend/docs/frontend_issues.md`](../../frontend/docs/frontend_issues.md).

## What happened

- Fast-forwarded local `master` to `origin/master`: **82 commits**, `9b0109ee` → `e42c5631` (upstream PRs #726–#744).
- **Scope of this record: backend first, web frontend second. The Flutter mobile app changes are excluded** (per request), even though they are the bulk of the churn.
- File churn (old→new): **backend 412** files · web **frontend 406** · mobile 234 (ignored).
- A **`upstream-fixes`** branch was cut from the updated `master` (pure upstream + fixes only) to hold the fixes below.

## Major backend changes (by area)

| Area | Files | What changed |
|---|---|---|
| **common** | 142 | RLS-context + **permissions refactor** ("improve security measures"; a unified `is_org_admin` helper replaces ad-hoc role checks), org-creation flow, **`POST /api/auth/logout/` that revokes the refresh token**, serializer/param-validation refactors, dashboard payload reduction, and **notifications: SSE stream replaced with a polling mechanism** (`24390478`). |
| **cases** | 96 | The full helpdesk suite matured: routing rules, escalation policies, **pre-close approval rules**, reopen policy, **inbound-email** (webhook + mailbox CRUD), macros, CSAT, SLA, time-entries/timesheet, **cascading close**, tags-merge, kanban boards — plus many tests. Fix: ambiguous column ref in case-list filters (`1817a6fe`). |
| **accounts / contacts / leads / opportunity views** | ~90 | Heavily rewritten for role/permission handling (unified `is_org_admin`, kanban access control), **parameter handling & validation**, **comment authorization**, and **attachment-deletion authorization**. |
| **invoices** | 24 | Invoice **template** creation page + list actions; enhancements. |
| **URLs** | — | `<uid:pk>` typed converters across leads/macros/opportunities/tasks. |
| **tests** | many | New unit tests: custom fields, macros, invoices, notifications, timesheet, escalation, routing, permissions, attachment-auth, SLA-breach filter. |

## Web frontend (secondary)

- URL-handling refactor; navigation via `resolve()` for path consistency; currency handling across components; invoice template pages; unsaved-changes guard in forms.

## Impact on our recorded issues

> A per-bug re-verification against the **new** code is running; the ✅/❌ table below is completed in the "Verification results" section once that finishes. Early, high-confidence items:

- **🔴 Dev-server hang (`UND_ERR_HEADERS_TIMEOUT` / Django wedge under SSE load)** — upstream **replaced the notification SSE stream with polling** (`24390478`). The long-lived-connection thread/DB-connection starvation that wedged `runserver` is gone. *Resolved upstream.*
- **Bugs 1 / 2 / 3 / 23 (EXEMPT_PATHS)** — upstream reworked `EXEMPT_PATHS` (added `/api/schema/`, `/swagger-ui/`, public `invoice`/`estimate`/`csat`, and `/api/auth/logout/`) **but still missed** `/schema/` (raw doc), `/healthz/`, `/api/cases/inbound/` (inbound-email webhook), and `/api/leads/create-from-site/`. **Fixed on `upstream-fixes`** — see below.
- **Bug 22 (JWT revocation / logout)** — upstream added `POST /api/auth/logout/` that revokes the refresh token, on top of the previously-merged `token_blacklist`. *Resolved upstream.*
- **Bug 5 (dead ownership check), Bug 8 (comment drop), Bug 9/10 (filters / 404), attachment-auth (Bug 4/18)** — the permission/comment/attachment/param-validation refactors likely address these; **verifying against new code**.

## Fixes applied on `upstream-fixes`

1. **`fix(rls)`** — exempt the four still-gated public routes the upstream rework missed: `/schema/`, `/healthz/`, `/api/cases/inbound/`, `/api/leads/create-from-site/`. This restores the docs UI (swagger/redoc), health probes, the inbound-email webhook, and website lead-capture. (`backend/common/middleware/rls_context.py`.)

_(more fixes appended as they land — see `git log upstream-fixes`.)_

## Verification results

_To be completed from the re-verification pass — each recorded bug marked **Resolved upstream** / **Still open (fixed here)** / **Still open (deferred, needs discussion)**._
