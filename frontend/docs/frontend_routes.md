# Frontend Route & Access Reference

Route map for the SvelteKit frontend (`frontend/`, `svelte-crm`), covering every user-navigable page and every internal API endpoint, with the access level each requires.

- **Framework:** SvelteKit 2 (file-based routing under `frontend/src/routes/`)
- **Route groups:** `(app)` = authenticated shell, `(no-layout)` = bare pages (auth, public portals), `api` = server-side proxy endpoints
- **Total:** 55 page routes (54 rendered `+page.svelte` + `/logout`, a server-only redirect) · 34 internal API endpoints

---

## How access control works

There are **two independent layers**. A route's real access level is the combination of both.

### Layer 1 — the server hook (auth + org gate)

`frontend/src/hooks.server.js` runs on every request. It decodes the JWT from the `jwt_access` cookie and classifies the path:

| Class | Paths | Requirement |
|---|---|---|
| **Public** | `/login`, `/logout`, `/bounce` (prefix match) | none |
| **Auth-only** | `/org` (prefix match) | valid JWT (no org needed) |
| **Protected** | everything else | valid JWT **and** an org context (else redirect to `/login` or `/org`) |

The hook does **not** check role. Admin-vs-user is decided entirely in Layer 2.

### Layer 2 — per-page role gate (`+page.server.js`)

Admin pages enforce role inside their `load()`:

```js
if (profile?.role !== 'ADMIN' && !profile?.is_organization_admin) {
  throw error(403, 'Only admins can manage …');
}
```

The role comes from the JWT `role` claim (`ADMIN` / `USER`), plus the `is_organization_admin` flag. The backend independently re-checks role on every write, so these frontend gates are UX, not the security boundary.

> **Sidebar note:** `AppSidebar.svelte` shows **all** settings links (Tags, Routing, Escalation, …) to every user regardless of role — there is no role check in the navigation. A non-admin who clicks an admin link reaches the page and then sees a `403` error screen from the `load()` gate. The gate is correct; the menu just isn't filtered to match.

### Access legend

| Badge | Meaning |
|---|---|
| 🌐 **Public** | No login required |
| 🔑 **Auth-only** | Logged in; org context not required |
| 👥 **Both** | Any authenticated member of the org (ADMIN or USER) |
| 🛡️ **Admin only** | `load()` throws `403` / permission error for non-admins |
| 🟡 **Both, role-aware** | Page loads for everyone, but shows/enables more for admins |

---

## Access summary

| Access | Count | Routes |
|---|---|---|
| 🛡️ Admin only | 9 | `/users`, `/settings/tags`, `/settings/reopen`, `/settings/custom-fields`, `/settings/routing`, `/settings/escalation`, `/settings/ticket-approvals`, `/settings/inbound-email`, `/settings/business-hours` |
| 🟡 Both, role-aware | 4 | `/timesheet`, `/tickets/approvals`, `/settings/macros`, `/settings/organization` |
| 👥 Both (any member) | 30 | all CRM record pages, tickets, tasks, invoices, solutions, goals, profile, support, api-tokens, salesforce |
| 🔑 Auth-only | 2 | `/org`, `/org/new` |
| 🌐 Public | 6 | `/login`, `/login/verify`, `/logout`, `/bounce`, `/csat/[token]`, `/portal/*/[token]` |

---

## Page routes

### Authentication & entry — `(no-layout)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/login` | 🌐 Public | `(no-layout)/login/+page.svelte` | Magic-link / Google sign-in |
| `/login/verify` | 🌐 Public | `(no-layout)/login/verify/+page.svelte` | Magic-link code verification (prefix of `/login`) |
| `/logout` | 🌐 Public | `(no-layout)/logout/+page.svelte` | Clears JWT cookies |
| `/bounce` | 🌐 Public | `(no-layout)/bounce/+page.svelte` | OAuth/redirect landing |
| `/org` | 🔑 Auth-only | `(no-layout)/org/+page.svelte` | Pick / switch organization |
| `/org/new` | 🔑 Auth-only | `(no-layout)/org/new/+page.svelte` | Create a new organization |

### Public customer portal — `(no-layout)` ⚠️ see caveat

| Path | Intended access | Source | Notes |
|---|---|---|---|
| `/csat/[token]` | 🌐 Public | `(no-layout)/csat/[token]/+page.server.js` | Anonymous CSAT survey; token is the only auth |
| `/portal/invoice/[token]` | 🌐 Public | `(no-layout)/portal/invoice/[token]/+page.server.js` | Customer invoice view; loader fetches `/api/public/invoice/{token}/` |
| `/portal/estimate/[token]` | 🌐 Public | `(no-layout)/portal/estimate/[token]/+page.server.js` | Customer estimate view; accept/decline |

> ⚠️ **These three are coded as public but are not reachable anonymously.** The hook's `PUBLIC_ROUTES` list contains only `/login`, `/logout`, `/bounce` — it does **not** include `/csat` or `/portal`. So an unauthenticated customer opening an emailed portal/survey link is classified as "Protected" and redirected to `/login`. Each loader's own comment says *"No authentication required"*, and the backend endpoints they call are the same ones blocked by backend [bug 2](../../backend/docs/bug_list.md). Fix: add `/csat` and `/portal` to `PUBLIC_ROUTES` in `frontend/src/hooks.server.js`.

