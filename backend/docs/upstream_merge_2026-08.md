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

## Fixes applied on `upstream-fixes` (10 commits, local only — nothing pushed)

Each is a single granular commit (see `git log master..upstream-fixes`).

**Backend**
1. `fix(rls)` — exempt `/schema/` (raw OpenAPI doc → restores swagger/redoc), `/healthz/`, `/api/cases/inbound/` (inbound-email webhook), `/api/leads/create-from-site/`. The upstream EXEMPT_PATHS rework missed these four. (bugs 1/2/3/23 remainder)
2. `fix(accounts)` — account `DELETE` returns **409**, not 500, when `PROTECT`ed invoices/estimates block it. (bug 35)
3. `fix(leads)` — comment/attachment `POST` uses org-scoped `get_object_or_404` → **404** not 500 on an unknown lead. (bug 10)
4. `fix(leads)` — pipeline detail / stage-create / stage-reorder now filter `is_active=True`, so soft-deleted pipelines aren't readable/writable by id. (bug 32)
5. `fix(opportunity)` — kanban-move creator check compares **user ids** (was Profile == User → always false). (bug-5 class, spotted during verification)
6. `fix(api-settings)` — list serializer includes `id` so rows can be edited/deleted. (bug 27, id half)
7. `fix(accounts)` — `created_at` range filtered on `__date__gte/lte` → no naive-datetime warning, tz-correct, inclusive end day. (bug 34)
8. `fix(tasks)` — task-move WIP check locks the stage with `select_for_update()` inside the atomic block. (bug 33)

**Frontend**
9. `fix(tasks)` — New Task form guarded against double-submit (submit disabled while in flight). (#7 remainder — routing/settings forms were already guarded upstream)
10. `fix(custom-fields)` — panel reseed no longer wipes unsaved input on an unrelated `invalidateAll`. (#24, data-loss half)

## Verification results

Every recorded issue was re-checked against the **new** code (two background agents).

### ✅ Resolved by the upstream overhaul — no action needed
- **Backend:** bug 5 (dead ownership → now `user_id == created_by_id`), bug 8 (comment-drop), bug 9 (contacts filters), bug 14 (`webhook_secret` now `write_only`), bug 29 (accounts PUT order), bug 31 (leads access User/Profile), bug 36 (escalation duplicate → serializer 400).
- **Frontend:** #16 (goals gate now uses server `data.can_edit`), #1 (live comment UI posts via server action; the localStorage `api.js` path survives only as dead code), #22 (Salesforce settings pages removed).
- **Infra:** the notification **SSE stream was replaced with polling** — the root of the `UND_ERR_HEADERS_TIMEOUT` dev-server hang is gone.

### 🔧 Still open — fixed here (on `upstream-fixes`)
bugs 1/2/3/23, 10, 27 (id), 32, 33, 34, 35, the opportunity-kanban RBAC bug; frontend #7, #24.

### ⏭️ Still open — deferred (needs your call or a bigger change)
- **bug 27 `apikey` exposure** — the list still returns `apikey` in plaintext to any member; gating/masking it could break a UI that shows the key to admins. Your call.
- **`compaign` typo** (`common/utils.py` LEAD_SOURCE) — fixing the stored value needs a data migration for existing rows. Discuss.
- **bug 12** (`per_page`/`page_number` ignore `limit`) — part of the pagination tech-debt (#25/#26), a coordinated breaking change — outside the "safe" scope you chose.
- **frontend #26** (routing condition *Value* is free-text for known-choice fields) — needs per-field choice-list wiring; a design decision.
- **Typos** `sucessfully` (×4) and `doesnot` (×2 remaining) — cosmetic, safe find-replace; left for a quick typo PR.
- **Broader frontend UX/perf** (#8 over-fetch, #10–15, #17–21, #23, #25) — larger reworks / UX polish; the frontend rewrite may have shifted some, not individually re-verified.
