# Django CRM — Backend Bug List

Defects found while producing [`api_reference.md`](api_reference.md) by reading every URLconf, view and serializer under `backend/`.

**Verification legend**

| Mark | Meaning |
|---|---|
| ✅ **Confirmed (live)** | Reproduced against a running dev server on `localhost:8000`, or via `django.urls.resolve()` |
| ✅ **Confirmed (source)** | The defective code was read directly and the defect is unambiguous |
| ⚠️ **Reported** | Identified during the documentation sweep, consistent with the code read, but not independently reproduced |

These findings were documented against the pre-merge code. Since then, **`origin/master` was merged in (commit `483256e`)** and upstream had independently fixed some of them — see [Resolved by the upstream merge](#resolved-by-the-upstream-merge) below for the verified deltas. Everything else in this list remains as documented; nothing here was fixed by this doc's author.

---

## Resolved by the upstream merge

Merging `origin/master` into `local-dev-setup` brought in upstream fixes that overlap this list. **Verified against the merged code** (not just commit messages):

| Bug | Status | Evidence in the merged code |
|---|---|---|
| [22](#bug-22) — JWT revocation | ✅ **Resolved** | `rest_framework_simplejwt.token_blacklist` now in `INSTALLED_APPS` (`crm/settings.py:37`, with a comment that `BLACKLIST_AFTER_ROTATION` was silently a no-op without it — the exact defect); refresh tokens are **single-use + blacklisted on rotation** (`common/views/auth_views.py:422`); the dead `SessionToken` model was **removed** (migration `0029_delete_sessiontoken`). *Residual:* `ACCESS_TOKEN_LIFETIME` is still 1h (`settings.py:334`) — instant access-token revocation wasn't added, so the "shorten to 5–10 min" suggestion is the only open piece. |
| [5](#bug-5) — dead `created_by` check | 🟡 **Partial (invoices only)** | `has_invoice_object_access` (`invoices/permissions.py`) uses `invoice.created_by_id == request.user.id`, and its docstring **explicitly documents** the `request.profile == created_by` bug. Still present (17 sites) in accounts / contacts / opportunity / leads. |
| [10](#bug-10) — 500 instead of 404 | 🟡 **Partial (invoices only)** | `get_invoice_or_error` (`invoices/permissions.py`) returns **404** for an unknown or other-org invoice. Cases / accounts / contacts / etc. still 500 on a bad pk. |
| — Invoice authorization gaps (upstream issue #698) | ✅ **Resolved** | `send` / `mark-paid` / `duplicate` / line-items / payments / comments / attachments now route through `get_invoice_or_error`; several previously **skipped** the permission check. Adjacent to bugs 5/10; not separately numbered here. |

**Not addressed by the merge (still open):**

- [4](#bug-4) / [30](#bug-30) — RLS was *optimized* (re-stamp migration `0028`), but the view-level org-filter gaps remain: `contacts POST /<pk>/` is still `Contact.objects.get(pk=pk)` with no org filter (`contacts/views.py:569`).
- [9](#bug-9) — contacts `?city` (still `address__city__icontains` → `FieldError`, `views.py:67`) and `?assigned_to` (still `.get()` into `__in`, `:74`) are unchanged; the merge only fixed *name* search.
- All other bugs (1–3, 6–8, 11–21, 23–29, 31–33) — untouched by this merge.

> Also note [bug 4](#bug-4)'s earlier premise was corrected independently of the merge: RLS **is** active (migrations + `common/rls`, `FORCE`d), so the cross-tenant risk is real only when the app runs as a DB **superuser** (default `DBUSER=postgres`), not because "RLS doesn't exist."

---

## Summary

| # | Severity | Area | Bug |
|---|---|---|---|
| [1](#bug-1) | 🔴 Critical | Middleware | Swagger UI and ReDoc are both broken — the schema fetch 403s |
| [2](#bug-2) | 🔴 Critical | Middleware | Every anonymous endpoint except CSAT is blocked, incl. the whole customer portal |
| [3](#bug-3) | 🔴 Critical | Middleware | `/healthz/` returns 403, so health probes fail |
| [4](#bug-4) | 🔴 High | Multi-tenancy | Attachment deletion is not org-scoped — cross-tenant delete |
| [5](#bug-5) | 🟠 High | Access control | Dead ownership check locks non-admin creators out of their own records |
| [6](#bug-6) | 🟠 Medium | Invoices | `InvoiceFromOpportunityView` is broken on four independent counts |
| [7](#bug-7) | 🟠 Medium | Accounts | `create_mail/` raises `TypeError`; recipients are silently discarded |
| [8](#bug-8) | 🟠 Medium | Comments | Comment-append via `POST /<resource>/<pk>/` silently drops the comment — **accounts & contacts only** (leads/cases/opportunities work) |
| [9](#bug-9) | 🟠 Medium | Contacts | `?city=` raises `FieldError`; `?assigned_to=` matches per-character |
| [10](#bug-10) | 🟡 Medium | Error handling | Bare `.get()` returns 500 instead of 404 across many sub-resources |
| [11](#bug-11) | 🟡 Medium | API contract | `PUT` silently behaves as `PATCH` on ~15 endpoints |
| [12](#bug-12) | 🟡 Low | API contract | `page_number` serializes as `[1]`; `per_page` ignores `limit` |
| [13](#bug-13) | 🟡 Low | Cases | Detail-view 403 branches are double-wrapped and lose their status |
| [14](#bug-14) | 🟡 Low | Cases | `mailboxes/` leaks `webhook_secret` to any org member |
| [15](#bug-15) | 🟡 Low | Business hours | `PUT /calendar/` (no pk) raises `TypeError`; `GET /calendar/<pk>/` ignores `pk` |
| [16](#bug-16) | 🟡 Low | Macros | Non-admin `POST /` 403s by default, contradicting the docstring |
| [17](#bug-17) | 🟡 Low | Serializers | Fields declared with no backing relation are silently dropped |
| [18](#bug-18) | 🟡 Low | Invoices | Payment response is stale; attachment delete isn't scoped to invoices |
| [19](#bug-19) | 🟢 Minor | Reports | Malformed dates 500 instead of 400 |
| [20](#bug-20) | 🟢 Minor | Schema | `swagger_params.py` is dead code describing an obsolete payload |
| [21](#bug-21) | 🟢 Minor | Logging | `django.server` formatter crashes on every client disconnect (dev server) |
| [22](#bug-22) | 🟠 High | Auth / sessions | JWTs cannot be revoked — logout doesn't invalidate tokens, blacklist and `SessionToken` both unwired |
| [23](#bug-23) | 🔴 Critical | Middleware | `EXEMPT_PATHS` is incomplete — intended-public routes 403 (single fix for bugs 1–3 + `/logout/`) |
| [24](#bug-24) | 🟢 Minor | Cleanup | The `org` request header is vestigial — remove it from CORS and every `swagger_params.py` |
| [25](#bug-25) | 🟡 Tech-debt | API consistency | Pagination is hand-rolled per endpoint with inconsistent keys — standardize (not a drop-in DRF swap) |
| [26](#bug-26) | 🟡 Tech-debt | API consistency | Error responses are hand-rolled and inconsistent — standardize the envelope |
| [27](#bug-27) | 🟡 Medium | API settings | `GET /api/api-settings/` omits `id`, so listed rows can't be edited/deleted; also leaks `apikey` to any member |
| [28](#bug-28) | 🟠 Medium | Access control | Leads `PUT` has **no** ownership check — bypasses the gate `PATCH` enforces |
| [29](#bug-29) | 🟡 Low | Access control | Accounts `PUT` runs validation **before** the permission check (every other handler does the reverse) |
| [30](#bug-30) | 🟠 Medium | Multi-tenancy | Contacts `POST /<pk>/` doesn't org-scope its lookup — an admin can comment/attach on another org's contact |
| [31](#bug-31) | 🟠 Medium | Access control | `GET /api/leads/<pk>/` appends a `User` (not a Profile ID) to the access list — a lead's own creator is wrongly denied |
| [32](#bug-32) | 🟡 Medium | Data integrity | Soft-deleted lead pipelines stay readable/writable by ID — detail & stage endpoints skip the `is_active` filter the list enforces |
| [33](#bug-33) | 🟢 Minor | Concurrency | Task-move WIP-limit check is not concurrency-safe — simultaneous moves can push a stage over its limit |
| [34](#bug-34) | 🟢 Minor | Filtering / TZ | Account list `created_at` filter feeds a naive datetime under `USE_TZ=True` — `RuntimeWarning` on every filtered request + off-by-offset day boundary |
| [35](#bug-35) | 🟡 Medium | Error handling | `DELETE /api/accounts/<pk>/` 500s (`ProtectedError`) when the account has invoices/estimates — should be a clean 409/400 |
| [36](#bug-36) | 🟡 Medium | Error handling | `POST /api/cases/escalation-policies/` 500s (`IntegrityError`) on a duplicate `(org, priority)` — uniqueness check races the DB constraint under the create multi-submit; should be 409/400 |

---

<a id="bug-1"></a>
## 1. 🔴 Swagger UI and ReDoc are both broken

✅ **Confirmed (live)**

Both API documentation UIs load their HTML shell but render empty, because the OpenAPI document they fetch returns `403`.

```
GET /schema/            -> 403  {"detail": "Organization context is required. Please login again."}
GET /swagger-ui/        -> 200  (shell only; requests url: "/schema/")
GET /api/schema/redoc/  -> 200  (shell only; requests spec-url="/schema/")
```

**Root cause.** `RequireOrgContext.EXEMPT_PATHS` (`backend/common/middleware/rls_context.py:109`) exempts `/swagger-ui/` and `/api/schema/`, but the schema document itself is served at **`/schema/`** — no `/api/` prefix — by `backend/crm/urls.py:28`:

```python
path("schema/", SpectacularAPIView.as_view(), name="schema"),
path("swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema")),
path("api/schema/redoc/", SpectacularRedocView.as_view(url_name="schema")),
```

Both UIs resolve `url_name="schema"` to `/schema/`. The exempt entry `/api/schema/` covers the *ReDoc page* but not the *schema document*, so the exemption never applies to the request that matters. The UI shells are exempt; the data they need is not.

**Fix.** Add the schema path to the exempt list:

```python
EXEMPT_PATHS = [
    ...
    "/schema/",        # OpenAPI document fetched by both swagger-ui and redoc
    "/api/schema/",
    "/swagger-ui/",
]
```

Or move the schema route under `/api/schema/` so the existing prefix covers it. Prefer the former — the latter changes a public URL.

> If the schema is meant to be non-public, exempting it from `RequireOrgContext` is still the right move; gate it with an authentication check instead, since a 403 from tenancy middleware is not an access-control decision about the schema.

---

<a id="bug-2"></a>
## 2. 🔴 Every anonymous endpoint except CSAT is blocked

✅ **Confirmed (live)**

`RequireOrgContext` runs last in `MIDDLEWARE` (`backend/crm/settings.py:63`) and rejects any resolvable path not in `EXEMPT_PATHS` when `request.org` is unset. The exempt list contains `/api/public/csat/` but **not** `/api/public/`, `/api/leads/` or `/api/cases/inbound/`, so every other endpoint designed for anonymous callers is unreachable:

| Endpoint | Intended caller | Actual |
|---|---|---|
| `POST /api/leads/create-from-site/` | Website lead-capture form | `403` |
| `POST /api/cases/inbound/<mailbox_id>/` | AWS SNS inbound-email webhook | `403` |
| `GET /api/public/invoice/<token>/` | Customer invoice portal | `403` |
| `GET /api/public/invoice/<token>/pdf/` | Customer invoice PDF | `403` |
| `GET /api/public/estimate/<token>/` | Customer estimate portal | `403` |
| `GET /api/public/estimate/<token>/pdf/` | Customer estimate PDF | `403` |
| `POST /api/public/estimate/<token>/accept/` | Customer accepts estimate | `403` |
| `POST /api/public/estimate/<token>/decline/` | Customer declines estimate | `403` |

All eight verified live; every one returns `{"detail": "Organization context is required. Please login again."}`.

The intent is explicit in the code. `backend/invoices/public_urls.py` opens with:

> *"Public URLs for client portal. These URLs do not require authentication and are accessed via public tokens."*

That is no longer true at runtime. The entire customer-facing invoice/estimate portal is dead, including the `accept/` and `decline/` actions a customer is emailed a link to.

**Why the test suite misses it.** `backend/cases/tests/test_inbound_email.py:562` exercises the webhook with an authenticated test client, so the middleware gate is never hit. The public-portal tests presumably do the same.

**Fix.** Extend the exempt list to cover the intended-public prefixes:

```python
EXEMPT_PATHS = [
    ...
    "/api/public/",                 # widen from /api/public/csat/ — covers invoice+estimate portal
    "/api/leads/create-from-site/",
    "/api/cases/inbound/",
]
```

Each of these views is responsible for its own authorization (opaque token, SNS signature, API-key `api_setting` lookup), so exempting them from *tenancy* middleware does not make them unauthenticated — it lets their own checks run. Add at least one anonymous-client test per endpoint to keep this from regressing.

---

<a id="bug-3"></a>
## 3. 🔴 `/healthz/` returns 403

✅ **Confirmed (live)**

```
GET /healthz/ -> 403 {"detail": "Organization context is required. Please login again."}
```

`backend/crm/urls.py:16` registers a health-check endpoint, but `/healthz/` is not in `EXEMPT_PATHS`. Any load balancer, Kubernetes liveness/readiness probe, or uptime monitor hitting it sees a 403 and marks the service unhealthy — while the service is in fact fine.

`/logout/` (`backend/crm/urls.py:25`) is affected the same way: a logged-out user cannot reach it.

**Fix.** Add `/healthz/` and `/logout/` to `EXEMPT_PATHS`. A health probe must never depend on tenancy state.

---

<a id="bug-4"></a>
## 4. 🔴 Attachment deletion is not org-scoped

✅ **Confirmed (source)**

`DELETE …/attachment/<pk>/` in **six** apps shares an identical body with no organization filter:

```python
def delete(self, request, pk, format=None):
    self.object = self.model.objects.get(pk=pk)          # ← no org filter
    if (
        request.profile.role == "ADMIN"
        or request.profile.is_admin
        or request.profile == self.object.created_by     # ← always False, see bug 5
    ):
        self.object.delete()
```

| App | Location |
|---|---|
| Cases | `backend/cases/views.py:1104` |
| Tasks | `backend/tasks/views/task_views.py:954` |
| Accounts | `backend/accounts/views.py` (`AccountAttachmentView.delete`) |
| Contacts | `backend/contacts/views.py` (`ContactAttachmentView.delete`) |
| Opportunity | `backend/opportunity/views/opportunity_views.py` (`OpportunityAttachmentView.delete`) |
| Leads | `backend/leads/views/lead_views.py` (`LeadAttachmentView.delete`) |

The lookup spans every organization, and the guard only asks whether the caller is an admin **somewhere** — not whether they administer the org that owns the attachment. An admin of org A who learns an attachment UUID can delete it from org B.

Because the third clause compares a `Profile` to a `User` FK it is always false (bug 5), so the guard reduces to *"is the caller any kind of admin"*.

**The intended backstop is not active.** `RequireOrgContext` sets the Postgres session variable `app.current_org` for row-level security, but the policies live in `RLS_SETUP_SQL` (`backend/common/middleware/rls_context.py:186`) which is **entirely commented out**, and `attachments` is listed there as a table that still needs one. So there is no database-level protection today.

**Fix.** Filter the lookup by org and check admin rights against that org:

```python
self.object = get_object_or_404(self.model, pk=pk, org=request.profile.org)
if request.profile.role == "ADMIN" or request.profile.is_admin \
   or request.profile.user == self.object.created_by:
```

Then enable the RLS policies for defence in depth.

---

<a id="bug-5"></a>
## 5. 🟠 Dead ownership check locks creators out of their own records

✅ **Confirmed (source)**

`AuditModel.created_by` (`backend/common/mixins.py:21`) is a FK to `common.User`, but several detail views compare it against `request.profile`, a `Profile`:

```python
if request.profile == self.object.created_by:   # different models — never True
```

Two objects of different classes are never equal, so the branch is unreachable. A non-admin who created a record gets no access through it and must also appear in `assigned_to`.

| App | Affected handlers | Correct form used elsewhere |
|---|---|---|
| Accounts | `AccountDetailView.get/put/post` (`backend/accounts/views.py:299`) | `.delete` at `backend/accounts/views.py:435` |
| Contacts | `ContactDetailView.get/put/post` | — |
| Opportunity | `OpportunityDetailView.get/put/patch/post` | `.delete`, and `backend/opportunity/views/line_item_views.py` |
| Leads | `LeadDetailView` handlers | — |

The correct comparison is `request.profile.user == self.object.created_by`. That both forms appear within single files shows the inconsistency is accidental.

**Related 500.** With `created_by` set, `GET /api/accounts/<pk>/` (`backend/accounts/views.py:492`) and `GET /api/contacts/<pk>/` (`backend/contacts/views.py:460`) then evaluate `created_by.user.email` — but `created_by` *is* a `User`, which has no `.user`. Non-admin non-creator callers get `AttributeError` → **500**.

---

<a id="bug-6"></a>
## 6. 🟠 `InvoiceFromOpportunityView` is broken on four counts

⚠️ **Reported** — `backend/invoices/api_views.py:2099`

The endpoint appears unmaintained; each of these alone would break it:

1. Passes `title=` to `Invoice.objects.create()`, but the model field is `invoice_title` → `TypeError`.
2. Sets `status="DRAFT"`, which is not a member of `INVOICE_STATUS` (the valid value is `"Draft"`).
3. Rolls its own `INV-%06d` numbering instead of the model's `INV-YYYYMMDD-%04d`, producing invoice numbers inconsistent with every other creation path.
4. Calls `create_invoice_history.delay(id, profile_id, "created", "<message>")` against a task whose signature is `(invoice_id, updated_by_user_id, changed_fields, org_id)` — the arguments do not line up.

**Fix.** Needs a deliberate repair plus a regression test; consider whether the endpoint is still wanted before investing in it.

---

<a id="bug-7"></a>
## 7. 🟠 `POST /api/accounts/<pk>/create_mail/` raises `TypeError`

✅ **Confirmed (source)**

Two independent defects in `AccountCreateMailView.post`:

**(a) Unexpected kwarg.** The view constructs the serializer with `request_obj=request`, but `EmailSerializer.__init__` (`backend/accounts/serializer.py:107`) forwards `**kwargs` straight to `super()` without popping it:

```python
class EmailSerializer(serializers.ModelSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)      # request_obj reaches ModelSerializer → TypeError
```

**(b) Recipients silently discarded.** `data = request.data` is captured, then reassigned to `data = {}` before the recipient block runs. `data.get("recipients")` therefore always returns `None`, so recipients are never attached to the email — even if (a) were fixed.

**Fix.** Pop `request_obj` in `__init__` (or drop the kwarg), and rename the second `data` to a distinct variable such as `errors`.

---

<a id="bug-8"></a>
## 8. 🟠 Comment-append via `POST /<resource>/<pk>/` cannot save a comment (accounts & contacts only)

✅ **Confirmed (source)** — accounts & contacts broken; leads, cases, opportunities verified **correct**

`POST` on a record's detail URL appends a comment and/or uploads a file (`GET` reads the record, `POST` adds to it). When `Comment` moved to a generic ContentType FK, only **two** of the five handlers were left un-migrated:

| App | Comment via `POST /<pk>/` | Detail |
|---|---|---|
| Leads | ✅ works | Generic `Comment.objects.create(content_type=…, object_id=…)` |
| Cases | ✅ works | Same generic path, plus an `is_internal` flag |
| Opportunities | ✅ works | **Explicitly fixed** — code comment documents the old bug and that it now "matches the lead/case create patterns" |
| **Accounts** | ❌ broken | `CommentSerializer.save(account_id=…)` — `Comment` has no `account_id` field |
| **Contacts** | ❌ broken | `CommentSerializer.save(contact_id=…)` (`backend/contacts/views.py:585`) — no `contact_id` field |

In the two broken apps, `CommentSerializer` requires `object_id` and `org`, so a natural `{"comment": "..."}` body fails validation — and the handler **still returns `200`**, so the caller believes it succeeded. The **attachment-upload half works in all five apps** (`account_attachment`, `contact_attachment`, …); only the comment half is affected.

> Correction: an earlier draft listed `leads` and `opportunities` as affected. They are not — both use the correct generic path (opportunities was deliberately repaired). Only **accounts** and **contacts** are broken.

**Related, on the edit path — `PUT` vs `PATCH /comment/<pk>/` disagree on a blank comment, and both mislead.** Verified in accounts (`backend/accounts/views.py`); the same shape recurs across the comment handlers:

- **`PUT`** guards the save with a *truthiness check* — `if data.get("comment"):` (`accounts/views.py:792`). When `comment` is missing or blank the guard is false, so neither the success nor the `400` branch fires and control falls through to the bottom `return` → a misleading **`403 "You don't have permission to edit this Comment"`** for what is really an empty-input problem.
- **`PATCH`** has **no** such guard (`accounts/views.py:826`). Because the serializer runs `partial=True`, an empty body `{}` passes `is_valid()`, `save()` runs as a **no-op**, and it returns **`200 "Comment Updated"`** as if something changed.

So the same empty request is a bogus `403` on `PUT` and a bogus `200` on `PATCH`. Both should return `400 "comment is required"`. (`PATCH` is otherwise the usable edit path, since some apps' `PUT` also demands `object_id`/`org` be resent.)

**Fix.** The root problem is that the handler makes the *client* supply the generic-FK fields (`object_id`, `org`) that the **server already knows**. Stop requiring them from the body and derive every non-comment field server-side (the leads/cases/opportunities pattern):

| Field | Source — **not** the request body |
|---|---|
| `object_id` | the `<pk>` in the URL (the record being commented on) |
| `content_type` | `ContentType.objects.get_for_model(Contact)` — the model the route serves |
| `org` | `request.profile.org` (auth context) |
| `commented_by` | `request.profile` (auth context) |

The client then sends only `{"comment": "…"}`. Concretely:

```python
serializer = CommentSerializer(data={"comment": params.get("comment")})
serializer.is_valid(raise_exception=True)          # → 400 on empty/missing comment
serializer.save(
    content_type=ContentType.objects.get_for_model(Contact),
    object_id=self.contact_obj.id,                 # from the URL <pk>
    commented_by=request.profile,                  # from auth
    org=request.profile.org,                       # from auth
)
return Response({"error": False, "message": "Comment added"}, status=201)
```

Return `201` on a real save and `400 {"errors": {"comment": [...]}}` on an empty comment — **never `200` on a non-save**. Repair, not removal: the endpoint is the app's comment/attachment entry point and works in the other three apps. In **contacts**, fix this together with [bug 30](#bug-30) — the same `post` handler also needs its object lookup org-scoped.

---

<a id="bug-9"></a>
## 9. 🟠 Two contact list filters are non-functional

✅ **Confirmed (source)** — `backend/contacts/views.py:63-72`

```python
if params.get("city"):
    queryset = queryset.filter(address__city__icontains=params.get("city"))
if params.getlist("assigned_to"):
    queryset = queryset.filter(assigned_to__id__in=params.get("assigned_to")).distinct()
```

**`?city=`** traverses `address__city`, but `Contact` has a **flat `city` column** (`backend/contacts/models.py:43`) and no `address` relation → `FieldError` → **500**.

**`?assigned_to=`** gates on `getlist` but filters with `get`, passing a *string* to `__in`. Django iterates it character by character, so `?assigned_to=<uuid>` becomes a match against `['a','3','f',…]` and returns nothing.

Both parameters are advertised in the OpenAPI schema.

**Fix.** `city__icontains=…` and `assigned_to__id__in=params.getlist("assigned_to")`.

---

<a id="bug-10"></a>
## 10. 🟡 Bare `.get()` returns 500 instead of 404

✅ **Confirmed (source)** in cases/tasks; ⚠️ **Reported** elsewhere

Comment/attachment handlers and several `post` handlers fetch with an unguarded `Model.objects.get(pk=pk)`, so an unknown or malformed id raises `DoesNotExist` as an unhandled exception:

- `CaseCommentView.get_object`, `CaseAttachmentView.delete`, `CaseDetailView.post`
- `TaskCommentView.get_object`, `TaskAttachmentView.delete`
- `AccountDetailView.post`, `AccountAttachmentView.delete`
- `ContactAttachmentView.delete`, `ContactDetailView.post`
- `OpportunityDetailView.post`, `OpportunityCommentView.get_object`, `OpportunityAttachmentView.delete`
- `LeadDetailView.post`, `LeadCommentView.get_object`, `LeadAttachmentView.delete`
- `TeamsDetailView.get_object` (`common`)

Separately, `CaseDetailView.put/patch/delete` dereference a `get_object()` that returns `None` for an unknown pk → `AttributeError` → 500.

**Fix.** Use `get_object_or_404(...)` with an org filter (see bug 4).

---

<a id="bug-11"></a>
## 11. 🟡 `PUT` silently behaves as `PATCH`

⚠️ **Reported** — consistent across the sweep

Many detail views pass `partial=True` inside the `put` handler, so omitted fields are preserved rather than cleared. A client doing a read-modify-write `PUT` to remove a field finds the old value intact.

Affected: business-hours calendar · task pipelines and stages · board detail · board-task detail · opportunity goals · opportunity line items · case escalation policies · routing rules · inbound mailboxes · approval rules · time entries · lead pipelines and stages.

Several also have **no `PATCH` handler at all**, so the partial-update verb is unavailable while `PUT` quietly performs one.

Genuine full-replace `PUT` exists too — `TaskDetailView.put` clears all four M2M relations unconditionally — so the behaviour is inconsistent across the API rather than uniformly wrong. Per-endpoint behaviour is recorded in `api_reference.md`.

**Fix.** Either honour `PUT` as full replacement and add explicit `PATCH` handlers, or rename these to `PATCH`. Pick one convention.

---

<a id="bug-12"></a>
## 12. 🟡 `page_number` serializes as `[1]`; `per_page` ignores `limit`

✅ **Confirmed (source)**

A stray trailing comma makes the value a tuple, which DRF renders as a JSON array:

```python
page_number = (int(self.offset / 10) + 1,)   # accounts/views.py:125, opportunity_views.py:153, contacts/views.py:114
```

So responses contain `"page_number": [1]` where the `inline_serializer` declares `IntegerField()` (`backend/opportunity/views/opportunity_views.py:184`) — the documented schema and the actual payload disagree. Also present in `leads` and `contacts`.

Related in the same envelopes: `per_page` is hard-coded to `10` regardless of the `limit` sent, and the returned `offset` is computed with a UUID `id__gte` comparison (`contacts/views.py:108`) — counting rows whose UUID is ≥ the last row's UUID. UUIDs aren't sequential, so this is not a meaningful page offset; real paging is via the `?limit=/offset=` query params, and this field should not be trusted to fetch the next page.

**Fix.** Drop the comma; return the real page size; paginate on an ordered column.

---

<a id="bug-13"></a>
## 13. 🟡 Detail-view 403 branches are double-wrapped

⚠️ **Reported**

`TaskDetailView.get_context_data` and `LeadDetailView.get` return a `Response` on the permission-denied path, which the calling `get()` then wraps in a *second* `Response`. The 403 status is lost and the caller receives a `200` whose body is a serialized response object.

**Fix.** Return the data, not a `Response`, from the context helper — or return the helper's `Response` directly instead of re-wrapping.

---

<a id="bug-14"></a>
## 14. 🟡 `GET /api/cases/mailboxes/` leaks `webhook_secret`

⚠️ **Reported**

The list/detail serializer returns `webhook_secret` in plaintext to **any authenticated org member**. Only write operations are admin-gated; reads are not. The secret authenticates inbound email webhooks, so any member can forge inbound mail for the org.

**Fix.** Mark it `write_only`, or return it once on creation and never again — the usual pattern for a shared secret.

---

<a id="bug-15"></a>
## 15. 🟡 Business-hours calendar route defects

✅ **Confirmed (source)** — `backend/business_hours/`

Both URL patterns bind the **same** view: `calendar/` (no pk, `urls.py:8`) and `calendar/<str:pk>/` (`urls.py:10`) → `BusinessCalendarView`. But its two methods disagree on the pk:

**(a)** `PUT /api/business-hours/calendar/` (no pk) → `put` requires a positional `pk` (`views.py:81` — `def put(self, request, pk, …)`). With no pk in the URL, Django raises `TypeError: put() missing 1 required positional argument: 'pk'` → **500**. Use `PUT …/calendar/<pk>/` instead; or the handler should default the pk / the no-pk route shouldn't accept `PUT`.

**(b)** `GET /api/business-hours/calendar/<pk>/` **ignores `pk` entirely** — `get` (`views.py:77`) calls `_get_or_create_default(request.profile.org)` (`:78`) and never reads the pk, so it always returns the org's *default* calendar. Requesting a specific calendar silently returns a different object — worse than a 404, because the caller can't tell.

---

<a id="bug-16"></a>
## 16. 🟡 Macros scope default contradicts the docstring

⚠️ **Reported**

`_resolve_scope_and_owner` defaults `scope` to `"org"`, so a non-admin who omits `scope` on `POST /api/macros/` gets a **403** — while the module docstring states *"Non-admins forced into personal scope"*.

Also in this app: `GET /api/macros/` returns a hand-rolled `{"results": [...]}` with **no pagination**, despite the project-wide `LimitOffsetPagination` default; and `?active=<anything-but-true>` filters to *inactive* rather than being ignored.

**Soft-delete is hidden only on opt-in.** `DELETE /api/macros/<id>/` (`macros/views.py:164`) soft-deactivates *org* macros (`is_active=False`, `:170`) but hard-deletes *personal* ones (`:173`) — that asymmetry is intentional, per the module docstring (`:10`). The bug is the **list default**: `GET /api/macros/` applies the `is_active` filter only when `?active` is passed (`:74-76`), so a soft-deleted org macro **still appears in the default list**. Deleting an org macro doesn't remove it from the default view unless the caller adds `?active=true` — the opposite of the app's own convention, where the pipelines list defaults to `is_active=True` (`kanban_views.py:373`, see [bug 32](#bug-32)). Fix: default the macros list to `is_active=True` and let `?active=false` reveal deactivated ones.

**Fix.** Default non-admins to `personal`, as documented.

---

<a id="bug-17"></a>
## 17. 🟡 Serializer fields with no backing relation are silently dropped

✅ **Confirmed (source)**

`AccountSerializer.account_attachment` and `ContactSerializer.contact_attachment` declare relations that do not exist on their models. Being read-only, DRF raises `SkipField` and omits them — so the key **never appears** in any response, while the OpenAPI schema advertises it.

**Fix.** Remove the fields, or back them with a real related name.

---

<a id="bug-18"></a>
## 18. 🟡 Invoice payment and attachment issues

⚠️ **Reported**

**(a)** `POST /api/invoices/<invoice_id>/payments/` returns the invoice without `refresh_from_db()`, so `amount_paid` and `status` in the response still show pre-payment values. The `mark-paid/` endpoint does refresh, so the two disagree.

**(b)** `DELETE /api/invoices/attachments/<pk>/` filters on `id` + `org` only — correctly org-scoped, unlike bug 4, but not restricted to *invoice* attachments, so any attachment in the org can be deleted through this route.

---

<a id="bug-19"></a>
## 19. 🟢 `RevenueReportView` 500s on a malformed date

⚠️ **Reported**

`start_date` / `end_date` are parsed with a bare `datetime.strptime`, so `?start_date=notadate` raises an uncaught `ValueError` → **500** instead of `400`.

**Fix.** Validate through a serializer field, or wrap and return `400`.

---

<a id="bug-20"></a>
## 20. 🟢 `swagger_params.py` is partly dead code

⚠️ **Reported**

**Invoices:** none of the `OpenApiParameter` lists in `backend/invoices/swagger_params.py` are imported by `api_views.py`. They describe an **obsolete flat-address payload** (`from_city`, `quality_hours`, `rate`, …) that no longer matches the model.

**Project-wide:** every app's `swagger_params.py` advertises an **`org` header** that no view reads — org comes from the signed JWT `org_id` claim (`backend/common/middleware/get_company.py:118`). The header is whitelisted in `CORS_ALLOW_HEADERS` but is not the source of truth for tenancy. It appears on ~300 operations in the published schema, so every consumer generating a client from it produces a useless required header.

Other schema-vs-reality mismatches found:

| Location | Schema says | Reality |
|---|---|---|
| `leads/swagger_params.py` | `title` query param | View reads `name` |
| `leads/serializer.py:189` | `CreateLeadFromSiteSwaggerSerializer` exposes `source`, `description` | Both ignored — `source` is hardcoded to `api_setting.website`, and the description is read from an **undeclared** `message` key (`lead_interactions.py:265`). A partner building from the schema sends `description` (dropped) and never sends `message`, so **every captured lead's description is empty** — silent data loss on a public integration endpoint. Serializer is OpenAPI-only, never validates. |
| `common` — `UserCreateSwaggerSerializer` | `pincode` | `BillingAddressSerializer` takes `postcode` |
| `POST /api/org/` | `201` | HTTP `200` with `"status": 201` in the body |
| `POST /api/teams/` | `201` | HTTP `200` |
| `TeamsListView.post` | gates on `assign_users` | reads member ids from `users` |
| `TeamsDetailView.put` | — | reads ids from `assign_users` (inconsistent with `post`) |

---

<a id="bug-21"></a>
## 21. 🟢 `django.server` log formatter crashes on every client disconnect

✅ **Confirmed (source)** — `backend/crm/settings.py:180`

Whenever a client disconnects mid-request, the dev server emits a large `--- Logging error ---` traceback ending in:

```
KeyError: 'server_time'
ValueError: Formatting field not found in record: 'server_time'
Call stack:
  File ".../django/core/servers/basehttp.py", line 82, in handle_error
    logger.info("- Broken pipe from %s", client_address)
Message: '- Broken pipe from %s'
Arguments: (('127.0.0.1', 53234),)
```

**The disconnect itself is harmless.** `ConnectionAbortedError: [WinError 10053]` just means the client went away — Django detects it and intends to log a tidy one-line `- Broken pipe from ('127.0.0.1', 53234)`. The bug is that *logging that line* crashes, turning a benign event into ~40 lines of traceback. The request is unaffected; only the log record fails.

**Root cause — a percent/brace style mismatch.** The project declares the formatter with a **percent-style** format string:

```python
# backend/crm/settings.py:180
"django.server": {
    "()": "django.utils.log.ServerFormatter",
    "format": "[%(server_time)s] %(message)s",     # ← percent style
},
```

Django's own default (`django/utils/log.py:32`) uses **brace style**: `"[{server_time}] {message}"`. That difference matters, because `ServerFormatter`'s safety net searches for the literal brace form:

```python
# django/utils/log.py:207
if self.uses_server_time() and not hasattr(record, "server_time"):
    record.server_time = self.formatTime(record, self.datefmt)

def uses_server_time(self):
    return self._fmt.find("{server_time}") >= 0    # ← only matches "{server_time}"
```

With `%(server_time)s`, `uses_server_time()` returns `False`, so the fallback **never fires** and `record.server_time` is never populated.

That is harmless for normal traffic, because `WSGIRequestHandler.log_message` supplies the attribute explicitly (`basehttp.py:205`, `server_time=self.log_date_time_string()`). But `handle_error` — the broken-pipe path — logs **without** it:

```python
# django/core/servers/basehttp.py:81
logger.info("- Broken pipe from %s", client_address)   # no extra={"server_time": ...}
```

So this is the one `django.server` record lacking the attribute, and the percent-style formatter has no fallback to fill it in → `KeyError`.

**Why it fires often here.** Any cancelled request triggers it: a closed browser tab, a reloaded page, an aborted `fetch`, a `curl` that hangs up. This project also ships a **Server-Sent Events** endpoint — `GET /api/notifications/stream/` (`backend/common/views/notification_views.py`, `StreamingHttpResponse` with `text/event-stream`) — and every `EventSource` a browser closes is a disconnect, so the traceback recurs throughout normal development.

**Scope.** Dev server only. `basehttp` is `runserver`'s WSGI implementation; under gunicorn/uvicorn the `django.server` logger is not used, so production is unaffected. The cost is log noise that buries real errors.

**Fix.** Match Django's default and use brace style, which re-enables the fallback:

```python
"django.server": {
    "()": "django.utils.log.ServerFormatter",
    "format": "[{server_time}] {message}",
    "style": "{",
},
```

`style` is forwarded to `logging.Formatter.__init__`, so `ServerFormatter` accepts it unchanged.

---

<a id="bug-22"></a>
## 22. 🟠 JWTs cannot be revoked — logout doesn't invalidate tokens

✅ **Confirmed (source)**

A JWT stays valid until it naturally expires. There is **no way for the server to kill one early** — logging out does not invalidate the token, and both mechanisms that were meant to provide revocation are present in the codebase but never wired up. Whoever holds a token (a copy captured before logout, a shared/public machine, a leaked cookie) can act **as that user** — read and modify that user's data — for the token's full remaining lifetime.

> Scope note: this is *not* a cross-user or cross-tenant hole. A JWT is HMAC-signed with `SECRET_KEY` (`backend/crm/settings.py:336`) and its `user_id` / `org_id` are inside the signed payload, so a token cannot be altered to impersonate a *different* user. The exposure is limited to continued access **as the token's own user** after logout should have ended it.

**Three findings combine to produce this:**

**(a) Logout is session-only and does nothing to JWTs.** `backend/crm/urls.py:25` maps `/logout/` to `django.contrib.auth.views.LogoutView`, which flushes the Django *session*. But the API doesn't use sessions — `SessionAuthentication` is commented out (`backend/crm/settings.py:252`); auth is PAT / JWT / org-key. So the endpoint is a no-op for API tokens. In practice logout works only because the **frontend** deletes the `jwt_access` / `jwt_refresh` cookies (`frontend/src/routes/(no-layout)/logout/+page.server.js`) — the token isn't invalidated, it's just dropped from that one browser. A copy taken beforehand keeps working.

**(b) Refresh-token blacklisting is enabled but the app isn't installed.** `SIMPLE_JWT` sets `ROTATE_REFRESH_TOKENS: True` and `BLACKLIST_AFTER_ROTATION: True` (`backend/crm/settings.py:333`), but `rest_framework_simplejwt.token_blacklist` is **not in `INSTALLED_APPS`** (`backend/crm/settings.py`). Without that app there are no blacklist tables, so old refresh tokens are not actually invalidated on rotation. The setting reads as protection but is inert.

**(c) The `SessionToken` table is dead infrastructure.** `backend/common/models.py:513` defines a model documented *"Track active JWT sessions for security"* with `token_jti`, `is_active`, and `revoked_at` — everything needed for server-side revocation. It is referenced **only** in `models.py`, `admin.py`, and a test. Nothing writes a row on login, and no auth class or middleware ever checks `token_jti`. The revocation mechanism was scaffolded and never connected.

**Current exposure window:** access token = 1 hour, refresh token = 14 days (`backend/crm/settings.py:330`). A captured access token is usable for up to 1 hour after logout; a captured refresh token, up to 14 days.

**Planned remediation (decided — to be implemented later).**

1. **Now / cheap:** shorten `ACCESS_TOKEN_LIFETIME` to **5–10 minutes**. This shrinks the un-revokable window without adding a per-request database check, keeping auth stateless and fast. *(Chosen over a per-request `SessionToken` lookup deliberately, for performance.)*
2. **Later:** install `rest_framework_simplejwt.token_blacklist`, migrate, and add a real logout API endpoint that calls `refresh.blacklist()` so the long-lived refresh token dies immediately on logout.
3. **Deferred / optional:** if instant access-token kill, "log out everywhere," or a session-management UI is ever needed, wire the existing `SessionToken` table into a custom `JWTAuthentication` subclass that rejects revoked `jti`s. Accepts a DB (or Redis) lookup per request in exchange for instant revocation.

Also either install the blacklist app or **remove** `BLACKLIST_AFTER_ROTATION` / `ROTATE_REFRESH_TOKENS` so the settings stop implying a protection that isn't active.

---

<a id="bug-23"></a>
## 23. 🔴 `EXEMPT_PATHS` is incomplete — intended-public routes return 403

✅ **Confirmed (live)**

> **This is the single root cause behind [bug 1](#bug-1) (docs UI), [bug 2](#bug-2) (customer portal / lead capture / inbound email), and [bug 3](#bug-3) (health check).** They are documented separately above because they surface as different broken features; this entry is the **one code change that fixes them all**, plus `/logout/`, which none of the three covers on its own.

`RequireOrgContext` (`backend/common/middleware/rls_context.py:92`) blocks any resolvable path that is **not** on its `EXEMPT_PATHS` prefix list when the request has no org context, returning:

```json
{"detail": "Organization context is required. Please login again."}
```

Several routes that are **meant to be reachable without an org** were left off that list, so anonymous callers get `403` instead of the intended behaviour. All verified live against a running dev server:

| Route | Intended caller | Currently |
|---|---|---|
| `/schema/` | Swagger UI & ReDoc fetch the OpenAPI spec here | `403` → both doc UIs render empty ([bug 1](#bug-1)) |
| `/healthz/` | Load-balancer / uptime probe | `403` → app looks "down" ([bug 3](#bug-3)) |
| `/logout/` | Any user logging out | `403` |
| `/api/public/` | Customer invoice & estimate portal (token-scoped) | `403` ([bug 2](#bug-2)) |
| `/api/leads/create-from-site/` | Website lead-capture form | `403` ([bug 2](#bug-2)) |
| `/api/cases/inbound/` | AWS SNS inbound-email webhook | `403` ([bug 2](#bug-2)) |

**Why it's safe to exempt these.** Exempting a path from `RequireOrgContext` only skips the *tenancy* gate — each of these views still runs its own authentication (opaque portal token, SNS signature verification, the lead-capture API-key `api_setting` lookup). They do not become unauthenticated; they become *reachable* so their own checks can run.

**Fix — one list.** Extend `EXEMPT_PATHS` (prefix-matched):

```python
EXEMPT_PATHS = [
    # …existing entries…
    "/schema/",                        # raw OpenAPI doc (distinct path from /api/schema/)
    "/healthz/",                       # health probe — must never depend on tenancy
    "/logout/",
    "/api/public/",                    # widen from /api/public/csat/ → whole customer portal
    "/api/leads/create-from-site/",
    "/api/cases/inbound/",
]
```

Note `/schema/` must be added explicitly — the existing `/api/schema/` entry does **not** cover it (different path; `/schema/` has no `/api/` prefix). If the raw schema should not be world-readable, exempt it from tenancy and gate it with an auth check instead — a tenancy 403 is the wrong tool for that.

**Add anonymous-client tests** for each route. The current suite exercises these endpoints with an *authenticated* client, which is exactly why the anonymous-path gate went unnoticed.

---

<a id="bug-24"></a>
## 24. 🟢 The `org` request header is vestigial — remove it

✅ **Confirmed (source)**

The API advertises and accepts an `org` request header that **nothing sends and nothing reads for tenancy**. It is a leftover from an older, pre-JWT design and should be removed to stop misleading API consumers.

**Nothing reads it.** Org context comes from the signed JWT `org_id` claim (`backend/common/middleware/get_company.py`). The `request.META["org"]` seen in the auth code is *written by the server* from the resolved JWT / PAT / org-key (`get_company.py:174`, `external_auth.py:43`, `pat_auth.py:71`) for downstream convenience — it is an output of auth, never an input from the client. `backend/common/tests/test_multitenancy.py:95` sends a spoofed `HTTP_ORG` header and asserts it is **ignored**.

**Nothing sends it.** The frontend's shared request helper only sends `Authorization`; `frontend/src/lib/api-helpers.js:47` carries the explicit comment *"Organization context is now embedded in JWT token, not sent as header."*

**The leftovers.** Two remnants of the old header-based approach were never cleaned up:

1. `CORS_ALLOW_HEADERS = default_headers + ("org",)` — `backend/crm/settings.py:303`.
2. The `org` `OpenApiParameter` declared in every app's `swagger_params.py`, which puts a **required-looking `org` header on ~300 operations** in the published OpenAPI schema (also noted in [bug 20](#bug-20)). Anyone generating a client from the schema builds in a useless header.

**Harm:** none to security — it is inert, with a test proving it. The cost is confusion for API consumers and dead configuration.

**Fix.**
- Remove `"org"` from `CORS_ALLOW_HEADERS` (`backend/crm/settings.py:303`).
- Remove the `org` `OpenApiParameter` from each `swagger_params.py`.

Low-risk deletions. Before removing the CORS entry, do a quick check that no external/legacy integration still sends the header — it is ignored either way, but dropping it from CORS would make a browser preflight that includes it fail, so confirm none does.

---

<a id="bug-25"></a>
## 25. 🟡 Pagination is hand-rolled per endpoint with inconsistent keys

⚠️ **Reported** — design/tech-debt, not a functional break

`REST_FRAMEWORK.DEFAULT_PAGINATION_CLASS` is `LimitOffsetPagination` (`backend/crm/settings.py:255`), but list views don't use the DRF machinery — they mix `LimitOffsetPagination` into `APIView` and **hand-build the response envelope**. The result is that every list endpoint invents its own shape and key names: `page_number`, `per_page`, and a per-collection `<name>_count` (`accounts_count`, `leads_count`, `open_accounts_count`, …). There is no single, documented pagination contract.

This inconsistency is the **root of several concrete bugs already logged**: [bug 12](#bug-12) (`page_number` serializes as `[1]`, `per_page` ignores `limit`, offset uses a UUID comparison). Each hand-rolled envelope is a place for that class of mistake to recur.

**Why this is not a simple "switch to DRF default."** Two reasons the obvious fix doesn't fully apply:

1. **Frontend coupling.** ~20 SvelteKit loaders read the custom keys, across **25+ distinct `*_count` fields**. Changing the shape is a breaking change that requires coordinated frontend edits.
2. **Composite payloads.** Many "list" endpoints return more than a page of rows — active **and** inactive buckets plus form choice-lists (accounts), or domain aggregates (`frt_breach_count`, `resolution_breach_count`, `imported_count`, `skipped_count`). DRF's default `LimitOffsetPagination` returns exactly `{count, next, previous, results}` and **structurally cannot express these**, so a blanket swap would break those endpoints.

**Recommended approach — standardize, don't blindly swap.**
- Define **one** documented pagination envelope and apply it uniformly to the pure-list endpoints. Adopting DRF's default (`{count, next, previous, results}`) is reasonable *for those*, or a single custom shape used everywhere — the win is consistency, not which shape.
- Keep the composite endpoints, but give their extra aggregates a documented, consistent naming convention rather than ad-hoc keys.
- Treat it as a **coordinated, breaking API change**: version it or migrate backend + frontend together, with contract tests asserting the shape.
- Fixing [bug 12](#bug-12) first removes the active defects even before the larger standardization.

---

<a id="bug-26"></a>
## 26. 🟡 Error responses are hand-rolled and inconsistent

⚠️ **Reported** — design/tech-debt, not a functional break

Most views build error bodies by hand instead of using DRF's exception handling, and they don't agree on a shape. Across the API you'll see all of:

```json
{"error": true, "errors": {"name": ["This field is required."]}}   // hand-built, field-level
{"error": "Something went wrong"}                                   // hand-built, string
{"detail": "Not found."}                                           // DRF default (auth/permission)
```

`REST_FRAMEWORK.EXCEPTION_HANDLER` is set to the DRF default (`backend/crm/settings.py:247`), yet the view code largely bypasses it. The inconsistency is the root of error-handling bugs already logged: [bug 8](#bug-8) (validation failure returns `200` with a dropped body) and [bug 13](#bug-13) (403 branches double-wrapped, losing status).

**Feasibility — more tractable than pagination, but still breaking.** The frontend's shared helper already parses **both** the custom envelope and DRF's `detail` (`frontend/src/lib/api-helpers.js:78-82`), so a move toward DRF-style errors is partly absorbed. The catch: the frontend reads **per-field** validation messages from `.errors`, whereas DRF's default returns field errors at the **top level** (`{"name": ["…"]}`), not under an `errors` key — so the field-error parser still needs updating.

**Recommended approach.**
- Pick **one** error contract and apply it everywhere — either a custom DRF `EXCEPTION_HANDLER` that always emits `{"error": true, "errors": {…}}` (keeps the current frontend field parser, standardizes every endpoint), or adopt DRF's native shape and update the frontend parser. The custom-handler route is lower-risk here because it preserves the field-level structure the UI already relies on.
- Always return the **correct HTTP status** (fixes the [bug 8](#bug-8) / [bug 13](#bug-13) class where a failure returns `200`/`403`).
- Add contract tests asserting `{status, body-shape}` per error case.

> Net: these two entries (25, 26) are **consistency/tech-debt**, not "the code is broken." They're worth doing because a single, documented pagination + error contract makes the whole API predictable and stops the recurring per-endpoint bugs — but both are **breaking changes coupled to the frontend**, so schedule them as coordinated migrations, not quick fixes.

---

<a id="bug-27"></a>
## 27. 🟡 `GET /api/api-settings/` omits `id`, so listed rows can't be edited or deleted

✅ **Confirmed (source)**

`APISettingsListSerializer` (`backend/common/serializer.py:644`) serializes `title, apikey, website, created_at, created_by, lead_assigned_to, tags, org` — but **not `id`**. Yet the update/delete endpoints are keyed by the row's UUID: `DomainDetailView.get_object` (`backend/common/views/settings_views.py:100`) resolves the object with `get_object_or_404(APISettings, pk=pk, org=…)`, and the route is `/api/api-settings/<str:pk>/`.

**Effect:** a client that calls `GET /api/api-settings/` gets every field **except the one it needs** to address a specific row. It cannot build `PUT` / `DELETE /api/api-settings/<pk>/` from the list response, so lead-capture settings can be listed but not edited or deleted without a separate lookup. Yes, the `id` is needed — this is a straightforward oversight.

**Fix.** Add `"id"` to `APISettingsListSerializer.Meta.fields`. One line.

**Related (same endpoint) — `apikey` is exposed to every member.** The same list serializer returns `apikey` (the website lead-capture secret) in plaintext, and `DomainList.permission_classes` is only `(IsAuthenticated,)` — no admin gate. So any authenticated org member can read every registered site's capture key. Same class as [bug 14](#bug-14) (`webhook_secret`). Consider gating reads to admins, or masking / `write_only` on `apikey`.

> Not to be confused with [bug 23](#bug-23): the `/api/api-settings/` CRUD endpoints here **are** reachable (authenticated). Bug 23 is about the separate `/api/leads/create-from-site/` capture endpoint — which *consumes* these keys — being unreachable anonymously. Same lead-capture feature, two different defects.

---

<a id="bug-28"></a>
## 28. 🟠 Leads `PUT` has no ownership check — it bypasses the gate `PATCH` enforces

✅ **Confirmed (source)**

`LeadDetailView` guards editing by ownership on `PATCH` but **not** on `PUT`:

- **`PATCH`** (`backend/leads/views/lead_views.py:795`) — after the org-match check, a non-admin who is neither `created_by` nor in `assigned_to` is rejected with `403` (`:817`).
- **`PUT`** (`backend/leads/views/lead_views.py:621`) — checks **only** org-match (`:625`), then validates and saves. There is **no** role/owner/assignee gate.

So a non-admin who is blocked from editing a lead via `PATCH` can send the **same change as `PUT`** and it succeeds — a full overwrite, including lead-to-account conversion. `PUT` is the strictly more powerful verb, yet it's the unguarded one.

**Effect:** any authenticated org member can fully edit (or convert) any lead in their org, defeating the `PATCH` ownership control. Intra-org only (org-match still holds), so it's not cross-tenant — but it nullifies an access control that exists elsewhere on the same object.

**Fix.** Add the same ownership check `PATCH` already has to `PUT`, **before** `serializer.is_valid()` (see [bug 29](#bug-29) for why order matters). Distinct from [bug 5](#bug-5): that is a *dead* ownership check (wrong comparison); this is a *missing* one.

---

<a id="bug-29"></a>
## 29. 🟡 Accounts `PUT` runs validation before the permission check

✅ **Confirmed (source)**

Across the write handlers, the convention is **permission first, then validation** — contacts, opportunities, cases (both `PUT` and `PATCH`) and accounts `PATCH` all do it that way. **Accounts `PUT` is the lone exception:** at `backend/accounts/views.py:293` the ownership check is nested *inside* `if serializer.is_valid():`, so validation runs first:

```python
def put(self, request, pk, ...):
    ...                                   # org-match check
    serializer = AccountCreateSerializer(account_object, data=data, ...)
    if serializer.is_valid():             # ← validation first
        if profile.role != "ADMIN" and not profile.is_admin:
            if not (owner or assignee):
                return 403                # ← permission second
```

**Effect:** an unauthorized caller who sends a **malformed** body gets a `400` with validation/field details (leaking the serializer's constraints) instead of a clean `403`; one who sends a **valid** body gets the `403`. The action is still blocked, but the response leaks information and returns the wrong status for unauthorized callers. Permission-before-validation is the correct, more secure order (and DRF's own default) — see also [bug 26](#bug-26) on error-shape consistency.

**Fix.** Move the ownership check above `serializer.is_valid()`, mirroring accounts `PATCH` and the other views. Note the check itself is also the dead comparison from [bug 5](#bug-5) (`request.profile == created_by` never matches) — fix both together: reorder *and* compare `request.profile.user == created_by`.

---

<a id="bug-30"></a>
## 30. 🟠 Contacts `POST /<pk>/` (comment/attachment) isn't org-scoped — admin cross-tenant write

✅ **Confirmed (source)** — `backend/contacts/views.py:569`

The comment/attachment handler fetches the contact with **no org filter and no org check afterward**:

```python
def post(self, request, pk, **kwargs):
    self.contact_obj = Contact.objects.get(pk=pk)      # ← no org=…, no follow-up org check
    if profile.role != "ADMIN" and not profile.is_admin:   # ← admins skip the check entirely
        if not (owner or assignee): return 403
```

It's the **only** POST-comment handler in the codebase that does this. Every sibling scopes the lookup one way or another:

| App | Lookup | Safe? |
|---|---|---|
| Accounts | `Account.objects.get(pk=pk, org=request.profile.org)` | ✅ filtered |
| Cases | `Case.objects.get(pk=pk, org=…)` | ✅ filtered |
| Opportunity | `Opportunity.objects.get(pk=pk, org=…)` | ✅ filtered |
| Leads | `Lead.objects.get(pk=pk)` **then** `if org != …: 403` | ✅ checked after |
| **Contacts** | `Contact.objects.get(pk=pk)` — no filter, no check | ❌ **neither** |

It's also inconsistent *within its own view*: `ContactDetailView.get_object` (`:263`), `put` (`:282`) and `patch` all resolve via `get_object_or_404(Contact, pk=pk, org=request.profile.org)`. Only `post` bypasses that.

**Effect.** Because admins skip the ownership branch, an **admin of org A who knows a contact's UUID can add comments/attachments to that contact in org B**. Non-admins are protected indirectly (a cross-org profile can't be in `assigned_to`), so the exploit path is admin-scoped — but it is a genuine cross-tenant write. The doc's earlier "relies on RLS for isolation" is not a real backstop: the RLS policies are commented out and inactive (see [bug 4](#bug-4)). The bare `.get()` also raises `DoesNotExist` → **500** on an unknown pk ([bug 10](#bug-10) family).

**Fix.** Use the same call the rest of the view uses:

```python
self.contact_obj = get_object_or_404(Contact, pk=pk, org=request.profile.org)
```

This closes the cross-tenant gap *and* turns the 500 into a proper 404 in one line.

---

<a id="bug-31"></a>
## 31. 🟠 `GET /api/leads/<pk>/` wrongly denies a lead's own creator (wrong type in the access list)

✅ **Confirmed (source)** — `backend/leads/views/lead_views.py:382`

`LeadDetailView.get_context_data` gates non-admin viewers against a list of assignee **Profile IDs**, but the branch meant to grant the *creator* access appends the wrong type:

```python
user_assgn_list = [a.id for a in self.lead_obj.assigned_to.all()]   # list of Profile UUIDs
if self.request.profile.user == self.lead_obj.created_by:
    user_assgn_list.append(self.request.profile.user)              # ← appends a User object
if role != "ADMIN" and not superuser:
    if self.request.profile.id not in user_assgn_list:             # ← searches for a Profile UUID
        return Response({... "errors": "You do not have Permission ..."}, status=403)
```

A `User` object is never equal to a `UUID`, so appending `self.request.profile.user` does **nothing** for the `profile.id in user_assgn_list` test. **Result: a lead's creator who is not also in `assigned_to` fails the check and gets a `403` on a lead they created.**

The same function contains a near-duplicate check a few lines later (`:445`) that does it **correctly** — `user_assgn_list.append(self.request.profile.id)` — but the buggy first check runs first and returns, so the correct one never fires. (The whole block is duplicated: comments/attachments are queried twice and the access list built twice; worth de-duplicating in the fix.)

**Two other defects compound on the same denial path:**
- The returned `403` is **double-wrapped** — `get()` re-wraps this `Response` in another `Response`, so the status is lost and the body fails to render cleanly ([bug 13](#bug-13)).
- Distinct from [bug 5](#bug-5): there the `profile == created_by` *comparison* is wrong; here the comparison `profile.user == created_by` is **correct** — the bug is the wrong-typed `.append()` afterward.

**Fix.** Append `self.request.profile.id` (not `.user`), matching the correct second check, and collapse the two duplicated checks into one. Direction of the error is over-restriction (denies legitimate access), not privilege escalation — but a creator being locked out of their own record is a real functional break.

---

<a id="bug-32"></a>
## 32. 🟡 Soft-deleted lead pipelines remain readable and writable by ID

✅ **Confirmed (source)** — `backend/leads/views/kanban_views.py`

`LeadPipeline` uses a soft delete (`is_active`, model `:243`; `DELETE` sets `is_active = False` at `:517`). But the `is_active` gate is enforced inconsistently — the collection endpoints respect it, the by-ID endpoints don't:

| Endpoint | Line | Filters `is_active`? |
|---|---|---|
| Pipeline list (`GET …/pipelines/`) | `:373` | ✅ `is_active=True` |
| Kanban board | `:172` | ✅ `is_active=True` |
| `DELETE …/pipelines/<pk>/` | `:517` | soft-delete (sets `False`) |
| `get_object` → `GET`/`PUT`/`DELETE …/pipelines/<pk>/` | `:465` | ❌ **no filter** |
| Stage create (`…/pipelines/<pk>/stages/`) | `:540` | ❌ **no filter** |
| Stage reorder (`…/pipelines/<pk>/stages/reorder/`) | `:627` | ❌ **no filter** |

**Effect.** A pipeline that has been "deleted" is hidden from the list and kanban, but by its ID a client can still **read it (`GET`), edit it (`PUT`), and create/reorder its stages** — so soft-deleted pipelines stay fully operational through direct-ID access. The two halves of the feature disagree on what "deleted" means. Org scoping still holds (`org=request.profile.org` is always applied), so this is **data-integrity, not cross-tenant** — the risk is mutating records that are supposed to be gone, and potentially resurfacing them (if `LeadPipelineSerializer` exposes `is_active` as writable, a `partial=True` `PUT` could flip it back to `True` — worth checking).

**Fix.** Add `is_active=True` to `get_object` and the stage-endpoint lookups (or route them through a shared "active" queryset/manager). If `GET` should *intentionally* still return archived pipelines (e.g. a lead references one and you need its name for display), then at minimum gate the **write** paths — `PUT`, stage create, stage reorder — on `is_active=True`, so dead pipelines can't be mutated.

> Check the siblings: `LeadStage` detail, and the equivalent **Case** and **Task** pipeline/stage endpoints, likely repeat this pattern (list filters `is_active`, by-ID lookup doesn't).

---

<a id="bug-33"></a>
## 33. 🟢 Task-move WIP-limit check is not concurrency-safe (TOCTOU)

✅ **Confirmed (source)** — `backend/tasks/views/kanban_views.py:284`

`PATCH /api/tasks/<pk>/move/` enforces a stage's `wip_limit` by counting, then saving, with no row lock between:

```python
current_count = stage.tasks.exclude(pk=task.pk).count()      # time-of-check
if current_count >= stage.wip_limit:
    return 400 "…reached its WIP limit…"
...
task.save()                                                  # time-of-use
```

The handler is wrapped in `@transaction.atomic` (`:253`), which makes each move all-or-nothing — but atomicity is **not** isolation. Two moves into the same near-full stage that run concurrently both read `count = limit − 1`, both pass the check, and both save → the stage ends up **over** its WIP limit. There is no `select_for_update` lock and no DB-level constraint, so the one guarantee the WIP limit provides can be violated.

**Severity: low.** It requires two moves into the *same* full stage at nearly the same instant — rare on a small-team CRM — and the consequence is a soft cap being exceeded, not data loss or a security issue. But it is a genuine correctness gap.

**Fix.** Serialize the check-and-save: `SELECT … FOR UPDATE` on the target stage (or the counted rows) inside the existing transaction, so a second concurrent move blocks until the first commits and then re-reads the count. A DB-level check/exclusion constraint would be the stronger guarantee.

> **Not a bug (documented for context):** the `_calculate_order` fractional-indexing scheme (`kanban_order = (above + below) / 2`, `DecimalField(decimal_places=6)`) can only collide after **~30 drops into the exact same slot** without the neighbors moving — far outside real usage, with a `-created_at` tiebreak behind it. It's the known limitation of midpoint ordering, well within tolerance here; no rebalancing routine is needed at this precision.

---

<a id="bug-34"></a>
## 34. 🟢 Account list `created_at` filter passes a naive datetime under `USE_TZ=True`

✅ **Confirmed (live)** — `backend/accounts/views.py:90-97`

The accounts list view forwards the raw date string straight into the ORM with no parsing or timezone handling:

```python
if params.get("created_at__gte"):
    queryset = queryset.filter(created_at__gte=params.get("created_at__gte"))   # "2025-08-01" (str)
if params.get("created_at__lte"):
    queryset = queryset.filter(created_at__lte=params.get("created_at__lte"))
```

`Account.created_at` is a `DateTimeField` and the project runs with `USE_TZ=True`, so Django coerces `"2025-08-01"` into a **naive** `datetime(2025, 8, 1, 0, 0)` and emits, on **every filtered request**:

```
RuntimeWarning: DateTimeField Account.created_at received a naive datetime
(2025-08-01 00:00:00) while time zone support is active.
  .../django/db/models/fields/__init__.py:1670: warnings.warn(...)
```

**Effect.** Two problems, both low-severity:
1. **Wrong day boundary.** Django interprets the naive value in the **default `TIME_ZONE`**, not the user's, so the `>=`/`<=` cut-offs land at that zone's midnight — off by the UTC offset from what the user picked. Rows created in the boundary window can be wrongly included/excluded. (The filter still broadly *works* — verified 200 with filtered results — the edges are just imprecise.)
2. **Log noise.** A `RuntimeWarning` (with stack context) is written for each request, the same class of "benign event floods the log" as [bug 21](#bug-21).

Contrast: contacts' date filter was verified working without this warning — so the parsing differs per app; accounts is the one passing an unparsed string.

**Fix.** Parse the input and make it timezone-aware before filtering — e.g. validate `created_at__gte`/`created_at__lte` through a `DateField`/`DateTimeField` serializer (also fixes the [bug 19](#bug-19) class where a bad date 500s), then `timezone.make_aware(...)`; or filter on the date part explicitly (`created_at__date__gte=…`) so a plain `YYYY-MM-DD` is compared as a date, not a naive datetime. Apply the same fix to any sibling list view that forwards `created_at__*` unparsed.

---

<a id="bug-35"></a>
## 35. 🟡 `DELETE /api/accounts/<pk>/` 500s on an account that has invoices or estimates

✅ **Confirmed (live)** — `backend/accounts/views.py:443`

The account delete handler calls `self.object.delete()` with no exception handling:

```python
def delete(self, request, pk, format=None):
    self.object = self.get_object(pk)
    ...                                  # org-match check, then a correct owner/admin check
    self.object.delete()                 # ← :443, unguarded
    return Response({"error": False, "message": "Account Deleted Successfully."}, status=200)
```

But two models reference `Account` with **`on_delete=models.PROTECT`**:

| Model | FK | Location |
|---|---|---|
| `Invoice` | `account` | `backend/invoices/models.py:192-194` |
| `Estimate` | `account` | `backend/invoices/models.py:983-985` |

So deleting an account that has **any** invoice or estimate raises `django.db.models.deletion.ProtectedError`, which is uncaught → **HTTP 500**. Verified live:

```
DELETE /api/accounts/d9f977c5-…/  ->  500
ProtectedError: Cannot delete some instances of model 'Account' because they are referenced
through protected foreign keys: 'Invoice.account', 'Estimate.account'.
  {<Invoice: INV-20260315-0044>, … (7 invoices), <Estimate: EST-20260712-0010>, … (2 estimates)}
```

**Effect.** Any account that has ever been invoiced (a normal state for a real customer) **cannot be deleted through the API**, and instead of a clear "this account has invoices" message the caller gets a 500 (a ~130 KB Django debug page with `DEBUG=True`; an opaque 500 in production). The `PROTECT` itself is correct — you *shouldn't* silently cascade-delete a customer's financial records — but the endpoint must **handle** the protection, not crash on it.

**Note — the permission check here is the *correct* form** (unlike [bug 5](#bug-5)): `:435` compares `request.profile.user != self.object.created_by` (User-to-User). So this bug is purely the unhandled `ProtectedError`, not the ownership logic.

**Fix.** Catch `ProtectedError` and return a clean 409 (or 400) that names the blockers:

```python
from django.db.models import ProtectedError

try:
    self.object.delete()
except ProtectedError as exc:
    return Response(
        {"error": True,
         "errors": "Cannot delete this account because it has related invoices or estimates. "
                   "Deactivate it instead, or remove/reassign those records first."},
        status=status.HTTP_409_CONFLICT,
    )
```

Consider offering **soft-delete/deactivate** (`is_active=False`) as the account-level equivalent of what the frontend's `deactivate` action already does — that's almost always the intended "delete" for a customer with history. The same unguarded-`delete()` pattern likely recurs in the other detail views (contacts, opportunities, leads, cases); audit them for `PROTECT`ed relations too.

---

<a id="bug-36"></a>
## 36. 🟡 `POST /api/cases/escalation-policies/` 500s on a duplicate `(org, priority)`

✅ **Confirmed (live)** — `backend/cases/escalation_views.py:62`

Escalation policies are **one per priority** — a DB unique constraint `uniq_escalation_policy_per_org_priority` on `(org, priority)` (`cases/models.py:680`). When a create targets a priority that already has a policy, the view's `serializer.save(org=org)` runs the `INSERT`, Postgres raises `IntegrityError` (`psycopg2.errors.UniqueViolation`), and it is **uncaught** → HTTP **500** (a ~237 KB debug page). Verified live:

```
POST /api/cases/escalation-policies/  ->  500
IntegrityError: duplicate key value violates unique constraint
"uniq_escalation_policy_per_org_priority"
DETAIL: Key (org_id, priority)=(296e69af-…, Low) already exists.
```

**Why it's inconsistent (400 sometimes, 500 others) — a uniqueness TOCTOU exposed by the multi-submit.** A same-priority create *sometimes* returns a clean `400` (a serializer-level uniqueness check), but that check isn't concurrency-safe. The frontend create button **double-submits** ([frontend #7](../../frontend/docs/frontend_issues.md)), firing two identical POSTs near-simultaneously: both pass the serializer check (neither transaction sees the other yet), both attempt the `INSERT`, and the **second violates the DB constraint** → the unhandled 500. Serialized/single duplicates hit the validator and get the clean 400; raced duplicates fall through to the DB error.

**Effect.** A duplicate-priority create — from the double-submit race *or* a direct API call — returns a 500 instead of a clear "a policy for this priority already exists." Same class as [bug 35](#bug-35) (unhandled DB error → 500). The UI's "missing policies" list should also stop the admin from picking an already-used priority.

**Fix.** Wrap the insert in `try/except IntegrityError` (inside `transaction.atomic()` so the transaction isn't left broken) and return **409 Conflict** (or 400) with a clear message; or use `get_or_create`/`update_or_create` keyed on `(org, priority)`. Fix the create multi-submit ([frontend #7](../../frontend/docs/frontend_issues.md)) so the racing duplicate isn't sent at all. The `PUT`/edit path is unaffected (priority is frozen post-create).

> **Reference implementation already in the codebase:** the **inbound-mailbox** create (`cases/mailbox_views.py`) has the *same* `(org, address)` unique constraint, and a duplicate create there returns a clean **400** even under the identical double-submit (confirmed live: `POST /api/cases/mailboxes/` → `201` then `400`, no 500). So escalation just needs to mirror what mailboxes already do.

---

## Typos & cosmetic string fixes (PR checklist)

Trivial spelling fixes in user-facing strings — **not counted among the numbered bugs above**. None affect behaviour (the frontend keys off `error`/status, not message text — verified), so they're safe find-and-replace changes. Grouped here as a checklist for a cleanup PR.

| Typo | → Fix | Occurrences (`file:line`) |
|---|---|---|
| `sucessfully` | `successfully` | `common/views/settings_views.py:87`, `:160`, `:220` · `leads/views/lead_interactions.py:297` |
| `Successfuly` | `Successfully` | `contacts/views.py:253` |
| `doesnot` (in *"User company doesnot match with header…."*) | `does not` | `accounts/views.py:286`, `:431`, `:458` · `contacts/views.py:285`, `:529` · `common/views/user_views.py:302` · `common/views/document_views.py:275`, `:321` · `opportunity/views/opportunity_views.py:362`, `:524`, `:575`, `:678` · `cases/views.py:397`, `:551`, `:595`, `:742` · `leads/views/lead_views.py:543` |
| `recieved_email` | `received_email` | `accounts/models.py:119` — ⚠️ see note |
| `compaign` | `campaign` | `common/utils.py` → `LEAD_SOURCE` value — ⚠️ **functional, not cosmetic**: the source is stored as `"compaign"` while the UI filters `source=campaign`, so the **Campaign source filter matches no leads**. Fixing needs a data migration for existing rows (and the seed data uses the misspelled value). |

**Notes**

- **The `doesnot` message is also *inaccurate*, not just misspelled.** *"User company doesnot match with header…."* refers to an `org` **header** that is never read (org comes from the JWT claim — see [bug 24](#bug-24)). While fixing the spelling, reword it to something like *"Your organization does not match this record."* — 17 identical copies, so one search-replace does all of them.
- **`recieved_email` is a `related_name` (code identifier), not a user-facing string.** Renaming it is safe (no DB column changes) but: (a) it generates a Django migration, and (b) you must update any reverse-accessor use of `contact.recieved_email` — a repo grep currently shows only the definition, no usages, so it's low-risk. Do this one in its own commit.
- **No change needed in tests or docs.** Test assertions already use the *correct* spellings (e.g. `"Invoice cancelled successfully"`), and this reference doc quotes the current (misspelled) strings on purpose to match live output — update those doc quotes only *after* the code is fixed.

**Optional style cleanups (not typos, judgment call):** inconsistent mid-sentence capitalization — *"You do not have Permission…"* (capital P) vs *"…permission…"*, and *"Please enter Valid Status"* (capital V). Harmless; normalize only if you're touching those lines anyway.

---

## Suggested order of work

1. **Bugs 1–3 (see [bug 23](#bug-23) for the consolidated fix)** — one shared root cause in `EXEMPT_PATHS`. A handful of lines restores the API docs, the customer portal, lead capture, inbound email, health checks, and logout. Highest value per unit of effort by a wide margin.
2. **Bug 4** — cross-tenant data deletion; then enable the RLS policies so there is a database-level backstop.
3. **Bug 5** — silently denies users access to records they created.
4. **Bugs 6–9** — endpoints that cannot work at all.
5. The remainder as cleanup, ideally alongside contract tests that assert status codes and response shapes.

For 1–3, add anonymous-client tests. The current suite exercises these endpoints authenticated, which is precisely why a middleware gate on the anonymous path went unnoticed.