### Home & CRM records — `(app)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/` | 👥 Both | `(app)/+page.svelte` | Dashboard (`GET /api/dashboard/`) |
| `/leads` | 👥 Both | `(app)/leads/+page.svelte` | Lead list / pipeline |
| `/leads/[id]` | 👥 Both | `(app)/leads/[id]/+page.svelte` | Lead detail |
| `/leads/[id]/edit` | 👥 Both | `(app)/leads/[id]/edit/+page.svelte` | Lead edit |
| `/contacts` | 👥 Both | `(app)/contacts/+page.svelte` | Contact list |
| `/accounts` | 👥 Both | `(app)/accounts/+page.svelte` | Account list |
| `/accounts/[id]` | 👥 Both | `(app)/accounts/[id]/+page.svelte` | Account detail |
| `/opportunities` | 👥 Both | `(app)/opportunities/+page.svelte` | Deal list |
| `/opportunities/[id]` | 👥 Both | `(app)/opportunities/[id]/+page.svelte` | Deal detail |
| `/opportunities/[id]/edit` | 👥 Both | `(app)/opportunities/[id]/edit/+page.svelte` | Deal edit |
| `/goals` | 👥 Both | `(app)/goals/+page.svelte` | Sales goals |

### Support desk — `(app)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/tickets` | 👥 Both | `(app)/tickets/+page.svelte` | Case/ticket list |
| `/tickets/[id]` | 👥 Both | `(app)/tickets/[id]/+page.svelte` | Ticket detail |
| `/tickets/analytics` | 👥 Both | `(app)/tickets/analytics/+page.svelte` | FRT/MTTR/SLA dashboards |
| `/tickets/approvals` | 🟡 Both, role-aware | `(app)/tickets/approvals/+page.server.js` | Approval inbox; `isAdmin` flag widens visibility |
| `/solutions` | 👥 Both | `(app)/solutions/+page.svelte` | Knowledge base list |
| `/solutions/[id]` | 👥 Both | `(app)/solutions/[id]/+page.svelte` | Solution detail |
| `/solutions/new` | 👥 Both | `(app)/solutions/new/+page.svelte` | Create solution |
| `/support` | 👥 Both | `(app)/support/+page.svelte` | Help-desk landing |

### Work management — `(app)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/tasks` | 👥 Both | `(app)/tasks/+page.svelte` | Task list |
| `/tasks/board/[boardId]` | 👥 Both | `(app)/tasks/board/[boardId]/+page.svelte` | Kanban board |
| `/tasks/calendar` | 👥 Both | `(app)/tasks/calendar/+page.svelte` | Task calendar |
| `/timesheet` | 🟡 Both, role-aware | `(app)/timesheet/+page.server.js` | Own entries for USER; admins can view others' |

### Billing — `(app)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/invoices` | 👥 Both | `(app)/invoices/+page.svelte` | Invoice list |
| `/invoices/[id]` | 👥 Both | `(app)/invoices/[id]/+page.svelte` | Invoice detail |
| `/invoices/new` | 👥 Both | `(app)/invoices/new/+page.svelte` | Create invoice |
| `/invoices/estimates` | 👥 Both | `(app)/invoices/estimates/+page.svelte` | Estimates |
| `/invoices/products` | 👥 Both | `(app)/invoices/products/+page.svelte` | Product catalog |
| `/invoices/recurring` | 👥 Both | `(app)/invoices/recurring/+page.svelte` | Recurring invoices |
| `/invoices/templates` | 👥 Both | `(app)/invoices/templates/+page.svelte` | Invoice templates |
| `/invoices/reports` | 👥 Both | `(app)/invoices/reports/+page.svelte` | Revenue reports |

### Account & settings — `(app)`

