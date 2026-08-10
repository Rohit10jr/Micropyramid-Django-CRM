# Frontend Issues — found during manual API testing

Bugs that live in the **SvelteKit frontend**, not the Django API. In every case the backend responds *correctly* (its `403`/`400` are the right answer to what the browser sent) — the defect is client-side. Backend defects live in [`../../backend/docs/bug_list.md`](../../backend/docs/bug_list.md); the chronological test record is [`../../backend/docs/api_test_log.md`](../../backend/docs/api_test_log.md).

**Severity:** 🔴 breaks a feature / harms the server · 🟠 feature broken but contained · 🟡 inconsistency / cosmetic.

---

## 1. 🔴 `api.js` (client-side, localStorage auth) is incompatible with the app's httpOnly-cookie auth

**The single biggest defect — one root cause, three symptoms.** The app stores the JWT in an **httpOnly cookie** (JS can't read it). Most calls go through the SvelteKit **server** proxy (`+page.server.js` / `api-helpers.js`), which reads the cookie server-side and works. But some features call Django **directly from the browser** via `frontend/src/lib/api.js`, which authenticates from **localStorage** — which is empty — so those requests carry **no token** and Django returns `403`.

Confirmed symptoms:
- **Comments 403.** `POST /api/<entity>/comment/<pk>/` (leads, contacts, **accounts**, **tasks**) → 403 "Organization context is required" (a CORS `OPTIONS` preflight precedes it — the fingerprint of a client-side call). `api.js:411-433`.
  - **Opportunities is worse — 404, not 403.** The client posts to **singular** `/api/opportunity/comment/<pk>/`, but the app is mounted at **plural** `/api/opportunities/` (`backend/common/app_urls/__init__.py:12`), so the path doesn't resolve → **404**. Two stacked defects: wrong path prefix *and* the api.js no-JWT problem. Even with the path fixed it would 403 like the others. (Correct create-comment call is `POST /api/opportunities/<pk>/` — the detail POST — routed through the server proxy.)
- **Drawer dropdowns empty.** Owner / teams / tags / contacts multi-selects show "None selected" because the options fetch 403s.
- **🔴 Runaway request loop (contacts drawer).** `loadDropdownOptions` (`contacts/+page.svelte:121`) fetches `/users/` + `/tags/` via `api.js` → 403; `dropdownOptionsLoaded` is set only on success (`:147`) and `apiRequest('/users/')` has no `.catch` (`:129`), so the flag stays false; the `$effect` at `:329` re-fires whenever `drawerOpen && !dropdownOptionsLoaded` → a **tight retry loop, no backoff**, firing hundreds of `403`s in seconds and hammering the server.

- **Dev warning: "Avoid calling `fetch` eagerly during server-side rendering".** Emitted when a component invokes an `api.js` function during component init/SSR (the module uses the bare global `fetch` + a `localStorage` token, `api.js:197-215`) instead of doing it in `load`/`onMount`. Dev-only (absent in a production build), but it fingerprints the exact misuse: the same call runs server-side/unauthenticated → **403**, so it correlates with "update failed" reports. Two instances appear per affected page (SSR pass + hydration).

**Fix:** route these calls through the SvelteKit **server proxy** (as the working pages do) instead of client-side `api.js`; and add a failure guard so a failed options-load doesn't retry forever. Moving the data-load into `load()`/form actions also clears the eager-SSR-fetch warning.

**Note:** this frontend 403 *masks* backend [bug 8](../../backend/docs/bug_list.md#bug-8) (contacts/accounts silently drop a comment) — the request never reaches Django, so bug 8 can only be seen via direct/curl calls.

---

## 2. 🟠 Date pickers don't emit a value (Leads)

The `DateRangeFilter` never produces a value, so the filter has no effect. Affects the **leads list filter**, the **leads drawer** (Last Contact / Follow-up), and the **leads edit page**. Backend supports the filter and the loader forwards it correctly (`leads/+page.server.js:55` maps `created_at_gte` → `created_at__gte`) — the component just never emits. **Contrast: the Contacts date filter WORKS** (`GET /api/contacts/?…&created_at__gte=…&created_at__lte=…` → 200), which proves the backend is fine and leads is the outlier. Live check needed: does the popover open; presets ('Today') apply in one click vs the calendar needing two.

---

## 3. 🟠 Dedicated lead edit page (`/leads/<id>/edit`) submits invalid choices

Separate full-page form from the drawer; sends malformed values the backend correctly rejects (`400 "not a valid choice"`):
- **Status casing** — submits `UPPERCASE_UNDERSCORE` (`ASSIGNED`) but `LEAD_STATUS` values are lowercase-with-spaces (`assigned`). `normalizeStatus` (`edit/+page.svelte:53-55`) converts for display but never back for submission.
- **Country free-text** — an `<Input>` (`edit/+page.svelte:269`) instead of a dropdown, so "USA" is sent but the field wants a country *code* (`US`). The list page has the dropdown; this page is missing it.

---

## 4. 🟠 Contacts has no dedicated detail/edit page

Leads, Accounts, and Opportunities all have a `/(app)/<entity>/[id]/` route; **Contacts only has the list** (`/contacts`). So the contacts drawer has **no "expand" button** — there's nowhere to expand to. Inconsistent with the other three record types; the per-contact page is simply missing.

---

## 5. 🟡 "Pipeline" and "Leads" sidebar items both link to `/leads`

`AppSidebar.svelte:180` (Pipeline) and `:184` (Leads) share `href: '/leads'`, so clicking Pipeline shows the Leads list, and **both** highlight as active on `/leads` (active = `currentPath === href`). Other Records items have unique hrefs. Fix: give Pipeline a distinct route (leads kanban view) or remove the duplicate.

---

## 6. 🟡 Duplicated `limit`/`offset` query params

`GET /api/tasks/?limit=10&offset=0&ordering=-created_at&limit=10&offset=0` and the equivalent on `/opportunities` — params appended twice by the client. Harmless (backend uses one), but sloppy.

---

## 7. 🔴 Create button multi-submits — confirmed creating duplicate records

The submit handler fires the create request **multiple times per click** (no in-flight guard / disabled-while-submitting), and this now has a confirmed data-loss repro, not just a risk:

- **Tasks (confirmed duplicates).** One "Create task" click fired **`POST /api/tasks/` seven times in ~3 s** (11:42:32–35), **all `200`** → **7 duplicate tasks** actually created (the kanban payload grew 9836 → 11727 B). The user then had to delete ~6 of them by hand (a string of `DELETE /api/tasks/<id>/`). So on tasks the bug reliably produces duplicates.
- **Routing rules (confirmed duplicates).** One "Create rule" click fired `POST /api/cases/routing-rules/` **twice, both `201`** (12:06:43) → two identical rules; the user deleted one. 4th form to show this (tasks, leads, routing, …).
- **Escalation policies (double-submit → backend 500).** One "Create policy" click fired `POST /api/cases/escalation-policies/` twice for the same priority; the 2nd raced past the serializer's uniqueness check and hit the DB `(org,priority)` unique constraint → an **uncaught `IntegrityError` → 500** ([backend bug 36](../../backend/docs/bug_list.md#bug-36)). Here the multi-submit doesn't just risk duplicates — it *triggers a server crash*.
- **Leads (near miss).** Earlier, creating a lead fired `POST /api/leads/` three times in the same second (`400`, `200`, `400`) — only one `200`, so one lead, but the same root cause.

**Not just create — edits double-fire too.** Confirmed on the inbound-mailbox form: a single "Save" fired `PUT /api/cases/mailboxes/<id>/` **twice** (14:49:46). So the double-submit is a general submit-handler problem, not create-only. (Some forms are clean — the approval-rules create fired a single `201` — so it's form-specific, but widespread.)

**Severity raised to 🔴:** on tasks it demonstrably creates duplicate records (data integrity), not merely risks it. Likely affects most create/edit forms. **Fix:** disable the submit button while a request is in flight and guard against concurrent submits (idempotency key or a per-form "submitting" flag).

---

## 8. 🟡 Heavy over-fetching on every interaction

Every filter change or drawer action refetches the **full reference set** — `tags` + `users` + `teams` + `contacts` + the list — 5+ requests, even when only one filter changed and the reference data (users/teams/tags) is static within a session. Combined with **large payloads** (dashboard 294 KB, opportunities 207 KB, cases 158 KB, accounts 137 KB — no field-limiting, full nested objects), a single click can pull ~1 MB. Also seen: opening one record refetches its detail (`GET /api/<entity>/<id>/`) several times. Not a correctness bug, but a real performance cost. Fix: cache the static reference lists for the session; only refetch the list that changed; trim list payloads to the fields the table needs.

---

## 9. 🟠 Create/update actions swallow the backend's field-validation error (generic 500)

When Django rejects a create/update with a `400` + field errors, the SvelteKit form action **discards the reason** and returns a generic 500. In `accounts/+page.server.js` the `create` action wraps the API call in `try/catch` and does `return fail(500, { error: 'Failed to create account' })` (`:287-290`); `update` is identical (`:366-369`). Since `apiRequest` throws on a non-2xx, the real body — e.g. `{"errors":{"website":["Enter a valid URL."]}}` — is caught and dropped, so the user sees only "Failed to create account" with **no field, no reason**.

**Live proof.** Creating an account with a website typed as `acme.com` (no `http(s)://`) → Django `400` "Enter a valid URL" (`Account.website` is a `URLField`). The user got no usable feedback and **retried the identical input**, failing again (`POST /api/accounts/` → 400 twice, 34 s apart). A correct backend rejection is rendered as an unactionable error.

**Fix:** in the `catch`, forward the backend's status + `errors` (`return fail(err.status ?? 500, { errors: err.body?.errors })`) and render them per-field. Also mask the two most common inputs that trigger it: **website** (prepend `https://` if the user omits the scheme, or use `<input type="url">` with a hint) and **email**. This pattern is shared across the entity create/update actions, so fix it once in the helper if possible. Distinct from #7 (multi-submit) — here the single submit *does* reach the server; the failure just isn't surfaced.

---

## 10. 🟡 Accounts table has no inline cell editing (Contacts does)

On `/contacts` a field can be edited **two** ways — the side drawer **and** inline in the table (click a cell, edit in place). On `/accounts` only the **drawer** works; the inline path is missing. This is a frontend feature-parity gap, not an API limit: `PATCH /api/accounts/<id>/` already works (test log row 35).

Both pages render the **same** `CrmTable` component; the difference is one wired-up prop:

| | Contacts | Accounts |
|---|---|---|
| `CrmTable` prop | `onRowChange={handleRowChange}` (`contacts/+page.svelte:860`) | **absent** — only `onRowClick` (`accounts/+page.svelte:906-912`) |
| Per-cell save | `handleQuickEdit` → `updateForm.requestSubmit()` → PATCH (`:631-643`) | none |
| Columns | several marked `editable` | not marked (`createdAt` is `editable: false`, `:200`) |

Without an `onRowChange` callback, `CrmTable` has nowhere to send an inline edit, so its cells stay read-only.

**Fix:** mirror the contacts page — add an `onRowChange` handler on `/accounts` that maps `(row, field, value)` to the existing `update` server action (PATCH), and mark the editable columns `editable: true`. Low-risk; the backend and the `update` action already exist. *(While doing so, apply issue #9's error-surfacing fix so an inline edit that 400s — e.g. a bad website URL — shows the reason instead of failing silently.)*

---

## 11. 🟠 Account detail-page "Edit" button navigates away instead of editing

`/accounts/<id>` is a proper detail page (good — contacts still lacks one, see #4). But its header **Edit** button doesn't open an editor; it runs `goto('/accounts?view=<id>')` (`[id]/+page.svelte:263-269`), leaving the detail route and landing back on the **list**, where a `$effect` is supposed to open the side drawer:

```js
// accounts/+page.svelte:374-379
} else if (viewId && accounts.length > 0 && !drawerOpen) {
  const account = accounts.find((a) => a.id === viewId);
  if (account) { selectedAccount = account; drawerMode = 'view'; drawerOpen = true; }
}
```

Two problems:
1. **Wrong altitude.** Clicking "Edit" on a record's own page bounces the user to a different route + reopens a drawer, rather than editing in place (a modal/inline form on the detail page). The detail page has no in-place edit path at all.
2. **Can silently no-op.** The drawer only opens when `accounts.length > 0 && !drawerOpen`. It also opens in `drawerMode = 'view'` (there is no dedicated "edit" mode — `view` doubles as the editor), so even when it works, the affordance labelled "Edit" produces a read-through drawer, which reads as "nothing happened."

Live symptom (user-reported): the Edit button "doesn't work." Exact runtime failure (drawer doesn't open vs opens but looks read-only) worth confirming in the browser, but the root cause is the indirect bounce-to-list design.

**Fix:** give the detail page its own edit affordance — an in-place modal/drawer, or a `/accounts/<id>/edit` route — instead of routing back to the list. If the list drawer is meant to be the single editor, at least make the button open it reliably (don't gate on `accounts.length`) and land the user in an obviously editable state. Related: #10 (accounts also lacks inline table editing) — both stem from the accounts edit UX being drawer-only and list-centric.

---

## 12. 🟡 Opportunities drawer uses a bespoke "Open full detail" link, not the standard expand icon

The shared **CrmDrawer** already has a built-in "open full page" affordance: a `Maximize2` icon button in the drawer header, shown whenever the caller passes a `fullPageHref` (`CrmDrawer.svelte:182-187`). **Leads** uses it — `fullPageHref={/leads/<id>}` (`leads/+page.svelte:1791`) → the drawer shows the expand icon. **Opportunities does not** pass `fullPageHref`; instead it hand-rolls a text link **"Open full detail ↗"** (`ArrowUpRight`) inside the drawer body's `activitySection` (`opportunities/+page.svelte:1475-1481`). Same destination, different control and placement — an inconsistency between two drawers built on the same component.

**Fix:** pass `fullPageHref={`/opportunities/${selectedRow.id}`}` to the opportunities `CrmDrawer` and delete the custom link, so both entities present the same header expand icon.

---

## 13. 🟠 Dead three-dot "More" button on every detail page

The record detail pages render a three-dot button that does nothing — no `onclick`, no menu:

```svelte
<Button variant="ghost" size="icon" aria-label="More"><MoreHorizontal class="size-4" /></Button>
```

Confirmed on **opportunities** (`opportunities/[id]/+page.svelte:109`) and **accounts** (`accounts/[id]/+page.svelte:260-262`); user reports the same on **leads**. It's a shared dead control — the button looks actionable (hover state, cursor) but clicking it is a no-op, so users hunt for actions (delete, duplicate, convert, deactivate…) that never appear. Either wire it to a dropdown menu with the record actions, or remove it. The adjacent **Edit** button is fine — on the opportunity detail page it correctly navigates to the dedicated `/opportunities/<id>/edit` page (`:110`); the `/edit` page itself has no three-dot button.

---

## 14. 🟠 Horizontal scroll paints the page header *over* the sidebar (z-index tie)

On a narrow viewport a wide table (e.g. opportunities, with many columns) forces a horizontal scrollbar. Scrolling right, the **table slides correctly *under* the sidebar**, but the **page header ("Opportunities" title bar) slides *over* the sidebar** — the two disagree on stacking.

**Root cause — equal z-index, DOM order breaks the tie:**
- Desktop **sidebar**: `fixed inset-y-0 z-10` (`ui/sidebar/sidebar.svelte:86`)
- **PageHeader**: `sticky top-0 z-10` (`layout/PageHeader.svelte:40`)

Both are `z-10`. The header sits later in the DOM (inside `Sidebar.Inset`, after `AppSidebar`), so at an equal z-index it wins the paint order and renders on top of the fixed sidebar. The **table** is static (no stacking context), so the `fixed z-10` sidebar correctly paints above it. Compounding this: `sticky top-0` pins the header **vertically only** — when the inset scrolls horizontally the header is dragged left with the content (nothing pins it horizontally), so it travels into the sidebar's column and overlaps it.

**Fix (either/both):**
1. **Contain the horizontal overflow to the table**, not the whole page — wrap the table in its own `overflow-x:auto` container so the header/inset never scroll sideways (the header then never moves over the sidebar). This is the cleaner fix and also stops the whole page from scrolling horizontally.
2. **Raise the sidebar above the header** — give the fixed sidebar a higher stacking level than the sticky header (e.g. sidebar `z-30`, header `z-20`) so it always paints on top regardless of scroll.

**Scope:** global, not opportunities-only — any list page using `PageHeader` + a table wider than the viewport. Opportunities just surfaces it first because it has the most columns.

---

## 15. 🟠 `DateRangeFilter` silently drops its `label` — the two opportunities date filters are indistinguishable

The `DateRangeFilter` trigger button renders only a calendar icon + `displayText` — where `displayText` is the selected range, or the `placeholder` (default **"Select dates"**) when empty (`DateRangeFilter.svelte:96-104`, `:189-190`). The **`label` prop is never rendered**: it's destructured as `label: _label = ''` (`:22`) and used **nowhere** in the template. So a caller's `label` is accepted and ignored.

On **opportunities** the filter strip has **two** of them (`opportunities/+page.svelte:1372-1385`) — `label="Close Date"` (`closed_on`) and `label="Created"` (`created_at`) — so the user sees **two identical "Select dates" buttons** with no way to tell which filters which. Even after picking dates each button shows only its range (e.g. "Aug 1 – Aug 3"), never the field name, so they stay ambiguous. The user's report is correct: they read as a confusing duplicate, even though they filter different fields.

Why it slipped through: contacts (`:823`) and accounts (`:871`) each render **one** DateRangeFilter, and a lone unlabelled date button is unambiguous. The dropped label only bites when a page shows **more than one** — opportunities is the first, which is why the earlier "two date pickers, by design" reading was wrong: the two filters *are* intentional, but the missing label makes them unusable-as-distinct.

**Note — the two filter *different* fields:** "Close Date" → `closed_on`, "Created" → `created_at` (`opportunities/+page.svelte:1372-1385`). They are the same component used twice, not a copy-paste duplicate — so this is really *two* questions: (a) the component drops its label, and (b) does opportunities need both date dimensions at all?

**Two resolutions (pick per product intent):**
1. **Keep both, make them distinguishable (component fix).** Render `label` on the trigger — prefix the text (`Close Date: Aug 1 – Aug 3`) or use it as the empty-state button text instead of the generic "Select dates". Small change in `DateRangeFilter.svelte`; fixes every page that uses the component. Quick stopgap: pass distinct `placeholder`s (`"Close date"` / `"Created date"`).
2. **Keep only one (chosen direction — user prefers a single date filter on opportunities).** Deals are normally filtered by **close date**, so keep the **"Close Date"** filter and **remove the "Created"** one (`opportunities/+page.svelte:1379-1385`). This drops the `created_at` filter *capability* from the opportunities list (not just a redundant button) — acceptable if that dimension isn't needed. The underlying label bug still exists in the component, but with one filter left it no longer causes confusion here.

---

## 16. 🔴 Goals drawer has no Save button — the admin gate reads the (empty) client-side user

On `/goals`, clicking a row opens the edit drawer showing the form fields, a header **✕** and a footer **Cancel** — but **no Save button**. The two controls the user sees are both "cancel": the header ✕ (`goals/+page.svelte:624-630`) and the footer Cancel (`:835`), each just `drawerOpen = false`. The Save that should sit beside the footer Cancel is **hidden**.

**Root cause — same as #1.** The submit button is gated `{#if isAdmin}` (`:838-842`), and `isAdmin` comes from `getCurrentUser()` (`:69-70`), imported from the client-side `api.js`. `getCurrentUser()` reads the `USER` key from **localStorage** (`api.js:108-111`) — but the app authenticates via an **httpOnly cookie** and never populates that key, so it returns `null` → `isAdmin` is `false` **even for a verified admin**. Every `{#if isAdmin}` control then vanishes:

- **Save / Create** submit (`:838`) — "Save Changes" / "Create Goal"
- **Delete** in-drawer (`:822`)
- **"New Goal"** header button (`:371`) and empty-state **"Create Goal"** (`:419`)

**Net effect: goals create/edit/delete is unreachable through the UI for everyone, admins included** — the page is effectively read-only. The backend and the server actions are fine: `+page.server.js` runs create/update/delete with the cookie (`:155/:186/:226`); only the client can't render the trigger.

**Fix:** derive `isAdmin` from **server-provided** data, not `getCurrentUser()`. The loader already has `locals.user` (`+page.server.js:11`, cookie-based and correct) — return the user's role / `is_admin` in `data` and gate on `data.isAdmin`. Broadly, stop using `api.js` for auth state under the cookie-auth app (see #1).

**Audit note:** `getCurrentUser()` is imported by **6** list pages — tasks, opportunities, leads, accounts, contacts, goals. Goals is the one that gates its **primary Save** on it (hence the visible break); opportunities and accounts create/edit were seen working (POST 200 in the test log), so their gating differs — but all six should be checked for `isAdmin`-from-`getCurrentUser` gating that silently hides admin controls.

---

## 17. 🟡 Timesheet page is read-only — no way to add/log time, and no hint where to

`/timesheet` (`timesheet/+page.svelte`) is a **read-only weekly aggregate**: date-range + week-nav + profile filters, per-day entry lists, running-timer ticker, totals. It has **no add / edit / delete / start-timer control anywhere** — a user lands on "Timesheet", sees a "No entries" placeholder, and has no way to create an entry and no hint where to. Entries only link *out* to their case (`/tickets/<case>`, `:278`).

This is **by backend design**: time entries are **case-scoped** (`backend/cases/time_views.py:6-16`) — created on a ticket via `POST /api/cases/<pk>/time-entries/` (manual) or `POST /api/cases/<pk>/time-entries/start/` (timer), then stopped/edited/deleted via entry-scoped `/api/time-entries/<pk>/stop` · `PUT` · `DELETE`. The timesheet page only calls `GET /api/time-entries/timesheet/` and aggregates. So the CRUD exists — just not here.

Not broken code; a **discoverability gap** — the page reads as somewhere to *manage* time but offers nothing actionable. Fix options: add a "Log time" affordance (pick a ticket → create/start an entry), make listed entries editable/deletable inline via the entry-scoped endpoints, and/or give the empty state a hint ("Time is logged on tickets — open a ticket to start a timer").

**Good-pattern note (reference for [#16](#16-🔴-goals-drawer-has-no-save-button--the-admin-gate-reads-the-empty-client-side-user)):** the timesheet derives admin status the *right* way — server-side `locals.profile?.role === 'ADMIN'` in `timesheet/+page.server.js:34`, surfaced as `data.isAdmin` — so its admin-only profile filter works. Goals should copy exactly this instead of the client-side `getCurrentUser()`.

---

## 18. 🟠 Tasks page loads every other entity's full list on every visit (~11 requests, ~½ MB)

Opening `/tasks` fires a `Promise.all` of **ten** endpoints plus a custom-fields call (`tasks/+page.server.js:71-105`):

```
/tasks/   (+ /tasks/kanban/ in kanban view)   /users/   /accounts/   /contacts/
/teams/   /opportunities/   /cases/   /leads/   /tags/   + /custom-fields/?target_model=Task
```

A page that shows 10 tasks pulls the **full lists of six other record types**. Observed: accounts 111 KB + opportunities 181 KB + cases 143 KB + leads 56 KB + contacts 42 KB + tasks 10 KB + teams/tags/users ~4 KB ≈ **~550 KB across 11 round-trips** for one tasks view. This is the **worst instance of the over-fetching in #8** — no other page loads *every* other entity.

Two reasons it fetches them, both fixable:
1. **FK→name display.** The task serializer returns bare FK **ids** for `account` / `opportunity` / `case` / `lead`, so the loader pulls each entity's *entire* list and resolves id→name client-side (`getRelatedName`, `:147-157`) — ~500 KB of records just to label a few FKs.
2. **Drawer dropdowns.** The create/edit drawer links a task to an account/opportunity/case/lead/contact/team, so it wants those lists — but they load **eagerly on every page view**, even when the drawer is never opened.

**Why the terminal "storms" on a Tasks click:** the 11-call load, compounded by hover-preload (the cursor crossing sidebar items re-runs their loads) and the goals leaderboard/list poll interleaving (the repeated `opportunities/goals/…` + `get-teams-and-users` lines) — so one click produces many cascades back-to-back.

**It also re-fires on every filter/search change, not just page load.** Confirmed live: typing `home` in the search box and toggling `priority`/`tags` re-ran the **entire 11-endpoint cascade per change** — so a filtered task list re-pulled accounts (111 KB), opportunities (181 KB), cases (143 KB), leads (56 KB) *again* on each keystroke/toggle, dozens of times in a few minutes. The filter only needs to refetch `/tasks/` — the reference lists are invariant to the filter. Debounce the search and refetch only `/tasks/` (+ `/tasks/kanban/` in board view) on filter changes.

**Fix:**
- Have the **task serializer embed `{id, name}`** for `account`/`opportunity`/`case`/`lead` (as other serializers do), so the loader needs **zero** of those list calls for display. Backend change; related to the response-shape tech-debt in [bug_list #25/#26](../../backend/docs/bug_list.md#bug-25).
- **Lazy-load** the drawer dropdown lists only when the drawer opens (cache per session), not on every page load.
- Together these drop the tasks page from ~11 requests / ~550 KB to ~2 requests / ~15 KB.

---

## 19. 🟠 Task create submits stale form state, with no required-field validation

Two defects on the Tasks **create** side panel combine so that pressing **Create Task** on a seemingly-empty form creates a task from the *previous* form's values, with no warning (user-reproduced).

**1. `formState` isn't reset on close — only `addNewTask()` clears it.** `closeTaskSheet()` (`tasks/+page.svelte:669-676`) runs on drawer close **and** after a successful create/update (via `createEnhanceHandler` → `closeTaskSheet`, `:715-716`). It clears `sheetOpen` and `selectedTaskId` but **leaves `formState` fully populated** with the just-submitted/edited task. Nothing else resets it — only `addNewTask()` (`:596-615`) rebuilds it empty. So `formState` **leaks across drawer opens**, and the hidden create form reads straight from it (`:1609-1621`). Reset isn't centralized in the open/close lifecycle; it depends on one specific entry function being called, so any open path that misses it carries stale data into the next create.

**2. No client-side validation on create.** The "Create Task" button (`:1582`) calls `handleDrawerSave()` → `createForm.requestSubmit()` (`:998-1004`) with **zero** required-field checks. The only guard is server-side `if (!subject) return {success:false, error:'Subject is required'}` (`+page.server.js:314-316`), surfaced as a generic **toast** — not an inline field-level warning. Required fields aren't marked or validated in the drawer.

**Combined symptom:** open create, press Create without filling anything → because `formState` still carries the last form's `subject` (and other fields), the server accepts it and a task is created from the stale data, with no "please fill required fields" warning. (If `subject` genuinely were empty you'd instead get only a toast, never inline validation.) This is distinct from #7 (which is the *same* create firing multiple times) — here a single create submits the wrong, retained data.

**Fix:**
- Reset `formState` to `emptyTask` **centrally** — inside `closeTaskSheet()` and/or on entering create mode — so state can't leak between opens (don't rely on `addNewTask()` being the sole reset path).
- Add **client-side required-field validation** before `createForm.requestSubmit()`: block the submit and show inline errors on `subject` (and any other required field) instead of depending on a server toast.
- Combine with #7's in-flight guard so create can neither multi-submit nor submit stale state.

---

## 20. 🟠 Organization settings form is out of sync with the API — phantom fields save nothing, real fields missing

`/settings/organization` offers **Domain** and **Description** inputs, but the `Org` model has **no such columns** (`backend/common/models.py:100+` — Org has `name`, `company_name`, address block, `default_currency/country`; no `domain`, no `description`). The form PATCHes `{name, domain, description, default_currency, default_country}` (`+page.server.js:22-28`); DRF's `OrgSettingsSerializer` (`common/serializer.py:106-128`) silently ignores the two unknown keys, so:

- **Domain & Description never save** (dropped server-side) and are **never returned**.
- **They blank out after save.** On PATCH success the page reloads `GET /org/settings/` (response has no domain/description), and the Svelte `$effect` (`organization/+page.svelte:61-65`) resets the inputs from that reloaded `settings` → the two fields go empty. The user reads this as "the form wiped my values."

**Inverse problem — real fields the form doesn't expose.** The serializer *and* model **do** support `company_name, address_line, city, state, postcode, country, phone, email, website, tax_id, logo` — but the form only renders name/domain/description/currency/country. So the company-profile fields visible in Django admin can't be edited from the UI at all.

**Fix:** make the form match the serializer — **remove** Domain/Description (or add real model columns if the product wants them), and **add** the supported company/address inputs (`company_name`, `address_line`, `city`, `state`, `postcode`, `country`, `phone`, `email`, `website`, `tax_id`, `logo`). The blank-after-save disappears once the form only binds fields the API round-trips.

---

## 21. 🟠 `EditableMultiSelect` selection is broken across every form that uses it

The shared `EditableMultiSelect` (`ui/editable-field/EditableMultiSelect.svelte`) is used for every "assign users / teams / contacts / tags" multi-picker — **teams** (`users/TeamFormDialog.svelte:135`), **leads** drawer (assignees/teams/contacts/tags), and others — and it consistently fails: preselected values render as **"None selected"** and picks don't reflect/persist. It computes `selectedOptions = normalizedOptions.filter(opt => value.includes(opt.id))` (`:112`), so it only shows a selection when the **`value` ids exactly equal the option ids**. That match keeps breaking because callers feed **mismatched id shapes** — e.g. the teams form's options use `id: odId` (the Profile id, `users/+page.svelte:66`) while the preselected `value` comes from `team.users[].id`; on leads the relation ids vs `formOptions` ids differ. Result: the picker looks empty even when data exists.

This is distinct from the api.js auth failure (#1): here the options **are** loaded (server-side), so it's the component's id-matching/selection logic, not missing data. It's the single "every dropdown is broken" pattern the user keeps hitting.

**Fix:** normalize id types on both sides (stringify, and agree on Profile-id vs User-id) before the `includes` check; and verify the component emits/persists `onchange`. One fix to `EditableMultiSelect` (+ consistent option/value ids from callers) repairs teams, leads, and the rest at once.

---

## 22. 🟠 Salesforce settings/import UI calls backend endpoints that don't exist (all 404)

`/settings/salesforce` and `/settings/salesforce/import` are full UIs wired to a Salesforce integration API — `salesforce/status/`, `salesforce/credentials/`, `salesforce/connect/`, `salesforce/disconnect/`, `salesforce/import/…` (`settings/salesforce/+page.server.js:7-49`, `settings/salesforce/import/+page.server.js:10-108`). **None of these are mounted in the backend** — there is no `salesforce` Django app and no `/salesforce/` include (verified: no `backend/salesforce*` dir, nothing in `common/app_urls` or `crm/urls.py`). So `GET /api/salesforce/status/` → **404** (seen live, 12:11 & 12:31), and the whole feature is dead end-to-end: the connect/import flows can never work.

**Fix:** either **hide** the Salesforce settings section (and the import page) until the backend exists, or implement + mount the `salesforce` API. As-is it's a settings area that only produces 404s. (Also: the page should surface the 404 as "integration unavailable" rather than a generic failure.)

---

## 23. 🟡 Custom fields don't render on the Leads create/edit form (only the detail page) — and never at create time

Custom-field definitions render through `CustomFieldsPanel`, but coverage is uneven across the app:

- **Leads:** only the **detail page** `/leads/<id>` renders them (`leads/[id]/+page.svelte:274-278`, `target="Lead"`). The **leads list page + New-Lead / edit drawer** (`leads/+page.svelte`) render **none** — and `leads/+page.server.js` doesn't even fetch `/custom-fields/?target_model=Lead`. So a Lead custom field (e.g. "Priority Score") is **invisible when creating or drawer-editing a lead**; you must open the record's own page to see/set it.
- **Create-time gap is broader.** Even where the drawer *does* show custom fields (e.g. tasks), it's gated to existing records — `tasks/+page.svelte` wraps the panel in `{#if selectedTask && !isCreateMode}`. So custom fields generally **can't be filled during creation**; you create the record first, then edit to set them.
- Contacts render them in the list drawer; accounts/opportunities/tickets/invoices on their detail pages.

**Symptom (user-hit):** created a `target=Lead` custom field, didn't see it on the New-Lead form. Correct — it only appears on `/leads/<id>`. (A `target=Contact` field never shows on Leads at all — different record type.)

**Fix:** load `target_model=<Entity>` definitions in each list loader and render `CustomFieldsPanel` in the create/edit drawer (mirror the contacts page), including in **create** mode, so custom fields can be set when the record is first made. Leads is the most incomplete (no custom-field rendering in its list/drawer at all).

---

## 24. 🟠 Custom-fields Save gives no clear feedback on validation failure — reads as "button does nothing"

Live repro: saving a lead's custom field fired `PATCH /api/leads/<id>/` → **400 five times in ~2s** (user kept clicking), with **no visible error**. The save path is correctly wired and the backend returns a *specific* reason — `{"error":true,"errors":{"custom_fields":{"<key>":"is required" | "must be a number" | ...}}}` from `common/custom_fields.py:validate_payload` (required-empty → `:189-194`; bad number → `:84-92`). The failure surfacing is the problem:

- **No inline, field-level error** in `CustomFieldsPanel` — the backend names the exact field + reason, but it's never shown next to the field.
- Failure is only a **transient bottom-right `toast.error`** (`CustomFieldsPanel.svelte:98-100`). Easy to miss, and nothing persists between the rapid retries the missing feedback provokes.
- The submit button disables only during the in-flight request (`disabled={saving}`), so between clicks it looks fully active with no error state — inviting the exact multi-click the user did.

Net: a rejected save is indistinguishable from a no-op. (`api-helpers.js:80-85` already flattens the field errors into the thrown message, so the toast *should* carry the reason — but a corner toast is the wrong surface for form validation, and the field-level detail is lost.)

**Common trigger (so testers aren't stuck):** a **required** custom field saved empty, or a value that doesn't match the field type (e.g. non-numeric in a `number` field). An empty *non-required* field saves fine (validator drops it).

**Fix:** map `errors.custom_fields[key]` to inline errors under each field in `CustomFieldsPanel`, keep the error visible until corrected (persistent, not just a toast), and reflect a clear failed/disabled state so users don't blind-retry.

**Related — typed values can be silently lost before submit (draft reseed).** `CustomFieldsPanel` seeds its editable `draft` inside a `$effect` that reruns on *every* change to `values`/`definitions` (`:46-52`): `draft = { ...values }`. Since `values` is `$derived(data.customFieldValues)`, **any `invalidateAll()`** — after an action, a notification refresh, or client navigation — produces a fresh `data` object and re-runs the effect, **overwriting in-progress edits back to the stored values**. So a number you typed can revert to empty before you press Save (matches the observed empty `{"priority_score":""}` payload despite the user typing a value). Fix: seed `draft` once (on mount / when the record id changes), or merge new values without clobbering fields the user has edited.

---

## 25. 🟡 App feels sluggish/unresponsive in dev — mixed causes (investigate later)

User reports the whole frontend is slow to react to clicks. It's **not "Svelte is slow"** — it's a stack of factors, split into app-side (fixable in this repo) and environment (local machine):

**App-side (real, already tracked):**
- **Massive over-fetching (#8, #18).** Every interaction refetches full lists — accounts ~111 KB, opportunities ~181 KB, cases ~143 KB — and `/tasks` fires **11 requests / ~550 KB per load**, re-firing on each keystroke. That's real network + JSON-parse + re-render work on every click. This is the biggest app-side lever; fixing #8/#18 would sharply improve responsiveness.
- **Google Analytics baked in.** `frontend/src/app.html` hard-codes a GA4 tag (`G-JNWHD22PPN`) that fires `collect` beacons to google-analytics.com on every page view — pointless for a self-hosted/local CRM, adds external round-trips, and **fails noisily when offline** (the `collect?...` errors in the network tab). Recommend removing/guarding it.
- **Django dev server.** `runserver` is single-threaded and each response is 100–280 KB (plus the naive-datetime warnings) — slow backend replies the UI waits on. Use a threaded/prod server for realistic speed.

**Environment (not the code):**
- **Dev mode itself.** `npm run dev` (Vite) is unoptimized — on-the-fly compile, HMR, no minification, source maps. A production build (`npm run build` + `npm run preview`) is dramatically faster; the "good frontend apps" the user compares against were prod builds. This is likely the dominant factor.
- **Windows Defender scanning `node_modules`.** A well-known Vite-on-Windows slowdown (a repo `ripgrep` over the frontend dir literally timed out on `node_modules`). Add the project folder + `node_modules` to Defender exclusions.
- **Browser extensions (uBlock/adblock).** Interfere with requests (incl. the failing GA calls). Test in an incognito window with extensions off and cache enabled.

**Not related:** changing the **org title** has nothing to do with performance (it's a small settings write). The intermittent `net::ERR_INTERNET_DISCONNECTED` / Chrome "dinosaur" page is the **machine's network dropping** (Wi-Fi/adapter), which also makes SvelteKit's `__data.json` invalidation fetches fail and the app hang until reconnected — an environment issue that *compounds* the perceived slowness.

**Intermittent 500 "Something went wrong / Internal Error" on a route (e.g. `/leads/<id>`) with NO Django request** is the same class: SvelteKit navigates by fetching `/<route>/__data.json` from its own dev server to run the server `load`; if the network stack drops at that instant, the browser can't complete that fetch, the server `load` never runs (→ **no backend hit, empty Django terminal**), and SvelteKit renders its error page. **Diagnostic:** a SvelteKit 500's real stack prints in the **`npm run dev` (Vite/Node) terminal**, never the Django one — check there. If it shows a JS stack (not a network error), it's a genuine SSR render/`load` bug to fix; if it shows a fetch/network failure or nothing, it's the connection drop (environment). `api.js` is *not* the culprit for this crash — `getFromStorage` is SSR-guarded (`api.js:36-39`).

**Sibling routes sometimes render the *same* (stale) page after in-app navigation** — reported for `/settings/inbound-email` vs `/settings/business-hours` showing identical content. Verified this is **not** a duplicate-page bug: the two routes, their sidebar `goto()` targets (`AppSidebar.svelte:1198` / `:1206`), and their `+page.svelte` components are all **distinct and correct** (Inbound Email → mailboxes/webhook; Business Hours → calendar/holidays), and both render properly on a direct load (the user used each successfully). It's the **client-side navigation not swapping the page**: `goto()` fetches the target route's `__data.json` from the dev server, and when that fetch stalls/fails (same network-drop as the intermittent 500 above), SvelteKit keeps the current page displayed while the URL changes. **Diagnostic:** a hard refresh (Ctrl+Shift+R) on each URL shows the correct distinct page; if the stale page survives a hard reload, escalate as a real routing bug, otherwise it's this stale-nav symptom.

**Confirmed live on business-hours — backend is *not* at fault.** User clicked Business Hours from Home; the view stayed stuck on Home content; a hard refresh (Ctrl+Shift+R) on `/settings/business-hours` then returned a **500**. But `server.log` shows Django's `GET /api/business-hours/calendar/` returning **200 (460 B) consistently** across that whole window — so the 500 is purely the **frontend/network layer** (the SvelteKit `load`'s fetch or the browser→SvelteKit request failing under the network drop), not a backend or route-code bug. **Compounding factor worth fixing regardless:** the business-hours `load` has **no resilience** — `throw error(500, 'Failed to load business calendar')` on *any* fetch failure (`settings/business-hours/+page.server.js:43-45`), so a transient blip becomes a hard 500 with no cached/empty fallback. Fix: catch and degrade (return an empty calendar + a soft inline error) instead of throwing 500, and stabilize the underlying connection (#25 root).

**Suggested triage order:** (1) prod build to isolate dev-mode cost, (2) Defender exclusion for the repo, (3) incognito/no-extensions, (4) fix over-fetch #8/#18, (5) strip the GA tag. Sources: [SvelteKit perf docs](https://svelte.dev/docs/kit/performance), [kit#7917 slow HMR](https://github.com/sveltejs/kit/discussions/7917), [Vite Windows/AV slowness](https://www.pagespeedfix.com/blog/vite-react-performance/).

---

## 26. 🟡 Routing-rule condition "Value" is unvalidated free text → typos silently create dead rules

On `/settings/routing`, a condition's **Value** is a plain text `<Input>` (`settings/routing/+page.svelte:377`), even for fields whose valid values are a **known, closed set** — **Priority**, **Ticket type** (`case_type`), **Tag**, **Account**, **Mailbox**. The backend matches with an **exact, case-sensitive** comparison: `cases/routing.py:_coerce` just stringifies, and `eq` is `str(actual) == str(value)`. So if the admin types anything that isn't a byte-for-byte match of a real ticket value — wrong casing (`high` vs `High`), a label that isn't a real choice, a stray space — the condition is never true and **the rule silently matches nothing**: no assignment, no error, no warning. The rule looks configured but is dead.

**Impact:** routing is "set once, trust forever." A silently-dead rule means new tickets quietly go unrouted and nobody notices. Same class as the custom-field save (#24): the UI accepts input the backend will never match, and says nothing.

**Fix:** for known-choice fields, replace the free-text Value with the right control — a **Priority** dropdown, a **Ticket-type** dropdown, a **Tag** picker, an **Account** picker, a **Mailbox** picker (the page already loads `mailboxes` and even hints "Mailbox IDs available: …"). Keep free text only for `from_email_domain` and `custom_fields.*`. Alternatively/additionally: make `eq`/`contains` case-insensitive and validate the typed Value against the field's allowed set on save (warn on no-match). A "Test" dry-run exists on the page, but it only helps if the admin remembers to use it.

---

## Not bugs (documented so they're not re-flagged)

- **`/settings/tags` has no hard "Delete" — by design.** "Archive" **is** the delete: `DELETE /api/tags/<id>/` soft-archives (`is_active=False`, "Tag archived successfully", `tags_views.py:290`); Restore reverses it (`POST /api/tags/<id>/restore/`). No hard delete is exposed because tags are FK-referenced by records — archiving avoids breaking them.
- **Custom fields can only be deactivated, not hard-deleted — by design.** `DELETE /api/custom-fields/<id>/` soft-deactivates (`is_active=false`, "Custom field deactivated"); there's no hard-delete in the API or the settings UI (the Active/Inactive toggle *is* the delete, `settings/custom-fields/+page.server.js:115-130`). Deactivated definitions drop off record forms but remain in the settings list, and values already stored in each record's `custom_fields` JSON are preserved. Same soft-delete pattern as tags/users. The detail-page **Save** (`CustomFieldsPanel` → `?/updateCustomFields` → `PATCH /api/leads/<id>/`) is correctly wired and the backend persists `custom_fields` (`lead_views.py:888-906`) — its only success feedback is a transient toast, which can read as "no reaction" when the value is unchanged.
- **`/users` "delete" is a deactivation — by design.** The button calls `POST /api/user/<id>/status/` `status:Inactive` (soft, reversible via activate). The confirmation dialog wording ("deactivate") is correct; the account is not destroyed. (A hard-delete `DELETE /api/user/<id>/` exists server-side but is intentionally not wired to the UI.)

- **Hover-preload fires every list API.** `<body data-sveltekit-preload-data="hover">` (`app.html:27`) prefetches each sidebar destination's `load()` on hover — expected SvelteKit behavior, all read-only.
- **Closed leads "disappear."** The list renders the `open_leads` bucket (excludes `status=closed`); closed leads move to the "Lost" tab, not deleted. Converted leads leave the list entirely (became an Account/Deal). By design.