| Path | Access | Source | Notes |
|---|---|---|---|
| `/profile` | 👥 Both | `(app)/profile/+page.svelte` | Own profile |
| `/users` | 🛡️ Admin only | `(app)/users/+page.server.js` | Users & Teams; non-admin gets *"You do not have permission to access this page"* |
| `/settings/organization` | 🟡 Both, role-aware | `(app)/settings/organization/+page.server.js` | Loads for all members; org edits enforced server-side by the API |
| `/settings/api-tokens` | 👥 Both | `(app)/settings/api-tokens/+page.server.js` | Personal Access Tokens — each user manages only their own; no role gate |
| `/settings/macros` | 🟡 Both, role-aware | `(app)/settings/macros/+page.server.js` | Loads for all (personal + org macros); `isAdmin` controls org-macro editing |
| `/settings/salesforce` | 👥 Both | `(app)/settings/salesforce/+page.server.js` | Salesforce connection; no role gate in loader |
| `/settings/salesforce/import` | 👥 Both | `(app)/settings/salesforce/import/+page.server.js` | Import wizard; redirects to `/settings/salesforce` if not configured |
| `/settings/tags` | 🛡️ Admin only | `(app)/settings/tags/+page.server.js` | `403` — *"Only admins can manage tags"* |
| `/settings/reopen` | 🛡️ Admin only | `(app)/settings/reopen/+page.server.js` | `403` — *"Only admins can manage the reopen policy"* |
| `/settings/custom-fields` | 🛡️ Admin only | `(app)/settings/custom-fields/+page.server.js` | `403` — *"Only admins can manage custom fields"* |
| `/settings/routing` | 🛡️ Admin only | `(app)/settings/routing/+page.server.js` | `403` — *"Only admins can manage routing rules"* |
| `/settings/escalation` | 🛡️ Admin only | `(app)/settings/escalation/+page.server.js` | `403` — *"Only admins can manage escalation policies"* |
| `/settings/ticket-approvals` | 🛡️ Admin only | `(app)/settings/ticket-approvals/+page.server.js` | `403` — *"Only admins can manage approval rules"* |
| `/settings/inbound-email` | 🛡️ Admin only | `(app)/settings/inbound-email/+page.server.js` | `403` — *"Only admins can manage inbound mailboxes"* |
| `/settings/business-hours` | 🛡️ Admin only | `(app)/settings/business-hours/+page.server.js` | `403` — *"Only admins can manage business hours"* |

> Don't confuse **`/tickets/approvals`** (🟡 both — the approval inbox agents use) with **`/settings/ticket-approvals`** (🛡️ admin — the rule editor).

---

## Internal API endpoints (`src/routes/api/*`)

These are SvelteKit server routes — a backend-for-frontend proxy layer the browser calls; they forward to the Django API with the JWT from cookies. All sit under the hook's **Protected** class, so every one requires **auth + org (👥 Both)**. Role is enforced downstream by Django (e.g. approval-rule writes are admin-only at the API, even though the proxy itself has no role check).

| Endpoint | Methods | Backend-enforced role |
|---|---|---|
| `/api/cases/search` | GET | any member |
| `/api/cases/analytics/[metric]` | GET | any member |
| `/api/cases/analytics/export` | GET | any member |
| `/api/cases/[id]/activities` | GET | any member |
| `/api/cases/[id]/tree` | GET | any member |
| `/api/cases/[id]/link` | POST | any member |
| `/api/cases/[id]/close-with-children` | POST | any member |
| `/api/cases/[id]/request-approval` | POST | any member |
| `/api/cases/[id]/solution-suggestions` | GET | any member |
| `/api/cases/[id]/solutions` | POST | any member |
| `/api/cases/[id]/watch` | POST, DELETE | any member |
| `/api/cases/[id]/watchers` | GET | any member |
| `/api/cases/[id]/time-entries` | GET, POST | any member |
| `/api/cases/[id]/time-entries/start` | POST | any member |
| `/api/cases/[id]/time-summary` | GET | any member |
| `/api/cases/approval-rules` | GET, POST | **admin** for POST |
| `/api/cases/approval-rules/[id]` | GET, PUT, DELETE | **admin** for PUT/DELETE |
| `/api/cases/approvals` | GET | any member (own inbox) |
| `/api/cases/approvals/[id]/approve` | POST | designated approver |
| `/api/cases/approvals/[id]/reject` | POST | designated approver |
| `/api/cases/approvals/[id]/cancel` | POST | requester / admin |
| `/api/invoices/from-time-entries` | POST | any member |
| `/api/macros` | GET | any member |
| `/api/macros/[id]/render` | POST | any member |
| `/api/notifications` | GET | own feed |
| `/api/notifications/[id]` | DELETE | own feed |
| `/api/notifications/[id]/read` | POST | own feed |
| `/api/notifications/read-all` | POST | own feed |
| `/api/notifications/stream` | GET | own feed (SSE) |
| `/api/salesforce-import-poll` | GET | any member |
| `/api/time-entries/timesheet` | GET | own; admins see others' |
| `/api/time-entries/unbilled` | GET | any member |
| `/api/time-entries/[id]` | PUT, DELETE | owner / admin |
| `/api/time-entries/[id]/stop` | POST | owner |

> In addition, 42 `+page.server.js` files expose SvelteKit **form actions** (POST) for their own pages (create/update/delete). These share the page's access level — e.g. the actions on `/settings/tags` are admin-only because the page's `load()` already blocked non-admins.

---

## Findings

1. **Public portal/CSAT pages are unreachable anonymously** (detailed above). The frontend hook's `PUBLIC_ROUTES` omits `/csat` and `/portal`, so emailed customer links redirect to `/login`. Mirrors backend [bug 2](../../backend/docs/bug_list.md). One-line fix in `hooks.server.js`.
2. **Sidebar isn't role-filtered.** Every settings link shows for all users; the 9 admin-only pages rely on their `load()` gate to reject non-admins with a `403` screen. Functional and safe, but a non-admin sees links that always error. Consider hiding admin links when `role !== 'ADMIN'`.
3. **`/settings/organization` and `/settings/salesforce` have no frontend role gate** while the other settings pages do. They render for any member; whether that's intended depends on whether org/Salesforce config should be admin-only — worth confirming, since the backend is the only thing enforcing write restrictions there.
