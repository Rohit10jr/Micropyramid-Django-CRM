# Django CRM — Backend API Reference

Complete reference for every HTTP route exposed by the `backend/` Django project (BottleCRM). Generated from the URLconfs, view classes and serializers in the repository.

- **Root URLconf:** `backend/crm/urls.py`
- **API aggregator:** `backend/common/app_urls/__init__.py` (mounted at `/api/`)
- **Interactive schema:** `GET /schema/` (OpenAPI 3), `GET /swagger-ui/`, `GET /api/schema/redoc/` — ⚠️ **all three currently return 403 / render empty**, see [bug 1](bug_list.md#bug-1)
- **Known defects:** [`bug_list.md`](bug_list.md) — 33 items found while writing this reference

---

## URL mount map

Everything under `/api/` is assembled by `backend/common/app_urls/__init__.py`:

| Prefix | URLconf | Namespace | Section |
|---|---|---|---|
| `/api/` | `backend/common/urls.py` | `api_common` | [Common](#common-api) |
| `/api/accounts/` | `backend/accounts/urls.py` | `api_accounts` | [Accounts](#accounts-apiaccounts) |
| `/api/contacts/` | `backend/contacts/urls.py` | `api_contacts` | [Contacts](#contacts-apicontacts) |
| `/api/leads/` | `backend/leads/urls.py` | `api_leads` | [Leads](#leads-apileads) |
| `/api/opportunities/` | `backend/opportunity/urls.py` | `api_opportunities` | [Opportunities](#opportunities-apiopportunities) |
| `/api/tasks/` | `backend/tasks/urls.py` (`urlpatterns`) | `api_tasks` | [Tasks & Boards](#tasks--boards-apitasks-apiboards) |
| `/api/boards/` | `backend/tasks/urls.py` (`board_urlpatterns`) | `api_boards` | [Tasks & Boards](#tasks--boards-apitasks-apiboards) |
| `/api/cases/` | `backend/cases/urls.py` | `api_cases` | [Cases](#cases-apicases) |
| `/api/time-entries/` | `backend/cases/time_entry_urls.py` | `api_time_entries` | [Cases](#cases-apicases) |
| `/api/invoices/` | `backend/invoices/api_urls.py` | `api_invoices` | [Invoices](#invoices-apiinvoices-apipublic) |
| `/api/public/` | `backend/invoices/public_urls.py` | `public_invoices` | [Invoices](#invoices-apiinvoices-apipublic) |
| `/api/business-hours/` | `backend/business_hours/urls.py` | `api_business_hours` | [Business Hours](#business-hours-apibusiness-hours) |
| `/api/macros/` | `backend/macros/urls.py` | `api_macros` | [Macros](#macros-apimacros) |
| `/api/public/csat/<token>/` | inline in `app_urls` → `cases.csat_views` | `public_csat` | [Cases](#cases-apicases) |

> The `orders` app (`backend/orders/`) ships models and admin only — it registers **no URLs** and exposes no API.

---

## Contents

**337 documented request handlers across 205 URL patterns** (197 API endpoint paths + 8 project-level/utility routes).

| Section | URL patterns | Handlers |
|---|---|---|
| [Common](#common-api) — auth, orgs, profiles, users, teams, tags, documents, notifications, custom fields, PATs | 37 | 65 |
| [Accounts](#accounts-apiaccounts) | 5 | 12 |
| [Contacts](#contacts-apicontacts) | 6 | 13 |
| [Leads](#leads-apileads) | 13 | 24 |
| [Opportunities](#opportunities-apiopportunities) | 12 | 26 |
| [Tasks & Boards](#tasks--boards-apitasks-apiboards) | 16 | 34 |
| [Cases](#cases-apicases) — incl. time entries & public CSAT | 63 | 95 |
| [Invoices](#invoices-apiinvoices-apipublic) — incl. public portal | 38 | 56 |
| [Business Hours](#business-hours-apibusiness-hours) | 4 | 5 |
| [Macros](#macros-apimacros) | 3 | 7 |
| [Project-level & utility routes](#project-level--utility-routes) | 8 | — |

Read [Cross-cutting implementation caveats](#cross-cutting-implementation-caveats) before relying on any endpoint — several documented behaviours (the `org` header, `PUT` semantics, ownership checks) do not work the way the OpenAPI schema advertises.

---

## Authentication

`REST_FRAMEWORK.DEFAULT_AUTHENTICATION_CLASSES` (`backend/crm/settings.py:246`) tries three schemes, in order:

| # | Scheme | Header | Class | Notes |
|---|---|---|---|---|
| 1 | Personal Access Token | `Authorization: Bearer bcrm_pat_…` or `Token: bcrm_pat_…` | `common.pat_auth.PATAuthentication` | A **user-owned** `bcrm_pat_…` token for agent / MCP / personal-script access. Authenticates **as the token's owning Profile**, inheriting that user's role and org. Must start with the `bcrm_pat_` prefix; each token is individually revocable and can expire. |
| 2 | JWT | `Authorization: Bearer <access_token>` | `rest_framework_simplejwt.authentication.JWTAuthentication` | Short-lived signed bearer token carrying `user_id` + `org_id` claims; the **primary scheme for the SvelteKit frontend and user sessions**. Access token lives 1 hour, refresh 14 days (see below). |
| 3 | Org API key | `Token: <org_api_key>` | `common.external_auth.APIKeyAuthentication` | A **per-organization secret** for service-to-service / programmatic access. Not tied to a person — authenticates **as the org's first active `ADMIN` profile**, so it always carries admin rights. |

### JWT tokens

`SIMPLE_JWT` (`backend/crm/settings.py:328`):

| Setting | Value |
|---|---|
| `ACCESS_TOKEN_LIFETIME` | 1 hour |
| `REFRESH_TOKEN_LIFETIME` | 14 days |
| `ROTATE_REFRESH_TOKENS` | `True` |
| `BLACKLIST_AFTER_ROTATION` | `True` |
| `ALGORITHM` | `HS256` |
| `USER_ID_CLAIM` | `user_id` |

Access tokens carry a custom **`org_id` claim** in addition to `user_id`.

### Organization context

`common.middleware.get_company.GetProfileAndOrg` (`backend/common/middleware/get_company.py`) runs on every request and populates `request.profile` and `request.org`.

**Org is read from the signed JWT `org_id` claim — not from a client header.** The middleware verifies the caller still has an active `Profile` in that org; if membership was revoked after the token was issued it raises `PermissionDenied`. A client-sent `org` header is accepted by CORS (`CORS_ALLOW_HEADERS` includes `"org"`, `backend/crm/settings.py:303`) but is **not** the source of truth for tenancy — use `POST /api/auth/switch-org/` to obtain a token scoped to a different org.

These paths skip org resolution entirely (they run before a caller has org context):

```
/api/auth/google/
/api/auth/refresh-token/
/api/auth/me/
/api/auth/switch-org/
/api/auth/magic-link/request/
/api/auth/magic-link/verify/
```

### Org-context gate (applies before every view)

`common.middleware.rls_context.RequireOrgContext` (`backend/common/middleware/rls_context.py:92`) runs immediately after `GetProfileAndOrg` and is the **last** entry in `MIDDLEWARE`. For any resolvable path not on its exempt list, a request without `request.org` is rejected before the view is ever called:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"detail": "Organization context is required. Please login again."}
```

It then sets the PostgreSQL session variable `app.current_org` for row-level-security policies, and clears it after the response.

Exempt path prefixes (`RequireOrgContext.EXEMPT_PATHS`):

```
/api/auth/refresh-token/     /api/auth/magic-link/request/      /admin/
/api/auth/me/                /api/auth/magic-link/verify/       /swagger-ui/
/api/auth/switch-org/        /api/auth/magic-link/verify-code/  /api/schema/
/api/auth/google/            /api/org/                          /api/public/csat/
```

> **What this means for every endpoint below.** Because the gate is global, **any endpoint in this reference also returns the `403` above if it is called without a valid org context** — on top of its own listed errors. To avoid repeating it on 300+ endpoints, this `403` is **not** shown in the per-endpoint Errors tables. Assume it applies everywhere except the exempt paths listed above.
>
> **A gap in the exempt list (a bug).** The exempt list is matched by path *prefix*. Three routes that are meant to be **public** were left off it, so anonymous requests to them wrongly get the `403` above instead of working:
>
> - `/healthz/` — the health-check probe (so load balancers see the app as "down"). See [bug 3](bug_list.md#bug-3).
> - `/logout/` — logging out.
> - `/schema/` — the raw OpenAPI document. See [bug 1](bug_list.md#bug-1).
>
> The `/schema/` gap is what breaks the API-docs UI. The two doc **pages** — `/swagger-ui/` (listed explicitly) and `/api/schema/redoc/` (covered by the `/api/schema/` prefix) — *are* exempt and load fine. But **both pages fetch the actual spec from `/schema/`**, and `/schema/` is a different path that the `/api/schema/` prefix does **not** cover and nothing else exempts. So the pages open but render empty.

### Permission classes

Defined in `backend/common/permissions.py`:

| Class | Requires |
|---|---|
| `HasOrgContext` | `request.profile` and `request.org` set, and the profile is active |
| `IsOrgAdmin` | `profile.role == "ADMIN"` or `profile.is_organization_admin` |
| `IsSuperAdmin` | Authenticated user whose email ends in `@micropyramid.com` |

Typical stack on an org-scoped view: `permission_classes = [IsAuthenticated, HasOrgContext]`.

---

## Conventions

### Pagination

`DEFAULT_PAGINATION_CLASS` is `LimitOffsetPagination` with `PAGE_SIZE = 10`. List views mix `LimitOffsetPagination` into `APIView` and build the envelope by hand, so the exact key names vary per endpoint — each endpoint below documents its own shape. The common form is:

```json
{
  "error": false,
  "per_page": 10,
  "page_number": 1,
  "<collection>_count": 42,
  "<collection>": []
}
```

Standard query params: `?limit=10&offset=0` (some endpoints also accept `?page=`).

### Error envelope

Most views hand-build errors rather than using DRF's default:

```json
{
  "error": true,
  "errors": { "name": ["This field is required."] }
}
```

Others return a plain `{"error": "message"}` or DRF's `{"detail": "…"}` for auth/permission failures. Each endpoint's **Errors** table records what it actually returns.

### Common status codes

| Status | Meaning |
|---|---|
| `200` | Success (also used for many creates in this codebase) |
| `201` | Created |
| `204` | Deleted / no content |
| `400` | Validation failure |
| `401` | Missing or invalid credentials |
| `403` | Authenticated but not permitted (incl. missing org context) |
| `404` | Object not found, or not visible in the caller's org |

### Cross-cutting implementation caveats

These patterns recur across most apps. They are stated once here and referenced (not repeated) at the individual endpoints.

**1. The `org` header is documentation-only.** Every app's `swagger_params.py` advertises an `org` header parameter, and it appears in the generated OpenAPI schema. **No view reads it.** Org comes from the signed JWT claim as described above. Sending it has no effect; omitting it breaks nothing.

**2. `PUT` frequently behaves as `PATCH`.** Many detail views instantiate their serializer with `partial=True` inside the `put` handler, so omitted fields are preserved rather than cleared. Confirmed on: business-hours calendar, task pipelines/stages, board + board-task detail, opportunity goals and line items, case escalation policies, routing rules, mailboxes, approval rules, time entries, lead pipelines/stages. Genuine full-replace `PUT` (clears omitted M2Ms) is the exception — `TaskDetailView.put` is one. Each endpoint below states which it is.

**3. Dead ownership check locks out non-admin creators.** `AuditModel.created_by` is a FK to `User`, but several views compare it against `request.profile` (a `Profile`):

```python
if request.profile == self.object.created_by:   # never true — different models
```

The branch can never be taken, so a non-admin who created a record gets no access through it and must instead appear in `assigned_to`. Affects detail views in `accounts`, `contacts`, `opportunity`, and `leads`. The correct form (`request.profile.user == created_by`) is used in some `delete` handlers and in `opportunity/views/line_item_views.py`, making the inconsistency visible within single files.

**4. Unknown sub-resource IDs return `500`, not `404`.** Comment/attachment handlers and several `post` handlers use a bare `Model.objects.get(pk=pk)` with no `try`/`except`, so `DoesNotExist` propagates as an unhandled exception. Assume `500` where you would expect `404` on those routes.

**5. Attachment deletion is not org-scoped.** `DELETE …/attachment/<pk>/` in `accounts`, `contacts`, `opportunity`, `leads`, `cases` and `tasks` all share this body:

```python
self.object = self.model.objects.get(pk=pk)          # no org filter
if request.profile.role == "ADMIN" or request.profile.is_admin \
   or request.profile == self.object.created_by:
    self.object.delete()
```

The lookup spans all organizations and the guard only asks whether the caller is an admin *somewhere*. An admin of org A who knows an attachment UUID can delete it from org B. The intended backstop is Postgres row-level security via `app.current_org`, but the policies in `RLS_SETUP_SQL` (`backend/common/middleware/rls_context.py:186`) are entirely commented out and `attachments` is listed there as still needing one — so that mitigation is **not** currently active.

**6. `page_number` serializes as a one-element array.** A stray trailing comma makes it a tuple:

```python
page_number = (int(self.offset / 10) + 1,)     # accounts/views.py:125, opportunity_views.py:153
```

So responses contain `"page_number": [1]`, not `"page_number": 1`. Also present in `leads`. Several list views additionally hard-code `per_page` to `10` regardless of the `limit` sent.

**7. Comment-append via `POST /<resource>/<pk>/` — the comment half is broken only in `accounts` and `contacts`.** `POST` on a record's detail URL appends a comment and/or uploads a file to that record (`GET` reads the record, `POST` adds to it). It is **not** dead code and **not** uniformly broken:

- In **`leads`, `cases`, and `opportunities`** it works correctly — the comment is created via the generic `Comment.objects.create(content_type=…, object_id=…)` path. (`opportunities` was explicitly fixed; its code carries a comment describing the old bug.)
- In **`accounts` and `contacts`** the comment half is broken: the handler calls `CommentSerializer.save(account_id=…)` / `save(contact_id=…)`, but `Comment` moved to a generic ContentType FK and no longer has those fields, so a `{"comment": "..."}` body fails validation and is **silently dropped while still returning `200`**.
- The **attachment-upload half works in all five apps** (`lead_attachment`, `account_attachment`, …).

Fix: copy the leads/opportunities generic-`Comment` pattern into `accounts` and `contacts` — repair, not removal. Separately, `PUT /comment/<pk>/` runs a non-partial serializer (so `object_id` and `org` must be resent) and, when `comment` is blank, falls through to a `403` rather than a `400`; `PATCH` is the usable edit path.

**8. Every anonymous endpoint except CSAT is unreachable as deployed.** `RequireOrgContext.EXEMPT_PATHS` exempts `/api/public/csat/` but **not** `/api/public/`, `/api/leads/`, `/api/cases/inbound/`, `/healthz/` or `/schema/`. All of the following return `403 {"detail": "Organization context is required. Please login again."}` before the view executes — verified live against a running dev server:

| Endpoint | Intended caller | Actual |
|---|---|---|
| `POST /api/leads/create-from-site/` | Website lead-capture form | `403` |
| `POST /api/cases/inbound/<mailbox_id>/` | AWS SNS inbound-email webhook | `403` |
| `GET\|POST /api/public/invoice/<token>/` + `…/pdf/` | Customer invoice portal | `403` |
| `GET\|POST /api/public/estimate/<token>/` + `…/pdf/`, `…/accept/`, `…/decline/` | Customer estimate portal | `403` |
| `GET /healthz/` | Load-balancer health probe | `403` |
| `GET /schema/` | Swagger UI & ReDoc schema fetch | `403` |

`backend/invoices/public_urls.py` opens with the docstring *"These URLs do not require authentication and are accessed via public tokens"* — that is no longer true at runtime. Only `/api/public/csat/` is correctly exempted. The inbound-email tests exercise the view with an authenticated client, so the suite does not catch this. See `backend/docs/bug_list.md` for details and the fix.

### Identifiers

Primary keys are UUIDv4 (`common.base.BaseModel`), serialized as strings — e.g. `"a3f1c0de-1e2b-4c3d-9a8b-7f6e5d4c3b2a"`.

### Timestamps

ISO-8601 UTC, e.g. `"2026-07-24T10:15:30.123456Z"`. Audit fields `created_at` / `updated_at` / `created_by` / `updated_by` come from `common.mixins.AuditModel`.

---


---

## Common (`/api/`)

**URLconf:** `backend/common/urls.py` · **Namespace:** `api_common`

The `common` app is the shared core of the CRM: it owns authentication (passwordless magic-link/OTP, Google OAuth + Google ID-token, JWT refresh and organization switching), multi-tenant organization and profile management, org-level settings, per-user Personal Access Tokens for the MCP/agent integration, user administration, teams, tags, documents, lead-capture API keys ("API settings"), the cross-entity custom-field schema registry, the dashboard aggregate + activity feed, and the per-recipient in-app notification feed (including an SSE stream). 37 URL patterns are mounted here, all under `/api/`.

Two request-level facts apply to nearly every endpoint below:

- **Authentication** is DRF-global (`crm/settings.py`): `common.pat_auth.PATAuthentication` → `rest_framework_simplejwt.authentication.JWTAuthentication` → `common.external_auth.APIKeyAuthentication`. So `Authorization: Bearer <jwt>`, `Authorization: Bearer bcrm_pat_…` and `Token: <org api_key>` are all accepted unless a view overrides `authentication_classes`.
- **Org context** is *not* taken from a header. `common/middleware/get_company.py:GetProfileAndOrg` resolves `request.profile` / `request.org` from the signed JWT `org_id` claim (or from the PAT / org API key). `common/middleware/rls_context.py:RequireOrgContext` then returns `403 {"detail": "Organization context is required. Please login again."}` for any path that is not in its `EXEMPT_PATHS` list (`/api/auth/refresh-token/`, `/api/auth/me/`, `/api/auth/switch-org/`, `/api/auth/google/`, `/api/auth/magic-link/…`, `/api/org/`, `/admin/`, `/swagger-ui/`, `/api/schema/`, `/api/public/csat/`). The `org` header advertised by `backend/common/swagger_params.py` is legacy documentation only — it is ignored at runtime.

---

### Authentication

#### `POST /api/auth/refresh-token/`

| | |
|---|---|
| **View** | `OrgAwareTokenRefreshView` — `backend/common/views/auth_views.py:289` |
| **URL name** | `token_refresh` |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Request body**

```json
{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `refresh` | string | yes | Refresh JWT previously issued by login / org-switch |

**Response `200 OK`**

```json
{
  "access": "eyJhbGciOiJIUzI1NiJ9...",
  "refresh": "eyJhbGciOiJIUzI1NiJ9..."
}
```

New tokens carry the same `org_id` claim as the old one, plus `org_name`, `role`, `user_email`, `user_name`, `user_profile_pic` and `org_settings` (see `OrgAwareRefreshToken.for_user_and_org`, `backend/common/serializer.py:47`). Every refresh writes an audit-log entry.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Refresh token is required"}` | `refresh` missing from body |
| `401` | `{"error": "Invalid or expired token"}` | `TokenError` while decoding |
| `401` | `{"error": "User not found"}` | `user_id` in token no longer exists |
| `403` | `{"error": "User account is disabled"}` | `user.is_active` is false |
| `403` | `{"error": "Organization membership revoked. Please login again."}` | token had `org_id` but no active `Profile` for it |

---

#### `GET /api/auth/me/`

| | |
|---|---|
| **View** | `MeView` — `backend/common/views/auth_views.py:272` |
| **URL name** | `me` |
| **Auth** | `JWTAuthentication` + `IsAuthenticated` (view overrides the global auth list) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Response `200 OK`** — `UserDetailSerializer` (`backend/common/serializer.py:747`)

```json
{
  "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
  "email": "jane@acme.com",
  "profile_pic": "https://lh3.googleusercontent.com/a/xyz",
  "is_active": true,
  "organizations": [
    {
      "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
      "name": "Acme Inc",
      "role": "ADMIN",
      "is_organization_admin": true,
      "has_sales_access": false,
      "has_marketing_access": false
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401` | `{"detail": "Authentication credentials were not provided."}` | no/invalid JWT |

---

#### `GET /api/auth/profile/`

| | |
|---|---|
| **View** | `ProfileDetailView` — `backend/common/views/organization_views.py:307` |
| **URL name** | `profile_detail` |
| **Auth** | `JWTAuthentication` + `IsAuthenticated` |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Response `200 OK`** — `ProfileDetailSerializer` (`backend/common/serializer.py:773`)

```json
{
  "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
  "user": {
    "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
    "email": "jane@acme.com",
    "name": "Jane Doe",
    "profile_pic": null
  },
  "org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Inc",
    "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
  },
  "role": "ADMIN",
  "is_organization_admin": true,
  "has_sales_access": false,
  "has_marketing_access": false,
  "phone": "+15551234567",
  "date_of_joining": "2025-03-01",
  "is_active": true
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"detail": "Organization context is required. Please login again."}` | `RequireOrgContext` middleware, org-less token |
| `400` | `{"error": "Organization header required"}` | in-view guard when `request.profile` is unset |

---

#### `POST /api/auth/switch-org/`

| | |
|---|---|
| **View** | `OrgSwitchView` — `backend/common/views/auth_views.py:392` |
| **URL name** | `switch_org` |
| **Auth** | `JWTAuthentication` + `IsAuthenticated` |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Request body**

```json
{
  "org_id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `org_id` | uuid | yes | Target organization; caller must have an active `Profile` in it |

**Response `200 OK`**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiJ9...",
  "current_org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Inc"
  },
  "profile": {
    "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
    "role": "ADMIN",
    "is_organization_admin": true
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "org_id is required"}` | missing field |
| `400` | `{"error": "org_id must be a valid UUID"}` | not parseable as UUID |
| `403` | `{"error": "User does not have access to this organization"}` | no active `Profile`; also writes a `permission_denied` audit entry |

---

#### `POST /api/auth/google/callback/`

| | |
|---|---|
| **View** | `GoogleOAuthCallbackView` — `backend/common/views/auth_views.py:25` |
| **URL name** | *(unnamed)* |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Exchanges an OAuth authorization code (PKCE) at `https://oauth2.googleapis.com/token`, decodes the returned `id_token` payload, and gets-or-creates the `User`. New users get a welcome email queued via Celery.

**Request body**

```json
{
  "code": "4/0AeaYSHB...",
  "code_verifier": "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk",
  "redirect_uri": "https://app.example.com/auth/google/callback"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `code` | string | yes | Google authorization code |
| `code_verifier` | string | yes | PKCE verifier |
| `redirect_uri` | string | yes | Must match the one used at authorize time |

**Response `200 OK`**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiJ9...",
  "user": {
    "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
    "email": "jane@acme.com"
  }
}
```

Tokens are issued with **no** `org_id` claim — the client must call `/api/auth/switch-org/` next.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Missing required parameters"}` | any of `code` / `code_verifier` / `redirect_uri` absent |
| `400` | `{"error": "<google error_description>"}` or `{"error": "Token exchange failed"}` | Google returned non-200 |
| `400` | `{"error": "No ID token received"}` | response had no `id_token` |
| `400` | `{"error": "Invalid ID token format"}` | JWT payload could not be base64/JSON decoded |
| `400` | `{"error": "No email in token"}` | ID token payload lacked `email` |
| `502` | `{"error": "Failed to communicate with Google"}` | `requests.RequestException` |

---

#### `POST /api/auth/google/`

| | |
|---|---|
| **View** | `GoogleIdTokenView` — `backend/common/views/auth_views.py:163` |
| **URL name** | `google_id_token` |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Mobile Google Sign-In: verifies the ID token server-side with `google.oauth2.id_token.verify_oauth2_token` against `settings.GOOGLE_CLIENT_ID`.

**Request body**

```json
{
  "idToken": "eyJhbGciOiJSUzI1NiIsImtpZCI6IjE2..."
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `idToken` | string | yes | Google-issued ID token (note the camelCase key) |

**Response `200 OK`**

```json
{
  "JWTtoken": "eyJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiJ9...",
  "user": {
    "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
    "email": "jane@acme.com",
    "name": "jane",
    "profileImage": "https://lh3.googleusercontent.com/a/xyz"
  },
  "organizations": [
    {
      "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
      "name": "Acme Inc",
      "role": "ADMIN"
    }
  ]
}
```

`user.name` is the email local-part, not the Google display name. The access token is returned as `JWTtoken` (not `access_token`) on this endpoint only.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Missing idToken"}` | field absent |
| `400` | `{"error": "Invalid token"}` | Google verification raised `ValueError` |
| `400` | `{"error": "No email in token"}` | verified payload lacked `email` |

---

#### `POST /api/auth/magic-link/request/`

| | |
|---|---|
| **View** | `MagicLinkRequestView` — `backend/common/views/auth_views.py:481` |
| **URL name** | `magic_link_request` |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Creates a `MagicLinkToken` (10-minute TTL), invalidates any prior unused tokens for the email, and queues `send_magic_link_email`. Rate limited to **5 tokens per email per hour**. With `delivery: "code"` a 6-digit OTP is generated and only its PBKDF2 hash is stored. Under `DEBUG` the link/code is also printed to the server console.

**Request body** — `MagicLinkRequestSerializer` (`backend/common/serializer.py:720`)

```json
{
  "email": "jane@acme.com",
  "delivery": "link"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | email | yes | Rejected if the domain is in `disposable_email_domains.blocklist` |
| `delivery` | string | no | `"link"` (default) or `"code"`; `"code"` sends a 6-digit OTP |

**Response `200 OK`**

```json
{
  "message": "If this email is valid, you will receive a sign-in link."
}
```

**Errors**

This endpoint has **no error responses** — validation failure, disposable domain and rate-limit exhaustion all return the same `200` body, deliberately, to prevent email enumeration.

---

#### `POST /api/auth/magic-link/verify/`

| | |
|---|---|
| **View** | `MagicLinkVerifyView` — `backend/common/views/auth_views.py:568` |
| **URL name** | `magic_link_verify` |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Atomically burns the token (`update(is_used=True)` guards against replay races), creates the `User` on first sign-in, and issues tokens scoped to the user's first active `Profile` if they have one.

**Request body** — `MagicLinkVerifySerializer` (`backend/common/serializer.py:736`)

```json
{
  "token": "a3f9c1d8e7b6a5f4c3d2e1b0a9f8e7d6c5b4a3f2e1d0c9b8a7f6e5d4c3b2a1f0"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `token` | string (≤64) | yes | 64-hex-char value from the emailed link's `?token=` param |

**Response `200 OK`**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiJ9...",
  "user": {
    "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
    "email": "jane@acme.com",
    "profile_pic": null,
    "is_active": true,
    "organizations": [
      {
        "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
        "name": "Acme Inc",
        "role": "ADMIN",
        "is_organization_admin": true,
        "has_sales_access": false,
        "has_marketing_access": false
      }
    ]
  },
  "current_org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Inc"
  }
}
```

`current_org` is present **only** when the user has at least one active profile; a brand-new user gets an org-less token and no `current_org` key.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Invalid request"}` | serializer validation failed (missing/oversized `token`) |
| `400` | `{"error": "Invalid or expired link"}` | token unknown, already used, or past `expires_at` |

---

#### `POST /api/auth/magic-link/verify-code/`

| | |
|---|---|
| **View** | `MagicLinkVerifyCodeView` — `backend/common/views/auth_views.py:678` |
| **URL name** | `magic_link_verify_code` |
| **Auth** | none (`permission_classes = []`, `authentication_classes = []`) |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Mobile OTP flow. Selects the most recent unused `delivery="code"` token for the email under `select_for_update()`, compares the PBKDF2 hash, and burns the row after `MAX_ATTEMPTS = 5` wrong guesses.

**Request body** — `MagicLinkVerifyCodeSerializer` (`backend/common/serializer.py:741`)

```json
{
  "email": "jane@acme.com",
  "code": "482915"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | email | yes | Must match the address the OTP was requested for |
| `code` | string | yes | Exactly 6 digits (`^\d{6}$`) |

**Response `200 OK`**

Identical shape to `/api/auth/magic-link/verify/` — `access_token`, `refresh_token`, `user` (`UserDetailSerializer`) and optional `current_org`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Invalid request"}` | serializer validation failed |
| `400` | `{"error": "Invalid or expired code"}` | no live code token for the email, or wrong code (attempt counter incremented) |

---

### Organizations

#### `GET /api/org/`

| | |
|---|---|
| **View** | `OrgProfileCreateView` — `backend/common/views/organization_views.py:23` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Response `200 OK`** — `ShowOrganizationListSerializer` (`backend/common/serializer.py:379`)

```json
{
  "error": false,
  "status": 200,
  "profile_org_list": [
    {
      "role": "ADMIN",
      "alternate_phone": null,
      "has_sales_access": false,
      "has_marketing_access": false,
      "is_organization_admin": true,
      "org": {
        "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
        "name": "Acme Inc",
        "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
      }
    }
  ]
}
```

Note that this returns **all** profiles for the user including inactive ones (no `is_active` filter).

---

#### `POST /api/org/`

| | |
|---|---|
| **View** | `OrgProfileCreateView` — `backend/common/views/organization_views.py:23` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

Creates the `Org` and an owning `Profile` for `request.user` with `role="ADMIN"` and `is_organization_admin=True`.

**Request body** — `OrgProfileCreateSerializer` (`backend/common/serializer.py:355`)

```json
{
  "name": "Acme Inc"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | yes | Rejected if it contains `~!@#$%^&*()+{}":;'/[]` or duplicates an existing org name (globally unique) |

The view also injects `data["api_key"] = secrets.token_hex(16)` into `request.data` before validating, but `api_key` is not a serializer field and is discarded; the model generates its own key.

**Response `200 OK`** *(note: HTTP status is 200 — the `201` appears only inside the body)*

```json
{
  "error": false,
  "message": "New Org is Created.",
  "org": {
    "name": "Acme Inc"
  },
  "status": 201
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["Organization already exists with this name"]}}` | validation failed |

---

#### `GET /api/org/settings/`

| | |
|---|---|
| **View** | `OrgSettingsView` — `backend/common/views/org_settings_views.py:9` |
| **URL name** | `org_settings` |
| **Auth** | `IsAuthenticated` |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Response `200 OK`** — `OrgSettingsSerializer` (`backend/common/serializer.py:99`), returned unwrapped

```json
{
  "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
  "name": "Acme Inc",
  "company_name": "Acme Incorporated",
  "logo": "/media/org_logos/acme.png",
  "logo_url": "https://api.example.com/media/org_logos/acme.png",
  "address_line": "500 Terry Francois St",
  "city": "San Francisco",
  "state": "CA",
  "postcode": "94158",
  "country": "US",
  "phone": "+14155550100",
  "email": "billing@acme.com",
  "website": "https://acme.com",
  "tax_id": "US-123456789",
  "default_currency": "USD",
  "default_country": "US",
  "currency_symbol": "$"
}
```

`id`, `currency_symbol` and `logo_url` are read-only.

---

#### `PATCH /api/org/settings/`

| | |
|---|---|
| **View** | `OrgSettingsView` — `backend/common/views/org_settings_views.py:9` |
| **URL name** | `org_settings` |
| **Auth** | `IsAuthenticated` **and** `request.profile.role == "ADMIN"` or `request.user.is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body** — any writable subset of `OrgSettingsSerializer` (`partial=True`)

```json
{
  "company_name": "Acme Incorporated",
  "default_currency": "EUR",
  "default_country": "DE",
  "tax_id": "DE811234567"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | |
| `company_name` | string | no | Used on invoice/estimate headers |
| `logo` | file | no | `ImageField`; send as multipart |
| `address_line`, `city`, `state`, `postcode` | string | no | |
| `country` | string (3) | no | From `COUNTRIES` choices |
| `phone`, `email`, `website`, `tax_id` | string | no | `email`/`website` are format-validated |
| `default_currency` | string | no | Drives `currency_symbol` and dashboard revenue aggregation |
| `default_country` | string | no | |

**Response `200 OK`**

The full updated `OrgSettingsSerializer` payload (same shape as GET).

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": "Only admins can update organization settings"}` | non-admin caller |
| `400` | `{"default_currency": ["\"XYZ\" is not a valid choice."]}` | raw `serializer.errors`, not wrapped in `error`/`errors` |

---

#### `GET /api/org/<str:pk>/`

| | |
|---|---|
| **View** | `OrgUpdateView` — `backend/common/views/organization_views.py:85` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated`; `pk` must equal the caller's current org |
| **Org context** | Not required — path is exempt from `RequireOrgContext` |

**Response `200 OK`** — `OrganizationSerializer` (`backend/common/serializer.py:93`)

```json
{
  "error": false,
  "org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Inc",
    "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "Organization context required"}` | `request.profile` unset |
| `403` | `{"error": true, "errors": "Cannot access a different organization"}` | `pk` ≠ current org |
| `404` | `{"error": true, "errors": "Organization not found"}` | no such `Org` |

---

#### `PUT /api/org/<str:pk>/`

| | |
|---|---|
| **View** | `OrgUpdateView` — `backend/common/views/organization_views.py:85` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_organization_admin`; `pk` must equal the caller's current org |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "name": "Acme Global Inc"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | **The only key the view reads.** Any other field in the body is silently ignored — use `PATCH /api/org/settings/` for the rest |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Organization updated successfully",
  "org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Global Inc",
    "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "Organization context required"}` | `request.profile` unset |
| `403` | `{"error": true, "errors": "Cannot update a different organization"}` | `pk` ≠ current org |
| `403` | `{"error": true, "errors": "Only organization admins can update organization details"}` | non-admin |
| `404` | `{"error": true, "errors": "Organization not found"}` | no such `Org` |

---

#### `PATCH /api/org/<str:pk>/`

| | |
|---|---|
| **View** | `OrgUpdateView` — `backend/common/views/organization_views.py:85` |
| **URL name** | *(unnamed)* |
| **Auth** | identical to `PUT` (admin of the current org) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Functionally identical to `PUT` — the handler body is a duplicate: it reads only `name`, saves, and returns the same payload and the same four error cases.

**Request body**

```json
{
  "name": "Acme Global Inc"
}
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Organization updated successfully",
  "org": {
    "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
    "name": "Acme Global Inc",
    "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
  }
}
```

---

### Profile

#### `GET /api/profile/`

| | |
|---|---|
| **View** | `ProfileView` — `backend/common/views/organization_views.py:244` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns the caller's own `Profile` in the current org.

**Response `200 OK`** — `ProfileSerializer` (`backend/common/serializer.py:467`)

```json
{
  "user_obj": {
    "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
    "user_details": {
      "email": "jane@acme.com",
      "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
      "name": "Jane Doe",
      "is_active": true,
      "profile_pic": null,
      "last_login": "2026-07-24T09:12:44.512Z"
    },
    "role": "ADMIN",
    "address": null,
    "has_marketing_access": false,
    "has_sales_access": false,
    "phone": "+15551234567",
    "date_of_joining": "2025-03-01",
    "is_active": true,
    "created_at": "2025-03-01T10:00:00Z"
  }
}
```

---

#### `PATCH /api/profile/`

| | |
|---|---|
| **View** | `ProfileView` — `backend/common/views/organization_views.py:244` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` — always edits the caller's own profile |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "name": "Jane Doe",
  "phone": "+15551234567"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | Written to `User.name` (shared across all the user's org memberships), stripped and truncated to 255 chars |
| `phone` | string | no | Written to `Profile.phone` (per-org); `null` becomes `""` |

No serializer is used — the view reads these two keys directly and ignores everything else.

**Response `200 OK`**

```json
{
  "message": "Profile updated successfully",
  "user_obj": {
    "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
    "user_details": {
      "email": "jane@acme.com",
      "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
      "name": "Jane Doe",
      "is_active": true,
      "profile_pic": null,
      "last_login": "2026-07-24T09:12:44.512Z"
    },
    "role": "ADMIN",
    "address": null,
    "has_marketing_access": false,
    "has_sales_access": false,
    "phone": "+15551234567",
    "date_of_joining": "2025-03-01",
    "is_active": true,
    "created_at": "2025-03-01T10:00:00Z"
  }
}
```

---

### Personal access tokens (MCP)

#### `GET /api/profile/tokens/`

| | |
|---|---|
| **View** | `PersonalAccessTokenListCreateView` — `backend/common/views/pat_views.py:25` |
| **URL name** | `pat_list_create` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Lists **only the caller's own** tokens (`org=request.profile.org, profile=request.profile`), newest first. `token_hash` is never serialized.

**Response `200 OK`** — `PersonalAccessTokenListSerializer` (`backend/common/serializer.py:896`)

```json
{
  "error": false,
  "tokens": [
    {
      "id": "e08c6f30-5b4a-4a4a-9c31-1b2a3c4d5e6f",
      "name": "Claude MCP laptop",
      "token_prefix": "bcrm_pat_Xy9",
      "scopes": ["read"],
      "expires_at": "2026-12-31T23:59:59Z",
      "last_used_at": "2026-07-24T08:55:02Z",
      "created_at": "2026-06-01T12:00:00Z",
      "revoked_at": null
    }
  ]
}
```

---

#### `POST /api/profile/tokens/`

| | |
|---|---|
| **View** | `PersonalAccessTokenListCreateView` — `backend/common/views/pat_views.py:25` |
| **URL name** | `pat_list_create` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body** — `PersonalAccessTokenCreateSerializer` (`backend/common/serializer.py:912`)

```json
{
  "name": "Claude MCP laptop",
  "scopes": ["read"],
  "expires_at": "2026-12-31T23:59:59Z"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Trimmed; must be non-empty and ≤255 chars |
| `scopes` | string[] | no | Defaults to `[]`; max 32 entries, all strings. **Stored but not enforced** — a PAT always inherits the owning profile's full role |
| `expires_at` | datetime | no | Must be in the future; `null`/omitted means never expires |

**Response `201 Created`**

```json
{
  "error": false,
  "id": "e08c6f30-5b4a-4a4a-9c31-1b2a3c4d5e6f",
  "name": "Claude MCP laptop",
  "token_prefix": "bcrm_pat_Xy9",
  "scopes": ["read"],
  "expires_at": "2026-12-31T23:59:59Z",
  "last_used_at": null,
  "created_at": "2026-07-24T09:30:00Z",
  "revoked_at": null,
  "token": "bcrm_pat_Xy9tR2mQ7vL4kP8sN1wD3fH6jB0cZ5aE"
}
```

`token` is the raw secret and is returned **exactly once** — only its SHA-256 hash is persisted.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["Name is required."]}}` | validation failed |
| `403` | `{"detail": "Organization context is required. Please login again."}` | no org context |

---

#### `DELETE /api/profile/tokens/<uuid:pk>/`

| | |
|---|---|
| **View** | `PersonalAccessTokenDetailView` — `backend/common/views/pat_views.py:64` |
| **URL name** | `pat_detail` |
| **Auth** | `IsAuthenticated` + `HasOrgContext`; the lookup is filtered by `org` **and** `profile`, so another user's token id 404s (IDOR guard) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Soft revoke — sets `revoked_at` if not already set; the row is kept. Idempotent.

**Response `200 OK`**

```json
{
  "error": false
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No PersonalAccessToken matches the given query."}` | unknown id, or a token belonging to another user/org |

---

### Users

#### `GET /api/users/get-teams-and-users/`

| | |
|---|---|
| **View** | `GetTeamsAndUsersView` — `backend/common/views/user_views.py:34` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` (no admin check — any org member can read this) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Convenience lookup for assignee/team pickers: all teams in the org (newest first) and all **active** profiles (ordered by email).

**Response `200 OK`**

```json
{
  "teams": [
    {
      "id": "9a7c1e22-1111-4b3c-8d44-aa11bb22cc33",
      "name": "Support EMEA",
      "description": "Tier 1 support",
      "users": [],
      "created_at": "2025-05-02T08:00:00Z",
      "created_by": {
        "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
        "email": "jane@acme.com",
        "name": "Jane Doe",
        "profile_pic": null
      }
    }
  ],
  "profiles": [
    {
      "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
      "user_details": {
        "email": "jane@acme.com",
        "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
        "name": "Jane Doe",
        "is_active": true,
        "profile_pic": null,
        "last_login": "2026-07-24T09:12:44.512Z"
      },
      "role": "ADMIN",
      "address": null,
      "has_marketing_access": false,
      "has_sales_access": false,
      "phone": "+15551234567",
      "date_of_joining": "2025-03-01",
      "is_active": true,
      "created_at": "2025-03-01T10:00:00Z"
    }
  ]
}
```

---

#### `GET /api/users/`

| | |
|---|---|
| **View** | `UsersListView` — `backend/common/views/user_views.py:63` (`APIView` + `LimitOffsetPagination`) |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `email` | string | no | Case-insensitive substring match on `user__email` |
| `role` | string | no | Exact match: `ADMIN` or `USER` |
| `status` | string | no | Passed straight into `filter(is_active=...)` — send `True` / `False` |
| `limit` | int | no | `LimitOffsetPagination`; `PAGE_SIZE` default is 10 |
| `offset` | int | no | Applied to **both** the active and inactive sub-lists |

**Response `200 OK`**

```json
{
  "active_users": {
    "active_users_count": 12,
    "active_users": [ { "id": "b2b6a2e1-...", "user_details": { "email": "jane@acme.com" }, "role": "ADMIN" } ],
    "offset": 10
  },
  "inactive_users": {
    "inactive_users_count": 3,
    "inactive_users": [],
    "offset": 0
  },
  "admin_email": "admin@acme.com",
  "roles": [["ADMIN", "ADMIN"], ["USER", "USER"]],
  "status": [["True", "Active"], ["False", "In Active"]]
}
```

`*_users` entries are full `ProfileSerializer` objects. `offset` is `null` once the last page has been reached. `admin_email` comes from `settings.ADMIN_EMAIL`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "Organization context required"}` | `request.profile` unset |
| `403` | `{"error": true, "errors": "Permission Denied"}` | caller is not an org ADMIN / superuser |

---

#### `POST /api/users/`

| | |
|---|---|
| **View** | `UsersListView` — `backend/common/views/user_views.py:63` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

The single flat body is fanned out to three serializers: `CreateUserSerializer` (the `User`), `BillingAddressSerializer` (a new `Address`) and `CreateProfileSerializer` (the org membership).

**Request body**

```json
{
  "email": "newrep@acme.com",
  "role": "USER",
  "phone": "+15557654321",
  "alternate_phone": "+15557654322",
  "has_sales_access": true,
  "has_marketing_access": false,
  "is_organization_admin": false,
  "address_line": "500 Terry Francois St",
  "street": "Suite 200",
  "city": "San Francisco",
  "state": "CA",
  "postcode": "94158",
  "country": "US"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `email` | string | yes | Must be unique **within the org** (a `Profile` with that email must not already exist) |
| `role` | string | yes | `ADMIN` or `USER` |
| `profile_pic` | string | no | URL, part of `CreateUserSerializer` |
| `phone`, `alternate_phone` | string | no | |
| `has_sales_access`, `has_marketing_access`, `is_organization_admin` | bool | no | |
| `address_line`, `street`, `city`, `state`, `postcode`, `country` | string | no | All optional here; `country` is a 3-char `COUNTRIES` code. Note the swagger-only `UserCreateSwaggerSerializer` advertises `pincode`, but the real `BillingAddressSerializer` field is **`postcode`** |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "User Created Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Permission Denied"}` | non-admin caller |
| `400` | `{"error": true, "errors": {"user_errors": {"email": ["Given Email id already exists"]}, "profile_errors": {"role": ["This field is required."]}, "address_errors": [{}]}}` | any of the three serializers failed; only the failing keys are present |
| `400` | `{"error": true, "errors": "Invalid request"}` | empty request body |

---

#### `GET /api/user/<str:pk>/`

| | |
|---|---|
| **View** | `UserDetailView` — `backend/common/views/user_views.py:212` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated`; ADMIN/`is_admin`, or the caller viewing their own profile |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **`User` id**, not the `Profile` id — `get_object` does `get_object_or_404(Profile, user__id=pk, org=request.profile.org)`, which also blocks cross-org enumeration.

**Response `200 OK`**

```json
{
  "error": false,
  "data": {
    "profile_obj": { "id": "b2b6a2e1-...", "role": "USER", "user_details": {} },
    "opportunity_list": [],
    "contacts": [],
    "cases": [],
    "assigned_data": [
      { "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001", "user__email": "jane@acme.com" }
    ],
    "comments": [],
    "countries": [["US", "United States"], ["IN", "India"]]
  }
}
```

`opportunity_list`, `contacts` and `cases` are the records assigned to that profile within the current org; `comments` are the comments they authored; `assigned_data` is the org's active-profile picker list.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Permission Denied"}` | non-admin viewing someone else |
| `404` | `{"detail": "Not found."}` | no such user in this org |

---

#### `PUT /api/user/<str:pk>/`

| | |
|---|---|
| **View** | `UserDetailView` — `backend/common/views/user_views.py:212` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated`; ADMIN / superuser, or the caller editing their own profile |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full update across `CreateUserSerializer` + `BillingAddressSerializer` + `CreateProfileSerializer` (non-partial, so `email` and `role` must be supplied).

**Request body**

```json
{
  "email": "newrep@acme.com",
  "role": "ADMIN",
  "phone": "+15557654321",
  "address_line": "500 Terry Francois St",
  "street": "Suite 200",
  "city": "San Francisco",
  "state": "CA",
  "postcode": "94158",
  "country": "US"
}
```

Same field table as `POST /api/users/`. `email` uniqueness is re-checked against other profiles in the org.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "User Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Permission Denied"}` | non-admin editing someone else |
| `403` | `{"error": true, "errors": "User company doesnot match with header...."}` | target profile is in another org |
| `400` | `{"error": true, "contact_errors": {...}, "address_errors": [{...}], "profile_errors": [{...}]}` | validation failed (note: keys are at the top level here, not nested under `errors`) |
| `404` | `{"detail": "Not found."}` | no such user in this org |

---

#### `PATCH /api/user/<str:pk>/`

| | |
|---|---|
| **View** | `UserDetailView` — `backend/common/views/user_views.py:212` |
| **URL name** | *(unnamed)* |
| **Auth** | same as `PUT` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update. Unlike `PUT`, this handler **does not touch the address** — only `CreateUserSerializer` and `CreateProfileSerializer` run, both with `partial=True`.

**Request body**

```json
{
  "role": "ADMIN",
  "has_sales_access": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `email`, `profile_pic` | string | no | `User` fields |
| `role`, `phone`, `alternate_phone`, `has_sales_access`, `has_marketing_access`, `is_organization_admin` | mixed | no | `Profile` fields |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "User Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Permission Denied"}` | non-admin editing someone else |
| `403` | `{"error": true, "errors": "User company does not match with header...."}` | target profile is in another org |
| `400` | `{"error": true, "contact_errors": {...}, "profile_errors": {...}}` | validation failed |
| `404` | `{"detail": "Not found."}` | no such user in this org |

---

#### `DELETE /api/user/<str:pk>/`

| | |
|---|---|
| **View** | `UserDetailView` — `backend/common/views/user_views.py:212` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard-deletes the `Profile` (the org membership) and queues `send_email_user_delete` to notify the removed user. Self-deletion is blocked.

**Response `200 OK`**

```json
{
  "status": "success"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Permission Denied"}` | non-admin caller, **or** the caller targeting their own profile |
| `404` | `{"detail": "Not found."}` | no such user in this org |

---

#### `POST /api/user/<str:pk>/status/`

| | |
|---|---|
| **View** | `UserStatusView` — `backend/common/views/user_views.py:435` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Activates/deactivates a membership. `pk` is the **`User` id** (`profiles.get(user__id=pk)`).

**Request body** — `UserUpdateStatusSwaggerSerializer` (`backend/common/serializer.py:711`)

```json
{
  "status": "Inactive"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `status` | string | no | `"Active"` or `"Inactive"`. If omitted/falsy the view skips the update and just returns the current lists |

**Response `200 OK`**

```json
{
  "active_profiles": [
    { "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001", "role": "ADMIN", "is_active": true }
  ],
  "inactive_profiles": [
    { "id": "cc3d1f77-2222-4a5b-9e10-770099aabbcc", "role": "USER", "is_active": false }
  ]
}
```

Both lists are full `ProfileSerializer` objects for the whole org.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You do not have permission to perform this action"}` | non-admin caller |
| `400` | `{"error": true, "errors": "Please enter Valid Status for user"}` | `status` present but not `Active`/`Inactive` |

---

### Dashboard & activities

#### `GET /api/dashboard/`

| | |
|---|---|
| **View** | `ApiHomeView` — `backend/common/views/dashboard_views.py:28` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

One aggregate call that backs the whole home screen. Non-admins see only records assigned to or created by them; admins (`role == "ADMIN"` or `is_superuser`) see the whole org. Monetary aggregates count only opportunities whose `currency` matches the org default (or is blank/null).

**Response `200 OK`**

```json
{
  "accounts_count": 42,
  "contacts_count": 310,
  "leads_count": 87,
  "opportunities_count": 23,
  "accounts": [],
  "contacts": [],
  "leads": [],
  "opportunities": [],
  "urgent_counts": {
    "overdue_tasks": 4,
    "tasks_due_today": 2,
    "followups_today": 5,
    "hot_leads": 9
  },
  "pipeline_by_stage": {
    "PROSPECTING": { "count": 8, "value": 120000.0, "label": "Prospecting" },
    "QUALIFICATION": { "count": 5, "value": 90000.0, "label": "Qualification" },
    "PROPOSAL": { "count": 4, "value": 75000.0, "label": "Proposal" },
    "NEGOTIATION": { "count": 3, "value": 60000.0, "label": "Negotiation" },
    "CLOSED_WON": { "count": 2, "value": 40000.0, "label": "Closed Won" },
    "CLOSED_LOST": { "count": 1, "value": 15000.0, "label": "Closed Lost" }
  },
  "revenue_metrics": {
    "pipeline_value": 345000.0,
    "weighted_pipeline": 138500.0,
    "won_this_month": 40000.0,
    "conversion_rate": 12.4,
    "currency": "USD",
    "other_currency_count": 2
  },
  "hot_leads": [
    {
      "id": "7b1e0f55-3333-4c4d-9a2b-ff1122334455",
      "first_name": "Sam",
      "last_name": "Rivera",
      "company": "Globex",
      "rating": "HOT",
      "next_follow_up": "2026-07-25",
      "last_contacted": "2026-07-20T14:03:00+00:00"
    }
  ],
  "tasks": [],
  "goal_summary": [
    {
      "id": "51c4a0e9-4444-4b1a-8c3d-aabbccdd1122",
      "name": "Q3 New Business",
      "goal_type": "REVENUE",
      "target_value": 500000.0,
      "progress_value": 187500.0,
      "progress_percent": 37.5,
      "status": "ON_TRACK"
    }
  ],
  "activities": []
}
```

- `accounts` / `contacts` / `leads` / `opportunities` are the **full** filtered querysets (`AccountSerializer`, `ContactSerializer`, `LeadSerializer`, `OpportunitySerializer`) — not paginated.
- `leads` excludes `converted` and `closed`.
- `tasks` is the next 10 `New`/`In Progress` tasks with a due date, ordered by `due_date` (`TaskSerializer`).
- `hot_leads` (list) is capped at 10; `activities` at 10 (`ActivitySerializer`); `goal_summary` at 3.
- `conversion_rate` is computed over **all** org leads, ignoring the per-user filter.

---

#### `GET /api/activities/`

| | |
|---|---|
| **View** | `ActivityListView` — `backend/common/views/dashboard_views.py:265` |
| **URL name** | `activities` |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Org-wide activity feed (not filtered per user), newest first via the model's `ordering = ("-created_at",)`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | Number of rows, default `10`, hard-capped at `50` |
| `entity_type` | string | no | Exact match on `Activity.entity_type`: `Account`, `Lead`, `Contact`, `Opportunity`, `Case`, `Task`, `Invoice`, `Event`, `Document`, `Team` |

**Response `200 OK`** — `ActivitySerializer` (`backend/common/serializer.py:812`)

```json
{
  "error": false,
  "count": 2,
  "activities": [
    {
      "id": "d41d8cd9-5555-4f00-9b20-112233445566",
      "user": {
        "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
        "email": "jane@acme.com",
        "name": "jane",
        "profile_pic": null
      },
      "action": "STATUS_CHANGED",
      "action_display": "Status Changed",
      "entity_type": "Case",
      "entity_id": "aa11bb22-6666-4c7d-8e9f-001122334455",
      "entity_name": "Printer offline in HQ",
      "description": "Status changed from New to In Progress",
      "timestamp": "2026-07-24T09:41:12Z",
      "humanized_time": "18 minutes ago"
    }
  ]
}
```

`count` is the length of the returned page, not the total row count. `user.name` is derived from the email local-part.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "Organization context required"}` | `request.profile` unset |

---

### Documents

#### `GET /api/documents/`

| | |
|---|---|
| **View** | `DocumentListView` — `backend/common/views/document_views.py:24` (`APIView` + `LimitOffsetPagination`) |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` + `HasOrgContext` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-admins see only documents they created plus active documents shared with them; admins/superusers see everything in the org. Active and inactive documents are paginated into two separate blocks by the same `limit`/`offset`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `title` | string | no | Case-insensitive substring match |
| `status` | string | no | `active` or `inactive` |
| `shared_to` | string | no | **JSON-encoded list** of profile ids, e.g. `["b2b6a2e1-…","cc3d1f77-…"]` |
| `document_file` | string | no | Only used to flip the returned `search` flag — it does not filter |
| `limit` / `offset` | int | no | `LimitOffsetPagination` |

**Response `200 OK`**

```json
{
  "search": true,
  "documents_active": {
    "documents_active_count": 7,
    "documents_active": [
      {
        "id": "1122aabb-7777-4d8e-9f01-223344556677",
        "title": "MSA template",
        "document_file": "/media/documents/acme/msa.pdf",
        "status": "active",
        "shared_to": [],
        "teams": [],
        "created_at": "2026-05-04T11:20:00Z",
        "created_by": {
          "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
          "email": "jane@acme.com",
          "name": "Jane Doe",
          "profile_pic": null
        },
        "org": {
          "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
          "name": "Acme Inc",
          "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
        }
      }
    ],
    "offset": 10
  },
  "documents_inactive": {
    "documents_inactive_count": 1,
    "documents_inactive": [],
    "offset": 0
  },
  "users": [],
  "status_choices": [["active", "active"], ["inactive", "inactive"]]
}
```

`users` is the assignee picker: all active profiles for admins, ADMIN-role profiles only for regular users. `search` is `true` when any of `document_file`, `status` or `shared_to` was supplied.

---

#### `POST /api/documents/`

| | |
|---|---|
| **View** | `DocumentListView` — `backend/common/views/document_views.py:24` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` + `HasOrgContext` (no admin check — any org member can upload) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Send as `multipart/form-data` — the file is read from `request.FILES["document_file"]`.

**Request body**

```
title: MSA template
document_file: <binary>
status: active
shared_to: ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"]
teams: ["9a7c1e22-1111-4b3c-8d44-aa11bb22cc33"]
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | Must be unique (case-insensitive) within the org |
| `document_file` | file | yes | Read from `request.FILES`, not the serializer |
| `status` | string | no | `active` (default) or `inactive` |
| `shared_to` | list or JSON string | no | Profile ids, or objects with an `id` key; silently filtered to active profiles in this org |
| `teams` | list or JSON string | no | Team ids, or objects with an `id` key; filtered to this org |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Document Created Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"title": ["Document with this Title already exists"]}}` | validation failed |

---

#### `GET /api/documents/<str:pk>/`

| | |
|---|---|
| **View** | `DocumentDetailView` — `backend/common/views/document_views.py:200` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` + `HasOrgContext`; non-admins must be the creator or in `shared_to` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "doc_obj": {
    "id": "1122aabb-7777-4d8e-9f01-223344556677",
    "title": "MSA template",
    "document_file": "/media/documents/acme/msa.pdf",
    "status": "active",
    "shared_to": [],
    "teams": [],
    "created_at": "2026-05-04T11:20:00Z",
    "created_by": {
      "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
      "email": "jane@acme.com",
      "name": "Jane Doe",
      "profile_pic": null
    },
    "org": {
      "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
      "name": "Acme Inc",
      "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
    }
  },
  "file_type_code": "fa fa-file-pdf",
  "users": []
}
```

`file_type_code` is the Font Awesome class derived from the file extension (`Document.file_type()[1]`).

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin who neither created nor was shared the doc |
| `404` | `{"detail": "Not found."}` | unknown id, or a document in another org |

---

#### `PUT /api/documents/<str:pk>/`

| | |
|---|---|
| **View** | `DocumentDetailView` — `backend/common/views/document_views.py:200` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` + `HasOrgContext`; non-admins must be the creator or in `shared_to` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Replaces the `shared_to` and `teams` M2M sets wholesale (both are cleared first, then re-added from the body). A new file is applied only if `request.FILES["document_file"]` is present.

**Request body** (multipart)

```
title: MSA template v2
document_file: <binary>
status: inactive
shared_to: ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"]
teams: ["9a7c1e22-1111-4b3c-8d44-aa11bb22cc33"]
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | no | Serializer runs with `partial=True`; uniqueness excludes the current row |
| `document_file` | file | no | Only replaced when a new file is uploaded |
| `status` | string | no | `active` / `inactive` |
| `shared_to` | list or JSON string | no | **Omitting this clears all shares** |
| `teams` | list or JSON string | no | **Omitting this clears all teams** |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Document Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "User company doesnot match with header...."}` | document belongs to a different org |
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin, not creator, not shared with |
| `400` | `{"error": true, "errors": {"title": ["Document with this Title already exists"]}}` | validation failed |
| `404` | `{"detail": "Not found."}` | unknown id |

---

#### `PATCH /api/documents/<str:pk>/`

| | |
|---|---|
| **View** | `DocumentDetailView` — `backend/common/views/document_views.py:200` |
| **URL name** | *(unnamed)* |
| **Auth** | same as `PUT` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Metadata-only partial update: it saves the serializer with `partial=True` and **does not touch `shared_to`, `teams`, or the uploaded file** — use `PUT` for those.

**Request body**

```json
{
  "title": "MSA template v2",
  "status": "inactive"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | no | Uniqueness excludes the current row |
| `status` | string | no | `active` / `inactive` |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Document Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "User company does not match with header...."}` | document belongs to a different org |
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin, not creator, not shared with |
| `400` | `{"error": true, "errors": {...}}` | validation failed |
| `404` | `{"detail": "Not found."}` | unknown id |

---

#### `DELETE /api/documents/<str:pk>/`

| | |
|---|---|
| **View** | `DocumentDetailView` — `backend/common/views/document_views.py:200` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` + `HasOrgContext`; non-admins must be the **creator** (being shared with is not enough) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Document deleted Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "User company doesnot match with header...."}` | document belongs to a different org |
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin who is not the creator |
| `404` | `{"detail": "Not found."}` | unknown id |

---

### API settings (lead-capture keys)

#### `GET /api/api-settings/`

| | |
|---|---|
| **View** | `DomainList` — `backend/common/views/settings_views.py:19` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` (no admin check) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Lists the org's inbound lead-capture API keys and the active profiles available for round-robin assignment.

**Response `200 OK`** — `APISettingsListSerializer` (`backend/common/serializer.py:634`)

```json
{
  "error": false,
  "api_settings": [
    {
      "title": "Marketing site form",
      "apikey": "9f8e7d6c5b4a39281706",
      "website": "https://acme.com",
      "created_at": "2026-02-11T09:00:00Z",
      "created_by": {
        "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
        "email": "jane@acme.com",
        "name": "Jane Doe",
        "profile_pic": null
      },
      "lead_assigned_to": [],
      "tags": [],
      "org": {
        "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
        "name": "Acme Inc",
        "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
      }
    }
  ],
  "users": []
}
```

Note there is no `id` field on `APISettingsListSerializer`, even though the detail/update/delete endpoints are keyed by pk.

---

#### `POST /api/api-settings/`

| | |
|---|---|
| **View** | `DomainList` — `backend/common/views/settings_views.py:19` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` (no admin check) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "title": "Marketing site form",
  "website": "https://acme.com",
  "lead_assigned_to": ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"],
  "tags": ["inbound", "web"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | `APISettingsSerializer` field |
| `website` | string | yes | Must start with `http://`/`https://` and match `^https?://host.tld$` (optionally `:port`) — **no trailing slash and no path** |
| `lead_assigned_to` | uuid[] | no | Profile ids added to the M2M after save; not validated against the org |
| `tags` | string[] | no | Tag **names**; existing tags are reused, otherwise a `Tags` row is created (note: created without an `org`) |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "API key added sucessfully"
}
```

(The typo `sucessfully` is literal in the code.)

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"website": ["Please provide valid schema"]}}` | validation failed |

---

#### `GET /api/api-settings/<str:pk>/`

| | |
|---|---|
| **View** | `DomainDetailView` — `backend/common/views/settings_views.py:96` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated`; lookup is `get_object_or_404(APISettings, pk=pk, org=request.profile.org)` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "error": false,
  "domain": {
    "title": "Marketing site form",
    "apikey": "9f8e7d6c5b4a39281706",
    "website": "https://acme.com",
    "created_at": "2026-02-11T09:00:00Z",
    "created_by": {
      "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
      "email": "jane@acme.com",
      "name": "Jane Doe",
      "profile_pic": null
    },
    "lead_assigned_to": [],
    "tags": [],
    "org": {
      "id": "0d9c0b1a-3e77-4a2b-bd0c-9a2c6f6a1122",
      "name": "Acme Inc",
      "api_key": "3f2b0c8e9a1d4f5b6c7d8e9f0a1b2c3d"
    }
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "Not found."}` | unknown id, or a record in another org |

---

#### `PUT /api/api-settings/<str:pk>/`

| | |
|---|---|
| **View** | `DomainDetailView` — `backend/common/views/settings_views.py:96` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full update. Both `tags` and `lead_assigned_to` are **cleared and rebuilt** from the body, so omitting them removes all existing links.

**Request body**

```json
{
  "title": "Marketing site form",
  "website": "https://acme.com",
  "lead_assigned_to": ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"],
  "tags": ["inbound"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | |
| `website` | string | yes | Same URL validation as create |
| `lead_assigned_to` | uuid[] | no | Omitting clears the set |
| `tags` | string[] | no | Omitting clears the set |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "API setting Updated sucessfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"website": ["Please provide valid schema"]}}` | validation failed |
| `404` | `{"detail": "Not found."}` | unknown id |

---

#### `PATCH /api/api-settings/<str:pk>/`

| | |
|---|---|
| **View** | `DomainDetailView` — `backend/common/views/settings_views.py:96` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update of `title` / `website` only — this handler never touches `tags` or `lead_assigned_to`.

**Request body**

```json
{
  "website": "https://www.acme.com"
}
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "API setting Updated successfully"
}
```

(Spelled correctly here, unlike the `PUT` message.)

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {...}}` | validation failed |
| `404` | `{"detail": "Not found."}` | unknown id |

---

#### `DELETE /api/api-settings/<str:pk>/`

| | |
|---|---|
| **View** | `DomainDetailView` — `backend/common/views/settings_views.py:96` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "API setting deleted sucessfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "Not found."}` | unknown id, or a record in another org |

---

### Teams

#### `GET /api/teams/`

| | |
|---|---|
| **View** | `TeamsListView` — `backend/common/views/team_views.py:19` (`APIView` + `LimitOffsetPagination`) |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `team_name` | string | no | Case-insensitive substring match on `name` |
| `created_by` | uuid | no | Exact match on the `created_by` FK |
| `assigned_users` | string | no | Passed to `users__id__in=` — supply repeated values or a sequence of ids |
| `limit` / `offset` | int | no | `LimitOffsetPagination` |

**Response `200 OK`**

```json
{
  "per_page": 10,
  "page_number": [1],
  "teams_count": 3,
  "offset": null,
  "teams": [
    {
      "id": "9a7c1e22-1111-4b3c-8d44-aa11bb22cc33",
      "name": "Support EMEA",
      "description": "Tier 1 support",
      "users": [],
      "created_at": "2025-05-02T08:00:00Z",
      "created_by": {
        "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
        "email": "jane@acme.com",
        "name": "Jane Doe",
        "profile_pic": null
      }
    }
  ]
}
```

`page_number` is built from a stray tuple literal in the view, so it serializes as a one-element array. `offset` is `null` on the last page.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |

---

#### `POST /api/teams/`

| | |
|---|---|
| **View** | `TeamsListView` — `backend/common/views/team_views.py:19` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body** — `TeamCreateSerializer` (`backend/common/serializer.py:852`)

```json
{
  "name": "Support EMEA",
  "description": "Tier 1 support",
  "assign_users": true,
  "users": ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤100) | yes | Must be unique (case-insensitive) within the org |
| `description` | string | no | |
| `assign_users` | any truthy | no | **Gate only** — members are only attached when this key is truthy |
| `users` | uuid[] | no | Profile ids; on **create** the view reads `users` while gating on `assign_users` (the update handler reads `assign_users` for the ids instead — the two handlers disagree) |

**Response `200 OK`** *(not 201)*

```json
{
  "error": false,
  "message": "Team Created Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |
| `400` | `{"error": true, "errors": {"name": ["Team already exists with this name"]}}` | validation failed |

---

#### `GET /api/teams/<str:pk>/`

| | |
|---|---|
| **View** | `TeamsDetailView` — `backend/common/views/team_views.py:129` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "team": {
    "id": "9a7c1e22-1111-4b3c-8d44-aa11bb22cc33",
    "name": "Support EMEA",
    "description": "Tier 1 support",
    "users": [
      {
        "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
        "user_details": {
          "email": "jane@acme.com",
          "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
          "name": "Jane Doe",
          "is_active": true,
          "profile_pic": null,
          "last_login": "2026-07-24T09:12:44.512Z"
        },
        "role": "ADMIN",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": false,
        "phone": "+15551234567",
        "date_of_joining": "2025-03-01",
        "is_active": true,
        "created_at": "2025-03-01T10:00:00Z"
      }
    ],
    "created_at": "2025-05-02T08:00:00Z",
    "created_by": {
      "id": "6f1c2a9e-4c53-4a2f-9f0b-2a2f7f7f9b31",
      "email": "jane@acme.com",
      "name": "Jane Doe",
      "profile_pic": null
    }
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |
| `500` | — | `get_object` uses a bare `.get()`, so an unknown pk raises `Teams.DoesNotExist` rather than returning `404` |

---

#### `PUT /api/teams/<str:pk>/`

| | |
|---|---|
| **View** | `TeamsDetailView` — `backend/common/views/team_views.py:129` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Clears the member set and rebuilds it from `assign_users`, then queues `update_team_users` and `remove_users` Celery tasks so downstream record access is re-synced.

**Request body**

```json
{
  "name": "Support EMEA",
  "description": "Tier 1 and 2 support",
  "assign_users": ["b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Uniqueness excludes the current team |
| `description` | string | no | |
| `assign_users` | uuid[] | no | Profile ids. **Here it carries the ids** (unlike create, where it is only a flag). Omitting it removes every member |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Team Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |
| `400` | `{"error": true, "errors": {"name": ["Team already exists with this name"]}}` | validation failed |

---

#### `PATCH /api/teams/<str:pk>/`

| | |
|---|---|
| **View** | `TeamsDetailView` — `backend/common/views/team_views.py:129` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update of `name` / `description` only — membership is untouched and no Celery re-sync is queued.

**Request body**

```json
{
  "description": "Tier 1 and 2 support"
}
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Team Updated Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |
| `400` | `{"error": true, "errors": {...}}` | validation failed |

---

#### `DELETE /api/teams/<str:pk>/`

| | |
|---|---|
| **View** | `TeamsDetailView` — `backend/common/views/team_views.py:129` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Team Deleted Successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action."}` | non-admin caller |

---

### Tags

#### `GET /api/tags/`

| | |
|---|---|
| **View** | `TagsListView` — `backend/common/views/tags_views.py:15` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` (read is open to all org members) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns every matching tag, ordered by name. Despite inheriting `LimitOffsetPagination`, this handler does **not** paginate.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `include_archived` | string | no | `"true"` also returns `is_active=false` tags; anything else returns active only |
| `name` | string | no | Case-insensitive substring match |

**Response `200 OK`** — `TagsSerializer` (`backend/common/serializer.py:144`)

```json
{
  "tags_count": 2,
  "tags": [
    {
      "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
      "name": "Enterprise",
      "slug": "enterprise",
      "color": "blue",
      "description": "Accounts over 500 seats",
      "is_active": true,
      "created_at": "2026-01-15T10:00:00Z"
    }
  ]
}
```

---

#### `POST /api/tags/`

| | |
|---|---|
| **View** | `TagsListView` — `backend/common/views/tags_views.py:15` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

The `slug` is derived from `name` via `slugify` and is unique per org. If an **archived** tag with the same slug exists it is reactivated instead of a new row being created.

**Request body**

```json
{
  "name": "Enterprise",
  "color": "blue",
  "description": "Accounts over 500 seats"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤50) | yes | Trimmed; slugified for the uniqueness check |
| `color` | string | no | One of `gray, red, orange, amber, yellow, lime, green, emerald, teal, cyan, sky, blue, indigo, violet, purple, fuchsia, pink, rose`; any other value silently falls back to `blue` |
| `description` | string | no | Defaults to `""` |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Tag Created Successfully",
  "tag": {
    "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
    "name": "Enterprise",
    "slug": "enterprise",
    "color": "blue",
    "description": "Accounts over 500 seats",
    "is_active": true,
    "created_at": "2026-01-15T10:00:00Z"
  }
}
```

**Response `200 OK`** (reactivation of an archived tag with the same slug)

```json
{
  "error": false,
  "message": "Tag reactivated successfully",
  "tag": {
    "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
    "name": "Enterprise",
    "slug": "enterprise",
    "color": "blue",
    "description": "Accounts over 500 seats",
    "is_active": true,
    "created_at": "2026-01-15T10:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Only admins can create tags"}` | non-admin caller |
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | `name` missing or blank |
| `400` | `{"error": true, "errors": {"name": ["A tag with this name already exists."]}}` | an **active** tag already has that slug |

---

#### `GET /api/tags/<str:pk>/`

| | |
|---|---|
| **View** | `TagsDetailView` — `backend/common/views/tags_views.py:146` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "tag": {
    "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
    "name": "Enterprise",
    "slug": "enterprise",
    "color": "blue",
    "description": "Accounts over 500 seats",
    "is_active": true,
    "created_at": "2026-01-15T10:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "errors": "Tag not found."}` | unknown id, or a tag in another org |

---

#### `PUT /api/tags/<str:pk>/`

| | |
|---|---|
| **View** | `TagsDetailView` — `backend/common/views/tags_views.py:146` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "name": "Enterprise Accounts",
  "color": "indigo",
  "description": "Accounts over 500 seats"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Re-slugified; must not collide with another tag in the org |
| `color` | string | no | Only applied if present **and** a valid choice |
| `description` | string | no | Only applied if the key is present |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Tag Updated Successfully",
  "tag": {
    "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
    "name": "Enterprise Accounts",
    "slug": "enterprise-accounts",
    "color": "indigo",
    "description": "Accounts over 500 seats",
    "is_active": true,
    "created_at": "2026-01-15T10:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Only admins can update tags"}` | non-admin caller |
| `404` | `{"error": true, "errors": "Tag not found."}` | unknown id |
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | `name` missing or blank |
| `400` | `{"error": true, "errors": {"name": ["A tag with this name already exists."]}}` | slug collision with another tag |

---

#### `DELETE /api/tags/<str:pk>/`

| | |
|---|---|
| **View** | `TagsDetailView` — `backend/common/views/tags_views.py:146` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Soft delete** — sets `is_active = False`. The row survives, and re-creating a tag with the same name reactivates it.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Tag archived successfully"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Only admins can archive tags"}` | non-admin caller |
| `404` | `{"error": true, "errors": "Tag not found."}` | unknown id |

---

#### `POST /api/tags/<str:pk>/restore/`

| | |
|---|---|
| **View** | `TagsRestoreView` — `backend/common/views/tags_views.py:300` |
| **URL name** | *(unnamed)* |
| **Auth** | `IsAuthenticated` **and** `role == "ADMIN"` or `is_superuser` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Un-archives a tag (`is_active = True`). No request body.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Tag restored successfully",
  "tag": {
    "id": "44556677-8888-4a9b-8c0d-e1f2a3b4c5d6",
    "name": "Enterprise",
    "slug": "enterprise",
    "color": "blue",
    "description": "Accounts over 500 seats",
    "is_active": true,
    "created_at": "2026-01-15T10:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Only admins can restore tags"}` | non-admin caller |
| `404` | `{"error": true, "errors": "Tag not found."}` | unknown id, or a tag in another org |

---

### Custom fields

#### `GET /api/custom-fields/`

| | |
|---|---|
| **View** | `CustomFieldDefinitionListCreateView` — `backend/common/views/custom_field_views.py:31` |
| **URL name** | `custom_fields_list_create` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` (read is open to all org members) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Per-org schema extensions for CRM entities. Default ordering is `(target_model, display_order, label)`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `target_model` | string | no | Exact match: `Account`, `Case`, `Contact`, `Estimate`, `Invoice`, `Lead`, `Opportunity`, `RecurringInvoice`, `Task` |
| `active_only` | string | no | Exactly `"true"` restricts to `is_active=true`; any other value is ignored |

**Response `200 OK`** — `CustomFieldDefinitionSerializer` (`backend/common/serializer.py:264`)

```json
{
  "definitions": [
    {
      "id": "7788aa99-9999-4b0c-8d1e-2f3a4b5c6d7e",
      "target_model": "Case",
      "key": "severity_tier",
      "label": "Severity tier",
      "field_type": "dropdown",
      "options": [
        { "value": "s1", "label": "S1 - Critical" },
        { "value": "s2", "label": "S2 - Major" }
      ],
      "is_required": false,
      "is_filterable": true,
      "display_order": 10,
      "is_active": true,
      "created_at": "2026-04-02T13:00:00Z",
      "updated_at": "2026-04-02T13:00:00Z"
    }
  ]
}
```

---

#### `POST /api/custom-fields/`

| | |
|---|---|
| **View** | `CustomFieldDefinitionListCreateView` — `backend/common/views/custom_field_views.py:31` |
| **URL name** | `custom_fields_list_create` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "target_model": "Case",
  "key": "severity_tier",
  "label": "Severity tier",
  "field_type": "dropdown",
  "options": [
    { "value": "s1", "label": "S1 - Critical" },
    { "value": "s2", "label": "S2 - Major" }
  ],
  "is_required": false,
  "is_filterable": true,
  "display_order": 10
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `target_model` | string | yes | Must be in `SUPPORTED_TARGETS` (`backend/common/custom_fields.py:22`) |
| `key` | string (≤64) | yes | Must match `^[a-z][a-z0-9_]*$` and be unique per `(org, target_model)`. Immutable after creation |
| `label` | string (≤128) | yes | |
| `field_type` | string | yes | `text`, `textarea`, `number`, `dropdown`, `date`, `checkbox`. Immutable after creation |
| `options` | object[] | conditional | Required and non-empty for `dropdown` — a list of `{value, label}` with unique, non-empty string values. Must be absent/empty/null for all other types |
| `is_required` | bool | no | Default `false` |
| `is_filterable` | bool | no | Default `false` |
| `display_order` | int | no | Default `0` |
| `is_active` | bool | no | Default `true` |

**Response `201 Created`**

```json
{
  "id": "7788aa99-9999-4b0c-8d1e-2f3a4b5c6d7e",
  "target_model": "Case",
  "key": "severity_tier",
  "label": "Severity tier",
  "field_type": "dropdown",
  "options": [
    { "value": "s1", "label": "S1 - Critical" },
    { "value": "s2", "label": "S2 - Major" }
  ],
  "is_required": false,
  "is_filterable": true,
  "display_order": 10,
  "is_active": true,
  "created_at": "2026-04-02T13:00:00Z",
  "updated_at": "2026-04-02T13:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | non-admin caller |
| `400` | `{"error": true, "errors": {"key": ["a Case field with key 'severity_tier' already exists"]}}` | validation failed (duplicate key, bad slug, unsupported target, malformed `options`) |

---

#### `GET /api/custom-fields/<str:pk>/`

| | |
|---|---|
| **View** | `CustomFieldDefinitionDetailView` — `backend/common/views/custom_field_views.py:70` |
| **URL name** | `custom_field_detail` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

The bare `CustomFieldDefinitionSerializer` object (same shape as the `POST` response), unwrapped.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "errors": "Custom field not found"}` | unknown id, or a definition in another org |

---

#### `PUT /api/custom-fields/<str:pk>/`

| | |
|---|---|
| **View** | `CustomFieldDefinitionDetailView` — `backend/common/views/custom_field_views.py:70` |
| **URL name** | `custom_field_detail` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Despite the `PUT` verb the serializer runs with `partial=True`, so this behaves like a PATCH.

**Request body**

```json
{
  "label": "Severity",
  "display_order": 5,
  "is_required": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `label`, `is_required`, `is_filterable`, `display_order`, `is_active` | mixed | no | Freely updatable |
| `options` | object[] | no | Re-validated against the (unchangeable) `field_type` |
| `key`, `target_model`, `field_type` | string | no | Accepted only if unchanged — sending a different value is a validation error |

**Response `200 OK`**

The updated `CustomFieldDefinitionSerializer` object, unwrapped.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | non-admin caller |
| `404` | `{"error": true, "errors": "Custom field not found"}` | unknown id |
| `400` | `{"error": true, "errors": {"key": "key cannot be changed after creation"}}` | attempt to change a frozen field, or bad `options` |

---

#### `DELETE /api/custom-fields/<str:pk>/`

| | |
|---|---|
| **View** | `CustomFieldDefinitionDetailView` — `backend/common/views/custom_field_views.py:70` |
| **URL name** | `custom_field_detail` |
| **Auth** | `IsAuthenticated` + `HasOrgContext` **and** `role == "ADMIN"` or `profile.is_admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Soft delete** — sets `is_active = False`. Values already stored on entities stay readable, but new writes against the key are rejected as unknown.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Custom field deactivated"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | non-admin caller |
| `404` | `{"error": true, "errors": "Custom field not found"}` | unknown id |

---

### Notifications

#### `GET /api/notifications/`

| | |
|---|---|
| **View** | `NotificationListView` — `backend/common/views/notification_views.py:67` |
| **URL name** | `notifications_list` |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Always scoped to the caller's own feed, newest first.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `unread` | string | no | Exactly `"true"` (case-insensitive) restricts to `read_at IS NULL` |
| `since` | ISO datetime | no | Only rows with `created_at > since`; unparseable values are ignored |
| `limit` | int | no | Default `20`, clamped to `1..100`; non-numeric values fall back to `20` |

**Response `200 OK`** — `NotificationSerializer` (`backend/common/serializer.py:227`)

```json
{
  "count": 34,
  "unread_count": 3,
  "results": [
    {
      "id": "abcd1234-aaaa-4b5c-9d6e-7f8091a2b3c4",
      "verb": "case.assigned",
      "actor": {
        "id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001",
        "user_details": {
          "email": "jane@acme.com",
          "profile_pic": null
        }
      },
      "entity_type": "Case",
      "entity_id": "aa11bb22-6666-4c7d-8e9f-001122334455",
      "entity_name": "Printer offline in HQ",
      "data": {},
      "link": "/cases/aa11bb22-6666-4c7d-8e9f-001122334455",
      "read_at": null,
      "created_at": "2026-07-24T09:41:12Z"
    }
  ]
}
```

`count` is the total matching the filters (before `limit`); `unread_count` always counts the caller's full unread set, ignoring the filters.

---

#### `GET /api/notifications/stream/`

| | |
|---|---|
| **View** | `NotificationStreamView` — `backend/common/views/notification_views.py:309` |
| **URL name** | `notifications_stream` |
| **Auth** | `IsAuthenticated`; `renderer_classes = (_EventStreamRenderer,)` so an `Accept: text/event-stream` request is not rejected with `406` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Long-lived **Server-Sent Events** stream backed by a Redis pub/sub channel. Requires an ASGI server in production. A single connection is capped at `MAX_STREAM_SECONDS = 300`; the browser's `EventSource` reconnects transparently. If Redis is unreachable the stream degrades to keepalive-only (`KEEPALIVE_SECONDS = 15`) and clients backfill via `?since=` on the list endpoint.

**Response `200 OK`** — `Content-Type: text/event-stream`, `Cache-Control: no-cache, no-transform`, `X-Accel-Buffering: no`

```
: keepalive

event: notification
data: {"id": "abcd1234-aaaa-4b5c-9d6e-7f8091a2b3c4", "verb": "case.assigned", "actor": {"id": "b2b6a2e1-9c1a-4e6c-9a11-88f0c3a5d001", "user_details": {"email": "jane@acme.com", "profile_pic": null}}, "entity_type": "Case", "entity_id": "aa11bb22-6666-4c7d-8e9f-001122334455", "entity_name": "Printer offline in HQ", "data": {}, "link": "/cases/aa11bb22-...", "read_at": null, "created_at": "2026-07-24T09:41:12Z"}

```

Each `notification` event's `data` is one serialized `NotificationSerializer` object. Lines beginning with `:` are keepalive comments.

---

#### `POST /api/notifications/read-all/`

| | |
|---|---|
| **View** | `NotificationReadAllView` — `backend/common/views/notification_views.py:111` |
| **URL name** | `notifications_read_all` |
| **Auth** | `IsAuthenticated` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Bulk-marks the caller's unread notifications read.

**Request body** (optional)

```json
{
  "before": "2026-07-24T09:00:00Z"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `before` | ISO datetime | no | Only marks rows with `created_at <= before`. Omitted, non-dict body, or unparseable value ⇒ cutoff is `now()`, i.e. mark everything read |

**Response `204 No Content`**

Empty body.

---

#### `POST /api/notifications/<str:pk>/read/`

| | |
|---|---|
| **View** | `NotificationReadView` — `backend/common/views/notification_views.py:98` |
| **URL name** | `notifications_read` |
| **Auth** | `IsAuthenticated`; lookup is scoped to `recipient=request.profile` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Idempotent — `read_at` is only set if it was `null`, so re-marking never moves the timestamp backwards. No request body.

**Response `204 No Content`**

Empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "Not found."}` | unknown id, or a notification addressed to someone else |

---

#### `DELETE /api/notifications/<str:pk>/`

| | |
|---|---|
| **View** | `NotificationDetailView` — `backend/common/views/notification_views.py:127` |
| **URL name** | `notifications_detail` |
| **Auth** | `IsAuthenticated`; lookup is scoped to `recipient=request.profile` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard-deletes one of the caller's notifications. This pattern is registered **after** `notifications/stream/`, `notifications/read-all/` and `notifications/<pk>/read/`, so those literal paths win.

**Response `204 No Content`**

Empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "Not found."}` | unknown id, or a notification addressed to someone else |


---

## Accounts (`/api/accounts/`)

**URLconf:** `backend/accounts/urls.py` · **Namespace:** `api_accounts`

The Accounts app manages company/organisation records (`Account`) — the top-level CRM entity that contacts, opportunities, cases, tasks and invoices hang off. It exposes 5 URL patterns: a list/create endpoint that also returns all the form-support choice lists (countries, industries, tags, users, teams, leads), a fat detail endpoint that returns the account plus every related collection, a per-account outbound-email endpoint, and two sub-resource endpoints for editing/deleting comments and deleting attachments. All views are plain `APIView` subclasses guarded by `IsAuthenticated + HasOrgContext`, and every queryset is filtered by `request.profile.org`, so the API is strictly multi-tenant. Note that none of the five `path()` entries declare a `name=`, so no reverse-able URL names exist inside the `api_accounts` namespace.

### Authentication & org context (applies to every endpoint below)

`REST_FRAMEWORK.DEFAULT_AUTHENTICATION_CLASSES` (`backend/crm/settings.py:248`) is, in order: `common.pat_auth.PATAuthentication` (personal access token, `Authorization: Bearer bcrm_pat_…`), `rest_framework_simplejwt.authentication.JWTAuthentication` (`Authorization: Bearer <access>`), `common.external_auth.APIKeyAuthentication` (`Token: <org api_key>` header).

Org context is **not** taken from the `org` header at runtime. `common.middleware.get_company.GetProfileAndOrg` (`backend/common/middleware/get_company.py:28`) resolves `request.profile` / `request.org` from the PAT, then from the signed `org_id` JWT claim, then from the `Token` API-key header. The `org` header parameter that appears in the OpenAPI schema comes from `backend/accounts/swagger_params.py:4` (`organization_params`) and is documentation-only — sending it does nothing. `HasOrgContext` (`backend/common/permissions.py:11`) then requires `request.profile`, `request.org` and `profile.is_active`.

Object-level rules used throughout: a caller is privileged when `request.profile.role == "ADMIN"` or `request.profile.is_admin` (i.e. `is_organization_admin`).

> **Bug worth knowing:** `Account.created_by` is a FK to `common.User` (`backend/common/mixins.py:21`), but `AccountDetailView.put/get/post` compare it against `request.profile` (a `Profile`) — e.g. `backend/accounts/views.py:299`. That comparison is always `False`, so a non-admin creator who is not also in `assigned_to` is denied. Only `AccountDetailView.delete` (`backend/accounts/views.py:435`) compares correctly (`request.profile.user != self.object.created_by`).

---

### Accounts collection

#### `GET /api/accounts/`

| | |
|---|---|
| **View** | `AccountsListView.get` — `backend/accounts/views.py:184` (class at `backend/accounts/views.py:57`) |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_list` |

Returns two paginated buckets (active + inactive accounts) plus the choice lists the account form needs. Non-privileged profiles only see accounts where `created_by == request.profile.user` **or** `assigned_to` contains their profile (`backend/accounts/views.py:67`).

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | `LimitOffsetPagination`; falls back to `PAGE_SIZE = 10` |
| `offset` | int | no | Row offset. Applied independently to both the active and inactive querysets |
| `name` | string | no | `name__icontains` |
| `city` | string | no | `city__icontains` |
| `industry` | string | no | `industry__icontains` |
| `tags` | UUID (repeatable) | no | `params.getlist("tags")` → `tags__id__in` |
| `assigned_to` | UUID (repeatable) | no | `params.getlist("assigned_to")` → `assigned_to__id__in` |
| `search` | string | no | Alias for `name__icontains` |
| `created_at__gte` | ISO datetime | no | Lower bound on `created_at` |
| `created_at__lte` | ISO datetime | no | Upper bound on `created_at` |
| `cf_<key>` | string | no | Custom-field filter — any param prefixed `cf_` becomes `custom_fields__contains={<key>: <value>}` (`backend/accounts/views.py:99`) |

**Response `200 OK`**

```json
{
  "per_page": 10,
  "page_number": [1],
  "active_accounts": {
    "offset": 10,
    "open_accounts": [
      {
        "id": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
        "name": "Acme Corporation",
        "email": "info@acme.com",
        "phone": "+442071234567",
        "website": "https://acme.com",
        "industry": "COMPUTER",
        "number_of_employees": 250,
        "annual_revenue": "1500000.00",
        "currency": "GBP",
        "address_line": "12 Bishopsgate",
        "city": "London",
        "state": "Greater London",
        "postcode": "EC2N 3AR",
        "country": "GB",
        "country_display": "United Kingdom",
        "assigned_to": [
          {
            "id": "6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44",
            "user_details": {
              "email": "sales@acme.com",
              "id": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
              "name": "Dana Sales",
              "is_active": true,
              "profile_pic": null,
              "last_login": "2026-07-20T08:31:02.104Z"
            },
            "role": "USER",
            "address": null,
            "has_marketing_access": false,
            "has_sales_access": true,
            "phone": "+442071234500",
            "date_of_joining": "2025-11-03",
            "is_active": true,
            "created_at": "2025-11-03T10:02:11.223Z"
          }
        ],
        "teams": [
          {
            "id": "d9a1b7f0-3c22-4f1e-9a55-8b7c6d5e4f31",
            "name": "EMEA Sales",
            "description": "Europe, Middle East and Africa",
            "users": [],
            "created_at": "2025-09-14T12:00:00Z",
            "created_by": {
              "id": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
              "email": "owner@acme.com",
              "name": "Owner",
              "profile_pic": null
            }
          }
        ],
        "contacts": [
          {
            "id": "3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c",
            "first_name": "Jane",
            "last_name": "Roe",
            "email": "jane.roe@acme.com",
            "phone": "+442071234599",
            "organization": "Acme Corporation",
            "title": "Head of IT",
            "department": "Technology",
            "do_not_call": false,
            "linkedin_url": "https://linkedin.com/in/janeroe",
            "address_line": "12 Bishopsgate",
            "city": "London",
            "state": "Greater London",
            "postcode": "EC2N 3AR",
            "country": "GB",
            "assigned_to": [],
            "teams": [],
            "tags": ["7d0e1f2a-3b4c-5d6e-7f80-91a2b3c4d5e6"],
            "description": "Primary technical contact",
            "created_by": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
            "created_at": "2026-01-08T14:22:41.910Z",
            "is_active": true,
            "org": { "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "name": "Acme Inc", "api_key": "9f8e7d6c5b4a" },
            "account": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
            "custom_fields": {}
          }
        ],
        "tags": [
          {
            "id": "7d0e1f2a-3b4c-5d6e-7f80-91a2b3c4d5e6",
            "name": "Enterprise",
            "slug": "enterprise",
            "color": "#2563eb",
            "description": null,
            "is_active": true,
            "created_at": "2025-12-01T09:00:00Z"
          }
        ],
        "description": "Key enterprise account",
        "cases": [{ "id": "5f4e3d2c-1b0a-4988-b776-6655443322aa", "name": "SSO login failure" }],
        "tasks": [{ "id": "1122aabb-ccdd-4eef-8899-001122334455", "title": "Send renewal proposal" }],
        "opportunities": [
          { "id": "aa11bb22-cc33-44dd-88ee-99ff00112233", "name": "Acme renewal FY27", "stage": "NEGOTIATION", "amount": "25000.00" }
        ],
        "created_by": {
          "id": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
          "email": "owner@acme.com",
          "name": "Owner",
          "profile_pic": null
        },
        "created_at": "2026-05-11T09:14:22.481Z",
        "is_active": true,
        "org": { "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "name": "Acme Inc", "api_key": "9f8e7d6c5b4a" },
        "custom_fields": { "account_tier": "gold" }
      }
    ],
    "open_accounts_count": 42
  },
  "contacts": [{ "id": "3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c", "first_name": "Jane" }],
  "closed_accounts": {
    "offset": 0,
    "close_accounts": [],
    "close_accounts_count": 3
  },
  "teams": [{ "id": "d9a1b7f0-3c22-4f1e-9a55-8b7c6d5e4f31", "name": "EMEA Sales", "description": "…", "users": [], "created_at": "2025-09-14T12:00:00Z", "created_by": { "id": "…", "email": "owner@acme.com", "name": "Owner", "profile_pic": null } }],
  "countries": [["GB", "United Kingdom"], ["AF", "Afghanistan"], ["AX", "Aland Islands"]],
  "industries": [["ADVERTISING", "ADVERTISING"], ["AGRICULTURE", "AGRICULTURE"], ["BANKING", "BANKING"]],
  "tags": [{ "id": "7d0e1f2a-3b4c-5d6e-7f80-91a2b3c4d5e6", "name": "Enterprise", "slug": "enterprise", "color": "#2563eb", "description": null, "is_active": true, "created_at": "2025-12-01T09:00:00Z" }],
  "users": [{ "id": "6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44", "user__email": "sales@acme.com" }],
  "leads": [],
  "status": ["active", "inactive"]
}
```

Notes on the response body:

| Key | Notes |
|---|---|
| `page_number` | Serialised as a **one-element list**, not an int — `page_number = (int(self.offset / 10) + 1,)` leaves a stray trailing comma (`backend/accounts/views.py:125`) |
| `active_accounts.offset` | Next offset, or `null` when the last page has been reached, or `0` when the page is empty |
| `contacts` | Flat `.values("id", "first_name")` list of every contact in the org — not the accounts' contacts |
| `users` | `.values("id", "user__email")` of active profiles in the org (assigned twice in the view, same value) |
| `leads` | Full `LeadSerializer` payload for org leads excluding `status in ("converted", "closed")` |
| `countries` / `industries` | Raw Django choice tuples from `common.utils.COUNTRIES` / `INDCHOICES` |
| `account_attachment` | Declared on `AccountSerializer` (`backend/accounts/serializer.py:30`) but `Account` has no such relation, so DRF raises `SkipField` and the key is **omitted** from every serialised account |

**Errors**

| Status | Body | When |
|---|---|---|
| `401` | `{"detail": "Authentication credentials were not provided."}` | missing/invalid bearer token |
| `403` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed (no org claim on the token, inactive profile) |

---

#### `POST /api/accounts/`

| | |
|---|---|
| **View** | `AccountsListView.post` — `backend/accounts/views.py:194` (class at `backend/accounts/views.py:57`) |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_create` |
| **Body type** | `application/json` or `multipart/form-data` (required for `account_attachment`) |

Validated by `AccountCreateSerializer` (`backend/accounts/serializer.py:172`); the M2M keys and `custom_fields` are read straight off `request.data` by the view. Any user with org context may create an account.

**Request body**

```json
{
  "name": "Acme Corporation",
  "email": "info@acme.com",
  "phone": "+442071234567",
  "website": "https://acme.com",
  "industry": "COMPUTER",
  "number_of_employees": 250,
  "annual_revenue": "1500000.00",
  "currency": "GBP",
  "address_line": "12 Bishopsgate",
  "city": "London",
  "state": "Greater London",
  "postcode": "EC2N 3AR",
  "country": "GB",
  "description": "Key enterprise account",
  "is_active": true,
  "contacts": ["3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c"],
  "teams": ["d9a1b7f0-3c22-4f1e-9a55-8b7c6d5e4f31"],
  "assigned_to": ["6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44"],
  "tags": ["Enterprise", "Renewal"],
  "custom_fields": { "account_tier": "gold" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | yes | Case-insensitively unique per org — `validate_name` raises `"Account already exists with this name"` (`backend/accounts/serializer.py:182`) |
| `email` | email | no | |
| `phone` | string (≤25) | no | `common.validators.flexible_phone_validator` |
| `website` | URL | no | |
| `industry` | enum | no | One of `common.utils.INDCHOICES` (`ADVERTISING`, `AGRICULTURE`, `BANKING`, `COMPUTER`, …) |
| `number_of_employees` | int ≥ 0 | no | |
| `annual_revenue` | decimal(15,2) | no | DB check constraint `annual_revenue >= 0` |
| `currency` | enum(3) | no | `common.utils.CURRENCY_CODES` — `USD`, `EUR`, `GBP`, `INR`, `CAD`, `AUD`, `JPY`, `CNY`, `CHF`, `SGD`, `AED`, `BRL`, `MXN`. Defaults to `org.default_currency` when omitted *and* `annual_revenue` is set (`backend/accounts/serializer.py:220`) |
| `address_line` | string (≤255) | no | |
| `city` / `state` | string (≤255) | no | |
| `postcode` | string (≤64) | no | |
| `country` | enum(2) | no | ISO-2 code from `common.utils.COUNTRIES` |
| `description` | string | no | Stored as the model's "Notes" field |
| `is_active` | bool | no | Defaults to `true`; drives which bucket the account lands in on the list endpoint |
| `custom_fields` | object *or* JSON string | no | Validated against the org's `CustomFieldDefinition` rows for `target_model="Account"`; unknown keys are dropped silently (`backend/common/custom_fields.py:121`) |
| `contacts` | array of UUID (or JSON string) | no | Filtered to `Contact` rows in the caller's org via `handle_m2m_assignment` |
| `teams` | array of UUID (or JSON string) | no | Filtered to `Teams` in the caller's org |
| `assigned_to` | array of UUID (or JSON string) | no | `Profile` IDs, additionally filtered `is_active=True`; each newly assigned profile is emailed by the `send_email_to_assigned_user` Celery task |
| `tags` | array of **tag names** (or JSON string) | no | ⚠ On create, tags are strings run through `get_or_create_tags` (`backend/common/utils.py:437`) which does `Tags.objects.get_or_create(slug=name.lower(), org=…)`. On PUT/PATCH the same key expects tag **IDs** instead |
| `account_attachment` | file (multipart) | no | Single file; creates an `Attachments` row generically linked to the account |

**Response `200 OK`** (note: `200`, not `201`)

```json
{ "error": false, "message": "Account Created Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["Account already exists with this name"]}}` | `AccountCreateSerializer` validation failed |
| `400` | `{"error": true, "errors": {"custom_fields": {"account_tier": "must be one of: gold, silver"}}}` | custom-field payload rejected |
| `401` | `{"detail": "Authentication credentials were not provided."}` | unauthenticated |
| `403` | `{"detail": "Organization context is required. Please login again."}` | no org context |

---

### Account detail

All five methods live on `AccountDetailView` (`backend/accounts/views.py:268`), mounted at `path("<str:pk>/", …)`. `get_object()` uses `get_object_or_404(Account, id=pk, org=request.profile.org)`.

#### `GET /api/accounts/{pk}/`

| | |
|---|---|
| **View** | `AccountDetailView.get` — `backend/accounts/views.py:454` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_retrieve` |

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | UUID | yes | Account id; 404 if it is not in the caller's org |

**Response `200 OK`**

```json
{
  "account_obj": { "…": "full AccountSerializer object — see GET /api/accounts/" },
  "attachments": [
    {
      "id": "c0ffee00-1111-2222-3333-444455556666",
      "created_by": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
      "file_name": "msa-2026.pdf",
      "created_at": "2026-06-02T11:04:00.512Z",
      "file_path": "/media/attachments/2026/06/msa-2026.pdf",
      "content_type": "account",
      "object_id": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
      "org": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
    }
  ],
  "comments": [
    {
      "id": "9e8d7c6b-5a49-4382-9170-abcdef123456",
      "comment": "Renewal call booked for Friday",
      "commented_on": "2026-07-01T15:20:33.882Z",
      "commented_by": { "id": "6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44", "user_details": { "email": "sales@acme.com", "profile_pic": null } },
      "content_type": "account",
      "object_id": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
      "org": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "is_internal": false
    }
  ],
  "contacts": [{ "…": "ContactSerializer objects for account.contacts.all()" }],
  "opportunity_list": [{ "…": "OpportunitySerializer objects where opportunity.account == this account" }],
  "users": [{ "…": "ProfileSerializer for all active org profiles, ordered by user__email" }],
  "cases": [{ "…": "CaseSerializer objects from account.accounts_cases" }],
  "teams": [{ "…": "TeamsSerializer objects for all org teams" }],
  "stages": [["PROSPECTING", "Prospecting"], ["QUALIFICATION", "Qualification"], ["PROPOSAL", "Proposal"], ["NEGOTIATION", "Negotiation"], ["CLOSED_WON", "Closed Won"], ["CLOSED_LOST", "Closed Lost"]],
  "sources": [["NONE", "NONE"], ["CALL", "CALL"], ["EMAIL", " EMAIL"], ["WEBSITE", "WEBSITE"], ["OTHER", "OTHER"]],
  "countries": [["GB", "United Kingdom"], ["AF", "Afghanistan"]],
  "currencies": [["USD", "USD, Dollar"], ["EUR", "EUR, Euro"], ["GBP", "GBP, Pound"]],
  "case_types": [["Question", "Question"], ["Incident", "Incident"], ["Problem", "Problem"]],
  "case_priority": [["Low", "Low"], ["Normal", "Normal"], ["High", "High"], ["Urgent", "Urgent"]],
  "case_status": [["New", "New"], ["Assigned", "Assigned"], ["Pending", "Pending"], ["Closed", "Closed"], ["Rejected", "Rejected"], ["Duplicate", "Duplicate"]],
  "comment_permission": true,
  "tasks": [{ "…": "TaskSerializer objects from account.accounts_tasks" }],
  "invoices": [
    {
      "id": "ab12cd34-ef56-7890-ab12-cd34ef567890",
      "invoice_number": "INV-2026-0041",
      "invoice_title": "Annual licence",
      "status": "Sent",
      "account": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
      "account_name": "Acme Corporation",
      "contact": "3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c",
      "contact_name": "Jane Roe",
      "client_name": "Acme Corporation",
      "client_email": "ap@acme.com",
      "issue_date": "2026-06-01",
      "due_date": "2026-06-30",
      "total_amount": "12000.00",
      "amount_due": "12000.00",
      "amount_paid": "0.00",
      "currency": "GBP",
      "is_overdue": false,
      "line_items_count": 3,
      "created_at": "2026-06-01T08:00:00Z"
    }
  ],
  "emails": [
    {
      "message_subject": "Your Acme renewal",
      "message_body": "<p>Hi {{ name }}</p>",
      "timezone": "UTC",
      "scheduled_date_time": null,
      "scheduled_later": false,
      "created_at": "2026-07-02T09:00:00Z",
      "from_email": "sales@acme.com",
      "rendered_message_body": "<p>Hi Jane</p>"
    }
  ],
  "users_mention": [{ "user__email": "sales@acme.com" }],
  "leads": [{ "…": "LeadSerializer objects, org leads excluding converted/closed" }],
  "status": ["open", "close"],
  "custom_field_definitions": [
    {
      "id": "44556677-8899-4aab-bbcc-ddeeff001122",
      "target_model": "Account",
      "key": "account_tier",
      "label": "Account Tier",
      "field_type": "dropdown",
      "options": [{ "value": "gold", "label": "Gold" }, { "value": "silver", "label": "Silver" }],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2026-02-10T10:00:00Z",
      "updated_at": "2026-02-10T10:00:00Z"
    }
  ]
}
```

Notes:

- `comment_permission` is `true` when the caller is the (Profile-compared) creator, `is_admin`, or `role == "ADMIN"`.
- `users_mention` is `[{"user__email": …}]` for admins. For non-admins the view executes `[{"username": self.account.created_by.user.email}]` (`backend/accounts/views.py:492`) — `created_by` is a `User`, which has no `.user`, so this raises `AttributeError` → **500** for any non-admin viewing an account that has a `created_by`. It only yields `[]` when `created_by` is `NULL`.
- `emails` comes from `account.sent_email.all()` via `EmailSerializer`; `recipients` is not part of that serializer.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin who is neither (Profile-compared) creator nor in `assigned_to` |
| `404` | `{"error": true, "errors": "User company doesnot match with header...."}` | dead branch — `get_object_or_404` already scopes by org, so this cannot fire |
| `404` | `{"detail": "No Account matches the given query."}` | unknown id, or id belonging to another org |
| `401`/`403` | `{"detail": "…"}` | unauthenticated / no org context |

---

#### `PUT /api/accounts/{pk}/`

| | |
|---|---|
| **View** | `AccountDetailView.put` — `backend/accounts/views.py:281` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_update` |
| **Body type** | `application/json` or `multipart/form-data` |

Full replace. Validation uses `AccountCreateSerializer` (non-partial → `name` is mandatory), even though the schema advertises `AccountWriteSerializer`. All four M2M collections are **cleared first** and then re-added from the body, so omitting `contacts` / `tags` / `teams` / `assigned_to` **empties** them.

**Request body**

```json
{
  "name": "Acme Corporation Ltd",
  "email": "hello@acme.com",
  "phone": "+442071234567",
  "website": "https://acme.com",
  "industry": "COMPUTER",
  "number_of_employees": 300,
  "annual_revenue": "1750000.00",
  "currency": "GBP",
  "address_line": "12 Bishopsgate",
  "city": "London",
  "state": "Greater London",
  "postcode": "EC2N 3AR",
  "country": "GB",
  "description": "Renewed FY27",
  "is_active": true,
  "contacts": [{ "id": "3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c" }],
  "tags": ["7d0e1f2a-3b4c-5d6e-7f80-91a2b3c4d5e6"],
  "teams": ["d9a1b7f0-3c22-4f1e-9a55-8b7c6d5e4f31"],
  "assigned_to": ["6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44"],
  "custom_fields": { "account_tier": "gold" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` … `is_active` | *as in `POST /api/accounts/`* | `name` yes, rest no | Same `AccountCreateSerializer` rules; `validate_name` skips the uniqueness check when the name is unchanged |
| `custom_fields` | object *or* JSON string | no | Only processed when the key is literally present in `request.data`; validated with `existing=account.custom_fields` so untouched required keys survive |
| `contacts` | array of UUID **or** `[{"id": …}]` **or** JSON string | no | Cleared then re-added; objects with an `id` key are unwrapped (`backend/accounts/views.py:340`) |
| `tags` | array of **tag UUIDs** or `[{"id": …}]` | no | ⚠ Unlike `POST`, these must be existing `Tags` ids (`is_active=True`) — names are not created here |
| `teams` | array of UUID or `[{"id": …}]` | no | Cleared then re-added, org-filtered |
| `assigned_to` | array of UUID or `[{"id": …}]` | no | Cleared then re-added, org-filtered + `is_active=True`; only *newly* added profiles get the assignment email |
| `account_attachment` | file (multipart) | no | Appends another `Attachments` row |

**Response `200 OK`**

```json
{ "error": false, "message": "Account Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | serializer validation failed |
| `400` | `{"error": true, "errors": {"custom_fields": {"account_tier": "…"}}}` | custom-field validation failed |
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin not in `assigned_to` (the creator check is broken — see the note above) |
| `403` | `{"error": true, "errors": "User company doesnot match with header...."}` | dead branch (object already org-scoped) |
| `404` | `{"detail": "No Account matches the given query."}` | unknown id / other org |

---

#### `PATCH /api/accounts/{pk}/`

| | |
|---|---|
| **View** | `AccountDetailView.patch` — `backend/accounts/views.py:639` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated (no explicit `operation_id`; described as "Partial Account Update") |
| **Body type** | `application/json` or `multipart/form-data` |

Same serializer as `PUT` but with `partial=True`, and — importantly — each M2M collection is only cleared/rewritten when its key is **present** in the body (`if "contacts" in data:` etc.). The permission check runs *before* validation here. Unlike `PUT`, `PATCH` does **not** handle `account_attachment` uploads and does **not** send assignment emails.

**Request body** (any subset)

```json
{
  "is_active": false,
  "description": "Churned — moved to competitor",
  "assigned_to": ["6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44"],
  "custom_fields": { "account_tier": "silver" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| *any `AccountCreateSerializer` field* | see `POST` | no | `partial=True`; `name` uniqueness still enforced if supplied |
| `custom_fields` | object or JSON string | no | Merged over existing values |
| `contacts` / `teams` / `assigned_to` | array of UUID or `[{"id": …}]` | no | Present ⇒ cleared and replaced; `[]` clears the relation |
| `tags` | array of tag UUIDs or `[{"id": …}]` | no | Existing active tags only |

**Response `200 OK`**

```json
{ "error": false, "message": "Account Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"annual_revenue": ["A valid number is required."]}}` | serializer validation failed |
| `400` | `{"error": true, "errors": {"custom_fields": {…}}}` | custom-field validation failed |
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin not in `assigned_to` |
| `403` | `{"error": true, "errors": "User company does not match with header...."}` | dead branch |
| `404` | `{"detail": "No Account matches the given query."}` | unknown id / other org |

---

#### `POST /api/accounts/{pk}/`

| | |
|---|---|
| **View** | `AccountDetailView.post` — `backend/accounts/views.py:572` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_add_comment` |
| **Body type** | `multipart/form-data` (for `account_attachment`) or `application/json` |

Intended as "add a comment and/or attachment to this account", then re-return the account with its comments and attachments. The advertised request schema is `AccountDetailEditSwaggerSerializer` (`comment` + `account_attachment`).

**Request body**

```json
{
  "comment": "Renewal call booked for Friday",
  "account_attachment": "<binary file>"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | ⚠ Broken path — the view builds `CommentSerializer(data=data)`, whose `Meta.fields` also expose the required model fields `object_id` and `org`. With only `comment` supplied `is_valid()` returns `False` and the comment is silently **not saved** (no error is reported). If `object_id`/`org` are supplied so that validation passes, `comment_serializer.save(account_id=…, commented_by=…)` (`backend/accounts/views.py:599`) blows up because `Comment` has no `account` field → 500 |
| `account_attachment` | file (multipart) | no | This part does work: creates an `Attachments` row generically linked to the account |

**Response `200 OK`**

```json
{
  "account_obj": { "…": "full AccountSerializer object" },
  "attachments": [
    {
      "id": "c0ffee00-1111-2222-3333-444455556666",
      "created_by": "0f2a91cc-2e4d-4d0e-9b6a-7c1f2d3e4a5b",
      "file_name": "msa-2026.pdf",
      "created_at": "2026-06-02T11:04:00.512Z",
      "file_path": "/media/attachments/2026/06/msa-2026.pdf",
      "content_type": "account",
      "object_id": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
      "org": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
    }
  ],
  "comments": [
    {
      "id": "9e8d7c6b-5a49-4382-9170-abcdef123456",
      "comment": "Renewal call booked for Friday",
      "commented_on": "2026-07-01T15:20:33.882Z",
      "commented_by": { "id": "6c1f0a2e-9d3b-4a77-b0c2-1e5d7f9a3b44", "user_details": { "email": "sales@acme.com", "profile_pic": null } },
      "content_type": "account",
      "object_id": "b3f1c2de-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
      "org": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "is_internal": false
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin not in `assigned_to` |
| `403` | `{"error": true, "errors": "User company does not match with header...."}` | dead branch |
| `500` | Django error page / `Account matching query does not exist` | this method uses a bare `Account.objects.get(pk=pk, org=…)` (`backend/accounts/views.py:575`), **not** `get_object_or_404`, so an unknown or malformed id raises instead of returning 404 |

---

#### `DELETE /api/accounts/{pk}/`

| | |
|---|---|
| **View** | `AccountDetailView.delete` — `backend/accounts/views.py:427` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | `accounts_destroy` |

Hard delete (no soft-delete flag is set). Allowed for org admins, or for the `User` who created the account — this is the one place the `created_by` comparison is written correctly.

**Response `200 OK`**

```json
{ "error": false, "message": "Account Deleted Successfully." }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | non-admin who did not create the account |
| `403` | `{"error": true, "errors": "User company doesnot match with header...."}` | dead branch |
| `404` | `{"detail": "No Account matches the given query."}` | unknown id / other org |

---

### Account email

#### `POST /api/accounts/{pk}/create_mail/`

| | |
|---|---|
| **View** | `AccountCreateMailView.post` — `backend/accounts/views.py:904` (class at `backend/accounts/views.py:894`) |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated |

Creates an `AccountEmail` linked to the account and dispatches the `accounts.tasks.send_email` Celery task, which renders `message_body` as a Django template with `{{ email }}` / `{{ name }}` per recipient and writes an `AccountEmailLog` row per successful send. The declared request schema is `EmailWriteSerializer`, but validation actually runs through `EmailSerializer`.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | UUID | yes | Account id. ⚠ Looked up with `Account.objects.filter(id=pk).first()` — **no org filter** (`backend/accounts/views.py:908`), and a miss yields `from_account=None` rather than a 404 |

**Request body**

```json
{
  "from_email": "sales@acme.com",
  "recipients": ["3a7c5e91-6b2d-41ff-8c0a-9d8e7f6a5b4c"],
  "message_subject": "Your Acme renewal",
  "message_body": "<p>Hi {{ name }}, your renewal quote is attached.</p>",
  "timezone": "UTC",
  "scheduled_later": false,
  "scheduled_date_time": null
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `from_email` | email | yes | `AccountEmail.from_email` is a non-null `EmailField` |
| `message_subject` | string | no | Model field is `null=True` |
| `message_body` | string (HTML/Django template) | no | `EmailSerializer.validate_message_body` rejects unbalanced `{` / `}` with `"Brackets do not match, Enter valid tags."` |
| `timezone` | string (≤100) | no | Defaults to `"UTC"` |
| `scheduled_later` | bool | no | Read off `request.data` before validation; the view only errors when it is truthy *and* `scheduled_date_time` is empty |
| `scheduled_date_time` | ISO datetime | no | Required when `scheduled_later` is set |
| `recipients` | array of contact UUID | no | ⚠ **Ignored.** `recipients` is not in `EmailSerializer.Meta.fields`, and the view reassigns `data = {}` at `backend/accounts/views.py:914` before reading `data.get("recipients")` — so no recipient is ever attached and the email has nobody to send to |

**Response `200 OK`**

```json
{ "error": false, "message": "Email sent successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"from_email": ["This field is required."]}}` | `EmailSerializer` validation failed |
| `400` | `{"error": true, "errors": {"message_body": ["Brackets do not match, Enter valid tags."]}}` | unbalanced template braces |
| `400` | `{"error": true, "errors": {}}` | `scheduled_later` truthy but `scheduled_date_time` empty (`serializer.errors` is empty at that point, so the body carries no detail) |
| `200` | `{"error": true, "errors": {"recipients": "Please enter valid recipient"}}` | unreachable dead branch (see the `recipients` note) — note it would return HTTP 200 with `error: true` |
| `500` | `TypeError: __init__() got an unexpected keyword argument 'request_obj'` | ⚠ The view calls `EmailSerializer(data=data, request_obj=request)` (`backend/accounts/views.py:909`) but `EmailSerializer.__init__` (`backend/accounts/serializer.py:108`) forwards `**kwargs` straight to `ModelSerializer`, which rejects `request_obj`. In its current state this endpoint raises before doing anything |

---

### Account comments

#### `PUT /api/accounts/comment/{pk}/`

| | |
|---|---|
| **View** | `AccountCommentView.put` — `backend/accounts/views.py:783` (class at `backend/accounts/views.py:770`) |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated |

Edits an existing `Comment`. `pk` is the **comment** id, not the account id; the comment is fetched with `Comment.objects.get(pk=pk, org=request.profile.org)`. Allowed for org admins and the comment's author (`commented_by == request.profile`, correct comparison here since `commented_by` is a `Profile`). Internally uses `CommentSerializer(obj, data=data, partial=True)`, so only `comment` needs to be sent.

**Request body**

```json
{ "comment": "Renewal call moved to Monday" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | yes | Must be non-empty/truthy — otherwise the method falls through to the 403 branch (see errors) |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | serializer validation failed |
| `403` | `{"error": true, "errors": "You don't have permission to edit this Comment"}` | caller is neither admin nor the author — **or** the caller is authorised but sent an empty/missing `comment`, because the `if data.get("comment")` block is skipped and control reaches the same return (`backend/accounts/views.py:792`) |
| `500` | `Comment matching query does not exist` | unknown comment id — `get_object` uses a bare `.get()` |

---

#### `PATCH /api/accounts/comment/{pk}/`

| | |
|---|---|
| **View** | `AccountCommentView.patch` — `backend/accounts/views.py:817` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated (described as "Partial Comment Update") |

Same permission rule as `PUT`, but without the truthiness guard — an empty body validates and saves a no-op, returning success.

**Request body**

```json
{ "comment": "Renewal call moved to Monday", "is_internal": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | `partial=True` |
| `is_internal` | bool | no | Writable on `CommentSerializer`; flags the comment as internal-only |
| `object_id` / `org` | UUID | no | Also writable on `CommentSerializer` — supplying them would re-point the comment, so treat them as fields to avoid |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"comment": ["This field may not be blank."]}}` | serializer validation failed |
| `403` | `{"error": true, "errors": "You don't have permission to edit this Comment"}` | caller is neither admin nor the comment's author |
| `500` | `Comment matching query does not exist` | unknown comment id |

---

#### `DELETE /api/accounts/comment/{pk}/`

| | |
|---|---|
| **View** | `AccountCommentView.delete` — `backend/accounts/views.py:846` |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to perform this action"}` | caller is neither admin nor the comment's author |
| `500` | `Comment matching query does not exist` | unknown comment id |

---

### Account attachments

#### `DELETE /api/accounts/attachment/{pk}/`

| | |
|---|---|
| **View** | `AccountAttachmentView.delete` — `backend/accounts/views.py:873` (class at `backend/accounts/views.py:867`) |
| **URL name** | *none* (pattern declared without `name=`) |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **operation_id** | auto-generated |

Deletes an `Attachments` row. `pk` is the **attachment** id. Permitted for org admins and for the attachment's `created_by`.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | UUID | yes | Attachment id. ⚠ Fetched with `Attachments.objects.get(pk=pk)` — **no org filter** (`backend/accounts/views.py:874`), so an org admin can delete another tenant's attachment if they learn its id |

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have permission to delete this Attachment"}` | caller is neither admin nor the uploader. Note `request.profile == self.object.created_by` compares a `Profile` to a `User`, so the uploader branch never matches — effectively admin-only |
| `500` | `Attachments matching query does not exist` | unknown attachment id |


---

## Contacts (`/api/contacts/`)

**URLconf:** `backend/contacts/urls.py` · **Namespace:** `api_contacts`

The contacts app exposes six URL patterns covering CRUD on `Contact`, a CSV bulk-import flow (preview + commit), and delete/edit of the comments and attachments hanging off a contact. Every view is a plain `APIView` with `permission_classes = (IsAuthenticated, HasOrgContext)` — there is no `authentication_classes` override, so the project defaults from `backend/crm/settings.py` apply (`common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.authentication.JWTAuthentication`, `common.external_auth.APIKeyAuthentication`). Organization scoping is resolved by the `GetProfileAndOrg` middleware (`backend/common/middleware/get_company.py`) which sets `request.profile` / `request.org` from the **signed JWT `org_id` claim** (or from a PAT / the `Token` API-key header) — the `org` header advertised in `backend/contacts/swagger_params.py` is documentation-only and is not read by the server. Within an org, non-admin profiles (`role != "ADMIN"` and `is_organization_admin is False`) only see contacts they are assigned to or created. Responses are hand-built dicts rather than DRF generics, so shapes vary per endpoint; write endpoints return the `{"error": bool, "message"|"errors": ...}` envelope.

### Contact collection

#### `GET /api/contacts/`

| | |
|---|---|
| **View** | `ContactsListView.get` — `backend/contacts/views.py:150` (class at `backend/contacts/views.py:45`) |
| **URL name** | *(unnamed — reverse via path only)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Queryset is `Contact.objects.filter(org=request.profile.org).order_by("-id")`. Non-admins are further restricted to `assigned_to contains me OR created_by == my user`. Pagination is `LimitOffsetPagination` (settings `PAGE_SIZE = 10`).

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | no | LimitOffsetPagination page size (default 10) |
| `offset` | integer | no | LimitOffsetPagination offset |
| `name` | string | no | `first_name__icontains` |
| `city` | string | no | `address__city__icontains` — **stale filter**: `Contact` has a flat `city` column and no `address` FK, so passing this raises a `FieldError` (500) |
| `phone` | string | no | `phone__icontains` |
| `email` | string | no | `email__icontains` |
| `assigned_to` | string (UUID) | no | Gate is `params.getlist("assigned_to")` but the filter uses `params.get("assigned_to")` into `assigned_to__id__in=` — a single string is iterated character-by-character, so this filter is effectively broken |
| `tags` | string (UUID, repeatable) | no | `tags__id__in=params.getlist("tags")` |
| `search` | string | no | icontains across `first_name`, `last_name`, `email`, `phone` |
| `created_at__gte` | date/datetime | no | e.g. `2020-01-01` |
| `created_at__lte` | date/datetime | no | e.g. `2030-12-31` |
| `cf_<key>` | string | no | Any param prefixed `cf_` filters `custom_fields__contains={"<key>": "<value>"}`, e.g. `?cf_industry=saas` |

**Response `200 OK`**

```json
{
  "per_page": 10,
  "page_number": [1],
  "count": 42,
  "results": [
    {
      "id": "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
      "first_name": "Alice",
      "last_name": "Anderson",
      "email": "alice@example.com",
      "phone": "+12025551234",
      "organization": "Acme Inc",
      "title": "CTO",
      "department": "Engineering",
      "do_not_call": false,
      "linkedin_url": "https://linkedin.com/in/alice",
      "address_line": "456 Oak St",
      "city": "Portland",
      "state": "OR",
      "postcode": "97201",
      "country": "US",
      "assigned_to": [
        {
          "id": "8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902",
          "user_details": {
            "email": "sam@acme.test",
            "id": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334",
            "name": "Sam Sales",
            "is_active": true,
            "profile_pic": null,
            "last_login": "2026-07-24T08:00:00Z"
          },
          "role": "USER",
          "address": null,
          "has_marketing_access": false,
          "has_sales_access": true,
          "phone": "+12025550000",
          "date_of_joining": "2025-01-15",
          "is_active": true,
          "created_at": "2025-01-15T09:00:00Z"
        }
      ],
      "teams": [
        {
          "id": "d40b6b21-9e2f-4c88-a1f0-6b3e9c7d2a55",
          "name": "Support Team",
          "description": "Tier 1 support",
          "users": [],
          "created_at": "2025-02-01T12:00:00Z",
          "created_by": {
            "id": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334",
            "email": "admin@acme.test",
            "name": "Ada Admin",
            "profile_pic": null
          }
        }
      ],
      "tags": ["9a7f1c05-3e6b-4d2a-8f11-0c4b6d9e7a20"],
      "description": "A very important contact",
      "created_by": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334",
      "created_at": "2026-07-20T10:15:00Z",
      "is_active": true,
      "org": {
        "id": "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
        "name": "Acme",
        "api_key": "b7d1f0c2e3a4..."
      },
      "account": "5e7c9a11-4d3b-4a80-9f22-13ca6b8e0d44",
      "custom_fields": { "industry": "saas" }
    }
  ],
  "contacts_count": 42,
  "offset": 10,
  "contact_obj_list": [ "…same array as results…" ],
  "countries": [["AF", "Afghanistan"], ["AL", "Albania"], ["US", "United States of America"]],
  "users": [
    { "id": "8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902", "user__email": "sam@acme.test" }
  ]
}
```

Notes on the payload:
- `results` and `contact_obj_list` are the same serialized list; `count` and `contacts_count` are the same integer. Both pairs exist for backwards compatibility (`backend/contacts/views.py:116`).
- `page_number` is built as a 1-tuple (`backend/contacts/views.py:114`) so it serializes as a **JSON array**, e.g. `[1]`.
- `offset` is the count of rows with `id >= last row's id`, or `null` when the last page has been reached, or `0` for an empty page.
- `ContactSerializer` declares `contact_attachment` (`backend/contacts/serializer.py:22`) but `Contact` has no such relation; being `read_only`, DRF raises `SkipField` and the key is simply **absent** from the output.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails (no `request.profile` / `request.org`, or inactive profile) |
| `403 Forbidden` | `{"detail": "You no longer have access to this organization. Please login again."}` | JWT `org_id` no longer matches an active `Profile` (raised in middleware) |

#### `POST /api/contacts/`

| | |
|---|---|
| **View** | `ContactsListView.post` — `backend/contacts/views.py:169` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Accepts JSON or `multipart/form-data` (the latter when uploading `contact_attachment`). Validated by `CreateContactSerializer` (`backend/contacts/serializer.py:66`); `teams`, `assigned_to`, `tags` and `custom_fields` are read straight off `request.data` by the view, outside the serializer.

**Request body**

```json
{
  "first_name": "Charlie",
  "last_name": "Brown",
  "email": "charlie@example.com",
  "phone": "+1234567890",
  "organization": "Acme Inc",
  "title": "CTO",
  "department": "Engineering",
  "do_not_call": true,
  "linkedin_url": "https://linkedin.com/in/fullcontact",
  "address_line": "456 Oak St",
  "city": "Portland",
  "state": "OR",
  "postcode": "97201",
  "country": "US",
  "description": "A very important contact",
  "account": "5e7c9a11-4d3b-4a80-9f22-13ca6b8e0d44",
  "is_active": true,
  "assigned_to": ["8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902"],
  "teams": ["d40b6b21-9e2f-4c88-a1f0-6b3e9c7d2a55"],
  "tags": ["9a7f1c05-3e6b-4d2a-8f11-0c4b6d9e7a20"],
  "custom_fields": { "industry": "saas" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `first_name` | string(255) | **yes** | Serializer field |
| `last_name` | string(255) | **yes** | Serializer field |
| `email` | email | no | Validated unique case-insensitively per org (`validate_email`, `backend/contacts/serializer.py:75`); DB also enforces `unique_contact_email_per_org` |
| `phone` | string(25) | no | `common.validators.flexible_phone_validator` |
| `organization` | string(255) | no | Company name (free text, not the `Org` FK) |
| `title` | string(255) | no | Job title |
| `department` | string(255) | no | |
| `do_not_call` | boolean | no | Defaults `false` |
| `linkedin_url` | url | no | |
| `address_line` | string(255) | no | Flat address column on `Contact` |
| `city` | string(255) | no | |
| `state` | string(255) | no | |
| `postcode` | string(64) | no | |
| `country` | string(3) | no | ISO code from `common.utils.COUNTRIES`, e.g. `"US"` |
| `description` | text | no | Maps to "Notes" |
| `account` | uuid | no | FK to `accounts.Account`, nullable |
| `is_active` | boolean | no | Defaults `true` |
| `assigned_to` | array of uuid **or** `[{"id": uuid}]` **or** JSON-string | no | Read at `backend/contacts/views.py:209`; filtered to `Profile`s in the caller's org; triggers `send_email_to_assigned_user` Celery task |
| `teams` | array of uuid **or** `[{"id": uuid}]` **or** JSON-string | no | Filtered to `Teams` in the caller's org |
| `tags` | array of uuid **or** `[{"id": uuid}]` **or** JSON-string | no | Filtered to `Tags` with `is_active=True` in the caller's org |
| `custom_fields` | object **or** JSON-string | no | Validated via `common.custom_fields.validate_payload("Contact", …)`; unknown keys are dropped silently, required definitions enforced |
| `contact_attachment` | file (multipart) | no | Read from `request.FILES`; creates an `Attachments` row generically linked to the contact |

**Response `200 OK`**

```json
{ "error": false, "message": "Contact created Successfuly" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"first_name": ["This field is required."]}}` | `CreateContactSerializer` invalid |
| `400 Bad Request` | `{"error": true, "errors": {"email": ["Contact already exists with this email"]}}` | Duplicate email in the same org |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"industry": "must be one of ['saas', 'retail']"}}}` | `validate_custom_fields_payload` returned errors |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures (as for `GET`) |

### CSV import

#### `POST /api/contacts/import/preview/`

| | |
|---|---|
| **View** | `ContactImportPreviewView.post` — `backend/contacts/import_views.py:86` (class at `backend/contacts/import_views.py:64`) |
| **URL name** | `api_contacts:contacts_import_preview` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) plus `_can_import(request.profile)` — requires `role == "ADMIN"` **or** `is_admin` **or** `has_sales_access` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`parser_classes = (MultiPartParser,)` — the request **must** be `multipart/form-data`. Nothing is written to the database; validation and reference resolution are read-only (`parse_and_validate`, `backend/contacts/services/csv_import.py:212`).

**Request body** (`multipart/form-data`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file | **yes** | Must end in `.csv`, must decode as UTF-8 (BOM tolerated), max 5 MB (`MAX_UPLOAD_BYTES`), max 5000 data rows (`MAX_ROWS`) |

CSV headers (lower-cased, order-independent). Required: `first_name`, `last_name`. Optional: `email`, `phone`, `organization`, `title`, `department`, `do_not_call`, `linkedin_url`, `address_line`, `city`, `state`, `postcode`, `country`, `description`, `account_name`, `assigned_emails`, `team_names`, `tags`. Any other header aborts the whole file with a `header_error`. Multi-value columns (`assigned_emails`, `team_names`, `tags`) are `;`-separated.

**Response `200 OK`**

```json
{
  "header_error": null,
  "valid": [
    {
      "row": 1,
      "first_name": "Charlie",
      "last_name": "Brown",
      "email": "charlie@example.com",
      "phone": "+1 (202) 555-1234",
      "organization": "Acme Inc",
      "title": "CTO",
      "department": "Engineering",
      "do_not_call": false,
      "linkedin_url": "https://linkedin.com/in/charlie",
      "address_line": "456 Oak St",
      "city": "Portland",
      "state": "OR",
      "postcode": "97201",
      "country": "US",
      "description": "Met at conference",
      "account_id": "5e7c9a11-4d3b-4a80-9f22-13ca6b8e0d44",
      "assigned_ids": ["8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902"],
      "team_ids": ["d40b6b21-9e2f-4c88-a1f0-6b3e9c7d2a55"],
      "tag_names": ["Partner"]
    }
  ],
  "errors": [
    { "row": 2, "field": "email", "message": "A contact with this email already exists in your organization" },
    { "row": 3, "field": "country", "message": "'Freedonia' is not a known country code" }
  ],
  "summary": { "total": 3, "valid": 1, "invalid": 2 }
}
```

`header_error` is a non-null string (and `valid`/`errors` are empty) for file-level problems: non-UTF-8 bytes, empty CSV, `Missing required header(s): last_name`, `Unknown header(s): nickname`, `Too many rows (6000); limit is 5000`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "message": "No file uploaded (expected field 'file')"}` | `request.FILES["file"]` absent |
| `400 Bad Request` | `{"error": true, "message": "File must have a .csv extension"}` | Filename does not end in `.csv` |
| `400 Bad Request` | `{"error": true, "message": "File exceeds the 5 MB upload limit"}` | Actual bytes read exceed 5 MB |
| `403 Forbidden` | `{"error": true, "message": "Permission denied"}` | Profile is not ADMIN and lacks `has_sales_access` |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures |

#### `POST /api/contacts/import/commit/`

| | |
|---|---|
| **View** | `ContactImportCommitView.post` — `backend/contacts/import_views.py:120` (class at `backend/contacts/import_views.py:99`) |
| **URL name** | `api_contacts:contacts_import_commit` |
| **Auth** | Same as preview — `IsAuthenticated`, `HasOrgContext`, and `_can_import` (ADMIN / `is_admin` / `has_sales_access`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`parser_classes = (MultiPartParser,)`. Re-runs the full preview validation server-side, then writes every row inside one `@transaction.atomic` block (`_commit_validated`, `backend/contacts/services/csv_import.py:675`). If **any** row is invalid nothing is written. Tags are created on demand via `get_or_create(slug=…, org=…)`; `created_by` is set to `request.profile.user`.

**Request body** (`multipart/form-data`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file | **yes** | Identical constraints and header contract as `import/preview/` |

**Response `200 OK`**

```json
{
  "error": false,
  "created": 2,
  "ids": [
    "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
    "7b2c4d8e-1a5f-4b90-83c6-9e0d2f4a6b13"
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "message": "Fix the invalid rows before importing", "errors": [{"row": 2, "field": "email", "message": "…"}], "created": 0}` | Any row failed validation |
| `400 Bad Request` | `{"error": true, "header_error": "Missing required header(s): last_name", "created": 0}` | File-level header/decoding/row-count problem |
| `400 Bad Request` | `{"error": true, "message": "A contact was created concurrently that conflicts with this import (likely a duplicate email). Re-run preview and try again.", "detail": "duplicate key value violates unique constraint …", "created": 0}` | `IntegrityError` during commit; whole batch rolled back |
| `400 Bad Request` | `{"error": true, "message": "No file uploaded (expected field 'file')"}` / `"File must have a .csv extension"` / `"File exceeds the 5 MB upload limit"` | Upload validation, same as preview |
| `403 Forbidden` | `{"error": true, "message": "Permission denied"}` | Profile is not ADMIN and lacks `has_sales_access` |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures |

### Contact detail

`ContactDetailView` (`backend/contacts/views.py:258`) implements **five** methods on `/<str:pk>/`: `GET`, `PUT`, `PATCH`, `POST`, `DELETE`. `get_object` is `get_object_or_404(Contact, pk=pk, org=request.profile.org)`, so a contact belonging to another org yields `404`.

#### `GET /api/contacts/<pk>/`

| | |
|---|---|
| **View** | `ContactDetailView.get` — `backend/contacts/views.py:421` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-admins must appear in `assigned_to`, be the creator, or share an assigned account with the contact.

**Response `200 OK`**

```json
{
  "contact_obj": {
    "id": "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
    "first_name": "Alice",
    "last_name": "Anderson",
    "email": "alice@example.com",
    "phone": "+12025551234",
    "organization": "Acme Inc",
    "title": "CTO",
    "department": "Engineering",
    "do_not_call": false,
    "linkedin_url": "https://linkedin.com/in/alice",
    "address_line": "456 Oak St",
    "city": "Portland",
    "state": "OR",
    "postcode": "97201",
    "country": "US",
    "assigned_to": [{ "id": "8c1e0f44-…", "user_details": { "email": "sam@acme.test", "id": "b21f8d3a-…", "name": "Sam Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T08:00:00Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+12025550000", "date_of_joining": "2025-01-15", "is_active": true, "created_at": "2025-01-15T09:00:00Z" }],
    "teams": [],
    "tags": ["9a7f1c05-3e6b-4d2a-8f11-0c4b6d9e7a20"],
    "description": "A very important contact",
    "created_by": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334",
    "created_at": "2026-07-20T10:15:00Z",
    "is_active": true,
    "org": { "id": "1c2d3e4f-…", "name": "Acme", "api_key": "b7d1f0c2e3a4…" },
    "account": "5e7c9a11-4d3b-4a80-9f22-13ca6b8e0d44",
    "custom_fields": { "industry": "saas" }
  },
  "address_obj": {
    "address_line": "456 Oak St",
    "city": "Portland",
    "state": "OR",
    "postcode": "97201",
    "country": "US"
  },
  "countries": [["AF", "Afghanistan"], ["US", "United States of America"]],
  "comments": [
    {
      "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
      "comment": "Called and left a voicemail",
      "commented_on": "2026-07-24T10:05:00Z",
      "commented_by": {
        "id": "8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902",
        "user_details": { "email": "sam@acme.test", "profile_pic": null }
      },
      "content_type": "contact",
      "object_id": "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
      "org": "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
      "is_internal": false
    }
  ],
  "attachments": [
    {
      "id": "0c9e8d7b-6a5f-4e3d-2c1b-0a9f8e7d6c5b",
      "created_by": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334",
      "file_name": "proposal.pdf",
      "created_at": "2026-07-21T14:30:00Z",
      "file_path": "/media/attachments/2026/07/proposal.pdf",
      "content_type": "contact",
      "object_id": "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
      "org": "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f"
    }
  ],
  "assigned_data": [
    { "id": "b21f8d3a-0c94-4f6e-9a7b-2d5c8e10f334", "name": "sam@acme.test" }
  ],
  "tasks": [
    {
      "id": "e1d2c3b4-a5f6-4079-8a1b-2c3d4e5f6071",
      "title": "Follow up call",
      "status": "New",
      "priority": "Medium",
      "due_date": "2026-08-01",
      "description": "Discuss renewal",
      "account": null,
      "opportunity": null,
      "case": null,
      "lead": null,
      "created_by": { "id": "b21f8d3a-…", "email": "admin@acme.test", "name": "Ada Admin", "profile_pic": null },
      "created_at": "2026-07-22T09:00:00Z",
      "contacts": ["…nested ContactSerializer objects…"],
      "teams": [],
      "assigned_to": [],
      "tags": [],
      "task_attachment": [],
      "task_comments": [],
      "custom_fields": {}
    }
  ],
  "users_mention": [{ "user__email": "sam@acme.test" }],
  "custom_field_definitions": [
    {
      "id": "44556677-8899-4aab-bccd-deeff0011223",
      "target_model": "Contact",
      "key": "industry",
      "label": "Industry",
      "field_type": "dropdown",
      "options": [{ "value": "saas", "label": "SaaS" }],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2026-01-10T08:00:00Z",
      "updated_at": "2026-01-10T08:00:00Z"
    }
  ]
}
```

`assigned_data[].id` is the **User** id (not the Profile id) and `name` holds the user's email. `users_mention` shape varies by role: admins get `[{"user__email": …}]` for every active profile in the org; the creator gets `[{"user__email": …}]` for each assignee; other callers get `[{"username": …}]`.

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is not assigned, not the creator, and shares no assigned account |
| `404 Not Found` | `{"detail": "No Contact matches the given query."}` | Unknown pk, or contact in another org |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures |
| `500` | — | Known defect: the non-admin branch at `backend/contacts/views.py:460` does `contact_obj.created_by.user.email`, but `created_by` is a `User` FK (`common/mixins.py:21`), so this raises `AttributeError` for any non-admin caller who is not the creator-profile |

#### `PUT /api/contacts/<pk>/`

| | |
|---|---|
| **View** | `ContactDetailView.put` — `backend/contacts/views.py:280` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full update via `CreateContactSerializer(instance=…, request_obj=request)` — `first_name` and `last_name` must be resent. `teams`, `assigned_to` and `tags` are **unconditionally cleared** first and then re-added from the body, so omitting them removes all existing links. `custom_fields` is merged against the stored value (`existing=contact_obj.custom_fields`) only when the key is present in the body.

**Request body**

```json
{
  "first_name": "Updated",
  "last_name": "Name",
  "email": "alice@example.com",
  "phone": "+12025551234",
  "organization": "Acme Inc",
  "title": "VP Engineering",
  "department": "Engineering",
  "do_not_call": false,
  "linkedin_url": "https://linkedin.com/in/alice",
  "address_line": "456 Oak St",
  "city": "Portland",
  "state": "OR",
  "postcode": "97201",
  "country": "US",
  "description": "Renewal owner",
  "account": "5e7c9a11-4d3b-4a80-9f22-13ca6b8e0d44",
  "is_active": true,
  "assigned_to": ["8c1e0f44-2b7a-4a55-9c31-77d0a1f5b902"],
  "teams": ["d40b6b21-9e2f-4c88-a1f0-6b3e9c7d2a55"],
  "tags": ["9a7f1c05-3e6b-4d2a-8f11-0c4b6d9e7a20"],
  "custom_fields": { "industry": "saas" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `first_name` | string(255) | **yes** | |
| `last_name` | string(255) | **yes** | |
| `email` | email | no | Uniqueness check excludes the current instance |
| `phone`, `organization`, `title`, `department`, `do_not_call`, `linkedin_url`, `address_line`, `city`, `state`, `postcode`, `country`, `description`, `account`, `is_active` | see `POST /api/contacts/` | no | Same types/validation as create |
| `assigned_to` | array of uuid / `[{"id": uuid}]` / JSON-string | no | M2M is cleared then set; omitting it clears all assignees |
| `teams` | array of uuid / `[{"id": uuid}]` / JSON-string | no | Cleared then set |
| `tags` | array of uuid / `[{"id": uuid}]` / JSON-string | no | Cleared then set (active tags in the org only) |
| `custom_fields` | object / JSON-string | no | Merged with stored values when the key is present |
| `contact_attachment` | file (multipart) | no | Appends a new `Attachments` row |

**Response `200 OK`**

```json
{ "error": false, "message": "Contact Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"first_name": ["This field is required."]}}` | Serializer invalid |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"industry": "is required"}}}` | Custom-field validation failed |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | `contact.org != request.profile.org` (unreachable in practice — `get_object` already org-filters) |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator-profile nor an assignee |
| `404 Not Found` | `{"detail": "No Contact matches the given query."}` | Unknown pk / other org |

Note: the assignment-notification block (`backend/contacts/views.py:376`) computes `previous_assigned_to_users` **after** the M2M has already been rewritten, so `recipients` is always empty and no email is actually sent on update.

#### `PATCH /api/contacts/<pk>/`

| | |
|---|---|
| **View** | `ContactDetailView.patch` — `backend/contacts/views.py:635` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Same permission rules as `PUT`, but uses `CreateContactSerializer(..., partial=True)`. M2M fields are only touched when the key is **present** in the body (`if "teams" in data`, etc.), so a PATCH that omits them leaves them intact. Unlike `PUT`, no assignment email is queued and no attachment is accepted.

**Request body** (any subset of the create fields)

```json
{
  "title": "VP Engineering",
  "do_not_call": true,
  "tags": ["9a7f1c05-3e6b-4d2a-8f11-0c4b6d9e7a20"],
  "custom_fields": { "industry": "retail" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| any `CreateContactSerializer` field | see `POST /api/contacts/` | no | Partial update |
| `assigned_to` | array of uuid / `[{"id": uuid}]` / JSON-string | no | Present-and-empty (`[]`) clears assignees; absent leaves them unchanged |
| `teams` | array of uuid / `[{"id": uuid}]` / JSON-string | no | Same present/absent semantics |
| `tags` | array of uuid / `[{"id": uuid}]` / JSON-string | no | Same present/absent semantics |
| `custom_fields` | object / JSON-string | no | Merged with the stored dict |

**Response `200 OK`**

```json
{ "error": false, "message": "Contact Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"email": ["Contact already exists with this email"]}}` | Serializer invalid |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"industry": "must be one of ['retail', 'saas']"}}}` | Custom-field validation failed |
| `403 Forbidden` | `{"error": true, "errors": "User company does not match with header...."}` | Org mismatch guard |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin, not creator-profile, not assignee |
| `404 Not Found` | `{"detail": "No Contact matches the given query."}` | Unknown pk / other org |

#### `POST /api/contacts/<pk>/`

| | |
|---|---|
| **View** | `ContactDetailView.post` — `backend/contacts/views.py:566` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Adds a comment and/or an attachment to a contact, then returns the refreshed comment + attachment lists. Documented request serializer is `ContactDetailEditSwaggerSerializer` (`backend/contacts/serializer.py:123`). Unlike the other detail methods this one uses `Contact.objects.get(pk=pk)` **without** an org filter (`backend/contacts/views.py:569`) — cross-org isolation here relies on the DB row-level-security context set by `common/middleware/rls_context.py`, not on the view.

**Request body** (`multipart/form-data` or JSON)

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string(255) | no | Validated by `common.serializer.CommentSerializer` |
| `contact_attachment` | file | no | Read from `request.FILES`; stored as a generic `Attachments` row |

Caveat — the comment path is effectively inert: `CommentSerializer` is a `ModelSerializer` over the generic `Comment` model whose writable required fields include `object_id` and `org`, so a body of `{"comment": "…"}` fails `is_valid()` and the comment is **silently dropped while still returning 200**. If `object_id`/`org` were supplied, `comment_serializer.save(contact_id=…)` (`backend/contacts/views.py:585`) would raise `TypeError` because `Comment` has no `contact_id` field (it moved to a `ContentType` generic FK).

**Response `200 OK`**

```json
{
  "contact_obj": { "id": "3f9a1c2e-…", "first_name": "Alice", "…": "full ContactSerializer payload" },
  "attachments": [
    {
      "id": "0c9e8d7b-…",
      "created_by": "b21f8d3a-…",
      "file_name": "proposal.pdf",
      "created_at": "2026-07-21T14:30:00Z",
      "file_path": "/media/attachments/2026/07/proposal.pdf",
      "content_type": "contact",
      "object_id": "3f9a1c2e-…",
      "org": "1c2d3e4f-…"
    }
  ],
  "comments": [
    {
      "id": "aa11bb22-…",
      "comment": "Called and left a voicemail",
      "commented_on": "2026-07-24T10:05:00Z",
      "commented_by": { "id": "8c1e0f44-…", "user_details": { "email": "sam@acme.test", "profile_pic": null } },
      "content_type": "contact",
      "object_id": "3f9a1c2e-…",
      "org": "1c2d3e4f-…",
      "is_internal": false
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator-profile nor an assignee |
| `500` | — | `Contact.DoesNotExist` for an unknown pk is not caught (no `get_object_or_404` here) |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures |

#### `DELETE /api/contacts/<pk>/`

| | |
|---|---|
| **View** | `ContactDetailView.delete` — `backend/contacts/views.py:525` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete. Allowed for org admins (`role == "ADMIN"` or `is_admin`) or the creating user (`request.profile.user == contact.created_by`).

**Response `200 OK`**

```json
{ "error": false, "message": "Contact Deleted Successfully." }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Org mismatch guard |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Non-admin who did not create the contact |
| `404 Not Found` | `{"detail": "No Contact matches the given query."}` | Unknown pk / other org |

### Contact comments

`ContactCommentView` (`backend/contacts/views.py:745`) operates on a `Comment` by its own pk, scoped with `Comment.objects.get(pk=pk, org=request.profile.org)`. It implements `PUT`, `PATCH` and `DELETE` — there is **no** `GET` and **no** `POST` (comments are created through `POST /api/contacts/<pk>/`).

#### `PUT /api/contacts/comment/<pk>/`

| | |
|---|---|
| **View** | `ContactCommentView.put` — `backend/contacts/views.py:766` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Allowed for org admins or the comment's author (`request.profile == comment.commented_by`). Documented request serializer is `ContactCommentEditSwaggerSerializer` (just `comment`), but the view actually runs the full `CommentSerializer` **non-partially**, so `object_id` and `org` are also required by validation.

**Request body**

```json
{
  "comment": "Left a second voicemail",
  "object_id": "3f9a1c2e-6b0d-4f21-9a3c-8e1d5b7c0a11",
  "org": "1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
  "is_internal": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string(255) | **yes** | The only field the endpoint is meant to change |
| `object_id` | uuid | **yes** | Required by `CommentSerializer` in non-partial mode |
| `org` | uuid | **yes** | Required by `CommentSerializer` in non-partial mode |
| `is_internal` | boolean | no | Defaults `false` |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["This field may not be blank."]}}` | `CommentSerializer` invalid (also fires when `object_id` / `org` are omitted) |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to edit this Comment"}` | Caller is not an admin and not the comment's author |
| `500` | — | `Comment.DoesNotExist` is not caught for an unknown pk or a comment in another org |

#### `PATCH /api/contacts/comment/<pk>/`

| | |
|---|---|
| **View** | `ContactCommentView.patch` — `backend/contacts/views.py:808` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Same permission rules as `PUT`, but `CommentSerializer(..., partial=True)`, so `{"comment": "…"}` alone is sufficient.

**Request body**

```json
{ "comment": "Updated note after the call" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string(255) | no | Partial update |
| `is_internal` | boolean | no | Partial update |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | Serializer invalid |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to edit this Comment"}` | Not an admin and not the author |
| `500` | — | Unknown pk / other-org comment (`Comment.DoesNotExist` uncaught) |

#### `DELETE /api/contacts/comment/<pk>/`

| | |
|---|---|
| **View** | `ContactCommentView.delete` — `backend/contacts/views.py:849` |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action"}` | Not an admin and not the comment's author |
| `500` | — | Unknown pk / other-org comment (`Comment.DoesNotExist` uncaught) |

### Contact attachments

#### `DELETE /api/contacts/attachment/<pk>/`

| | |
|---|---|
| **View** | `ContactAttachmentView.delete` — `backend/contacts/views.py:887` (class at `backend/contacts/views.py:870`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

The only method on this view — no `GET`, `POST`, `PUT` or `PATCH`. Attachments are created through `POST /api/contacts/` or `POST /api/contacts/<pk>/`. Lookup is `Attachments.objects.get(pk=pk)` with **no** org filter (`backend/contacts/views.py:888`); tenant isolation depends on the RLS middleware. Allowed for org admins or the uploader (`request.profile == attachment.created_by` — note `created_by` is a `User`, so the equality only holds for admins in practice).

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to delete this Attachment"}` | Not an admin and not the uploader |
| `500` | — | `Attachments.DoesNotExist` for an unknown pk is not caught |
| `401 / 403` | `{"detail": "…"}` | Auth / `HasOrgContext` failures |


---

## Leads (`/api/leads/`)

**URLconf:** `backend/leads/urls.py` · **Namespace:** `api_leads`

The leads app exposes 13 URL patterns covering lead CRUD, CSV bulk import, an unauthenticated "lead from website" webhook, comment/attachment sub-resources, and a full Kanban subsystem (boards, pipelines, stages, drag-and-drop moves). All views are plain `APIView` subclasses (no ViewSets/routers), so only the HTTP methods explicitly defined on each class are available. Except for `CreateLeadFromSite`, every view declares `permission_classes = (IsAuthenticated, HasOrgContext)`; authentication uses the project-wide DRF defaults (`common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.authentication.JWTAuthentication`, `common.external_auth.APIKeyAuthentication`). **Organization scoping is not taken from an `org` request header** — `backend/common/middleware/get_company.py` resolves `request.profile` / `request.org` from the signed JWT's `org_id` claim (or from a PAT, or from a `Token: <org_api_key>` header). The `org` header still appears in `backend/leads/swagger_params.py` and therefore in the generated OpenAPI schema, but no code reads it. `common.middleware.rls_context.RequireOrgContext` runs globally and returns `403 {"detail": "Organization context is required. Please login again."}` for **any** `/api/leads/...` path (including `create-from-site/`) when org context could not be established. Non-ADMIN, non-superuser profiles are additionally restricted to leads they created or are assigned to; pipeline/stage mutation is ADMIN-only.

### Lead capture (external)

#### `POST /api/leads/create-from-site/`

| | |
|---|---|
| **View** | `CreateLeadFromSite` — `backend/leads/views/lead_interactions.py:224` |
| **URL name** | `api_leads:create_lead_from_site` |
| **Auth** | No `permission_classes` on the view → DRF default (`AllowAny`). Authorization is the `apikey` field in the body, matched against `common.models.APISettings.apikey`. |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body**

```json
{
  "apikey": "1f4c2a90b7e34d5f8c1a6b2d9e0f3a7c",
  "title": "Mr",
  "first_name": "Amara",
  "last_name": "Okafor",
  "phone": "+1-415-555-0142",
  "email": "amara.okafor@northwind.example",
  "message": "Interested in the enterprise plan"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `apikey` | string | yes | Looked up via `APISettings.objects.filter(apikey=...).first()`. Determines `created_by` (`api_setting.created_by`) and `org` (`api_setting.org`). |
| `email` | string | yes | If absent the view returns 400 even with a valid apikey. Written to `Lead.email` and to the auto-created `Contact.email`. |
| `title` | string | no | Read from `params.get("title")` but stored on `Lead.salutation` (kept for backwards compatibility). |
| `first_name` | string | no | |
| `last_name` | string | no | |
| `phone` | string | no | |
| `message` | string | no | Stored in `Lead.description` and `Contact.description`. |

Server-set values not accepted from the body: `status="assigned"`, `source=api_setting.website`, `is_active=True`, `created_by=api_setting.created_by`, `org=api_setting.org`. The lead is assigned to `api_setting.created_by`, `send_lead_assigned_emails.delay(...)` is queued, and a matching `Contact` is created and linked (contact creation failures are swallowed). Note `CreateLeadFromSiteSwaggerSerializer` (`backend/leads/serializer.py:189`) advertises `source` and `description`, but the view ignores those keys and reads `message` instead — the serializer is documentation-only and is never used for validation.

**Response `200 OK`**

```json
{ "error": false, "message": "Lead Created sucessfully." }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "message": "You don't have permission, please contact the admin!."}` | No `APISettings` row matches `apikey`. |
| `400 Bad Request` | `{"error": true, "message": "Invalid data"}` | `email` missing from the body. |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `RequireOrgContext` middleware — no org context on the request. |

---

### Lead collection

#### `GET /api/leads/`

| | |
|---|---|
| **View** | `LeadListView` — `backend/leads/views/lead_views.py:46` (method at `:207`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Base queryset is `Lead.objects.filter(org=request.profile.org).exclude(status="converted")` ordered by `-id`. Non-ADMIN, non-superuser profiles are further narrowed to `assigned_to=me OR created_by=my user`. The result set is split into two independently paginated buckets — `open_leads` (everything except `status="closed"`) and `close_leads` (`status="closed"`) — via `LimitOffsetPagination`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | `LimitOffsetPagination` page size (project default `PAGE_SIZE = 10`). |
| `offset` | int | no | `LimitOffsetPagination` offset; also drives the reported `page_number`. |
| `name` | string | no | Matches `first_name__icontains` **AND** `last_name__icontains` with the same value (both must match). |
| `salutation` | string | no | `salutation__icontains`. |
| `source` | string | no | Exact match on `source` (`call`, `email`, `existing customer`, `partner`, `public relations`, `compaign`, `other`). |
| `assigned_to` | string (repeatable) | no | Read with `params.getlist("assigned_to")` → `assigned_to__id__in`. Repeat the key for multiple profile IDs. |
| `status` | string | no | Exact match (`assigned`, `in process`, `converted`, `recycled`, `closed`). |
| `tags` | string (repeatable) | no | `params.getlist("tags")` → `tags__id__in`. |
| `city` | string | no | `city__icontains`. |
| `email` | string | no | `email__icontains`. |
| `rating` | string | no | Exact match (`HOT`, `WARM`, `COLD`). |
| `search` | string | no | OR across `first_name`, `last_name`, `company_name`, `email` (all `icontains`). |
| `created_at__gte` | date/datetime | no | |
| `created_at__lte` | date/datetime | no | |
| `close_date__gte` | date | no | |
| `close_date__lte` | date | no | |
| `cf_<key>` | string | no | Any param prefixed `cf_` filters the `custom_fields` JSONB: `custom_fields__contains={"<key>": "<value>"}`. E.g. `?cf_territory=EMEA`. |

`swagger_params.lead_list_get_params` also declares a `title` query parameter, but the view never reads `title` — use `name` or `search`.

**Response `200 OK`**

```json
{
  "per_page": 10,
  "page_number": [1],
  "open_leads": {
    "leads_count": 42,
    "open_leads": [
      {
        "id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f",
        "title": "Enterprise Deal",
        "salutation": "Ms",
        "first_name": "Amara",
        "last_name": "Okafor",
        "email": "amara.okafor@northwind.example",
        "phone": "+1-415-555-0142",
        "job_title": "VP of Sales",
        "website": "https://northwind.example",
        "linkedin_url": "https://linkedin.com/in/amaraokafor",
        "status": "in process",
        "source": "email",
        "industry": "COMPUTER",
        "rating": "HOT",
        "opportunity_amount": "45000.00",
        "currency": "USD",
        "probability": 40,
        "close_date": "2026-09-30",
        "address_line": "500 Market St",
        "city": "San Francisco",
        "state": "CA",
        "postcode": "94105",
        "country": "US",
        "assigned_to": [
          {
            "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9",
            "user_details": {
              "email": "sales.rep@example.com",
              "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f",
              "name": "Sales Rep",
              "is_active": true,
              "profile_pic": null,
              "last_login": "2026-07-24T09:12:33Z"
            },
            "role": "USER",
            "address": null,
            "has_marketing_access": false,
            "has_sales_access": true,
            "phone": "+1-415-555-0100",
            "date_of_joining": "2025-01-15",
            "is_active": true,
            "created_at": "2025-01-15T10:00:00Z"
          }
        ],
        "teams": [],
        "last_contacted": "2026-07-10",
        "next_follow_up": "2026-07-28",
        "description": "Interested in the enterprise plan",
        "contacts": [],
        "lead_attachment": [],
        "lead_comments": [],
        "tags": [
          {
            "id": "3a2b1c0d-4e5f-6a7b-8c9d-0e1f2a3b4c5d",
            "name": "priority",
            "slug": "priority",
            "color": "#EF4444",
            "description": "High priority lead",
            "is_active": true,
            "created_at": "2025-03-02T08:30:00Z"
          }
        ],
        "created_by": {
          "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f",
          "email": "admin@example.com",
          "name": "Org Admin",
          "profile_pic": null
        },
        "created_at": "2026-06-01T12:00:00Z",
        "updated_at": "2026-07-20T15:45:00Z",
        "is_active": true,
        "company_name": "Northwind Traders",
        "stage": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
        "kanban_order": "2000.000000",
        "custom_fields": { "territory": "EMEA" }
      }
    ],
    "offset": 32
  },
  "close_leads": {
    "leads_count": 5,
    "close_leads": [],
    "offset": 0
  },
  "contacts": [
    { "id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d", "first_name": "Devi" }
  ],
  "status": [["assigned", "Assigned"], ["in process", "In Process"], ["converted", "Converted"], ["recycled", "Recycled"], ["closed", "Closed"]],
  "source": [["call", "Call"], ["email", "Email"], ["existing customer", "Existing Customer"], ["partner", "Partner"], ["public relations", "Public Relations"], ["compaign", "Campaign"], ["other", "Other"]],
  "tags": [
    { "id": "3a2b1c0d-4e5f-6a7b-8c9d-0e1f2a3b4c5d", "name": "priority", "slug": "priority", "color": "#EF4444", "description": "High priority lead", "is_active": true, "created_at": "2025-03-02T08:30:00Z" }
  ],
  "users": [
    { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "user__email": "sales.rep@example.com" }
  ],
  "countries": [["GB", "United Kingdom"], ["US", "United States"]],
  "industries": [["ADVERTISING", "ADVERTISING"], ["COMPUTER", "COMPUTER"]]
}
```

`page_number` is emitted as a 1-tuple because of a trailing comma in the view (`page_number = (int(self.offset / 10) + 1,)`), so it serializes as a single-element array. `offset` inside each bucket is `null` once the last page has been reached. `contacts` and `users` are raw `.values()` dicts, hence the `user__email` key.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | Missing/invalid credentials. |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `RequireOrgContext` middleware or `HasOrgContext` permission. |

---

#### `POST /api/leads/`

| | |
|---|---|
| **View** | `LeadListView` — `backend/leads/views/lead_views.py:46` (method at `:234`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `LeadCreateSerializer` (`backend/leads/serializer.py:80`). `first_name`, `last_name` and `salutation` are forced optional; `email` becomes **required** when `status == "converted"`. M2M relations (`tags`, `contacts`, `teams`, `assigned_to`) are *not* serializer fields — the view reads them straight off `request.data` after `serializer.save()`. Accepts `multipart/form-data` so that a single `lead_attachment` file can ride along; in that mode `teams` / `assigned_to` may be sent as JSON-encoded strings, and each list element may be either a bare ID or an object with an `id` key.

**Request body**

```json
{
  "title": "Enterprise Deal",
  "salutation": "Ms",
  "first_name": "Amara",
  "last_name": "Okafor",
  "email": "amara.okafor@northwind.example",
  "phone": "+1-415-555-0142",
  "job_title": "VP of Sales",
  "website": "https://northwind.example",
  "linkedin_url": "https://linkedin.com/in/amaraokafor",
  "status": "assigned",
  "source": "email",
  "industry": "COMPUTER",
  "rating": "HOT",
  "opportunity_amount": "45000.00",
  "currency": "USD",
  "probability": 40,
  "close_date": "2026-09-30",
  "address_line": "500 Market St",
  "city": "San Francisco",
  "state": "CA",
  "postcode": "94105",
  "country": "US",
  "last_contacted": "2026-07-10",
  "next_follow_up": "2026-07-28",
  "description": "Interested in the enterprise plan",
  "company_name": "Northwind Traders",
  "is_active": true,
  "custom_fields": { "territory": "EMEA" },
  "tags": ["3a2b1c0d-4e5f-6a7b-8c9d-0e1f2a3b4c5d"],
  "contacts": ["1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d"],
  "teams": ["5e4d3c2b-1a09-8f7e-6d5c-4b3a29187060"],
  "assigned_to": ["b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | no | Lead subject, max 255. |
| `salutation` | string | no | Max 64. |
| `first_name` | string | no | Explicitly made optional in `LeadCreateSerializer.__init__`. |
| `last_name` | string | no | Explicitly made optional. |
| `email` | email | conditional | Required only when `status == "converted"`. Case-insensitively unique per org (`unique_lead_email_per_org`). |
| `phone` | string | no | Validated by `common.validators.flexible_phone_validator`. |
| `job_title` | string | no | |
| `website` | string | no | Plain `CharField`, not a URL field. |
| `linkedin_url` | url | no | |
| `status` | choice | no | `assigned` / `in process` / `converted` / `recycled` / `closed`. Sending `converted` triggers the conversion flow. |
| `source` | choice | no | `call` / `email` / `existing customer` / `partner` / `public relations` / `compaign` / `other`. |
| `industry` | choice | no | `common.utils.INDCHOICES`. |
| `rating` | choice | no | `HOT` / `WARM` / `COLD`. |
| `opportunity_amount` | decimal(12,2) | no | Nullable; DB check constraint requires `>= 0`. |
| `currency` | choice(3) | no | `common.utils.CURRENCY_CODES`. Defaults to `org.default_currency` when omitted but `opportunity_amount` is present. |
| `probability` | int | no | `max_value=100`, nullable; DB check constraint `0 <= probability <= 100`. |
| `close_date` | date | no | Nullable. |
| `address_line`, `city`, `state`, `postcode` | string | no | |
| `country` | choice(3) | no | `common.utils.COUNTRIES`. |
| `last_contacted`, `next_follow_up` | date | no | |
| `description` | text | no | |
| `company_name` | string | no | Used as the Account name on conversion. |
| `is_active` | bool | no | Defaults to `true`. |
| `custom_fields` | object *or* JSON string | no | Validated by `common.custom_fields.validate_payload("Lead", …, org)`. Unknown keys are silently dropped. |
| `tags` | array&lt;uuid&gt; | no | Not a serializer field; filtered to `is_active=True` tags in the caller's org. |
| `contacts` | array&lt;uuid&gt; | no | Not a serializer field; filtered to the caller's org. |
| `teams` | array&lt;uuid&gt; or array&lt;{id}&gt; or JSON string | no | Not a serializer field. |
| `assigned_to` | array&lt;uuid&gt; or array&lt;{id}&gt; or JSON string | no | Profile IDs. Triggers `send_email_to_assigned_user.delay(...)`. |
| `lead_attachment` | file (multipart) | no | Read from `request.FILES`; creates an `Attachments` row bound to the lead. |

Server-set: `created_by = request.profile.user`, `org = request.profile.org`.

**Response `200 OK`** — normal create

```json
{ "error": false, "message": "Lead Created Successfully" }
```

**Response `200 OK`** — when `status == "converted"` (runs `leads.services.convert_lead_to_account`, creating an Account, a Contact when the lead has an email, and an Opportunity in stage `QUALIFICATION`)

```json
{
  "error": false,
  "message": "Lead Converted Successfully",
  "account_id": "8b7a6959-4837-2615-0403-f2e1d0c9b8a7",
  "contact_id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d",
  "opportunity_id": "7c6b5a49-3827-1605-f4e3-d2c1b0a99887"
}
```

`contact_id` is `null` when the lead has no email; `opportunity_id` is `null` when the lead has no `opportunity_amount`, `first_name` or `company_name`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"email": ["This field is required."]}}` | Serializer validation failure (shape mirrors DRF field errors). |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"territory": "must be one of: EMEA, AMER"}}}` | `validate_custom_fields_payload` rejected a value. |
| `400 Bad Request` | `{"error": true, "errors": {"email": ["A lead with this email already exists in your organization."]}}` | `IntegrityError` mentioning `email` (unique-per-org constraint). |
| `400 Bad Request` | `{"error": true, "errors": "A lead with these details already exists."}` | Any other `IntegrityError`. |
| `401 / 403` | DRF default bodies | Auth / org-context failures. |

---

#### `POST /api/leads/upload/`

| | |
|---|---|
| **View** | `LeadUploadView` — `backend/leads/views/lead_interactions.py:22` (method at `:40`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`multipart/form-data` only — the view builds a Django form from `request.POST` / `request.FILES`, not a DRF serializer. Parsing/validation happens in `LeadListForm` (`backend/leads/forms.py:67`): the CSV must have a header row containing a `title` column, and at least one valid data row. Rows are then handed to the Celery task `create_lead_from_file.delay(validated_rows, invalid_rows, profile_id, host, org_id)`, so lead creation is asynchronous and the 200 response does **not** mean the rows landed.

**Request body** (`multipart/form-data`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `leads_file` | file (`.csv`) | yes | Decoded as `iso-8859-1`. Header row is lower-cased; `title` is the only required header. Rows with an empty `title` go to `invalid_rows`. |

**Response `200 OK`**

```json
{ "error": false, "message": "Leads created Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"leads_file": ["This field is required."]}}` | No file supplied. |
| `400 Bad Request` | `{"error": true, "errors": {"leads_file": ["Missing headers: title"]}}` | CSV header row lacks `title`. |
| `400 Bad Request` | `{"error": true, "errors": {"leads_file": ["Not a valid CSV file"]}}` | File could not be parsed as CSV. |
| `400 Bad Request` | `{"error": true, "errors": {"leads_file": ["All the leads in the file are invalid."]}}` | Zero valid rows. |
| `401 / 403` | DRF default bodies | Auth / org-context failures. |

---

### Lead detail

#### `GET /api/leads/<pk>/`

| | |
|---|---|
| **View** | `LeadDetailView` — `backend/leads/views/lead_views.py:373` (method at `:515`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`get_object` is `get_object_or_404(Lead, id=pk, org=request.profile.org)`, so cross-org IDs 404. The response bundles the lead with its comments, attachments, mention candidates, assignable users, the org's teams, choice lists, and the org's active `Lead` custom-field definitions — enough to render the whole detail/edit screen in one round trip.

**Response `200 OK`**

```json
{
  "lead_obj": {
    "id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f",
    "title": "Enterprise Deal",
    "salutation": "Ms",
    "first_name": "Amara",
    "last_name": "Okafor",
    "email": "amara.okafor@northwind.example",
    "phone": "+1-415-555-0142",
    "job_title": "VP of Sales",
    "website": "https://northwind.example",
    "linkedin_url": "https://linkedin.com/in/amaraokafor",
    "status": "in process",
    "source": "email",
    "industry": "COMPUTER",
    "rating": "HOT",
    "opportunity_amount": "45000.00",
    "currency": "USD",
    "probability": 40,
    "close_date": "2026-09-30",
    "address_line": "500 Market St",
    "city": "San Francisco",
    "state": "CA",
    "postcode": "94105",
    "country": "US",
    "assigned_to": [ { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "user_details": { "email": "sales.rep@example.com", "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "name": "Sales Rep", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:33Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+1-415-555-0100", "date_of_joining": "2025-01-15", "is_active": true, "created_at": "2025-01-15T10:00:00Z" } ],
    "teams": [],
    "last_contacted": "2026-07-10",
    "next_follow_up": "2026-07-28",
    "description": "Interested in the enterprise plan",
    "contacts": [],
    "lead_attachment": [],
    "lead_comments": [],
    "tags": [],
    "created_by": { "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "email": "admin@example.com", "name": "Org Admin", "profile_pic": null },
    "created_at": "2026-06-01T12:00:00Z",
    "updated_at": "2026-07-20T15:45:00Z",
    "is_active": true,
    "company_name": "Northwind Traders",
    "stage": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
    "kanban_order": "2000.000000",
    "custom_fields": { "territory": "EMEA" }
  },
  "attachments": [
    {
      "id": "aa11bb22-cc33-dd44-ee55-ff6677889900",
      "created_by": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f",
      "file_name": "proposal.pdf",
      "created_at": "2026-07-02T09:00:00Z",
      "file_path": "/media/attachments/proposal.pdf",
      "content_type": "lead",
      "object_id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f",
      "org": "2b3c4d5e-6f70-8192-a3b4-c5d6e7f80912"
    }
  ],
  "comments": [
    {
      "id": "cc11dd22-ee33-ff44-0055-667788990011",
      "comment": "Left a voicemail, following up Friday.",
      "commented_on": "2026-07-15T11:20:00Z",
      "commented_by": {
        "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9",
        "user_details": { "email": "sales.rep@example.com", "profile_pic": null }
      }
    }
  ],
  "users_mention": [ { "user__email": "sales.rep@example.com" } ],
  "assigned_data": [ { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "name": "sales.rep@example.com" } ],
  "users": [ { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "user_details": { "email": "sales.rep@example.com", "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "name": "Sales Rep", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:33Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+1-415-555-0100", "date_of_joining": "2025-01-15", "is_active": true, "created_at": "2025-01-15T10:00:00Z" } ],
  "users_excluding_team": [],
  "source": [["call", "Call"], ["email", "Email"], ["existing customer", "Existing Customer"], ["partner", "Partner"], ["public relations", "Public Relations"], ["compaign", "Campaign"], ["other", "Other"]],
  "status": [["assigned", "Assigned"], ["in process", "In Process"], ["converted", "Converted"], ["recycled", "Recycled"], ["closed", "Closed"]],
  "teams": [
    { "id": "5e4d3c2b-1a09-8f7e-6d5c-4b3a29187060", "name": "West Coast", "description": "West coast sellers", "users": [], "created_at": "2025-02-01T08:00:00Z", "created_by": { "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "email": "admin@example.com", "name": "Org Admin", "profile_pic": null } }
  ],
  "countries": [["GB", "United Kingdom"], ["US", "United States"]],
  "custom_field_definitions": [
    {
      "id": "dd11ee22-ff33-0044-1155-667788990022",
      "target_model": "Lead",
      "key": "territory",
      "label": "Territory",
      "field_type": "dropdown",
      "options": ["EMEA", "AMER", "APAC"],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2025-05-01T10:00:00Z",
      "updated_at": "2025-05-01T10:00:00Z"
    }
  ]
}
```

`users_mention` shape varies with the caller: ADMIN/superuser gets `[{"user__email": ...}]`, the lead's creator gets `[{"user__email": ...}]` for each assignee, and any other viewer gets `[{"username": "<creator username>"}]`. `custom_field_definitions` is returned by the view but is not listed in its `@extend_schema` response, so it is absent from the generated OpenAPI schema.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "No Lead matches the given query."}` | Unknown `pk` or lead belongs to another org. |
| `401 / 403` | DRF default bodies | Auth / org-context failures. |

Known quirk: the non-ADMIN access check inside `get_context_data` builds a `Response(...)` object and `get()` then wraps it in another `Response`, so a denied non-ADMIN viewer does not receive a clean `403` — the nested response fails to render. The first of the two checks also appends `request.profile.user` (a `User`) to a list of profile IDs, so lead creators who are not also assignees hit that branch.

---

#### `POST /api/leads/<pk>/`

| | |
|---|---|
| **View** | `LeadDetailView` — `backend/leads/views/lead_views.py:373` (method at `:536`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Despite living on the detail URL, `POST` does **not** create or replace a lead — it appends a comment and (optionally) an attachment, then returns the refreshed comment/attachment lists. The attachment is only saved when a non-empty `comment` is also present, because the `request.FILES` branch is nested inside `if params.get("comment")`.

**Request body** (`multipart/form-data` when sending a file)

```json
{ "comment": "Left a voicemail, following up Friday." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string | yes in practice | Max 255 (`Comment.comment`). If omitted, nothing is written and the view simply returns the current lists. |
| `lead_attachment` | file | no | Only persisted when `comment` is also present. |

**Response `200 OK`**

```json
{
  "lead_obj": { "id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f", "title": "Enterprise Deal", "status": "in process", "…": "full LeadSerializer payload as in GET" },
  "attachments": [
    { "id": "aa11bb22-cc33-dd44-ee55-ff6677889900", "created_by": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "file_name": "proposal.pdf", "created_at": "2026-07-02T09:00:00Z", "file_path": "/media/attachments/proposal.pdf", "content_type": "lead", "object_id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f", "org": "2b3c4d5e-6f70-8192-a3b4-c5d6e7f80912" }
  ],
  "comments": [
    { "id": "cc11dd22-ee33-ff44-0055-667788990011", "comment": "Left a voicemail, following up Friday.", "commented_on": "2026-07-15T11:20:00Z", "commented_by": { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "user_details": { "email": "sales.rep@example.com", "profile_pic": null } } }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Lead's org differs from the caller's org. |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-ADMIN, non-superuser who neither created the lead nor is assigned to it. |
| `500` | Django exception | Unknown `pk` — this method uses `Lead.objects.get(pk=pk)` (unguarded) rather than `get_object_or_404`. |

---

#### `PUT /api/leads/<pk>/`

| | |
|---|---|
| **View** | `LeadDetailView` — `backend/leads/views/lead_views.py:373` (method at `:621`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full update via `LeadCreateSerializer(instance=…)` (not partial). All four M2M sets — `tags`, `contacts`, `teams`, `assigned_to` — are **cleared unconditionally** and re-added from the body, so omitting a key wipes that relation. `custom_fields` is only touched when the key is present in the body, and merges with existing values (`existing=` is passed to the validator). Newly-added assignees (set difference against the previous assignees) get `send_email_to_assigned_user.delay(...)`. Note this method performs **no** creator/assignee permission check — only the org match — unlike `POST` and `PATCH`.

**Request body** — same field set as `POST /api/leads/` (see that table). Example:

```json
{
  "title": "Enterprise Deal — renewal",
  "first_name": "Amara",
  "last_name": "Okafor",
  "email": "amara.okafor@northwind.example",
  "status": "in process",
  "source": "email",
  "rating": "WARM",
  "opportunity_amount": "52000.00",
  "currency": "USD",
  "probability": 60,
  "close_date": "2026-10-31",
  "company_name": "Northwind Traders",
  "custom_fields": { "territory": "AMER" },
  "tags": ["3a2b1c0d-4e5f-6a7b-8c9d-0e1f2a3b4c5d"],
  "contacts": ["1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d"],
  "teams": [{ "id": "5e4d3c2b-1a09-8f7e-6d5c-4b3a29187060" }],
  "assigned_to": [{ "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9" }]
}
```

**Response `200 OK`**

```json
{ "error": false, "message": "Lead updated Successfully" }
```

**Response `200 OK`** — when `status == "converted"`

```json
{
  "error": false,
  "message": "Lead Converted Successfully",
  "account_id": "8b7a6959-4837-2615-0403-f2e1d0c9b8a7",
  "contact_id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d",
  "opportunity_id": "7c6b5a49-3827-1605-f4e3-d2c1b0a99887"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company does not match with header...."}` | Lead's org differs from the caller's org. |
| `400 Bad Request` | `{"error": true, "errors": {"email": ["This field is required."]}}` | Serializer validation failure (e.g. `status="converted"` without `email`). |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"territory": "…"}}}` | Custom-field validation failure. |
| `404 Not Found` | `{"detail": "No Lead matches the given query."}` | Unknown `pk` / other org. |

---

#### `PATCH /api/leads/<pk>/`

| | |
|---|---|
| **View** | `LeadDetailView` — `backend/leads/views/lead_views.py:373` (method at `:795`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update (`LeadCreateSerializer(..., partial=True)`). Unlike `PUT`, each M2M set is only cleared/rewritten when its key is **present** in the body. If `status == "converted"` **or** a truthy `is_converted` is sent, the view short-circuits: it persists `custom_fields` first (if supplied), runs `convert_lead_to_account`, emails all assignees, and returns the conversion payload — no other field in the body is applied on that path.

**Request body** — any subset of the `POST /api/leads/` fields, plus:

```json
{ "status": "converted" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| *(any `POST` field)* | — | no | Applied partially. |
| `is_converted` | bool | no | Not a model field; any truthy value triggers the same conversion branch as `status: "converted"`. |
| `tags` / `contacts` / `teams` / `assigned_to` | array&lt;uuid&gt; or array&lt;{id}&gt; or JSON string | no | Cleared then re-added only when the key is present; sending `[]` clears the relation. |
| `custom_fields` | object or JSON string | no | Merged with the stored value. |

**Response `200 OK`**

```json
{ "error": false, "message": "Lead updated Successfully" }
```

**Response `200 OK`** — conversion branch

```json
{
  "error": false,
  "message": "Lead Converted Successfully",
  "account_id": "8b7a6959-4837-2615-0403-f2e1d0c9b8a7",
  "contact_id": "1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d",
  "opportunity_id": "7c6b5a49-3827-1605-f4e3-d2c1b0a99887"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company does not match with header...."}` | Lead's org differs from the caller's org. |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-ADMIN, non-superuser who neither created the lead nor is assigned to it. |
| `400 Bad Request` | `{"error": true, "errors": {"probability": ["Ensure this value is less than or equal to 100."]}}` | Serializer validation failure. |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"territory": "…"}}}` | Custom-field validation failure. |
| `404 Not Found` | `{"detail": "No Lead matches the given query."}` | Unknown `pk` / other org. |

---

#### `DELETE /api/leads/<pk>/`

| | |
|---|---|
| **View** | `LeadDetailView` — `backend/leads/views/lead_views.py:373` (method at `:1009`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete. Allowed for org ADMINs, superusers, or the lead's creator.

**Response `200 OK`**

```json
{ "error": false, "message": "Lead deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "you don't have permission to delete this lead"}` | Caller is not ADMIN/superuser/creator. |
| `404 Not Found` | `{"detail": "No Lead matches the given query."}` | Unknown `pk` / other org. |

---

### Kanban board

#### `GET /api/leads/kanban/`

| | |
|---|---|
| **View** | `LeadKanbanView` — `backend/leads/views/kanban_views.py:29` (method at `:71`) |
| **URL name** | `api_leads:lead_kanban` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Two modes. Without `pipeline_id` the columns are the `LEAD_STATUS` values minus `converted` ("status mode"). With `pipeline_id` the columns are that pipeline's `LeadStage` rows ordered by `order`, and the lead queryset is narrowed to `stage__pipeline=<pipeline>`. In both modes the base queryset is `Lead.objects.filter(org=…, is_active=True).exclude(status="converted")`, non-ADMIN callers see only their created/assigned leads, and each column caps its embedded card list at **100** leads (`lead_count` is the true, uncapped count) ordered by `kanban_order, -created_at`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pipeline_id` | uuid | no | Switches to pipeline mode. Must be an active pipeline in the caller's org or the request 404s. |
| `assigned_to` | uuid | no | Single profile ID → `assigned_to__id`. |
| `rating` | string | no | `HOT` / `WARM` / `COLD`. |
| `search` | string | no | OR across `first_name`, `last_name`, `company_name`, `email`, `title` (all `icontains`). |
| `source` | string | no | Exact match; read by `_apply_filters` but not declared in the view's `@extend_schema`. |
| `created_at__gte` | datetime | no | Also undeclared in the schema. |
| `created_at__lte` | datetime | no | Also undeclared in the schema. |

**Response `200 OK`** — status mode

```json
{
  "mode": "status",
  "pipeline": null,
  "columns": [
    {
      "id": "assigned",
      "name": "Assigned",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "is_status_column": true,
      "wip_limit": null,
      "lead_count": 12,
      "leads": [
        {
          "id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f",
          "title": "Enterprise Deal",
          "full_name": "Ms Amara Okafor",
          "company_name": "Northwind Traders",
          "email": "amara.okafor@northwind.example",
          "rating": "HOT",
          "opportunity_amount": "45000.00",
          "currency": "USD",
          "status": "assigned",
          "stage": null,
          "kanban_order": "2000.000000",
          "next_follow_up": "2026-07-28",
          "is_follow_up_overdue": false,
          "assigned_to": [ { "id": "b71e6c02-9f4d-4a11-8c3e-77b0d2e1a4c9", "user_details": { "email": "sales.rep@example.com", "id": "0c9d8e7f-6a5b-4c3d-2e1f-0a9b8c7d6e5f", "name": "Sales Rep", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:33Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+1-415-555-0100", "date_of_joining": "2025-01-15", "is_active": true, "created_at": "2025-01-15T10:00:00Z" } ],
          "created_at": "2026-06-01T12:00:00Z"
        }
      ]
    },
    { "id": "in process", "name": "In Process", "order": 2, "color": "#F59E0B", "stage_type": "open", "is_status_column": true, "wip_limit": null, "lead_count": 7, "leads": [] },
    { "id": "recycled", "name": "Recycled", "order": 3, "color": "#F97316", "stage_type": "lost", "is_status_column": true, "wip_limit": null, "lead_count": 2, "leads": [] },
    { "id": "closed", "name": "Closed", "order": 4, "color": "#6B7280", "stage_type": "lost", "is_status_column": true, "wip_limit": null, "lead_count": 5, "leads": [] }
  ],
  "total_leads": 26
}
```

**Response `200 OK`** — pipeline mode (`?pipeline_id=…`)

```json
{
  "mode": "pipeline",
  "pipeline": {
    "id": "4c5d6e7f-8091-a2b3-c4d5-e6f708192a3b",
    "name": "Inbound Pipeline",
    "description": "Leads from the website",
    "is_default": true,
    "is_active": true,
    "stage_count": 6,
    "lead_count": 18,
    "created_at": "2026-01-10T09:00:00Z"
  },
  "columns": [
    {
      "id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
      "name": "Qualified",
      "order": 3,
      "color": "#F59E0B",
      "stage_type": "open",
      "wip_limit": 20,
      "win_probability": 25,
      "maps_to_status": "in process",
      "is_status_column": false,
      "lead_count": 4,
      "leads": []
    }
  ],
  "total_leads": 18
}
```

Status-mode columns carry `is_status_column: true` and no `win_probability` / `maps_to_status`; pipeline-mode columns carry those two extra keys and `is_status_column: false`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | `pipeline_id` unknown, inactive, or in another org. |
| `401 / 403` | DRF default bodies | Auth / org-context failures. |

---

#### `PATCH /api/leads/<pk>/move/`

| | |
|---|---|
| **View** | `LeadMoveView` — `backend/leads/views/kanban_views.py:208` (method at `:219`) |
| **URL name** | `api_leads:lead_move` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`PATCH` is the only method on this view. Wrapped in `@transaction.atomic`. Body is validated by `LeadMoveSerializer` (`backend/leads/serializer.py:330`), which requires **either** `stage_id` **or** `status`. Moving into a stage that declares `maps_to_status` also rewrites `Lead.status`; a stage with `win_probability` sets `Lead.probability` only when the lead's current probability is `0`. `kanban_order` is computed by `_calculate_order`: explicit `kanban_order` wins, otherwise the midpoint between `above_lead_id` and `below_lead_id` (or `above ± 1000` / `below - 1000`), otherwise `last_in_column + 1000`, otherwise `1000`.

**Request body**

```json
{
  "stage_id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
  "above_lead_id": "11223344-5566-7788-99aa-bbccddeeff00",
  "below_lead_id": "00ffeedd-ccbb-aa99-8877-665544332211"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_id` | uuid | conditional | Nullable — passing `null` detaches the lead from its pipeline stage. Required unless `status` is given. |
| `status` | choice | conditional | One of `assigned` / `in process` / `converted` / `recycled` / `closed`. Required unless `stage_id` is given (a `null` `stage_id` does **not** satisfy the "either/or" validator). |
| `kanban_order` | decimal(15,6) | no | Explicit position; bypasses the above/below computation. |
| `above_lead_id` | uuid | no | Insert immediately after this lead. |
| `below_lead_id` | uuid | no | Insert immediately before this lead. |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Lead moved successfully",
  "lead": {
    "id": "6d0d3f4a-1b2c-4d5e-9f60-0a1b2c3d4e5f",
    "title": "Enterprise Deal",
    "full_name": "Ms Amara Okafor",
    "company_name": "Northwind Traders",
    "email": "amara.okafor@northwind.example",
    "rating": "HOT",
    "opportunity_amount": "45000.00",
    "currency": "USD",
    "status": "in process",
    "stage": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
    "kanban_order": "2500.000000",
    "next_follow_up": "2026-07-28",
    "is_follow_up_overdue": false,
    "assigned_to": [],
    "created_at": "2026-06-01T12:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser who neither created the lead nor is assigned to it. |
| `400 Bad Request` | `{"error": true, "errors": {"non_field_errors": ["Either stage_id or status must be provided"]}}` | Serializer validation failure. |
| `400 Bad Request` | `{"error": "Stage 'Qualified' has reached its WIP limit of 20"}` | Target stage's `wip_limit` already met by other leads. |
| `404 Not Found` | `{"detail": "No Lead matches the given query."}` | Unknown lead `pk` / other org. |
| `404 Not Found` | `{"detail": "No LeadStage matches the given query."}` | `stage_id` unknown or in another org. |

---

### Pipelines

#### `GET /api/leads/pipelines/`

| | |
|---|---|
| **View** | `LeadPipelineListCreateView` — `backend/leads/views/kanban_views.py:362` (method at `:370`) |
| **URL name** | `api_leads:pipeline_list_create` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Lists `LeadPipeline.objects.filter(org=…, is_active=True)` using the lightweight `LeadPipelineListSerializer` (no nested stages). Unpaginated.

**Response `200 OK`**

```json
{
  "pipelines": [
    {
      "id": "4c5d6e7f-8091-a2b3-c4d5-e6f708192a3b",
      "name": "Inbound Pipeline",
      "description": "Leads from the website",
      "is_default": true,
      "is_active": true,
      "stage_count": 6,
      "lead_count": 18,
      "created_at": "2026-01-10T09:00:00Z"
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401 / 403` | DRF default bodies | Auth / org-context failures. |

---

#### `POST /api/leads/pipelines/`

| | |
|---|---|
| **View** | `LeadPipelineListCreateView` — `backend/leads/views/kanban_views.py:362` (method at `:382`) |
| **URL name** | `api_leads:pipeline_list_create` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `LeadPipelineSerializer`. Unless `create_default_stages` is explicitly `false`, six stages are created automatically: New (#3B82F6 → `assigned`), Contacted (#8B5CF6 → `in process`), Qualified (#F59E0B → `in process`, 25%), Proposal (#10B981 → `in process`, 50%), Won (#22C55E, `won` → `converted`, 100%), Lost (#EF4444, `lost` → `closed`).

**Request body**

```json
{
  "name": "Inbound Pipeline",
  "description": "Leads from the website",
  "is_default": true,
  "create_default_stages": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Max 255. |
| `description` | string | no | Nullable text. |
| `is_default` | bool | no | Defaults `false`. Only one default pipeline per org (`unique_default_pipeline_per_org`). |
| `is_active` | bool | no | Defaults `true`. |
| `create_default_stages` | bool | no | Not a model field — read straight off `request.data`, defaults to `true`. |

`org` and `created_by` are server-set (`org=request.profile.org`, `created_by=request.user`); `id`, `created_at`, `updated_at`, `stages`, `stage_count` and `lead_count` are read-only.

**Response `201 Created`**

```json
{
  "id": "4c5d6e7f-8091-a2b3-c4d5-e6f708192a3b",
  "name": "Inbound Pipeline",
  "description": "Leads from the website",
  "is_default": true,
  "is_active": true,
  "stages": [
    {
      "id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
      "name": "New",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "maps_to_status": "assigned",
      "win_probability": 0,
      "wip_limit": null,
      "lead_count": 0,
      "created_at": "2026-07-24T10:00:00Z",
      "updated_at": "2026-07-24T10:00:00Z"
    }
  ],
  "stage_count": 6,
  "lead_count": 0,
  "created_at": "2026-07-24T10:00:00Z",
  "updated_at": "2026-07-24T10:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Only admins can create pipelines"}` | Caller's profile role is not `ADMIN` and they are not a superuser. |
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure. |

---

#### `GET /api/leads/pipelines/<pk>/`

| | |
|---|---|
| **View** | `LeadPipelineDetailView` — `backend/leads/views/kanban_views.py:459` (method at `:468`) |
| **URL name** | `api_leads:pipeline_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`get_object_or_404(LeadPipeline, pk=pk, org=request.profile.org)` — note this does **not** filter on `is_active`, so soft-deleted pipelines are still retrievable by ID.

**Response `200 OK`**

```json
{
  "id": "4c5d6e7f-8091-a2b3-c4d5-e6f708192a3b",
  "name": "Inbound Pipeline",
  "description": "Leads from the website",
  "is_default": true,
  "is_active": true,
  "stages": [
    {
      "id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
      "name": "Qualified",
      "order": 3,
      "color": "#F59E0B",
      "stage_type": "open",
      "maps_to_status": "in process",
      "win_probability": 25,
      "wip_limit": 20,
      "lead_count": 4,
      "created_at": "2026-01-10T09:00:00Z",
      "updated_at": "2026-05-04T11:30:00Z"
    }
  ],
  "stage_count": 6,
  "lead_count": 18,
  "created_at": "2026-01-10T09:00:00Z",
  "updated_at": "2026-05-04T11:30:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | Unknown `pk` / other org. |

---

#### `PUT /api/leads/pipelines/<pk>/`

| | |
|---|---|
| **View** | `LeadPipelineDetailView` — `backend/leads/views/kanban_views.py:459` (method at `:478`) |
| **URL name** | `api_leads:pipeline_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Despite the `PUT` verb the serializer is instantiated with `partial=True`, so this behaves as a partial update — omitted fields are left untouched. `updated_by` is set to `request.user`. Stages cannot be edited here (`stages` is read-only); use the stage endpoints.

**Request body**

```json
{ "name": "Inbound Pipeline (2026)", "description": "Web + campaign leads", "is_default": false }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | Max 255. |
| `description` | string | no | |
| `is_default` | bool | no | Constrained to one default per org. |
| `is_active` | bool | no | |

**Response `200 OK`** — the full `LeadPipelineSerializer` payload (identical shape to `GET /api/leads/pipelines/<pk>/`).

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field may not be blank."]}}` | Serializer validation failure. |
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | Unknown `pk` / other org. |

---

#### `DELETE /api/leads/pipelines/<pk>/`

| | |
|---|---|
| **View** | `LeadPipelineDetailView` — `backend/leads/views/kanban_views.py:459` (method at `:498`) |
| **URL name** | `api_leads:pipeline_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Soft delete: sets `is_active = False` rather than removing the row. Refuses while any lead still sits in one of the pipeline's stages.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": "Cannot delete pipeline with 18 leads. Move leads first."}` | `Lead.objects.filter(stage__pipeline=pipeline).count() > 0`. |
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | Unknown `pk` / other org. |

---

### Stages

#### `POST /api/leads/pipelines/<pipeline_pk>/stages/`

| | |
|---|---|
| **View** | `LeadStageCreateView` — `backend/leads/views/kanban_views.py:522` (method at `:532`) |
| **URL name** | `api_leads:stage_create` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`POST` is the only method. `pipeline`, `org` and `created_by` are server-set from the URL and the request. Stage names are unique per pipeline (`unique_together = ("pipeline", "name")`).

**Request body**

```json
{
  "name": "Negotiation",
  "order": 5,
  "color": "#10B981",
  "stage_type": "open",
  "maps_to_status": "in process",
  "win_probability": 75,
  "wip_limit": 15
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Max 100; unique within the pipeline. |
| `order` | positive int | no | Defaults `0`; column ordering key. |
| `color` | string(7) | no | Hex colour, defaults `#6B7280`. |
| `stage_type` | choice | no | `open` / `won` / `lost`, defaults `open`. |
| `maps_to_status` | choice | no | `assigned` / `in process` / `converted` / `recycled` / `closed`. When set, moving a lead into this stage also rewrites `Lead.status`. |
| `win_probability` | int | no | Defaults `0`; applied to a lead entering the stage only when its `probability` is `0`. |
| `wip_limit` | positive int | no | Nullable = unlimited; enforced by `LeadMoveView`. |

`id`, `lead_count`, `created_at`, `updated_at` are read-only.

**Response `201 Created`**

```json
{
  "id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
  "name": "Negotiation",
  "order": 5,
  "color": "#10B981",
  "stage_type": "open",
  "maps_to_status": "in process",
  "win_probability": 75,
  "wip_limit": 15,
  "lead_count": 0,
  "created_at": "2026-07-24T10:05:00Z",
  "updated_at": "2026-07-24T10:05:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure. |
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | `pipeline_pk` unknown or in another org. |

---

#### `POST /api/leads/pipelines/<pipeline_pk>/stages/reorder/`

| | |
|---|---|
| **View** | `LeadStageReorderView` — `backend/leads/views/kanban_views.py:606` (method at `:619`) |
| **URL name** | `api_leads:stage_reorder` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`POST` is the only method; wrapped in `@transaction.atomic`. Read directly from `request.data` (no serializer instantiated). Each stage's `order` is set to its **zero-based index** in the submitted array. All submitted IDs must belong to `pipeline_pk`, and the count must match exactly — so a partial list is rejected.

**Request body**

```json
{
  "stage_ids": [
    "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
    "8e7d6c5b-4a39-2817-06f5-e4d3c2b1a099",
    "7d6c5b4a-3928-1706-f5e4-d3c2b1a09988"
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_ids` | array&lt;uuid&gt; | yes | Ordered list. Defaults to `[]` if omitted, which passes the count check and is a silent no-op. |

**Response `200 OK`**

```json
{ "message": "Stages reordered successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": "Invalid stage IDs provided"}` | One or more IDs don't belong to this pipeline (matched count ≠ submitted count). |
| `404 Not Found` | `{"detail": "No LeadPipeline matches the given query."}` | `pipeline_pk` unknown or in another org. |

---

#### `PUT /api/leads/stages/<pk>/`

| | |
|---|---|
| **View** | `LeadStageDetailView` — `backend/leads/views/kanban_views.py:553` (method at `:563`) |
| **URL name** | `api_leads:stage_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

As with the pipeline `PUT`, the serializer is created with `partial=True`, so omitted fields are preserved. `updated_by` is set to `request.user`. A stage cannot be moved to a different pipeline through this endpoint (`pipeline` is not a serializer field).

**Request body**

```json
{ "name": "Negotiation", "color": "#22C55E", "wip_limit": 10, "win_probability": 80 }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | Max 100; unique within the pipeline. |
| `order` | positive int | no | |
| `color` | string(7) | no | |
| `stage_type` | choice | no | `open` / `won` / `lost`. |
| `maps_to_status` | choice | no | `assigned` / `in process` / `converted` / `recycled` / `closed`. |
| `win_probability` | int | no | |
| `wip_limit` | positive int | no | `null` = unlimited. |

**Response `200 OK`**

```json
{
  "id": "9f8e7d6c-5b4a-3928-1706-f5e4d3c2b1a0",
  "name": "Negotiation",
  "order": 5,
  "color": "#22C55E",
  "stage_type": "open",
  "maps_to_status": "in process",
  "win_probability": 80,
  "wip_limit": 10,
  "lead_count": 4,
  "created_at": "2026-07-24T10:05:00Z",
  "updated_at": "2026-07-24T12:40:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": true, "errors": {"stage_type": ["\"archived\" is not a valid choice."]}}` | Serializer validation failure. |
| `404 Not Found` | `{"detail": "No LeadStage matches the given query."}` | Unknown `pk` / other org. |

---

#### `DELETE /api/leads/stages/<pk>/`

| | |
|---|---|
| **View** | `LeadStageDetailView` — `backend/leads/views/kanban_views.py:553` (method at `:583`) |
| **URL name** | `api_leads:stage_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) — **ADMIN role or superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete (unlike pipelines, which are soft-deleted). Refuses while any lead references the stage.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-ADMIN, non-superuser. |
| `400 Bad Request` | `{"error": "Cannot delete stage with 4 leads. Move leads first."}` | `stage.leads.count() > 0`. |
| `404 Not Found` | `{"detail": "No LeadStage matches the given query."}` | Unknown `pk` / other org. |

---

### Comments & attachments

#### `PUT /api/leads/comment/<pk>/`

| | |
|---|---|
| **View** | `LeadCommentView` — `backend/leads/views/lead_interactions.py:60` (method at `:81`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **Comment** ID, not the lead ID. Editable by org ADMINs, superusers, or the comment's author. Uses `LeadCommentSerializer`, whose only writable field is `comment` (`id`, `commented_on` and `commented_by` are read-only or auto).

**Request body**

```json
{ "comment": "Updated: voicemail returned, demo booked for Tuesday." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string | yes | Max 255. Non-partial update, so it must be present. |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action"}` | Caller is not ADMIN/superuser/author. |
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["This field is required."]}}` | Serializer validation failure. |
| `500` | Django exception | Unknown `pk` — `get_object` uses a bare `.objects.get(...)` and lets `Comment.DoesNotExist` propagate. |

---

#### `PATCH /api/leads/comment/<pk>/`

| | |
|---|---|
| **View** | `LeadCommentView` — `backend/leads/views/lead_interactions.py:60` (method at `:123`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Same permission rule as `PUT`; the only difference is `partial=True` and a different success message.

**Request body**

```json
{ "comment": "Demo booked for Tuesday." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string | no | Max 255. Sending an empty body is accepted and saves nothing. |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action"}` | Caller is not ADMIN/superuser/author. |
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | Serializer validation failure. |
| `500` | Django exception | Unknown `pk` (`Comment.DoesNotExist`). |

---

#### `DELETE /api/leads/comment/<pk>/`

| | |
|---|---|
| **View** | `LeadCommentView` — `backend/leads/views/lead_interactions.py:60` (method at `:164`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You do not have permission to perform this action"}` | Caller is not ADMIN/superuser/author. |
| `500` | Django exception | Unknown `pk` (`Comment.DoesNotExist`). |

---

#### `DELETE /api/leads/attachment/<pk>/`

| | |
|---|---|
| **View** | `LeadAttachmentView` — `backend/leads/views/lead_interactions.py:186` (method at `:203`) |
| **URL name** | *(unnamed)* |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`DELETE` is the only method on this view. `pk` is the **Attachments** ID. Permitted for org ADMINs, superusers, or the uploader (`request.profile.user == attachment.created_by`). Note the lookup is `Attachments.objects.get(pk=pk)` with **no org filter**, so org scoping here relies on the `created_by` check (or on database RLS) rather than on the query — an ADMIN of one org passing another org's attachment ID would pass the role check.

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action"}` | Caller is not ADMIN/superuser/uploader. |
| `500` | Django exception | Unknown `pk` (`Attachments.DoesNotExist`). |


---

## Opportunities (`/api/opportunities/`)

**URLconf:** `backend/opportunity/urls.py` · **Namespace:** `api_opportunities`

The opportunity app exposes 12 URL patterns covering six logical areas: core opportunity CRUD (`OpportunityListView`, `OpportunityDetailView`), a status-based kanban board plus a drag-drop move endpoint, per-opportunity product line items, comment/attachment interactions, a per-org stage-aging configuration, and sales goals (list/detail/leaderboard). Every view is a plain DRF `APIView` with `permission_classes = (IsAuthenticated, HasOrgContext)`; there are no `authentication_classes` overrides, so the project defaults from `REST_FRAMEWORK` in `backend/crm/settings.py` apply — `common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.authentication.JWTAuthentication`, then `common.external_auth.APIKeyAuthentication`. Organization context is **not** taken from a request header: `common/middleware/get_company.py` resolves `request.org`/`request.profile` from the signed JWT `org_id` claim (or from a PAT, or from an org API key in the `Token` header), and `HasOrgContext` (`backend/common/permissions.py:11`) rejects the request with 403 when that context is missing or the profile is inactive. The `org` header advertised by `backend/opportunity/swagger_params.py` is documentation-only legacy and is never read by these views. Row-level scoping is repeated per view: non-`ADMIN`, non-superuser profiles only see opportunities they created or are assigned to. Note that several ownership checks in `opportunity_views.py` compare `request.profile` (a `Profile`) against `Opportunity.created_by` (a `common.User` FK inherited from `AuditModel`), which can never be equal — in practice a non-admin creator is only granted write access through the `assigned_to` branch. `line_item_views.py` uses the correct `request.profile.user == opportunity.created_by` comparison.

Response bodies below use `OpportunitySerializer` (`backend/opportunity/serializer.py:118`) as the canonical opportunity shape; it is expanded in full under `GET /api/opportunities/` and referenced by name afterwards.

---

### Opportunity CRUD

#### `GET /api/opportunities/`

| | |
|---|---|
| **View** | `OpportunityListView.get` — `backend/opportunity/views/opportunity_views.py:196` (class at `:40`) |
| **URL name** | none (`path("", ...)` declares no `name=`) |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Pagination** | `LimitOffsetPagination` mixed into the view; default limit 10 (`REST_FRAMEWORK["PAGE_SIZE"]`) |
| **RBAC** | Non-admin/non-superuser: queryset limited to `created_by=profile.user` OR `assigned_to=profile`. The returned `accounts_list` / `contacts_list` are filtered the same way. |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | Page size (LimitOffsetPagination). Defaults to 10. |
| `offset` | int | no | Row offset (LimitOffsetPagination). |
| `name` | string | no | `name__icontains` |
| `search` | string | no | Also `name__icontains` (alias of `name`) |
| `account` | uuid | no | Exact `account` FK match |
| `stage` | string | no | `stage__contains` — e.g. `PROPOSAL` |
| `lead_source` | string | no | `lead_source__contains` — e.g. `WEBSITE` |
| `tags` | uuid (repeatable) | no | `tags__id__in=[...]`; read with `params.getlist("tags")` |
| `assigned_to` | uuid (repeatable) | no | `assigned_to__id__in=[...]`; read with `params.getlist("assigned_to")` |
| `created_at__gte` | datetime | no | Lower bound on `created_at` |
| `created_at__lte` | datetime | no | Upper bound on `created_at` |
| `closed_on__gte` | date | no | Lower bound on `closed_on` |
| `closed_on__lte` | date | no | Upper bound on `closed_on` |
| `amount__gte` | decimal | no | Lower bound on `amount` |
| `amount__lte` | decimal | no | Upper bound on `amount` |
| `cf_<key>` | string | no | Custom-field filter; any param starting with `cf_` becomes `custom_fields__contains={<key>: <value>}` |
| `rotten` | `"true"` | no | Only non-closed deals whose `stage_changed_at` is older than `expected_days * 1.5` for that stage (`ROTTEN_MULTIPLIER` in `backend/opportunity/workflow.py`), using per-org `StageAgingConfig` with `DEFAULT_STAGE_EXPECTED_DAYS` fallback |

**Response `200 OK`**

```json
{
  "per_page": 10,
  "page_number": [1],
  "opportunities_count": 37,
  "offset": 10,
  "opportunities": [
    {
      "id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
      "name": "Acme Corp - Enterprise Rollout",
      "account": {
        "id": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
        "name": "Acme Corp",
        "email": "ops@acme.example",
        "phone": "+14155550142",
        "website": "https://acme.example",
        "industry": "SOFTWARE",
        "number_of_employees": 450,
        "annual_revenue": "12000000.00",
        "currency": "USD",
        "address_line": "500 Market St",
        "city": "San Francisco",
        "state": "CA",
        "postcode": "94105",
        "country": "US",
        "country_display": "United States",
        "assigned_to": [],
        "teams": [],
        "contacts": [],
        "tags": [],
        "description": "Strategic account",
        "account_attachment": [],
        "cases": [{ "id": "a4c1...", "name": "Onboarding blocker" }],
        "tasks": [{ "id": "b7e2...", "title": "Send SOW" }],
        "opportunities": [
          { "id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10", "name": "Acme Corp - Enterprise Rollout", "stage": "PROPOSAL", "amount": "45000.00" }
        ],
        "created_by": { "id": "9a8b...", "email": "sales@bottlecrm.example", "name": "Dana Reyes", "profile_pic": null },
        "created_at": "2026-05-04T11:20:03.884Z",
        "is_active": true,
        "org": { "id": "0b1c2d3e-4f50-4617-8829-aabbccddeeff", "name": "BottleCRM Demo", "api_key": "7f3c..." },
        "custom_fields": {}
      },
      "stage": "PROPOSAL",
      "opportunity_type": "NEW_BUSINESS",
      "currency": "USD",
      "amount": "45000.00",
      "amount_source": "CALCULATED",
      "probability": 50,
      "closed_on": "2026-09-30",
      "lead_source": "WEBSITE",
      "contacts": [
        {
          "id": "c11f9a70-4d2b-4a1e-9f33-77e5b2a1c904",
          "first_name": "Priya",
          "last_name": "Nair",
          "email": "priya.nair@acme.example",
          "phone": "+14155550188",
          "organization": "Acme Corp",
          "title": "VP Engineering",
          "department": "Engineering",
          "do_not_call": false,
          "linkedin_url": "https://linkedin.com/in/priyanair",
          "address_line": "500 Market St",
          "city": "San Francisco",
          "state": "CA",
          "postcode": "94105",
          "country": "US",
          "assigned_to": [],
          "teams": [],
          "tags": [],
          "description": "Technical champion",
          "created_by": "9a8b7c6d-5e4f-4012-8345-6789abcdef01",
          "created_at": "2026-05-06T08:02:11.004Z",
          "is_active": true,
          "org": { "id": "0b1c2d3e-4f50-4617-8829-aabbccddeeff", "name": "BottleCRM Demo", "api_key": "7f3c..." },
          "account": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
          "contact_attachment": [],
          "custom_fields": {}
        }
      ],
      "line_items": [
        {
          "id": "e5d4c3b2-a190-4877-9f66-1122334455aa",
          "product": {
            "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
            "name": "Platform License (Annual)",
            "description": "Per-seat annual license",
            "sku": "PLAT-ANN",
            "price": "1500.00",
            "currency": "USD",
            "category": "Software",
            "is_active": true,
            "created_at": "2026-01-10T09:00:00Z",
            "updated_at": "2026-01-10T09:00:00Z"
          },
          "name": "Platform License (Annual)",
          "description": "30 seats",
          "quantity": "30.00",
          "unit_price": "1500.00",
          "discount_type": "PERCENTAGE",
          "discount_value": "0.00",
          "discount_amount": "0.00",
          "subtotal": "45000.00",
          "total": "45000.00",
          "order": 0,
          "formatted_unit_price": "USD 1,500.00",
          "formatted_total": "USD 45,000.00",
          "created_at": "2026-06-02T14:31:55.220Z",
          "updated_at": "2026-06-02T14:31:55.220Z"
        }
      ],
      "line_items_total": 45000.0,
      "assigned_to": [
        {
          "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
          "user_details": {
            "email": "dana@bottlecrm.example",
            "id": "9a8b7c6d-5e4f-4012-8345-6789abcdef01",
            "name": "Dana Reyes",
            "is_active": true,
            "profile_pic": null,
            "last_login": "2026-07-24T06:11:02.551Z"
          },
          "role": "USER",
          "address": null,
          "has_marketing_access": false,
          "has_sales_access": true,
          "phone": "+14155550101",
          "date_of_joining": "2025-11-03",
          "is_active": true,
          "created_at": "2025-11-03T10:15:00Z"
        }
      ],
      "teams": [
        {
          "id": "88997766-5544-4332-a110-fedcba987654",
          "name": "West Sales",
          "description": "US West territory",
          "users": [],
          "created_at": "2025-09-01T12:00:00Z",
          "created_by": { "id": "9a8b...", "email": "admin@bottlecrm.example", "name": "Admin", "profile_pic": null }
        }
      ],
      "closed_by": null,
      "tags": [
        {
          "id": "12345678-90ab-4cde-8f01-234567890abc",
          "name": "enterprise",
          "slug": "enterprise",
          "color": "#3B82F6",
          "description": "",
          "is_active": true,
          "created_at": "2026-02-01T00:00:00Z"
        }
      ],
      "description": "Multi-site rollout for FY27",
      "created_by": { "id": "9a8b7c6d-5e4f-4012-8345-6789abcdef01", "email": "dana@bottlecrm.example", "name": "Dana Reyes", "profile_pic": null },
      "created_at": "2026-06-01T09:12:44.120Z",
      "is_active": true,
      "org": { "id": "0b1c2d3e-4f50-4617-8829-aabbccddeeff", "name": "BottleCRM Demo", "api_key": "7f3c..." },
      "created_on_arrow": "1 month, 3 weeks ago",
      "stage_changed_at": "2026-07-14T10:00:00Z",
      "days_in_stage": 10,
      "aging_status": "yellow",
      "custom_fields": { "renewal_risk": "low" }
    }
  ],
  "accounts_list": [ "…AccountSerializer objects (same shape as `opportunities[].account`)…" ],
  "contacts_list": [ "…ContactSerializer objects (same shape as `opportunities[].contacts[]`)…" ],
  "tags": [ { "id": "12345678-90ab-4cde-8f01-234567890abc", "name": "enterprise", "slug": "enterprise", "color": "#3B82F6", "description": "", "is_active": true, "created_at": "2026-02-01T00:00:00Z" } ],
  "stage": [["PROSPECTING", "Prospecting"], ["QUALIFICATION", "Qualification"], ["PROPOSAL", "Proposal"], ["NEGOTIATION", "Negotiation"], ["CLOSED_WON", "Closed Won"], ["CLOSED_LOST", "Closed Lost"]],
  "lead_source": [["NONE", "NONE"], ["CALL", "CALL"], ["EMAIL", " EMAIL"], ["EXISTING CUSTOMER", "EXISTING CUSTOMER"], ["PARTNER", "PARTNER"], ["PUBLIC RELATIONS", "PUBLIC RELATIONS"], ["CAMPAIGN", "CAMPAIGN"], ["WEBSITE", "WEBSITE"], ["OTHER", "OTHER"]],
  "currency": [["USD", "USD, Dollar"], ["EUR", "EUR, Euro"], ["GBP", "GBP, Pound"], ["INR", "INR, Rupee"], ["CAD", "CAD, Dollar"], ["AUD", "AUD, Dollar"], ["JPY", "JPY, Yen"], ["CNY", "CNY, Yuan"], ["CHF", "CHF, Franc"], ["SGD", "SGD, Dollar"], ["AED", "AED, Dirham"], ["BRL", "BRL, Real"], ["MXN", "MXN, Peso"]]
}
```

Quirks in this payload, straight from `get_context_data`:

- `per_page` is hard-coded to `10` regardless of the `limit` query param.
- `page_number` is built as `(int(self.offset / 10) + 1,)` — a one-element **tuple**, so it serializes as an array (`[1]`), not an integer.
- `offset` is `queryset.filter(id__gte=<last row id>).count()` (a UUID comparison), and is set to `null` when it equals the total count and to `0` when the page is empty.
- `stage`, `lead_source` and `currency` are the raw choice tuples from `backend/common/utils.py`, i.e. arrays of `[value, label]` pairs.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails (no `org_id` claim, inactive profile) |

---

#### `POST /api/opportunities/`

| | |
|---|---|
| **View** | `OpportunityListView.post` — `backend/opportunity/views/opportunity_views.py:215` (class at `:40`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Content type** | `application/json` or `multipart/form-data` (the latter is needed to send `opportunity_attachment`) |
| **RBAC** | Any authenticated profile in the org may create |

**Request body**

Validated by `OpportunityCreateSerializer` (`backend/opportunity/serializer.py:198`); the M2M keys, `custom_fields` and the file are read straight off `request.data` / `request.FILES` by the view.

```json
{
  "name": "Acme Corp - Enterprise Rollout",
  "account": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
  "stage": "PROPOSAL",
  "opportunity_type": "NEW_BUSINESS",
  "currency": "USD",
  "amount": "45000.00",
  "probability": 50,
  "closed_on": "2026-09-30",
  "lead_source": "WEBSITE",
  "description": "Multi-site rollout for FY27",
  "is_active": true,
  "contacts": ["c11f9a70-4d2b-4a1e-9f33-77e5b2a1c904"],
  "assigned_to": ["3c4d5e6f-7081-4923-a4b5-c6d7e8f90123"],
  "teams": ["88997766-5544-4332-a110-fedcba987654"],
  "tags": ["12345678-90ab-4cde-8f01-234567890abc"],
  "custom_fields": { "renewal_risk": "low" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | yes | `validate_name` rejects a case-insensitive duplicate within the org |
| `account` | uuid | no | FK to `accounts.Account` |
| `stage` | choice | no | `PROSPECTING`\|`QUALIFICATION`\|`PROPOSAL`\|`NEGOTIATION`\|`CLOSED_WON`\|`CLOSED_LOST`; defaults to `PROSPECTING`. Setting a `CLOSED_*` value assigns `closed_by = request.profile` in memory (note: the view never re-saves after this assignment, so it is not persisted on create) |
| `opportunity_type` | choice | no | `NEW_BUSINESS`\|`EXISTING_BUSINESS`\|`RENEWAL`\|`UPSELL`\|`CROSS_SELL` |
| `currency` | choice (3 chars) | no | `USD`, `EUR`, `GBP`, `INR`, … Falls back to `request.profile.org.default_currency` when omitted |
| `amount` | decimal(12,2) | no | DB check constraint requires `>= 0` or null |
| `probability` | integer 0–100 | no | Serializer enforces `max_value=100`. `Opportunity.save()` auto-fills from `STAGE_PROBABILITIES` when 0/null (`PROSPECTING`→10, `QUALIFICATION`→25, `PROPOSAL`→50, `NEGOTIATION`→75, `CLOSED_WON`→100, `CLOSED_LOST`→0) |
| `closed_on` | date `YYYY-MM-DD` | no | Passed a second time to `serializer.save(closed_on=params.get("closed_on"))` |
| `lead_source` | choice | no | From `SOURCES` |
| `description` | string | no | Maps to the "Notes" column |
| `is_active` | boolean | no | Defaults `true` |
| `contacts` | array of uuid **or** array of `{"id": …}` **or** JSON string | no | Filtered to `org`; added via `.add()` |
| `assigned_to` | array of uuid / `{"id": …}` / JSON string | no | Filtered to `org` + `is_active=True` Profiles; triggers the `send_email_to_assigned_user` Celery task |
| `teams` | array of uuid / `{"id": …}` / JSON string | no | Filtered to `org` |
| `tags` | array of uuid / `{"id": …}` / JSON string | no | Filtered to `org` + `is_active=True` |
| `custom_fields` | object or JSON string | no | Validated by `common.custom_fields.validate_payload("Opportunity", …, org)` |
| `opportunity_attachment` | file (multipart) | no | Read from `request.FILES`; creates a generic `Attachments` row bound to the new opportunity |

**Response `200 OK`**

```json
{ "error": false, "message": "Opportunity Created Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["Opportunity already exists with this name"]}}` | Serializer validation fails |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"renewal_risk": "not a valid choice"}}}` | `validate_custom_fields_payload` returns errors |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails |

---

#### `GET /api/opportunities/<pk>/`

| | |
|---|---|
| **View** | `OpportunityDetailView.get` — `backend/opportunity/views/opportunity_views.py:564` (class at `:330`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID (`<str:pk>`) |
| **RBAC** | Non-admin/non-superuser must be the creator or an assignee (creator branch is effectively dead — see the section preamble) |

**Response `200 OK`**

```json
{
  "opportunity_obj": { "…full OpportunitySerializer object, same shape as `opportunities[]` in GET /api/opportunities/…": null },
  "comments": [
    {
      "id": "aa00bb11-cc22-4d33-8e44-ff5566778899",
      "comment": "Legal review scheduled for Friday.",
      "commented_on": "2026-07-20T15:44:02.113Z",
      "commented_by": {
        "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
        "user_details": { "email": "dana@bottlecrm.example", "profile_pic": null }
      },
      "content_type": "opportunity",
      "object_id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
      "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff",
      "is_internal": false
    }
  ],
  "attachments": [
    {
      "id": "77665544-3322-4110-8fee-ddccbbaa9988",
      "created_by": "9a8b7c6d-5e4f-4012-8345-6789abcdef01",
      "file_name": "acme-proposal-v3.pdf",
      "created_at": "2026-07-18T12:00:31.902Z",
      "file_path": "/media/attachments/acme-proposal-v3.pdf",
      "content_type": "opportunity",
      "object_id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
      "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff"
    }
  ],
  "contacts": [ "…ContactSerializer objects for `opportunity.contacts.all()`…" ],
  "users": [ "…ProfileSerializer objects for every active profile in the org, ordered by user email…" ],
  "stage": [["PROSPECTING", "Prospecting"], ["QUALIFICATION", "Qualification"], ["PROPOSAL", "Proposal"], ["NEGOTIATION", "Negotiation"], ["CLOSED_WON", "Closed Won"], ["CLOSED_LOST", "Closed Lost"]],
  "lead_source": [["NONE", "NONE"], ["CALL", "CALL"], ["EMAIL", " EMAIL"], ["EXISTING CUSTOMER", "EXISTING CUSTOMER"], ["PARTNER", "PARTNER"], ["PUBLIC RELATIONS", "PUBLIC RELATIONS"], ["CAMPAIGN", "CAMPAIGN"], ["WEBSITE", "WEBSITE"], ["OTHER", "OTHER"]],
  "currency": [["USD", "USD, Dollar"], ["EUR", "EUR, Euro"], ["GBP", "GBP, Pound"], ["INR", "INR, Rupee"], ["CAD", "CAD, Dollar"], ["AUD", "AUD, Dollar"], ["JPY", "JPY, Yen"], ["CNY", "CNY, Yuan"], ["CHF", "CHF, Franc"], ["SGD", "SGD, Dollar"], ["AED", "AED, Dirham"], ["BRL", "BRL, Real"], ["MXN", "MXN, Peso"]],
  "comment_permission": true,
  "users_mention": [{ "user__email": "dana@bottlecrm.example" }, { "user__email": "admin@bottlecrm.example" }],
  "custom_field_definitions": [
    {
      "id": "cf01aa22-bb33-4c44-8d55-e66f77889900",
      "target_model": "Opportunity",
      "key": "renewal_risk",
      "label": "Renewal Risk",
      "field_type": "select",
      "options": ["low", "medium", "high"],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2026-03-02T10:00:00Z",
      "updated_at": "2026-03-02T10:00:00Z"
    }
  ]
}
```

`users_mention` shape varies by role: admins/superusers get `[{"user__email": "…"}, …]` for every active profile in the org; a non-creator gets `[{"username": "<creator email>"}]`; the creator gets `[]`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Opportunity not found."}` | No opportunity with that id in the caller's org |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | `opportunity.org != request.profile.org` (unreachable given `get_object` already filters by org) |
| `403 Forbidden` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |

---

#### `PUT /api/opportunities/<pk>/`

| | |
|---|---|
| **View** | `OpportunityDetailView.put` — `backend/opportunity/views/opportunity_views.py:352` (class at `:330`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID |
| **Content type** | `application/json` or `multipart/form-data` |
| **RBAC** | Admin/superuser, or an assignee (see preamble note about the creator comparison) |

**Request body**

Full replace via `OpportunityCreateSerializer` (not partial). Same field set as `POST /api/opportunities/`, with these behavioural differences:

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | yes | Uniqueness check excludes the current instance |
| `contacts` / `tags` / `teams` / `assigned_to` | array / JSON string | no | Each M2M is **cleared first**, then re-added from the payload — omitting a key wipes that relation |
| `custom_fields` | object / JSON string | no | Only processed when the key is present; merged against the existing value via the `existing=` argument |
| `closed_on` | date | no | Re-passed to `serializer.save(closed_on=…)` |
| `opportunity_attachment` | file (multipart) | no | Appends a new `Attachments` row |

All other fields (`account`, `stage`, `opportunity_type`, `currency`, `amount`, `probability`, `lead_source`, `description`, `is_active`) behave as in the create endpoint.

```json
{
  "name": "Acme Corp - Enterprise Rollout",
  "account": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f",
  "stage": "NEGOTIATION",
  "opportunity_type": "NEW_BUSINESS",
  "currency": "USD",
  "amount": "52000.00",
  "probability": 75,
  "closed_on": "2026-10-15",
  "lead_source": "WEBSITE",
  "description": "Pricing agreed; contract in legal.",
  "is_active": true,
  "contacts": ["c11f9a70-4d2b-4a1e-9f33-77e5b2a1c904"],
  "assigned_to": [{ "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123" }],
  "teams": [],
  "tags": ["12345678-90ab-4cde-8f01-234567890abc"],
  "custom_fields": { "renewal_risk": "medium" }
}
```

**Response `200 OK`**

```json
{ "error": false, "message": "Opportunity Updated Successfully" }
```

Newly-added assignees (set difference against the previous assignee list) are notified via `send_email_to_assigned_user.delay(...)`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Opportunity not found."}` | Unknown id in this org |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Org mismatch guard |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `400 Bad Request` | `{"error": true, "errors": {"name": ["Opportunity already exists with this name"]}}` | Serializer validation fails |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": { … }}}` | Custom-field validation fails |

---

#### `PATCH /api/opportunities/<pk>/`

| | |
|---|---|
| **View** | `OpportunityDetailView.patch` — `backend/opportunity/views/opportunity_views.py:757` (class at `:330`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID |
| **RBAC** | Same as `PUT` |

**Request body**

Same fields as `PUT`, but the serializer runs with `partial=True` and the M2M handling is key-presence based: `contacts` / `tags` / `teams` / `assigned_to` are only cleared and rewritten **if the key is present** in `request.data`. Sending `[]` clears; omitting leaves untouched. `closed_on` keeps its stored value when the key is absent. Unlike `PUT`, this method does **not** dispatch the assignment email and does **not** create attachments.

```json
{ "stage": "CLOSED_WON", "amount": "52000.00", "closed_on": "2026-08-01" }
```

**Response `200 OK`**

```json
{ "error": false, "message": "Opportunity Updated Successfully" }
```

Setting `stage` to `CLOSED_WON` / `CLOSED_LOST` here stamps `closed_by = request.profile` and persists it with an extra `save()`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Opportunity not found."}` | Unknown id in this org |
| `403 Forbidden` | `{"error": true, "errors": "User company does not match with header...."}` | Org mismatch guard (note: this message uses "does not", unlike the PUT/GET variants) |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `400 Bad Request` | `{"error": true, "errors": { … }}` | Serializer or custom-field validation fails |

---

#### `POST /api/opportunities/<pk>/`

Adds a comment and/or an attachment to an existing opportunity, then returns the refreshed interaction lists.

| | |
|---|---|
| **View** | `OpportunityDetailView.post` — `backend/opportunity/views/opportunity_views.py:672` (class at `:330`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID |
| **Content type** | `application/json` or `multipart/form-data` |
| **RBAC** | Admin/superuser, or an assignee (see preamble note about the creator comparison) |

**Request body**

```json
{ "comment": "Legal review scheduled for Friday." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | Trimmed; a blank/absent value simply skips comment creation. Written directly with `Comment.objects.create(content_type=<opportunity>, object_id=<pk>, commented_by=request.profile, org=request.profile.org)` — deliberately bypassing `CommentSerializer`, whose required `object_id`/`org` inputs used to silently drop the comment |
| `opportunity_attachment` | file (multipart) | no | Creates a generic `Attachments` row owned by `request.profile.user` |

**Response `200 OK`**

```json
{
  "opportunity_obj": { "…full OpportunitySerializer object…": null },
  "attachments": [
    {
      "id": "77665544-3322-4110-8fee-ddccbbaa9988",
      "created_by": "9a8b7c6d-5e4f-4012-8345-6789abcdef01",
      "file_name": "acme-proposal-v3.pdf",
      "created_at": "2026-07-18T12:00:31.902Z",
      "file_path": "/media/attachments/acme-proposal-v3.pdf",
      "content_type": "opportunity",
      "object_id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
      "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff"
    }
  ],
  "comments": [
    {
      "id": "aa00bb11-cc22-4d33-8e44-ff5566778899",
      "comment": "Legal review scheduled for Friday.",
      "commented_on": "2026-07-24T09:02:44.601Z",
      "commented_by": { "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123", "user_details": { "email": "dana@bottlecrm.example", "profile_pic": null } },
      "content_type": "opportunity",
      "object_id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
      "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff",
      "is_internal": false
    }
  ]
}
```

Both lists are ordered `-id`.

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Org mismatch guard |
| `403 Forbidden` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `500 Internal Server Error` | Django `Opportunity.DoesNotExist` traceback | The view calls `Opportunity.objects.get(pk=pk, org=…)` without a `.first()`/404 guard, so an unknown `pk` raises instead of returning 404 |

---

#### `DELETE /api/opportunities/<pk>/`

| | |
|---|---|
| **View** | `OpportunityDetailView.delete` — `backend/opportunity/views/opportunity_views.py:515` (class at `:330`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID |
| **RBAC** | Admin/superuser, or the creator (`request.profile.user == object.created_by` — this comparison is correct here, unlike in `put`/`patch`). Assignees who did not create the record cannot delete. |

**Response `200 OK`**

```json
{ "error": false, "message": "Opportunity Deleted Successfully." }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Opportunity not found."}` | Unknown id in this org |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Org mismatch guard |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin non-creator |

---

### Kanban

#### `GET /api/opportunities/kanban/`

| | |
|---|---|
| **View** | `OpportunityKanbanView.get` — `backend/opportunity/views/kanban_views.py:56` (class at `:39`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **RBAC** | Non-admin/non-superuser: only opportunities they created or are assigned to (mirrors the list view) |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `search` | string | no | `name__icontains` |
| `account` | uuid | no | `account_id` exact |
| `assigned_to` | uuid (repeatable) | no | `assigned_to__id__in=[...]` via `getlist` |
| `tags` | uuid (repeatable) | no | `tags__id__in=[...]` via `getlist` |
| `closed_on__gte` | date | no | Lower bound on `closed_on` |
| `closed_on__lte` | date | no | Upper bound on `closed_on` |

**Response `200 OK`**

One column per `Opportunity.stage` choice, sorted by the `order` in `STAGE_CONFIG` (`backend/opportunity/views/kanban_views.py:29`). Each column's `items` are capped at 100 rows, ordered by `kanban_order` then `-created_at`; `item_count` is the uncapped total.

```json
{
  "mode": "status",
  "pipeline": null,
  "total_items": 37,
  "columns": [
    {
      "id": "PROSPECTING",
      "name": "Prospecting",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "is_status_column": true,
      "wip_limit": null,
      "item_count": 12,
      "items": [
        {
          "id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
          "name": "Acme Corp - Enterprise Rollout",
          "stage": "PROSPECTING",
          "amount": "45000.00",
          "opportunity_amount": "45000.00",
          "currency": "USD",
          "probability": 10,
          "closed_on": "2026-09-30",
          "kanban_order": "2000.000000",
          "account": { "id": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f", "name": "Acme Corp" },
          "assigned_to": [
            {
              "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
              "user_details": { "email": "dana@bottlecrm.example", "id": "9a8b7c6d-5e4f-4012-8345-6789abcdef01", "name": "Dana Reyes", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T06:11:02.551Z" },
              "role": "USER",
              "address": null,
              "has_marketing_access": false,
              "has_sales_access": true,
              "phone": "+14155550101",
              "date_of_joining": "2025-11-03",
              "is_active": true,
              "created_at": "2025-11-03T10:15:00Z"
            }
          ],
          "days_in_stage": 4,
          "aging_status": "green",
          "created_at": "2026-07-20T09:12:44.120Z"
        }
      ]
    },
    { "id": "QUALIFICATION", "name": "Qualification", "order": 2, "color": "#8B5CF6", "stage_type": "open", "is_status_column": true, "wip_limit": null, "item_count": 8, "items": [] },
    { "id": "PROPOSAL", "name": "Proposal", "order": 3, "color": "#F59E0B", "stage_type": "in_progress", "is_status_column": true, "wip_limit": null, "item_count": 6, "items": [] },
    { "id": "NEGOTIATION", "name": "Negotiation", "order": 4, "color": "#EF4444", "stage_type": "in_progress", "is_status_column": true, "wip_limit": null, "item_count": 4, "items": [] },
    { "id": "CLOSED_WON", "name": "Won", "order": 5, "color": "#22C55E", "stage_type": "completed", "is_status_column": true, "wip_limit": null, "item_count": 5, "items": [] },
    { "id": "CLOSED_LOST", "name": "Lost", "order": 6, "color": "#6B7280", "stage_type": "completed", "is_status_column": true, "wip_limit": null, "item_count": 2, "items": [] }
  ]
}
```

`opportunity_amount` is a read-only alias of `amount` kept for the shared frontend `KanbanBoard` component.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails |

---

#### `PATCH /api/opportunities/<pk>/move/`

| | |
|---|---|
| **View** | `OpportunityMoveView.patch` — `backend/opportunity/views/kanban_views.py:156` (class at `:140`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — opportunity UUID |
| **Transaction** | Wrapped in `@transaction.atomic` |
| **RBAC** | Admin/superuser, or creator, or assignee |

**Request body**

`OpportunityMoveSerializer` (`backend/opportunity/serializer.py:318`).

```json
{
  "stage": "NEGOTIATION",
  "above_id": "aaaa1111-2222-4333-8444-555566667777",
  "below_id": "bbbb8888-9999-4aaa-8bbb-ccccddddeeee"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage` | choice | **yes** | One of the six `Opportunity.stage` choices. Moving into `CLOSED_WON`/`CLOSED_LOST` from a different stage stamps `closed_by = request.profile` |
| `kanban_order` | decimal(15,6) | no | Explicit position; wins over the neighbour hints |
| `above_id` | uuid \| null | no | Neighbour above the drop target |
| `below_id` | uuid \| null | no | Neighbour below the drop target |

Fractional ordering (`_calculate_order`, `backend/opportunity/views/kanban_views.py:206`): both neighbours → average of their `kanban_order`; only `above_id` → midpoint with the next row in the column, else `above + 1000`; only `below_id` → `below - 1000`; neither → `last_in_column + 1000`, or `1000` for an empty column. `Opportunity.save()` then auto-updates `probability` and `stage_changed_at`.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Opportunity moved successfully",
  "opportunity": {
    "id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
    "name": "Acme Corp - Enterprise Rollout",
    "stage": "NEGOTIATION",
    "amount": "45000.00",
    "opportunity_amount": "45000.00",
    "currency": "USD",
    "probability": 75,
    "closed_on": "2026-09-30",
    "kanban_order": "1500.000000",
    "account": { "id": "1d2e3f40-5a6b-4c7d-8e9f-0a1b2c3d4e5f", "name": "Acme Corp" },
    "assigned_to": [],
    "days_in_stage": 0,
    "aging_status": "green",
    "created_at": "2026-06-01T09:12:44.120Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"stage": ["This field is required."]}}` | Move serializer invalid |
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-admin who is neither creator nor assignee (note: this body uses a bare `error` string, not the `{"error": true, "errors": …}` envelope used elsewhere) |
| `404 Not Found` | `{"detail": "No Opportunity matches the given query."}` | `get_object_or_404(Opportunity, pk=pk, org=org)` misses |

---

### Line items

#### `GET /api/opportunities/<opportunity_id>/line-items/`

| | |
|---|---|
| **View** | `OpportunityLineItemListView.get` — `backend/opportunity/views/line_item_views.py:68` (class at `:17`) |
| **URL name** | `api_opportunities:opportunity-line-items-list` |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `opportunity_id` — opportunity UUID |
| **RBAC** | Admin/superuser, or `request.profile.user == opportunity.created_by`, or an assignee |

**Response `200 OK`**

Line items ordered by `order` then `created_at`; `products` is the org's active `invoices.Product` catalogue (for the picker), ordered by `name`.

```json
{
  "line_items": [
    {
      "id": "e5d4c3b2-a190-4877-9f66-1122334455aa",
      "product": {
        "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
        "name": "Platform License (Annual)",
        "description": "Per-seat annual license",
        "sku": "PLAT-ANN",
        "price": "1500.00",
        "currency": "USD",
        "category": "Software",
        "is_active": true,
        "created_at": "2026-01-10T09:00:00Z",
        "updated_at": "2026-01-10T09:00:00Z"
      },
      "name": "Platform License (Annual)",
      "description": "30 seats",
      "quantity": "30.00",
      "unit_price": "1500.00",
      "discount_type": "PERCENTAGE",
      "discount_value": "10.00",
      "discount_amount": "4500.00",
      "subtotal": "45000.00",
      "total": "40500.00",
      "order": 0,
      "formatted_unit_price": "USD 1,500.00",
      "formatted_total": "USD 40,500.00",
      "created_at": "2026-06-02T14:31:55.220Z",
      "updated_at": "2026-06-02T14:31:55.220Z"
    }
  ],
  "products": [
    { "id": "aa11bb22-cc33-4d44-8e55-ff6677889900", "name": "Platform License (Annual)", "description": "Per-seat annual license", "sku": "PLAT-ANN", "price": "1500.00", "currency": "USD", "category": "Software", "is_active": true, "created_at": "2026-01-10T09:00:00Z", "updated_at": "2026-01-10T09:00:00Z" }
  ],
  "opportunity_amount": "40500.00",
  "opportunity_amount_source": "CALCULATED"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity in this org |
| `403 Forbidden` | `{"error": true, "message": "You do not have permission to access this opportunity"}` | Non-admin who is neither creator nor assignee |

---

#### `POST /api/opportunities/<opportunity_id>/line-items/`

| | |
|---|---|
| **View** | `OpportunityLineItemListView.post` — `backend/opportunity/views/line_item_views.py:111` (class at `:17`) |
| **URL name** | `api_opportunities:opportunity-line-items-list` |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `opportunity_id` — opportunity UUID |
| **RBAC** | Same as the GET above |

**Request body**

`OpportunityLineItemCreateSerializer` (`backend/opportunity/serializer.py:70`). `opportunity` and `org` are injected server-side.

```json
{
  "product_id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
  "name": "Platform License (Annual)",
  "description": "30 seats",
  "quantity": "30.00",
  "unit_price": "1500.00",
  "discount_type": "PERCENTAGE",
  "discount_value": "10.00",
  "order": 0
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `product_id` | uuid \| null | no | Resolved to an `invoices.Product`; a non-existent id is silently ignored |
| `name` | string (≤255) | no | Copied from the product when blank |
| `description` | string (≤500) | no | |
| `quantity` | decimal(10,2) | no | Defaults `1` |
| `unit_price` | decimal(12,2) | no | Defaults `0`; falls back to `product.price` when 0 and a product is linked |
| `discount_type` | choice | no | `PERCENTAGE` or `FIXED` |
| `discount_value` | decimal(12,2) | no | Defaults `0` |
| `order` | integer ≥ 0 | no | Display order; defaults `0` |

`discount_amount`, `subtotal` and `total` are computed in `OpportunityLineItem.save()` and are read-only. Saving a line item recalculates the parent opportunity's `amount` and flips `amount_source` to `CALCULATED`.

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Line item created successfully",
  "line_item": { "…OpportunityLineItemSerializer object, same shape as `line_items[]` above…": null },
  "opportunity_amount": "40500.00"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"quantity": ["A valid number is required."]}}` | Serializer validation fails |
| `404 Not Found` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity in this org |
| `403 Forbidden` | `{"error": true, "message": "You do not have permission to access this opportunity"}` | RBAC failure |

---

#### `GET /api/opportunities/<opportunity_id>/line-items/<line_item_id>/`

| | |
|---|---|
| **View** | `OpportunityLineItemDetailView.get` — `backend/opportunity/views/line_item_views.py:189` (class at `:141`) |
| **URL name** | `api_opportunities:opportunity-line-items-detail` |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path params** | `opportunity_id`, `line_item_id` — UUIDs |
| **RBAC** | Admin/superuser, or opportunity creator, or assignee |

**Response `200 OK`**

A bare `OpportunityLineItemSerializer` object (no envelope):

```json
{
  "id": "e5d4c3b2-a190-4877-9f66-1122334455aa",
  "product": { "id": "aa11bb22-cc33-4d44-8e55-ff6677889900", "name": "Platform License (Annual)", "description": "Per-seat annual license", "sku": "PLAT-ANN", "price": "1500.00", "currency": "USD", "category": "Software", "is_active": true, "created_at": "2026-01-10T09:00:00Z", "updated_at": "2026-01-10T09:00:00Z" },
  "name": "Platform License (Annual)",
  "description": "30 seats",
  "quantity": "30.00",
  "unit_price": "1500.00",
  "discount_type": "PERCENTAGE",
  "discount_value": "10.00",
  "discount_amount": "4500.00",
  "subtotal": "45000.00",
  "total": "40500.00",
  "order": 0,
  "formatted_unit_price": "USD 1,500.00",
  "formatted_total": "USD 40,500.00",
  "created_at": "2026-06-02T14:31:55.220Z",
  "updated_at": "2026-06-02T14:31:55.220Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity in this org |
| `404 Not Found` | `{"error": true, "message": "Line item not found"}` | Line item missing, or not attached to that opportunity/org |
| `403 Forbidden` | `{"error": true, "message": "You do not have permission to access this opportunity"}` | RBAC failure |

---

#### `PUT /api/opportunities/<opportunity_id>/line-items/<line_item_id>/`

| | |
|---|---|
| **View** | `OpportunityLineItemDetailView.put` — `backend/opportunity/views/line_item_views.py:223` (class at `:141`) |
| **URL name** | `api_opportunities:opportunity-line-items-detail` |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path params** | `opportunity_id`, `line_item_id` — UUIDs |
| **RBAC** | Same as the GET above |

**Request body**

`OpportunityLineItemCreateSerializer` run with `partial=True`, so despite the `PUT` verb this behaves as a partial update — every field is optional. Same field table as `POST .../line-items/`. Sending `"product_id": null` explicitly detaches the product (handled in `OpportunityLineItemCreateSerializer.update`).

```json
{ "quantity": "35.00", "discount_value": "12.50" }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Line item updated successfully",
  "line_item": { "…OpportunityLineItemSerializer object…": null },
  "opportunity_amount": "45937.50"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"unit_price": ["A valid number is required."]}}` | Serializer validation fails |
| `404 Not Found` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity in this org |
| `404 Not Found` | `{"error": true, "message": "Line item not found"}` | Unknown line item |
| `403 Forbidden` | `{"error": true, "message": "You do not have permission to access this opportunity"}` | RBAC failure |

---

#### `DELETE /api/opportunities/<opportunity_id>/line-items/<line_item_id>/`

| | |
|---|---|
| **View** | `OpportunityLineItemDetailView.delete` — `backend/opportunity/views/line_item_views.py:274` (class at `:141`) |
| **URL name** | `api_opportunities:opportunity-line-items-detail` |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path params** | `opportunity_id`, `line_item_id` — UUIDs |
| **RBAC** | Same as the GET above |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Line item deleted successfully",
  "opportunity_amount": "0.00"
}
```

`OpportunityLineItem.delete()` recalculates the parent amount; when the last line item is removed, `amount_source` reverts to `MANUAL` and `amount` becomes `0`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity in this org |
| `404 Not Found` | `{"error": true, "message": "Line item not found"}` | Unknown line item |
| `403 Forbidden` | `{"error": true, "message": "You do not have permission to access this opportunity"}` | RBAC failure |

---

### Comments & attachments

#### `PUT /api/opportunities/comment/<pk>/`

| | |
|---|---|
| **View** | `OpportunityCommentView.put` — `backend/opportunity/views/opportunity_interactions.py:35` (class at `:14`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `common.Comment` UUID (looked up with `org=request.profile.org`) |
| **RBAC** | Admin/superuser, or `request.profile == comment.commented_by` |

**Request body**

`CommentSerializer` (`backend/common/serializer.py:178`) is instantiated **non-partial**, so `object_id` and `org` are required inputs in addition to `comment`; sending only `comment` returns 400.

```json
{
  "comment": "Legal review moved to Monday.",
  "object_id": "6f0a1c2e-9b7d-4a55-8e21-3c9f0b4d7a10",
  "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | yes | Must be truthy — a falsy/absent value skips validation entirely and falls through to the 403 branch |
| `object_id` | uuid | yes | Required by the non-partial serializer |
| `org` | uuid | yes | Required by the non-partial serializer |
| `is_internal` | boolean | no | Defaults `false` |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"object_id": ["This field is required."], "org": ["This field is required."]}}` | Non-partial serializer validation fails |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Caller is neither admin nor the comment author — **also returned when `comment` is missing/blank**, because the guard `if params.get("comment")` falls through to this branch |
| `500 Internal Server Error` | `Comment.DoesNotExist` traceback | `get_object` uses `.get()` with no 404 guard |

---

#### `PATCH /api/opportunities/comment/<pk>/`

| | |
|---|---|
| **View** | `OpportunityCommentView.patch` — `backend/opportunity/views/opportunity_interactions.py:78` (class at `:14`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `common.Comment` UUID |
| **RBAC** | Admin/superuser, or the comment author |

**Request body**

`CommentSerializer` with `partial=True`, so only the fields you send are validated — this is the practical way to edit a comment.

```json
{ "comment": "Legal review moved to Monday." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | |
| `object_id` | uuid | no | |
| `org` | uuid | no | |
| `is_internal` | boolean | no | |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | Serializer validation fails |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Neither admin nor the comment author |
| `500 Internal Server Error` | `Comment.DoesNotExist` traceback | Unknown `pk` (no 404 guard) |

---

#### `DELETE /api/opportunities/comment/<pk>/`

| | |
|---|---|
| **View** | `OpportunityCommentView.delete` — `backend/opportunity/views/opportunity_interactions.py:119` (class at `:14`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `common.Comment` UUID |
| **RBAC** | Admin/superuser, or the comment author |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You do not have permission to perform this action"}` | Neither admin nor the comment author |
| `500 Internal Server Error` | `Comment.DoesNotExist` traceback | Unknown `pk` (no 404 guard) |

---

#### `DELETE /api/opportunities/attachment/<pk>/`

| | |
|---|---|
| **View** | `OpportunityAttachmentView.delete` — `backend/opportunity/views/opportunity_interactions.py:157` (class at `:140`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `common.Attachments` UUID |
| **RBAC** | Admin/superuser, or `request.profile == attachment.created_by`. Note the lookup is `Attachments.objects.get(pk=pk)` with **no org filter**, so cross-org ids resolve before the permission check runs; `created_by` is a `User` FK, so the author branch compares a `Profile` to a `User` and never matches — in practice only org admins and superusers can delete. |

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Caller is not an admin/superuser |
| `500 Internal Server Error` | `Attachments.DoesNotExist` traceback | Unknown `pk` (no 404 guard) |

---

### Stage aging configuration

#### `GET /api/opportunities/aging-config/`

| | |
|---|---|
| **View** | `StageAgingConfigView.get` — `backend/opportunity/views/aging_views.py:16` (class at `:13`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **RBAC** | Any authenticated profile in the org |

**Response `200 OK`**

A bare JSON array (no envelope), one entry per **open** stage — `CLOSED_WON`/`CLOSED_LOST` are skipped. Stages without a stored `StageAgingConfig` row are synthesised with `"id": null` and the default from `DEFAULT_STAGE_EXPECTED_DAYS` (fallback 14).

```json
[
  { "id": "d1c2b3a4-9586-4778-8a9b-0c1d2e3f4a5b", "stage": "PROSPECTING", "expected_days": 21, "warning_days": 14 },
  { "id": null, "stage": "QUALIFICATION", "expected_days": 14, "warning_days": null },
  { "id": null, "stage": "PROPOSAL", "expected_days": 10, "warning_days": null },
  { "id": null, "stage": "NEGOTIATION", "expected_days": 10, "warning_days": null }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails |

---

#### `PUT /api/opportunities/aging-config/`

| | |
|---|---|
| **View** | `StageAgingConfigView.put` — `backend/opportunity/views/aging_views.py:40` (class at `:13`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **RBAC** | **Admins only** — `request.profile.role == "ADMIN"` or `request.user.is_superuser` |

**Request body**

A top-level **array** of stage configs (not an object). Each entry is upserted with `StageAgingConfig.objects.update_or_create(org=…, stage=…)`. Entries are silently skipped when: `stage` is missing or is not an open stage, `expected_days` is not int-coercible, or `expected_days < 1`. A non-int-coercible `warning_days` is coerced to `null` rather than skipping the row.

```json
[
  { "stage": "PROSPECTING", "expected_days": 21, "warning_days": 14 },
  { "stage": "QUALIFICATION", "expected_days": 14, "warning_days": null },
  { "stage": "PROPOSAL", "expected_days": 10, "warning_days": 7 },
  { "stage": "NEGOTIATION", "expected_days": 10, "warning_days": 7 }
]
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage` | choice | yes | Must be an open stage: `PROSPECTING`, `QUALIFICATION`, `PROPOSAL`, `NEGOTIATION`. Closed stages are ignored |
| `expected_days` | integer ≥ 1 | no | Defaults to `14` when the key is absent |
| `warning_days` | integer \| null | no | Yellow-status threshold; `null` means "use `expected_days`" |

**Response `200 OK`**

Only the rows that were actually upserted are echoed back.

```json
{
  "error": false,
  "message": "Aging config updated",
  "configs": [
    { "id": "d1c2b3a4-9586-4778-8a9b-0c1d2e3f4a5b", "stage": "PROSPECTING", "expected_days": 21, "warning_days": 14 },
    { "id": "e2d3c4b5-a697-4889-9bac-1d2e3f4a5b6c", "stage": "QUALIFICATION", "expected_days": 14, "warning_days": null }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Only admins can update aging config"}` | Caller is not an org admin or superuser |
| `400 Bad Request` | `{"error": true, "errors": "Expected a list of stage configs"}` | Body is not a JSON array |

---

### Sales goals

#### `GET /api/opportunities/goals/`

| | |
|---|---|
| **View** | `SalesGoalListView.get` — `backend/opportunity/views/goal_views.py:51` (class at `:16`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Pagination** | `LimitOffsetPagination` mixed into the view; default limit 10 |
| **RBAC** | Non-admin/non-superuser: only goals assigned to them or to one of their teams (`request.profile.user_teams`) |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | Page size; default 10 |
| `offset` | int | no | Row offset |
| `active` | `"true"` | no | Only `is_active=True` goals |
| `current` | `"true"` | no | Only goals whose period spans today (`period_start <= today <= period_end`) |
| `assigned_to` | uuid | no | Exact `assigned_to_id` |
| `team` | uuid | no | Exact `team_id` |
| `period_type` | choice | no | `MONTHLY` \| `QUARTERLY` \| `YEARLY` \| `CUSTOM` |
| `search` | string | no | `name__icontains` |

**Response `200 OK`**

```json
{
  "goals": [
    {
      "id": "b3a29180-7f6e-4d5c-8b4a-392817465fed",
      "name": "Q3 Revenue - West",
      "goal_type": "REVENUE",
      "target_value": "250000.00",
      "period_type": "QUARTERLY",
      "period_start": "2026-07-01",
      "period_end": "2026-09-30",
      "assigned_to": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
      "assigned_to_detail": {
        "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
        "user_details": { "email": "dana@bottlecrm.example", "id": "9a8b7c6d-5e4f-4012-8345-6789abcdef01", "name": "Dana Reyes", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T06:11:02.551Z" },
        "role": "USER",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": true,
        "phone": "+14155550101",
        "date_of_joining": "2025-11-03",
        "is_active": true,
        "created_at": "2025-11-03T10:15:00Z"
      },
      "team": null,
      "team_detail": null,
      "is_active": true,
      "milestone_50_notified": false,
      "milestone_90_notified": false,
      "milestone_100_notified": false,
      "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff",
      "created_at": "2026-06-28T08:00:00Z",
      "updated_at": "2026-07-20T11:45:12.007Z",
      "progress_value": 118500.0,
      "progress_percent": 47,
      "status": "at_risk"
    }
  ],
  "goals_count": 4,
  "offset": null,
  "per_page": 10
}
```

`progress_value` is computed from `CLOSED_WON` opportunities whose `closed_on` falls in the goal period, summing `amount` for `REVENUE` goals or counting rows for `DEALS_CLOSED` goals, scoped to the assignee or the team's members. `status` is one of `completed` / `on_track` / `at_risk` / `behind`, derived from progress vs. elapsed-period pace. `offset` is the next offset, or `null` on the last page.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails |

---

#### `POST /api/opportunities/goals/`

| | |
|---|---|
| **View** | `SalesGoalListView.post` — `backend/opportunity/views/goal_views.py:69` (class at `:16`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **RBAC** | **Admins only** — `request.profile.role == "ADMIN"` or `request.user.is_superuser` |

**Request body**

`SalesGoalCreateSerializer` (`backend/opportunity/serializer.py:420`); `org` and `created_by` are injected server-side.

```json
{
  "name": "Q3 Revenue - West",
  "goal_type": "REVENUE",
  "target_value": "250000.00",
  "period_type": "QUARTERLY",
  "period_start": "2026-07-01",
  "period_end": "2026-09-30",
  "assigned_to": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123",
  "team": null,
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | yes | |
| `goal_type` | choice | yes | `REVENUE` or `DEALS_CLOSED` |
| `target_value` | decimal(12,2) | yes | Must be `> 0` (`validate`) |
| `period_type` | choice | yes | `MONTHLY` \| `QUARTERLY` \| `YEARLY` \| `CUSTOM` |
| `period_start` | date | yes | |
| `period_end` | date | yes | Must be strictly after `period_start` (`validate`) |
| `assigned_to` | uuid \| null | no | `common.Profile` FK; takes precedence over `team` when computing progress |
| `team` | uuid \| null | no | `common.Teams` FK; used only when `assigned_to` is null |
| `is_active` | boolean | no | Defaults `true` |

**Response `201 Created`**

```json
{ "error": false, "message": "Goal Created Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Only admins can create goals."}` | Caller is not an org admin or superuser |
| `400 Bad Request` | `{"error": true, "errors": {"period_end": ["Period end must be after period start."]}}` | Period validation fails |
| `400 Bad Request` | `{"error": true, "errors": {"target_value": ["Target value must be greater than 0."]}}` | Non-positive target |

---

#### `GET /api/opportunities/goals/leaderboard/`

| | |
|---|---|
| **View** | `SalesGoalLeaderboardView.get` — `backend/opportunity/views/goal_views.py:167` (class at `:164`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **RBAC** | Any authenticated profile in the org — **no per-user scoping**, every active in-period goal in the org is visible |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `period_type` | choice | no | `MONTHLY` (default) \| `QUARTERLY` \| `YEARLY` \| `CUSTOM`. Only goals with `is_active=True`, a period spanning today, and a non-null `assigned_to` are included |

**Response `200 OK`**

Sorted by `percent` descending; `rank` is assigned after sorting, starting at 1. `percent` is capped at 100 and is `0` when `target_value` is 0/null. Both `name` and `email` are the assignee's user email.

```json
{
  "leaderboard": [
    {
      "goal_id": "b3a29180-7f6e-4d5c-8b4a-392817465fed",
      "goal_name": "Q3 Revenue - West",
      "user": { "id": "3c4d5e6f-7081-4923-a4b5-c6d7e8f90123", "name": "dana@bottlecrm.example", "email": "dana@bottlecrm.example" },
      "target": 250000.0,
      "achieved": 118500.0,
      "percent": 47,
      "rank": 1
    },
    {
      "goal_id": "c4b3a291-8072-4e6d-9c5b-4a3928176054",
      "goal_name": "Q3 Revenue - East",
      "user": { "id": "5e6f7081-9203-4a45-b6c7-d8e9f0a12345", "name": "sam@bottlecrm.example", "email": "sam@bottlecrm.example" },
      "target": 250000.0,
      "achieved": 61000.0,
      "percent": 24,
      "rank": 2
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails |

---

#### `GET /api/opportunities/goals/<pk>/`

| | |
|---|---|
| **View** | `SalesGoalDetailView.get` — `backend/opportunity/views/goal_views.py:100` (class at `:92`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `SalesGoal` UUID |
| **RBAC** | Admin/superuser, or the goal's assignee, or a member of the goal's team |

**Response `200 OK`**

A bare `SalesGoalSerializer` object (no envelope) — identical shape to an element of `goals[]` in `GET /api/opportunities/goals/`:

```json
{
  "id": "b3a29180-7f6e-4d5c-8b4a-392817465fed",
  "name": "Q3 Revenue - West",
  "goal_type": "REVENUE",
  "target_value": "250000.00",
  "period_type": "QUARTERLY",
  "period_start": "2026-07-01",
  "period_end": "2026-09-30",
  "assigned_to": null,
  "assigned_to_detail": null,
  "team": "88997766-5544-4332-a110-fedcba987654",
  "team_detail": { "id": "88997766-5544-4332-a110-fedcba987654", "name": "West Sales" },
  "is_active": true,
  "milestone_50_notified": false,
  "milestone_90_notified": false,
  "milestone_100_notified": false,
  "org": "0b1c2d3e-4f50-4617-8829-aabbccddeeff",
  "created_at": "2026-06-28T08:00:00Z",
  "updated_at": "2026-07-20T11:45:12.007Z",
  "progress_value": 118500.0,
  "progress_percent": 47,
  "status": "at_risk"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Goal not found."}` | Unknown goal in this org |
| `403 Forbidden` | `{"error": true, "errors": "You do not have permission."}` | Non-admin who is neither the assignee nor a member of the goal's team |

---

#### `PUT /api/opportunities/goals/<pk>/`

| | |
|---|---|
| **View** | `SalesGoalDetailView.put` — `backend/opportunity/views/goal_views.py:119` (class at `:92`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `SalesGoal` UUID |
| **RBAC** | **Admins only** — checked *before* the object lookup |

**Request body**

`SalesGoalCreateSerializer` run with `partial=True`, so despite the `PUT` verb every field is optional. Field table is identical to `POST /api/opportunities/goals/`; the cross-field `validate` still runs, falling back to the stored instance values for any key you omit.

```json
{ "target_value": "300000.00", "is_active": true }
```

**Response `200 OK`**

```json
{ "error": false, "message": "Goal Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Only admins can update goals."}` | Caller is not an org admin or superuser |
| `404 Not Found` | `{"error": true, "errors": "Goal not found."}` | Unknown goal in this org |
| `400 Bad Request` | `{"error": true, "errors": {"target_value": ["Target value must be greater than 0."]}}` | Validation fails |

---

#### `DELETE /api/opportunities/goals/<pk>/`

| | |
|---|---|
| **View** | `SalesGoalDetailView.delete` — `backend/opportunity/views/goal_views.py:145` (class at `:92`) |
| **URL name** | none |
| **Auth** | PAT / JWT / org API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Path param** | `pk` — `SalesGoal` UUID |
| **RBAC** | **Admins only** — checked before the object lookup |

**Response `200 OK`**

```json
{ "error": false, "message": "Goal Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Only admins can delete goals."}` | Caller is not an org admin or superuser |
| `404 Not Found` | `{"error": true, "errors": "Goal not found."}` | Unknown goal in this org |


---

## Tasks & Boards (`/api/tasks/`, `/api/boards/`)

**URLconf:** `backend/tasks/urls.py` · **Namespaces:** `api_tasks`, `api_boards`

The `tasks` app ships two independent feature sets from one URLconf, mounted twice in `backend/common/app_urls/__init__.py`. The `urlpatterns` list (11 patterns, prefix `/api/tasks/`) covers the CRM `Task` model — CRUD, comments/attachments, and a Kanban layer built on `TaskPipeline`/`TaskStage` plus the per-task `kanban_order` decimal. The `board_urlpatterns` list (5 patterns, prefix `/api/boards/`) covers a completely separate, lightweight Trello-style model tree (`Board` → `BoardColumn` → `BoardTask`) with its own `BoardMember` role system (`owner`/`admin`/`member`); board tasks are **not** CRM tasks and share no table. Every view is an `APIView` with `permission_classes = (IsAuthenticated, HasOrgContext)`; authentication is resolved by the DRF defaults in `backend/crm/settings.py` (`common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.JWTAuthentication`, `common.external_auth.APIKeyAuthentication`), and the organization is taken from the **signed JWT `org_id` claim** (or the PAT / `Token` API key) by `backend/common/middleware/get_company.py` — the `org` header that `backend/tasks/swagger_params.py` advertises is documentation-only and is never read. Note the ordering convention in `/api/tasks/`: the literal `kanban/`, `pipelines/` and `stages/` prefixes are declared before the `<str:pk>/` catch-all and must stay there. In `/api/boards/`, `<str:pk>/` is declared before `columns/…` and `tasks/…`, but this is **not** a conflict — `<str:pk>` matches a single path segment, so multi-segment routes fall through correctly. All five board routes were verified with `django.urls.resolve()` to reach their intended views.

### Tasks

#### `GET /api/tasks/`

| | |
|---|---|
| **View** | `TaskListView` — `backend/tasks/views/task_views.py:39` |
| **URL name** | unnamed (`path("", TaskListView.as_view())`) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-admin profiles (`profile.role != "ADMIN"` and `not profile.is_admin`) only see tasks they are assigned to or created. Paginated with `LimitOffsetPagination` (`PAGE_SIZE = 10`).

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | Page size (default 10) |
| `offset` | int | no | Pagination offset |
| `title` | string | no | `title__icontains` |
| `status` | string | no | Exact — `New` \| `In Progress` \| `Completed` |
| `priority` | string | no | Exact — `Low` \| `Medium` \| `High` |
| `assigned_to` | uuid (repeatable) | no | `assigned_to__id__in`, read with `getlist()` |
| `tags` | uuid (repeatable) | no | `tags__id__in`, read with `getlist()` |
| `search` | string | no | Also `title__icontains` (alias of `title`) |
| `due_date__gte` | date `YYYY-MM-DD` | no | Due date lower bound |
| `due_date__lte` | date `YYYY-MM-DD` | no | Due date upper bound |
| `created_at__gte` | datetime | no | Created lower bound |
| `created_at__lte` | datetime | no | Created upper bound |
| `account` | uuid | no | `account_id` exact |
| `opportunity` | uuid | no | `opportunity_id` exact |
| `case` | uuid | no | `case_id` exact |
| `lead` | uuid | no | `lead_id` exact |
| `cf_<key>` | string | no | Any param prefixed `cf_` filters `custom_fields__contains={<key>: <value>}` |

**Response `200 OK`** (`TaskListSerializer`)

```json
{
  "tasks_count": 42,
  "offset": 10,
  "tasks": [
    {
      "id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
      "title": "Send renewal quote",
      "status": "In Progress",
      "priority": "High",
      "due_date": "2026-08-15",
      "account": { "id": "b2a1…", "name": "Acme Corp" },
      "opportunity": null,
      "case": null,
      "lead": null,
      "assigned_to": [
        {
          "id": "9f8e…",
          "user_details": {
            "email": "sales@acme.test",
            "id": "3d2c…",
            "name": "Dana Sales",
            "is_active": true,
            "profile_pic": null,
            "last_login": "2026-07-24T09:12:00Z"
          },
          "role": "USER",
          "address": null,
          "has_marketing_access": false,
          "has_sales_access": true,
          "phone": "+15551234567",
          "date_of_joining": "2025-01-10",
          "is_active": true,
          "created_at": "2025-01-10T08:00:00Z"
        }
      ],
      "tags": [
        {
          "id": "aa11…",
          "name": "urgent",
          "slug": "urgent",
          "color": "#EF4444",
          "description": null,
          "is_active": true,
          "created_at": "2025-03-02T10:00:00Z"
        }
      ],
      "created_at": "2026-07-01T11:30:00Z"
    }
  ]
}
```

`offset` is `null` on the last page and `0` when the page is empty.

**Errors**

| Status | Body | When |
|---|---|---|
| `401` | `{"detail": "Authentication credentials were not provided."}` | No/invalid bearer token |
| `403` | `{"detail": "Organization context is required. Please login again."}` | JWT has no `org_id`, profile inactive, or `HasOrgContext` fails |

#### `POST /api/tasks/`

| | |
|---|---|
| **View** | `TaskListView` — `backend/tasks/views/task_views.py:39` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Serializer is `TaskCreateSerializer` (`backend/tasks/serializer.py:244`). M2M fields and `custom_fields` are **not** on that serializer — the view reads them straight from `request.data` and accepts either bare ids or `{"id": …}` objects, and also accepts JSON-encoded strings (for `multipart/form-data` clients).

**Request body**

```json
{
  "title": "Send renewal quote",
  "status": "New",
  "priority": "High",
  "due_date": "2026-08-15",
  "description": "Attach the FY27 price list.",
  "account": "b2a1c3d4-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "opportunity": null,
  "case": null,
  "lead": null,
  "contacts": ["3f2e1d0c-9b8a-4756-8342-1a2b3c4d5e6f"],
  "teams": [{ "id": "11aa22bb-33cc-4dd4-8ee5-66ff77aa88bb" }],
  "assigned_to": ["9f8e7d6c-5b4a-4392-8172-0a1b2c3d4e5f"],
  "tags": ["aa11bb22-cc33-4dd4-8ee5-ff6677889900"],
  "custom_fields": { "billing_code": "RENEW-2026" }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤200) | **yes** | Forced required in `TaskCreateSerializer.__init__` |
| `status` | string | **yes** | Model choice, no blank/default → required. `New` \| `In Progress` \| `Completed` |
| `priority` | string | **yes** | Model choice, no blank/default → required. `Low` \| `Medium` \| `High` |
| `due_date` | date | no | `DateField` |
| `description` | string | no | Model verbose name is "Notes" |
| `account` | uuid | no | Mutually exclusive with `opportunity`/`case`/`lead` |
| `opportunity` | uuid | no | Set post-save, only if the id exists in the caller's org |
| `case` | uuid | no | Same |
| `lead` | uuid | no | Same |
| `created_by` | uuid | no | On the serializer but always overwritten with `request.profile.user` |
| `contacts` | list\<uuid\|{id}\> \| JSON string | no | Filtered to the caller's org |
| `teams` | list\<uuid\|{id}\> \| JSON string | no | Filtered to the caller's org |
| `assigned_to` | list\<uuid\|{id}\> \| JSON string | no | Filtered to org + `is_active=True` |
| `tags` | list\<uuid\|{id}\> \| JSON string | no | Filtered to org + `is_active=True` |
| `custom_fields` | object \| JSON string | no | Validated by `common.custom_fields.validate_payload("Task", …)` |

**Response `200 OK`** (note: not 201)

```json
{ "error": false, "message": "Task Created Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"title": ["This field is required."]}}` | Serializer validation |
| `400` | `{"error": true, "errors": {"account": ["A task can only be linked to one parent entity (Account, Opportunity, Case, or Lead). Currently set: account, lead"]}}` | More than one of account/opportunity/case/lead set |
| `400` | `{"error": true, "errors": {"custom_fields": {"billing_code": "…"}}}` | Custom-field payload rejected |
| `403` | `{"detail": "Organization context is required. Please login again."}` | No org context |

#### `GET /api/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `TaskDetailView` — `backend/tasks/views/task_views.py:271` |
| **URL name** | unnamed (`path("<str:pk>/", TaskDetailView.as_view())`) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Object lookup is `get_object_or_404(Task, pk=pk, org=request.profile.org)`.

**Response `200 OK`**

```json
{
  "task_obj": {
    "id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
    "title": "Send renewal quote",
    "status": "In Progress",
    "priority": "High",
    "due_date": "2026-08-15",
    "description": "Attach the FY27 price list.",
    "account": { "id": "b2a1…", "name": "Acme Corp" },
    "opportunity": null,
    "case": null,
    "lead": null,
    "created_by": { "id": "3d2c…", "email": "dana@acme.test", "name": "Dana Sales", "profile_pic": null },
    "created_at": "2026-07-01T11:30:00Z",
    "contacts": [],
    "teams": [
      {
        "id": "11aa…",
        "name": "Renewals",
        "description": "FY27 renewals pod",
        "users": [],
        "created_at": "2025-02-01T09:00:00Z",
        "created_by": { "id": "3d2c…", "email": "dana@acme.test", "name": "Dana Sales", "profile_pic": null }
      }
    ],
    "assigned_to": [
      {
        "id": "9f8e…",
        "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" },
        "role": "USER",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": true,
        "phone": "+15551234567",
        "date_of_joining": "2025-01-10",
        "is_active": true,
        "created_at": "2025-01-10T08:00:00Z"
      }
    ],
    "tags": [{ "id": "aa11…", "name": "urgent", "slug": "urgent", "color": "#EF4444", "description": null, "is_active": true, "created_at": "2025-03-02T10:00:00Z" }],
    "task_attachment": [],
    "task_comments": [],
    "custom_fields": { "billing_code": "RENEW-2026" }
  },
  "attachments": [
    {
      "id": "cc33…",
      "created_by": "3d2c…",
      "file_name": "quote.pdf",
      "created_at": "2026-07-02T08:00:00Z",
      "file_path": "/media/attachments/2026/07/quote.pdf",
      "content_type": "task",
      "object_id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
      "org": "0a0b…"
    }
  ],
  "comments": [
    {
      "id": "dd44…",
      "comment": "Quote sent, awaiting signature.",
      "commented_on": "2026-07-03T14:05:00Z",
      "commented_by": { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "profile_pic": null } },
      "content_type": "task",
      "object_id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
      "org": "0a0b…",
      "is_internal": false
    }
  ],
  "users_mention": [{ "user__email": "sales@acme.test" }],
  "assigned_data": [{ "id": "9f8e…", "user__email": "sales@acme.test" }],
  "custom_field_definitions": [
    {
      "id": "ee55…",
      "target_model": "Task",
      "key": "billing_code",
      "label": "Billing Code",
      "field_type": "text",
      "options": [],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2025-05-01T10:00:00Z",
      "updated_at": "2025-05-01T10:00:00Z"
    }
  ],
  "users": [ /* ProfileSerializer[] — all active org profiles for admins, only ADMIN profiles otherwise */ ],
  "users_excluding_team": [ /* ProfileSerializer[] — `users` minus members of the task's teams */ ],
  "teams": [ /* TeamsSerializer[] — every team in the org */ ]
}
```

`users_mention` shape varies: admins get `[{"user__email": …}, …]` for all active profiles; a non-creator gets `[{"username": "<creator email>"}]`; the creator gets `[{"user__email": …}]` for each assignee.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No Task matches the given query."}` | Unknown pk, or task in another org |
| `403` | *(buggy)* the intended body is `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. `get_context_data()` returns a `Response` object which `get()` then re-wraps in a second `Response`, so the 403 status is lost |

#### `POST /api/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `TaskDetailView` — `backend/tasks/views/task_views.py:271` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Adds a comment and/or an attachment to the task. Send as `multipart/form-data` when uploading. Both fields are optional — an empty POST returns the current comment/attachment lists unchanged.

**Request body** (`multipart/form-data`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | Creates a `Comment` with `content_type=task`, `commented_by=request.profile`, `org=request.profile.org` |
| `task_attachment` | file | no | Read from `request.FILES`; `file_name` is taken from the uploaded filename |

**Response `200 OK`**

```json
{
  "task_obj": { "…": "TaskSerializer — same shape as GET task_obj" },
  "attachments": [ { "id": "cc33…", "file_name": "quote.pdf", "file_path": "/media/attachments/2026/07/quote.pdf", "content_type": "task", "object_id": "7c1e…", "org": "0a0b…", "created_by": "3d2c…", "created_at": "2026-07-02T08:00:00Z" } ],
  "comments": [ { "id": "dd44…", "comment": "Quote sent, awaiting signature.", "commented_on": "2026-07-03T14:05:00Z", "commented_by": { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "profile_pic": null } }, "content_type": "task", "object_id": "7c1e…", "org": "0a0b…", "is_internal": false } ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `404` | `{"detail": "No Task matches the given query."}` | Unknown pk / other org |

#### `PUT /api/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `TaskDetailView` — `backend/tasks/views/task_views.py:271` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full replace via `TaskCreateSerializer(instance=…)` (not partial), so `title`, `status` and `priority` must all be resent. All four M2Ms (`contacts`, `teams`, `assigned_to`, `tags`) are **cleared unconditionally** and re-added from the payload — omitting one empties it. `opportunity`/`case`/`lead` are nulled when present-but-falsy in the body.

**Request body** — identical to `POST /api/tasks/` (see field table there).

```json
{
  "title": "Send renewal quote (v2)",
  "status": "Completed",
  "priority": "Medium",
  "due_date": "2026-08-20",
  "description": "Signed.",
  "assigned_to": ["9f8e7d6c-5b4a-4392-8172-0a1b2c3d4e5f"],
  "tags": [],
  "custom_fields": { "billing_code": "RENEW-2026" }
}
```

**Response `200 OK`**

```json
{ "error": false, "message": "Task updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"status": ["This field is required."]}}` | Serializer validation |
| `400` | `{"error": true, "errors": {"custom_fields": {…}}}` | Custom-field payload rejected (only checked when `custom_fields` is in the body) |
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `404` | `{"detail": "No Task matches the given query."}` | Unknown pk / other org |

#### `PATCH /api/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `TaskDetailView` — `backend/tasks/views/task_views.py:271` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`TaskCreateSerializer(partial=True)`. Unlike PUT, each M2M and each of `opportunity`/`case`/`lead` is only touched when its key is present in the body; sending `"tags": []` clears tags, omitting `tags` leaves them alone.

**Request body**

```json
{ "status": "Completed", "tags": ["aa11bb22-cc33-4dd4-8ee5-ff6677889900"] }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| any of the `POST /api/tasks/` fields | — | no | All optional under `partial=True` |

**Response `200 OK`**

```json
{ "error": false, "message": "Task updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"priority": ["\"Urgent\" is not a valid choice."]}}` | Serializer validation |
| `400` | `{"error": true, "errors": {"custom_fields": {…}}}` | Custom-field payload rejected |
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee |
| `404` | `{"detail": "No Task matches the given query."}` | Unknown pk / other org |

#### `DELETE /api/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `TaskDetailView` — `backend/tasks/views/task_views.py:271` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete. Allowed for org admins (`role == "ADMIN"` or `is_admin`) and the task creator only — assignees cannot delete.

**Response `200 OK`**

```json
{ "error": false, "message": "Task deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "you don't have permission to delete this task"}` | Caller is neither admin nor creator |
| `404` | `{"detail": "No Task matches the given query."}` | Unknown pk / other org |

### Task comments & attachments

#### `PUT /api/tasks/comment/<str:pk>/`

| | |
|---|---|
| **View** | `TaskCommentView` — `backend/tasks/views/task_views.py:810` |
| **URL name** | unnamed (`path("comment/<str:pk>/", TaskCommentView.as_view())`) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **Comment** id, looked up with `Comment.objects.get(pk=pk, org=request.profile.org)`. Uses `CommentSerializer` **without** `partial=True`, so its required writable fields (`object_id`, `org`) must also be resent — a body containing only `comment` fails validation with 400. Prefer `PATCH`.

**Request body**

```json
{
  "comment": "Quote countersigned.",
  "object_id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
  "org": "0a0b1c2d-3e4f-4a5b-8c9d-0e1f2a3b4c5d",
  "is_internal": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | **yes** | If falsy the view skips the save entirely and falls through to the 403 branch |
| `object_id` | uuid | **yes** | Required by `CommentSerializer` in non-partial mode |
| `org` | uuid | **yes** | Required by `CommentSerializer` in non-partial mode |
| `is_internal` | bool | no | Defaults to `false` |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"object_id": ["This field is required."]}}` | Serializer validation |
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Caller is not an admin and not `commented_by`; **also** returned when the caller *is* permitted but sent no `comment` |
| `500` | — | `Comment.DoesNotExist` is not caught (`get_object` uses `.get()`, not `get_object_or_404`) |

#### `PATCH /api/tasks/comment/<str:pk>/`

| | |
|---|---|
| **View** | `TaskCommentView` — `backend/tasks/views/task_views.py:810` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`CommentSerializer(partial=True)` — `comment` alone is enough.

**Request body**

```json
{ "comment": "Quote countersigned." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (≤255) | no | Partial update; empty body is accepted and saves nothing |
| `is_internal` | bool | no | Toggles internal-only visibility |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | Serializer validation |
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Not admin and not `commented_by` |
| `500` | — | Unknown comment id (uncaught `DoesNotExist`) |

#### `DELETE /api/tasks/comment/<str:pk>/`

| | |
|---|---|
| **View** | `TaskCommentView` — `backend/tasks/views/task_views.py:810` |
| **URL name** | unnamed |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Not admin and not `commented_by` |
| `500` | — | Unknown comment id (uncaught `DoesNotExist`) |

#### `DELETE /api/tasks/attachment/<str:pk>/`

| | |
|---|---|
| **View** | `TaskAttachmentView` — `backend/tasks/views/task_views.py:937` |
| **URL name** | unnamed (`path("attachment/<str:pk>/", TaskAttachmentView.as_view())`) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **Attachments** id. Only `delete` is implemented. The lookup is `Attachments.objects.get(pk=pk)` with **no org filter** — cross-org isolation here rests entirely on the `created_by`/admin check below (an admin of org A can delete an attachment belonging to org B if they know its id).

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Not admin and not the uploader |
| `500` | — | Unknown attachment id (uncaught `Attachments.DoesNotExist`) |

### Task kanban

#### `GET /api/tasks/kanban/`

| | |
|---|---|
| **View** | `TaskKanbanView` — `backend/tasks/views/kanban_views.py:28` |
| **URL name** | `api_tasks:task_kanban` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Two modes. Without `pipeline_id` the columns are the three `Task.STATUS_CHOICES` values; with `pipeline_id` the columns are that pipeline's `TaskStage` rows (ordered by `order`) and the queryset is narrowed to `stage__pipeline=<pipeline>`. Each column caps its `tasks` array at **100** cards while `task_count` reports the true total. Non-admins (`role != "ADMIN"` and not a Django superuser) only see tasks they are assigned to or created.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pipeline_id` | uuid | no | Switches to pipeline mode; must be an active pipeline in the org |
| `assigned_to` | uuid | no | Single id — `assigned_to__id` exact |
| `priority` | string | no | `Low` \| `Medium` \| `High` |
| `search` | string | no | `title__icontains` OR `description__icontains` |
| `due_date__gte` | date | no | Due date lower bound |
| `due_date__lte` | date | no | Due date upper bound |
| `account` | uuid | no | `account_id` exact |
| `lead` | uuid | no | `lead_id` exact |
| `opportunity` | uuid | no | `opportunity_id` exact |
| `case` | uuid | no | `case_id` exact |
| `tags` | uuid | no | `tags__id` exact — implemented in `_apply_filters` but undocumented in the schema decorator |

**Response `200 OK`** — status mode

```json
{
  "mode": "status",
  "pipeline": null,
  "columns": [
    {
      "id": "New",
      "name": "New",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "is_status_column": true,
      "wip_limit": null,
      "task_count": 12,
      "tasks": [
        {
          "id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
          "title": "Send renewal quote",
          "status": "New",
          "priority": "High",
          "due_date": "2026-08-15",
          "is_overdue": false,
          "stage": null,
          "kanban_order": "1000.000000",
          "assigned_to": [ { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+15551234567", "date_of_joining": "2025-01-10", "is_active": true, "created_at": "2025-01-10T08:00:00Z" } ],
          "related_entity": { "id": "b2a1…", "name": "Acme Corp", "type": "account" },
          "created_at": "2026-07-01T11:30:00Z"
        }
      ]
    },
    { "id": "In Progress", "name": "In Progress", "order": 2, "color": "#F59E0B", "stage_type": "in_progress", "is_status_column": true, "wip_limit": null, "task_count": 5, "tasks": [] },
    { "id": "Completed", "name": "Completed", "order": 3, "color": "#22C55E", "stage_type": "completed", "is_status_column": true, "wip_limit": null, "task_count": 25, "tasks": [] }
  ],
  "total_tasks": 42
}
```

**Response `200 OK`** — pipeline mode (`?pipeline_id=…`)

```json
{
  "mode": "pipeline",
  "pipeline": {
    "id": "5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d",
    "name": "Development",
    "description": "Engineering task flow",
    "is_default": true,
    "is_active": true,
    "stage_count": 4,
    "task_count": 17,
    "created_at": "2026-02-01T09:00:00Z"
  },
  "columns": [
    {
      "id": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
      "name": "To Do",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "wip_limit": null,
      "maps_to_status": "New",
      "is_status_column": false,
      "task_count": 6,
      "tasks": [ { "…": "TaskKanbanCardSerializer, same shape as above" } ]
    }
  ],
  "total_tasks": 17
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | `pipeline_id` unknown, in another org, or `is_active=False` |
| `403` | `{"detail": "Organization context is required. Please login again."}` | No org context |

#### `PATCH /api/tasks/<str:pk>/move/`

| | |
|---|---|
| **View** | `TaskMoveView` — `backend/tasks/views/kanban_views.py:243` |
| **URL name** | `api_tasks:task_move` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Only `patch` is implemented (wrapped in `@transaction.atomic`). Body is `TaskMoveSerializer`; **at least one of `stage_id` or `status` must be present**. Moving into a stage with `maps_to_status` also rewrites `Task.status`; moving into a stage with a `wip_limit` is rejected when the stage is already at capacity. `kanban_order` is either taken verbatim or computed by `_calculate_order`: midpoint between `above_task_id`/`below_task_id`, `above.kanban_order + 1000`, `below.kanban_order - 1000`, or `last.kanban_order + 1000` (defaulting to `1000`) when appending.

**Request body**

```json
{
  "stage_id": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
  "above_task_id": "1111aaaa-2222-4bbb-8ccc-3333dddd4444",
  "below_task_id": "5555eeee-6666-4fff-8000-7777aaaa8888"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_id` | uuid \| null | conditional | One of `stage_id`/`status` required. `null` detaches the task from any stage |
| `status` | string | conditional | `New` \| `In Progress` \| `Completed` (status-mode kanban) |
| `kanban_order` | decimal (15,6) | no | Explicit position; wins over the hint fields |
| `above_task_id` | uuid \| null | no | Card immediately above the drop target |
| `below_task_id` | uuid \| null | no | Card immediately below the drop target |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Task moved successfully",
  "task": {
    "id": "7c1e0a5e-2f43-4d0a-9d0b-3a2b1c4d5e6f",
    "title": "Send renewal quote",
    "status": "In Progress",
    "priority": "High",
    "due_date": "2026-08-15",
    "is_overdue": false,
    "stage": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
    "kanban_order": "1500.000000",
    "assigned_to": [],
    "related_entity": { "id": "b2a1…", "name": "Acme Corp", "type": "account" },
    "created_at": "2026-07-01T11:30:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"non_field_errors": ["Either stage_id or status must be provided"]}}` | Neither field sent |
| `400` | `{"error": "Stage 'In Progress' has reached its WIP limit of 5"}` | Target stage at capacity |
| `403` | `{"error": "Permission denied"}` | Non-admin, non-superuser who is neither creator nor assignee |
| `404` | `{"detail": "No Task matches the given query."}` / `"No TaskStage matches the given query."` | Unknown task or `stage_id` outside the org |

### Task pipelines

#### `GET /api/tasks/pipelines/`

| | |
|---|---|
| **View** | `TaskPipelineListCreateView` — `backend/tasks/views/kanban_views.py:393` |
| **URL name** | `api_tasks:pipeline_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns every `is_active=True` pipeline in the org. Not paginated, no filters.

**Response `200 OK`** (`TaskPipelineListSerializer`)

```json
{
  "pipelines": [
    {
      "id": "5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d",
      "name": "Development",
      "description": "Engineering task flow",
      "is_default": true,
      "is_active": true,
      "stage_count": 4,
      "task_count": 17,
      "created_at": "2026-02-01T09:00:00Z"
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"detail": "Organization context is required. Please login again."}` | No org context |

#### `POST /api/tasks/pipelines/`

| | |
|---|---|
| **View** | `TaskPipelineListCreateView` — `backend/tasks/views/kanban_views.py:393` |
| **URL name** | `api_tasks:pipeline_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Unless `create_default_stages` is explicitly `false`, four stages are auto-created: To Do (`#3B82F6`, open → `New`), In Progress (`#F59E0B`, in_progress → `In Progress`), Review (`#8B5CF6`, in_progress → `In Progress`), Done (`#22C55E`, completed → `Completed`).

**Request body**

```json
{
  "name": "Development",
  "description": "Engineering task flow",
  "is_default": true,
  "create_default_stages": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | **yes** | |
| `description` | string | no | |
| `is_default` | bool | no | Default `false`; a DB constraint allows only one default pipeline per org |
| `is_active` | bool | no | Default `true` |
| `create_default_stages` | bool | no | Read from `request.data`, not on the serializer. Defaults to `true` |

**Response `201 Created`** (`TaskPipelineSerializer`)

```json
{
  "id": "5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d",
  "name": "Development",
  "description": "Engineering task flow",
  "is_default": true,
  "is_active": true,
  "stages": [
    {
      "id": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
      "name": "To Do",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "maps_to_status": "New",
      "wip_limit": null,
      "task_count": 0,
      "created_at": "2026-02-01T09:00:00Z",
      "updated_at": "2026-02-01T09:00:00Z"
    }
  ],
  "stage_count": 4,
  "task_count": 0,
  "created_at": "2026-02-01T09:00:00Z",
  "updated_at": "2026-02-01T09:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation |
| `403` | `{"error": "Only admins can create pipelines"}` | Caller is not `role == "ADMIN"` and not a superuser |

#### `GET /api/tasks/pipelines/<str:pk>/`

| | |
|---|---|
| **View** | `TaskPipelineDetailView` — `backend/tasks/views/kanban_views.py:473` |
| **URL name** | `api_tasks:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — any org member |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns inactive pipelines too (the org filter is the only constraint).

**Response `200 OK`** — `TaskPipelineSerializer`, identical shape to the POST 201 body above (nested `stages`, `stage_count`, `task_count`).

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | Unknown pk / other org |

#### `PUT /api/tasks/pipelines/<str:pk>/`

| | |
|---|---|
| **View** | `TaskPipelineDetailView` — `backend/tasks/views/kanban_views.py:473` |
| **URL name** | `api_tasks:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Despite the verb, the serializer is instantiated with `partial=True`, so this behaves as a partial update.

**Request body**

```json
{ "name": "Engineering", "is_active": false }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | no | Partial mode |
| `description` | string | no | |
| `is_default` | bool | no | |
| `is_active` | bool | no | |

**Response `200 OK`** — `TaskPipelineSerializer` (same shape as the POST 201 body).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field may not be blank."]}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser (checked *before* the object lookup) |
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | Unknown pk / other org |

#### `DELETE /api/tasks/pipelines/<str:pk>/`

| | |
|---|---|
| **View** | `TaskPipelineDetailView` — `backend/tasks/views/kanban_views.py:473` |
| **URL name** | `api_tasks:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Soft delete — sets `is_active = False`; the row and its stages remain. Refused while any task still references one of its stages.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Cannot delete pipeline with 17 tasks. Move tasks first."}` | `Task.objects.filter(stage__pipeline=pipeline).count() > 0` |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser |
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | Unknown pk / other org |

### Task stages

#### `POST /api/tasks/pipelines/<str:pipeline_pk>/stages/`

| | |
|---|---|
| **View** | `TaskStageCreateView` — `backend/tasks/views/kanban_views.py:536` |
| **URL name** | `api_tasks:stage_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Only `post` is implemented — there is no list endpoint for stages (read them through `GET /api/tasks/pipelines/<pk>/`). `pipeline` and `org` are set server-side.

**Request body**

```json
{
  "name": "QA",
  "order": 3,
  "color": "#8B5CF6",
  "stage_type": "in_progress",
  "maps_to_status": "In Progress",
  "wip_limit": 5
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤100) | **yes** | Unique together with `pipeline` |
| `order` | int ≥0 | no | Default `0` |
| `color` | string (≤7) | no | Hex, default `#6B7280` |
| `stage_type` | string | no | `open` \| `in_progress` \| `completed`, default `open` |
| `maps_to_status` | string (≤50) \| null | no | When set, entering the stage rewrites `Task.status` |
| `wip_limit` | int ≥0 \| null | no | `null` = unlimited; enforced by `TaskMoveView` |

**Response `201 Created`**

```json
{
  "id": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
  "name": "QA",
  "order": 3,
  "color": "#8B5CF6",
  "stage_type": "in_progress",
  "maps_to_status": "In Progress",
  "wip_limit": 5,
  "task_count": 0,
  "created_at": "2026-07-24T10:00:00Z",
  "updated_at": "2026-07-24T10:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser (checked before the pipeline lookup) |
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | Unknown `pipeline_pk` / other org |
| `500` | — | Duplicate `(pipeline, name)` — the DB `unique_together` is not surfaced by the serializer |

#### `POST /api/tasks/pipelines/<str:pipeline_pk>/stages/reorder/`

| | |
|---|---|
| **View** | `TaskStageReorderView` — `backend/tasks/views/kanban_views.py:620` |
| **URL name** | `api_tasks:stage_reorder` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`@transaction.atomic`. Every id must belong to `pipeline_pk`, otherwise the whole call is rejected. `order` is rewritten to the array index, so the first id gets `order = 0`.

**Request body**

```json
{
  "stage_ids": [
    "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
    "1111aaaa-2222-4bbb-8ccc-3333dddd4444",
    "5555eeee-6666-4fff-8000-7777aaaa8888"
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_ids` | list\<uuid\> | **yes** | Read via `request.data.get("stage_ids", [])`; an empty/missing list is a no-op that still returns 200 |

**Response `200 OK`**

```json
{ "message": "Stages reordered successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Invalid stage IDs provided"}` | Any id is unknown, duplicated, or belongs to another pipeline |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser |
| `404` | `{"detail": "No TaskPipeline matches the given query."}` | Unknown `pipeline_pk` / other org |

#### `PUT /api/tasks/stages/<str:pk>/`

| | |
|---|---|
| **View** | `TaskStageDetailView` — `backend/tasks/views/kanban_views.py:567` |
| **URL name** | `api_tasks:stage_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No `get` on this view. The serializer runs with `partial=True`, so PUT behaves as a partial update. A stage cannot be moved between pipelines here (`pipeline` is not a serializer field).

**Request body**

```json
{ "name": "QA Review", "wip_limit": 3, "color": "#8B5CF6" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤100) | no | |
| `order` | int ≥0 | no | |
| `color` | string (≤7) | no | |
| `stage_type` | string | no | `open` \| `in_progress` \| `completed` |
| `maps_to_status` | string \| null | no | |
| `wip_limit` | int \| null | no | |

**Response `200 OK`**

```json
{
  "id": "8b7a6c5d-4e3f-4a2b-9c8d-7e6f5a4b3c2d",
  "name": "QA Review",
  "order": 3,
  "color": "#8B5CF6",
  "stage_type": "in_progress",
  "maps_to_status": "In Progress",
  "wip_limit": 3,
  "task_count": 2,
  "created_at": "2026-07-24T10:00:00Z",
  "updated_at": "2026-07-24T12:30:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"stage_type": ["\"blocked\" is not a valid choice."]}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser |
| `404` | `{"detail": "No TaskStage matches the given query."}` | Unknown pk / other org |

#### `DELETE /api/tasks/stages/<str:pk>/`

| | |
|---|---|
| **View** | `TaskStageDetailView` — `backend/tasks/views/kanban_views.py:567` |
| **URL name** | `api_tasks:stage_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **org ADMIN or Django superuser only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete, refused while the stage still holds tasks.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Cannot delete stage with 2 tasks. Move tasks first."}` | `stage.tasks.count() > 0` |
| `403` | `{"error": "Permission denied"}` | Not an admin/superuser |
| `404` | `{"detail": "No TaskStage matches the given query."}` | Unknown pk / other org |

### Boards

#### `GET /api/boards/`

| | |
|---|---|
| **View** | `BoardListCreateView` — `backend/tasks/views/board_views.py:21` |
| **URL name** | `api_boards:board_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns boards in the caller's org where the caller is the owner **or** a member, newest first. Paginated with `LimitOffsetPagination` (`PAGE_SIZE = 10`) and a standard `count`/`next`/`previous`/`results` envelope.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | int | no | Page size (default 10) |
| `offset` | int | no | Pagination offset |
| `search` | string | no | `name__icontains` |
| `archived` | bool-ish | no | `true`/`1`/`yes` (case-insensitive) → archived boards, anything else → non-archived. Omit to get both |

**Response `200 OK`** (`BoardListSerializer`)

```json
{
  "count": 3,
  "next": "http://localhost:8000/api/boards/?limit=10&offset=10",
  "previous": null,
  "results": [
    {
      "id": "aabbccdd-1122-4334-8556-77889900aabb",
      "name": "Q3 Launch",
      "description": "Launch checklist",
      "owner": {
        "id": "9f8e…",
        "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" },
        "role": "ADMIN",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": true,
        "phone": "+15551234567",
        "date_of_joining": "2025-01-10",
        "is_active": true,
        "created_at": "2025-01-10T08:00:00Z"
      },
      "is_archived": false,
      "member_count": 4,
      "column_count": 3,
      "task_count": 12,
      "created_at": "2026-06-01T09:00:00Z",
      "updated_at": "2026-07-20T15:45:00Z"
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401` | `{"detail": "Authentication credentials were not provided."}` | No/invalid bearer token |
| `403` | `{"detail": "Organization context is required. Please login again."}` | No org context |

#### `POST /api/boards/`

| | |
|---|---|
| **View** | `BoardListCreateView` — `backend/tasks/views/board_views.py:21` |
| **URL name** | `api_boards:board_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — any org member |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

The creator is saved as `owner` and inserted into `BoardMember` with `role="owner"`. Unless `create_default_columns` is explicitly `false`, three columns are created: To Do (`#EF4444`, order 1), In Progress (`#F59E0B`, order 2), Done (`#10B981`, order 3).

**Request body**

```json
{
  "name": "Q3 Launch",
  "description": "Launch checklist",
  "is_archived": false,
  "create_default_columns": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | **yes** | |
| `description` | string | no | |
| `is_archived` | bool | no | Default `false` |
| `create_default_columns` | bool | no | Read from `request.data`, not on the serializer. Defaults to `true` |

`owner`, `org`, `members`, `columns`, `created_by`, `updated_by`, `created_at`, `updated_at` are read-only.

**Response `201 Created`** (`BoardSerializer`, `fields = "__all__"`)

```json
{
  "id": "aabbccdd-1122-4334-8556-77889900aabb",
  "name": "Q3 Launch",
  "description": "Launch checklist",
  "is_archived": false,
  "owner": { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" }, "role": "ADMIN", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+15551234567", "date_of_joining": "2025-01-10", "is_active": true, "created_at": "2025-01-10T08:00:00Z" },
  "members": [
    {
      "id": "ffee…",
      "profile": { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" }, "role": "ADMIN", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+15551234567", "date_of_joining": "2025-01-10", "is_active": true, "created_at": "2025-01-10T08:00:00Z" },
      "role": "owner",
      "created_at": "2026-06-01T09:00:00Z",
      "updated_at": "2026-06-01T09:00:00Z",
      "created_by": "3d2c…",
      "updated_by": null,
      "board": "aabbccdd-1122-4334-8556-77889900aabb",
      "org": "0a0b…"
    }
  ],
  "columns": [
    { "id": "c0c0…", "name": "To Do", "order": 1, "color": "#EF4444", "limit": null, "task_count": 0 },
    { "id": "c1c1…", "name": "In Progress", "order": 2, "color": "#F59E0B", "limit": null, "task_count": 0 },
    { "id": "c2c2…", "name": "Done", "order": 3, "color": "#10B981", "limit": null, "task_count": 0 }
  ],
  "member_count": 1,
  "task_count": 0,
  "org": "0a0b1c2d-3e4f-4a5b-8c9d-0e1f2a3b4c5d",
  "created_by": "3d2c…",
  "updated_by": null,
  "created_at": "2026-06-01T09:00:00Z",
  "updated_at": "2026-06-01T09:00:00Z"
}
```

The `columns` array is serialized from the in-memory `board` instance and may be empty in the create response even when the default columns were written.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation |
| `403` | `{"detail": "Organization context is required. Please login again."}` | No org context |

#### `GET /api/boards/<str:pk>/`

| | |
|---|---|
| **View** | `BoardDetailView` — `backend/tasks/views/board_views.py:126` |
| **URL name** | `api_boards:board_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — owner or board member |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`** — `BoardSerializer`, same shape as the `POST /api/boards/` 201 body (nested `owner`, `members`, `columns`, plus `member_count`/`task_count`).

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Board not found or access denied"}` | Board exists in the org but the caller is neither owner nor member |
| `404` | `{"detail": "No Board matches the given query."}` | Unknown pk / other org |

#### `PUT /api/boards/<str:pk>/`

| | |
|---|---|
| **View** | `BoardDetailView` — `backend/tasks/views/board_views.py:126` |
| **URL name** | `api_boards:board_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — `BoardMember.role` must be `owner` or `admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Serializer runs with `partial=True`, so PUT and PATCH are functionally identical here.

**Request body**

```json
{ "name": "Q3 Launch (revised)", "is_archived": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | no | Partial mode |
| `description` | string | no | |
| `is_archived` | bool | no | |

**Response `200 OK`** — `BoardSerializer` (same shape as the create response).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field may not be blank."]}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | Caller has no membership row, or `role == "member"` |
| `404` | `{"error": "Board not found or access denied"}` | Caller is neither owner nor member |
| `404` | `{"detail": "No Board matches the given query."}` | Unknown pk / other org |

#### `PATCH /api/boards/<str:pk>/`

| | |
|---|---|
| **View** | `BoardDetailView` — `backend/tasks/views/board_views.py:126` |
| **URL name** | `api_boards:board_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — `BoardMember.role` must be `owner` or `admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Byte-for-byte the same implementation as `put`.

**Request body**

```json
{ "is_archived": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | no | |
| `description` | string | no | |
| `is_archived` | bool | no | |

**Response `200 OK`** — `BoardSerializer` (same shape as the create response).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {…}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | No membership row, or `role == "member"` |
| `404` | `{"error": "Board not found or access denied"}` | Caller is neither owner nor member |

#### `DELETE /api/boards/<str:pk>/`

| | |
|---|---|
| **View** | `BoardDetailView` — `backend/tasks/views/board_views.py:126` |
| **URL name** | `api_boards:board_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — **board owner only** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete; columns, tasks and membership rows cascade.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": "Only board owner can delete the board"}` | Caller is a member/admin but not `board.owner` |
| `404` | `{"error": "Board not found or access denied"}` | Caller is neither owner nor member |
| `404` | `{"detail": "No Board matches the given query."}` | Unknown pk / other org |

### Board columns

#### `GET /api/boards/<str:board_pk>/columns/`

| | |
|---|---|
| **View** | `BoardColumnListCreateView` — `backend/tasks/views/board_views.py:268` |
| **URL name** | `api_boards:column_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — owner or board member |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns a bare array (no pagination envelope), ordered by `order` (model `Meta.ordering`), with every column's tasks nested inline.

**Response `200 OK`** (`BoardColumnSerializer`, `fields = "__all__"`)

```json
[
  {
    "id": "c0c0d0d0-1111-4222-8333-444455556666",
    "name": "To Do",
    "order": 1,
    "color": "#EF4444",
    "limit": null,
    "task_count": 2,
    "tasks": [
      {
        "id": "t1t1t1t1-2222-4333-8444-555566667777",
        "title": "Draft launch email",
        "description": "Include the pricing table",
        "order": 1,
        "priority": "high",
        "due_date": "2026-08-01T17:00:00Z",
        "completed_at": null,
        "is_completed": false,
        "is_overdue": false,
        "assigned_to": [],
        "account": null,
        "contact": null,
        "opportunity": null,
        "column": "c0c0d0d0-1111-4222-8333-444455556666",
        "org": "0a0b…",
        "created_by": "3d2c…",
        "updated_by": null,
        "created_at": "2026-06-02T09:00:00Z",
        "updated_at": "2026-06-02T09:00:00Z"
      }
    ],
    "board": "aabbccdd-1122-4334-8556-77889900aabb",
    "org": "0a0b1c2d-3e4f-4a5b-8c9d-0e1f2a3b4c5d",
    "created_by": "3d2c…",
    "updated_by": null,
    "created_at": "2026-06-01T09:00:00Z",
    "updated_at": "2026-06-01T09:00:00Z"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Board not found or access denied"}` | Caller is neither owner nor member |
| `404` | `{"detail": "No Board matches the given query."}` | Unknown `board_pk` / other org |

#### `POST /api/boards/<str:board_pk>/columns/`

| | |
|---|---|
| **View** | `BoardColumnListCreateView` — `backend/tasks/views/board_views.py:268` |
| **URL name** | `api_boards:column_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — `BoardMember.role` must be `owner` or `admin` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`board` and `org` are read-only and injected server-side from the URL.

**Request body**

```json
{ "name": "Blocked", "order": 4, "color": "#6B7280", "limit": 5 }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤100) | **yes** | Unique together with `board` |
| `order` | int ≥0 | no | Default `0` |
| `color` | string (≤7) | no | Hex, default `#6B7280` |
| `limit` | int ≥0 \| null | no | WIP limit — stored but not enforced by any board endpoint |

**Response `201 Created`** — `BoardColumnSerializer` (same shape as a GET element; `tasks` is `[]`).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation |
| `403` | `{"error": "Permission denied"}` | No membership row, or `role == "member"` |
| `404` | `{"detail": "No Board matches the given query."}` | Unknown `board_pk` / other org |
| `500` | — | Duplicate `(board, name)` — the `unique_together` is not surfaced by the serializer |

### Board tasks

#### `GET /api/boards/columns/<str:column_pk>/tasks/`

| | |
|---|---|
| **View** | `BoardTaskListCreateView` — `backend/tasks/views/board_views.py:339` |
| **URL name** | `api_boards:task_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — owner or board member |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Bare array, ordered by `order`. `BoardTask` is a distinct model from the CRM `Task` — it has its own lowercase priority scale (`low`/`medium`/`high`/`urgent`).

**Response `200 OK`** (`BoardTaskSerializer`, `fields = "__all__"`)

```json
[
  {
    "id": "t1t1t1t1-2222-4333-8444-555566667777",
    "title": "Draft launch email",
    "description": "Include the pricing table",
    "order": 1,
    "priority": "high",
    "due_date": "2026-08-01T17:00:00Z",
    "completed_at": null,
    "is_completed": false,
    "is_overdue": false,
    "assigned_to": [
      { "id": "9f8e…", "user_details": { "email": "sales@acme.test", "id": "3d2c…", "name": "Dana Sales", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T09:12:00Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+15551234567", "date_of_joining": "2025-01-10", "is_active": true, "created_at": "2025-01-10T08:00:00Z" }
    ],
    "account": null,
    "contact": null,
    "opportunity": null,
    "column": "c0c0d0d0-1111-4222-8333-444455556666",
    "org": "0a0b1c2d-3e4f-4a5b-8c9d-0e1f2a3b4c5d",
    "created_by": "3d2c…",
    "updated_by": null,
    "created_at": "2026-06-02T09:00:00Z",
    "updated_at": "2026-06-02T09:00:00Z"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Access denied"}` | Caller is neither owner nor member of the column's board |
| `404` | `{"detail": "No BoardColumn matches the given query."}` | Unknown `column_pk` / other org |

#### `POST /api/boards/columns/<str:column_pk>/tasks/`

| | |
|---|---|
| **View** | `BoardTaskListCreateView` — `backend/tasks/views/board_views.py:339` |
| **URL name** | `api_boards:task_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — any `BoardMember` of the board (any role) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`column` and `org` are read-only and injected from the URL. `assigned_to_ids` is a write-only list handled after `save()` via `assigned_to.set(...)`, scoped to the caller's org. Send JSON — with `multipart/form-data` the view reads `data["assigned_to_ids"]` off a `QueryDict`, which yields only the last value.

**Request body**

```json
{
  "title": "Draft launch email",
  "description": "Include the pricing table",
  "order": 1,
  "priority": "high",
  "due_date": "2026-08-01T17:00:00Z",
  "assigned_to_ids": ["9f8e7d6c-5b4a-4392-8172-0a1b2c3d4e5f"],
  "account": null,
  "contact": null,
  "opportunity": null
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤255) | **yes** | |
| `description` | string | no | |
| `order` | int ≥0 | no | Default `0` |
| `priority` | string | no | `low` \| `medium` \| `high` \| `urgent`, default `medium` |
| `due_date` | datetime | no | `DateTimeField` (unlike CRM tasks, which use a date) |
| `assigned_to_ids` | list\<uuid\> | no | Write-only; filtered to the caller's org |
| `account` | uuid | no | Optional CRM link |
| `contact` | uuid | no | Optional CRM link |
| `opportunity` | uuid | no | Optional CRM link |

**Response `201 Created`** — `BoardTaskSerializer` (same shape as a GET element).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"title": ["This field is required."]}}` | Serializer validation |
| `403` | `{"error": "Access denied"}` | Caller has no `BoardMember` row for the board |
| `404` | `{"detail": "No BoardColumn matches the given query."}` | Unknown `column_pk` / other org |

#### `PUT /api/boards/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `BoardTaskDetailView` — `backend/tasks/views/board_views.py:415` |
| **URL name** | `api_boards:task_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — any `BoardMember` of the board (any role) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

The view implements only `put` and `delete` — there is **no** `GET` and no `PATCH` for a single board task (read it through the column listing). The serializer runs with `partial=True`, so PUT is a partial update. `column` is in `read_only_fields`, so despite the docstring ("including moving to different column") a column change sent in the body is silently ignored.

**Request body**

```json
{ "title": "Draft launch email v2", "priority": "urgent", "order": 2, "assigned_to_ids": ["9f8e7d6c-5b4a-4392-8172-0a1b2c3d4e5f"] }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤255) | no | Partial mode |
| `description` | string | no | |
| `order` | int ≥0 | no | Reordering within the column |
| `priority` | string | no | `low` \| `medium` \| `high` \| `urgent` |
| `due_date` | datetime | no | |
| `assigned_to_ids` | list\<uuid\> | no | Replaces the assignee set |
| `account` / `contact` / `opportunity` | uuid \| null | no | Optional CRM links |

**Response `200 OK`** — `BoardTaskSerializer` (same shape as a GET element).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"priority": ["\"critical\" is not a valid choice."]}}` | Serializer validation |
| `403` | `{"error": "Access denied"}` | Caller has no `BoardMember` row for the board |
| `404` | `{"detail": "No BoardTask matches the given query."}` | Unknown pk / other org |

#### `DELETE /api/boards/tasks/<str:pk>/`

| | |
|---|---|
| **View** | `BoardTaskDetailView` — `backend/tasks/views/board_views.py:415` |
| **URL name** | `api_boards:task_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`, `HasOrgContext`) — `BoardMember.role` in `owner`/`admin`/`member` (i.e. any membership row) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": "Permission denied"}` | Caller has no `BoardMember` row for the board |
| `404` | `{"detail": "No BoardTask matches the given query."}` | Unknown pk / other org |


---

## Cases (`/api/cases/`)

**URLconfs:** `backend/cases/urls.py`, `backend/cases/time_entry_urls.py` · **Namespaces:** `api_cases`, `api_time_entries`

The largest app in the project: a full support-desk built on top of the CRM. Beyond case CRUD it covers a kanban pipeline/stage system, a Solutions knowledge base with publish workflow, SLA/escalation policies, assignment routing rules, inbound email-to-case ingestion, watchers, parent/child case trees, merge and unmerge, time tracking, multi-step approvals, CSV import, bulk operations, CSAT surveys, and a suite of analytics dashboards.

Its 63 routes are grouped below by capability. Two additional mounts belong to this app: `/api/time-entries/` (standalone time-entry CRUD, `backend/cases/time_entry_urls.py`) and the anonymous `POST|GET /api/public/csat/<token>/` survey endpoint, which is wired directly in `backend/common/app_urls/__init__.py` because the customer reaches it from an emailed link with no auth context.

> **Route-ordering note.** `backend/cases/urls.py` deliberately declares every literal-prefix route (`kanban/`, `solutions/`, `analytics/…`, `bulk/…`, `approvals/…`) *before* the `<str:pk>/` catch-all, and the file carries comments to that effect. Preserve that ordering when adding routes, or the new path will be swallowed by `CaseDetailView`.



---

### Cases — core CRUD

All endpoints in this section are mounted under the `api_cases` namespace at `/api/cases/`.

Authentication is the project default (`backend/crm/settings.py:246`): `common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.authentication.JWTAuthentication`, `common.external_auth.APIKeyAuthentication` — i.e. `Authorization: Bearer <access_token>` for the web/mobile clients, `Token: <api_key>` for server integrations.

Org scoping is enforced by `common.permissions.HasOrgContext` (`backend/common/permissions.py:11`), which requires `request.profile` **and** `request.org` to be set by `common.middleware.get_company.GetProfileAndOrg`. For JWT auth the org is read from the signed `org_id` claim, **not** from the `org` request header (`backend/common/middleware/get_company.py:117`) — the header is only advertised in the OpenAPI schema via `cases.swagger_params.organization_params`.

#### `GET /api/cases/`

| | |
|---|---|
| **View** | `CaseListView` — `backend/cases/views.py:141` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-admin profiles only see cases where they are the creator, an assignee, or a watcher. Admins (`profile.role == "ADMIN"` or `profile.is_admin`) see every case in the org.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | `LimitOffsetPagination` page size. Defaults to `PAGE_SIZE = 10`. |
| `offset` | integer | No | `LimitOffsetPagination` start index. |
| `name` | string | No | `name__icontains` filter. |
| `status` | string (repeatable) | No | Single value → exact match; repeated (`?status=New&status=Assigned&status=Pending`) → `status__in`. |
| `priority` | string | No | One of `Low`, `Normal`, `High`, `Urgent`. |
| `account` | UUID | No | Exact `account` FK match. |
| `case_type` | string | No | One of `Question`, `Incident`, `Problem`. |
| `assigned_to` | UUID (repeatable) | No | `assigned_to__id__in`. |
| `tags` | UUID (repeatable) | No | `tags__id__in`. |
| `search` | string | No | `name__icontains` OR `description__icontains`. |
| `created_at__gte` | ISO-8601 datetime | No | Lower bound on `created_at`. |
| `created_at__lte` | ISO-8601 datetime | No | Upper bound on `created_at`. |
| `sla_breached` | `"true"` | No | Wall-clock approximation of a first-response OR resolution breach (raw SQL `INTERVAL`, Postgres-only). |
| `ordering` | string | No | Whitelisted: `created_at`, `-created_at`, `priority`, `-priority`, `id`, `-id`, `name`, `-name`. Anything else is ignored (default `-id`). |
| `include_deleted` | `"true"` | No | Admin-only; includes `is_active=False` rows. Ignored for non-admins. |
| `show_merged` | `"true"` | No | Includes merged duplicates (`merged_into` set / `status="Duplicate"`), hidden by default. |
| `cf_<key>` | string | No | Custom-field filter — `?cf_severity=S2` → `custom_fields__contains={"severity": "S2"}`. |

**Response `200 OK`**

```json
{
  "cases_count": 42,
  "offset": 32,
  "cases": [
    {
      "id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "name": "Login page returns 500",
      "status": "Assigned",
      "priority": "High",
      "case_type": "Incident",
      "closed_on": null,
      "description": "Customer cannot sign in after the 3.2 release.",
      "created_by": {
        "id": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d",
        "email": "dana@acme-support.com",
        "name": "Dana Agent",
        "profile_pic": null
      },
      "created_at": "2026-07-20T09:14:03.482000Z",
      "is_active": true,
      "account": {
        "id": "a1b2c3d4-e5f6-4708-9a1b-2c3d4e5f6071",
        "name": "Globex Ltd",
        "email": "ops@globex.example",
        "phone": "+14155550123",
        "website": "https://globex.example",
        "industry": "SOFTWARE",
        "cases": [{ "id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51", "name": "Login page returns 500" }],
        "tags": [],
        "assigned_to": [],
        "contacts": [],
        "teams": [],
        "account_attachment": [],
        "org": { "id": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22", "name": "Acme Support", "api_key": "8f0c…" }
      },
      "contacts": [],
      "teams": [],
      "assigned_to": [
        {
          "id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e",
          "user_details": { "email": "dana@acme-support.com", "profile_pic": null },
          "role": "USER",
          "address": null,
          "has_marketing_access": false,
          "has_sales_access": true,
          "phone": "+14155550111",
          "date_of_joining": "2025-02-01",
          "is_active": true,
          "created_at": "2025-02-01T10:00:00Z"
        }
      ],
      "tags": [
        {
          "id": "b7e1c2d3-4a5b-4c6d-8e9f-0a1b2c3d4e5f",
          "name": "billing",
          "slug": "billing",
          "color": "#F59E0B",
          "description": "",
          "is_active": true,
          "created_at": "2025-06-11T08:00:00Z"
        }
      ],
      "org": { "id": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22", "name": "Acme Support", "api_key": "8f0c…" },
      "custom_fields": { "severity": "S2" },
      "escalation_count": 1,
      "last_escalation_fired_at": "2026-07-21T13:00:00Z",
      "sla_first_response_hours": 4,
      "sla_resolution_hours": 24,
      "first_response_at": null,
      "resolved_at": null,
      "sla_paused_at": null,
      "first_response_sla_deadline": "2026-07-20T13:14:03.482000Z",
      "resolution_sla_deadline": "2026-07-21T09:14:03.482000Z",
      "is_sla_first_response_breached": true,
      "is_sla_resolution_breached": false,
      "parent": null,
      "is_problem": false,
      "parent_summary": null,
      "child_count": 0,
      "time_summary": {
        "total_minutes": 95,
        "billable_minutes": 60,
        "last_entry_at": "2026-07-22T11:05:00Z",
        "by_profile": [
          { "profile_id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e", "name": "dana@acme-support.com", "minutes": 95 }
        ]
      }
    }
  ],
  "status": [["New", "New"], ["Assigned", "Assigned"], ["Pending", "Pending"], ["Closed", "Closed"], ["Rejected", "Rejected"], ["Duplicate", "Duplicate"]],
  "priority": [["Low", "Low"], ["Normal", "Normal"], ["High", "High"], ["Urgent", "Urgent"]],
  "type_of_case": [["Question", "Question"], ["Incident", "Incident"], ["Problem", "Problem"]],
  "accounts_list": [{ "id": "a1b2c3d4-e5f6-4708-9a1b-2c3d4e5f6071", "name": "Globex Ltd", "…": "full AccountSerializer shape" }],
  "contacts_list": [
    {
      "id": "c0ffee00-1111-4222-8333-444455556666",
      "first_name": "Rita",
      "last_name": "Nowak",
      "email": "rita@globex.example",
      "phone": "+14155550190",
      "organization": "Globex Ltd",
      "title": "IT Manager",
      "department": "IT",
      "do_not_call": false,
      "linkedin_url": "",
      "address_line": "",
      "city": "",
      "state": "",
      "postcode": "",
      "country": null,
      "assigned_to": [],
      "teams": [],
      "tags": [],
      "description": "",
      "created_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d",
      "created_at": "2025-09-02T12:00:00Z",
      "is_active": true,
      "org": { "id": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22", "name": "Acme Support", "api_key": "8f0c…" },
      "account": "a1b2c3d4-e5f6-4708-9a1b-2c3d4e5f6071",
      "contact_attachment": [],
      "custom_fields": {}
    }
  ]
}
```

Notes on the pagination fields: `cases_count` is the total row count of the filtered queryset (`LimitOffsetPagination.count`); `offset` is a home-grown "how many rows remain from the last returned id" hint — it is `null` when the current page ends the queryset and `0` when the page is empty.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | Missing/invalid token. |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails (no profile / no org / inactive profile). |

#### `POST /api/cases/`

| | |
|---|---|
| **View** | `CaseListView` — `backend/cases/views.py:256` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Accepts `application/json` or `multipart/form-data` (the latter is required to attach a file). M2M list fields may be sent as JSON arrays of UUID strings, arrays of `{"id": "..."}` objects, or as a JSON-encoded string of either.

**Request body**

```json
{
  "name": "Login page returns 500",
  "status": "New",
  "priority": "High",
  "case_type": "Incident",
  "description": "Customer cannot sign in after the 3.2 release.",
  "account": "a1b2c3d4-e5f6-4708-9a1b-2c3d4e5f6071",
  "closed_on": null,
  "is_active": true,
  "custom_fields": { "severity": "S2" },
  "parent": null,
  "is_problem": false,
  "contacts": ["c0ffee00-1111-4222-8333-444455556666"],
  "teams": ["7a8b9c0d-1e2f-4304-8516-273849506172"],
  "assigned_to": ["5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e"],
  "tags": ["b7e1c2d3-4a5b-4c6d-8e9f-0a1b2c3d4e5f"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (max 64) | Yes | `CaseCreateSerializer.validate_name` rejects a name that already exists (case-insensitive) inside the org. |
| `status` | enum | Yes | `New` \| `Assigned` \| `Pending` \| `Closed` \| `Rejected` \| `Duplicate`. |
| `priority` | enum | Yes | `Low` \| `Normal` \| `High` \| `Urgent`. Drives the auto-SLA defaults (`backend/cases/workflow.py`): first response 24/8/4/1 h, resolution 72/48/24/4 h. |
| `case_type` | enum | No | `Question` \| `Incident` \| `Problem`. Read from `request.data` and passed to `serializer.save()`. |
| `closed_on` | date (`YYYY-MM-DD`) | No | Required by `Case.clean()` when `status = "Closed"`. |
| `description` | string | No | Free text. |
| `is_active` | boolean | No | Defaults `true`. |
| `account` | UUID | No | FK to `accounts.Account`. Becomes read-only on update. |
| `custom_fields` | object or JSON string | No | Validated against the org's `common.CustomFieldDefinition` rows for `target_model="Case"`. |
| `parent` | UUID | No | Parent case (ITIL problem→incident). Must be same-org, not self, not `Duplicate`. |
| `is_problem` | boolean | No | Marks the case as an umbrella "problem" ticket. |
| `contacts` | array of UUID / `{id}` / JSON string | No | Added to `case.contacts` (org-scoped). |
| `teams` | array of UUID / `{id}` / JSON string | No | Added to `case.teams` (org-scoped). |
| `assigned_to` | array of UUID / `{id}` / JSON string | No | Added to `case.assigned_to` (active org profiles only); triggers `send_email_to_assigned_user` Celery task. |
| `tags` | array of UUID / `{id}` / JSON string | No | Added to `case.tags` (active org tags only). |
| `case_attachment` | file (multipart) | No | Read from `request.FILES`; creates an `Attachments` row bound to the case. |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Case Created Successfully",
  "id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
  "cases_obj": { "…": "full CaseSerializer object (see GET /api/cases/)" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["Case already exists with this name"]}}` | Serializer validation failure. |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {"severity": "value is not one of the allowed options"}}}` | `common.custom_fields.validate_payload` rejected the payload. |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | Missing/invalid token. |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails. |

#### `GET /api/cases/<pk>/`

| | |
|---|---|
| **View** | `CaseDetailView` — `backend/cases/views.py:586` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-admins must be the case's creator or an assignee.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `show_merged` | `"true"` | No | View a merged duplicate directly instead of receiving the redirect payload. |

**Response `200 OK`** (normal case)

```json
{
  "cases_obj": { "…": "full CaseSerializer object (see GET /api/cases/)" },
  "attachments": [
    {
      "id": "e1e2e3e4-0000-4111-8222-333344445555",
      "created_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d",
      "file_name": "browser-console.png",
      "created_at": "2026-07-20T09:20:11Z",
      "file_path": "/media/attachments/2026/07/browser-console.png",
      "content_type": "case",
      "object_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "org": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22"
    }
  ],
  "comments": [
    {
      "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
      "comment": "Asked the customer for a HAR file.",
      "commented_on": "2026-07-20T10:02:00Z",
      "commented_by": {
        "id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e",
        "user_details": { "email": "dana@acme-support.com", "profile_pic": null }
      },
      "content_type": "case",
      "object_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "org": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22",
      "is_internal": false
    }
  ],
  "internal_notes": [],
  "contacts": [{ "…": "ContactSerializer objects" }],
  "solutions": [
    {
      "id": "50111111-2222-4333-8444-555566667777",
      "title": "Clearing a stale session cookie",
      "description": "Steps to clear …",
      "status": "approved",
      "is_published": true,
      "org": { "id": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22", "name": "Acme Support", "api_key": "8f0c…" },
      "case_count": 4,
      "created_at": "2026-01-12T09:00:00Z",
      "updated_at": "2026-05-02T15:30:00Z",
      "created_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d",
      "updated_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d"
    }
  ],
  "activities": [
    {
      "id": "ac000001-1111-4222-8333-444455556666",
      "action": "STATUS_CHANGED",
      "user": {
        "id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e",
        "user_details": { "email": "dana@acme-support.com", "profile_pic": null }
      },
      "entity_type": "Case",
      "entity_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "entity_name": "Login page returns 500",
      "description": "Status changed from New to Assigned",
      "metadata": { "from": "New", "to": "Assigned" },
      "created_at": "2026-07-20T09:30:00Z"
    }
  ],
  "email_messages": [
    {
      "id": "em000001-1111-4222-8333-444455556666",
      "case": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "direction": "inbound",
      "message_id": "<CAB1234@mail.globex.example>",
      "in_reply_to": "",
      "from_address": "rita@globex.example",
      "to_addresses": "support@acme-support.com",
      "cc_addresses": "",
      "subject": "Cannot log in",
      "body_text": "Hi, since this morning …",
      "body_html": "",
      "received_at": "2026-07-20T09:13:50Z",
      "drop_reason": "",
      "created_at": "2026-07-20T09:14:03Z"
    }
  ],
  "merged_from_cases": [
    { "id": "9a9a9a9a-0000-4111-8222-333344445555", "name": "Cannot sign in (dup)", "merged_at": "2026-07-21T08:00:00Z" }
  ],
  "custom_field_definitions": [
    {
      "id": "cf000001-1111-4222-8333-444455556666",
      "target_model": "Case",
      "key": "severity",
      "label": "Severity",
      "field_type": "select",
      "options": ["S1", "S2", "S3"],
      "is_required": false,
      "is_filterable": true,
      "display_order": 1,
      "is_active": true,
      "created_at": "2026-02-01T00:00:00Z",
      "updated_at": "2026-02-01T00:00:00Z"
    }
  ],
  "status": [["New", "New"], ["Assigned", "Assigned"], ["Pending", "Pending"], ["Closed", "Closed"], ["Rejected", "Rejected"], ["Duplicate", "Duplicate"]],
  "priority": [["Low", "Low"], ["Normal", "Normal"], ["High", "High"], ["Urgent", "Urgent"]],
  "type_of_case": [["Question", "Question"], ["Incident", "Incident"], ["Problem", "Problem"]],
  "comment_permission": true,
  "users_mention": [{ "user__email": "dana@acme-support.com" }]
}
```

`attachments`, `comments` (public only) and `internal_notes` are newest-first; `activities` is capped at 20 rows and `email_messages` at 50 (`drop_reason=""` only). `users_mention` is a list of `{"user__email": …}` for admins, `[{"username": <creator email>}]` for other viewers, or `[]`.

**Response `200 OK`** (case was merged into another and `show_merged` was not `"true"`)

```json
{
  "redirect_to": "1c1c1c1c-2222-4333-8444-555566667777",
  "merged_into": "1c1c1c1c-2222-4333-8444-555566667777",
  "source_case_id": "9a9a9a9a-0000-4111-8222-333344445555",
  "source_case_name": "Cannot sign in (dup)"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Case not found"}` | No case with that id inside the caller's org. |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Case org ≠ `request.profile.org` (defensive; the lookup is already org-scoped). |
| `403 Forbidden` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | Missing/invalid token. |

#### `PUT /api/cases/<pk>/`

| | |
|---|---|
| **View** | `CaseDetailView` — `backend/cases/views.py:392` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full replace. Non-admins must be the creator or an assignee. `account` is forced read-only on updates (`CaseCreateSerializer.__init__`). `contacts`, `teams`, `assigned_to` and `tags` are **cleared first** and then re-added from the payload, so omitting them empties the relation. Newly-added assignees get a `send_email_to_assigned_user` notification.

**Request body**

Same shape and field table as `POST /api/cases/` (including `case_attachment` via multipart), except `account` is ignored.

```json
{
  "name": "Login page returns 500",
  "status": "Pending",
  "priority": "Urgent",
  "case_type": "Incident",
  "closed_on": null,
  "description": "Escalated to platform team.",
  "assigned_to": ["5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e"],
  "tags": [],
  "teams": [],
  "contacts": [],
  "custom_fields": { "severity": "S1" }
}
```

**Response `200 OK`**

```json
{ "error": false, "message": "Case Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["Case already exists with this name"]}}` | Serializer validation failure. |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {…}}}` | Custom-field validation failure. |
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Case belongs to a different org. |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. |
| `500` | Django error page / `AttributeError` | `get_object()` returns `None` for an unknown `pk` and the view dereferences it without a guard. |

#### `PATCH /api/cases/<pk>/`

| | |
|---|---|
| **View** | `CaseDetailView` — `backend/cases/views.py:824` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update (`partial=True`). Same permission rules as `PUT`. `closed_on`, `case_type` and `custom_fields` fall back to the stored values when the key is absent. M2M keys (`contacts`, `teams`, `assigned_to`, `tags`) are only cleared/rewritten when the key is **present** in the body. Unlike `PUT`, this method does not send assignment emails and does not accept `case_attachment`.

**Request body**

```json
{ "status": "Closed", "closed_on": "2026-07-24" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| Any of the `POST` body fields | — | No | All optional; only supplied keys are applied. |

**Response `200 OK`**

```json
{ "error": false, "message": "Case Updated Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"status": ["An approval is required before this case can be closed (rule: Manager sign-off)."]}}` | Serializer / model-`clean()` validation failure (approval gate, `closed_on` required on close, parent cycle guards). |
| `400 Bad Request` | `{"error": true, "errors": {"custom_fields": {…}}}` | Custom-field validation failure. |
| `403 Forbidden` | `{"error": true, "errors": "User company does not match with header...."}` | Case belongs to a different org. |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. |

#### `POST /api/cases/<pk>/`

| | |
|---|---|
| **View** | `CaseDetailView` — `backend/cases/views.py:737` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Adds a comment and/or an attachment to the case, then returns the refreshed discussion panes. Non-admins must be the creator or an assignee.

**Request body** (`multipart/form-data` when uploading a file)

```json
{ "comment": "Reproduced on staging — assigning to platform.", "is_internal": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (max 255) | No | When present, a `Comment` row is created with `commented_by = request.profile`. |
| `is_internal` | boolean or `"true"`/`"1"`/`"yes"` | No | Defaults `false`. Internal notes are returned under `internal_notes`, not `comments`. |
| `case_attachment` | file (multipart) | No | Creates an `Attachments` row bound to the case. |

**Response `200 OK`**

```json
{
  "cases_obj": { "…": "full CaseSerializer object" },
  "attachments": [{ "…": "AttachmentsSerializer objects, newest first" }],
  "comments": [{ "…": "public CommentSerializer objects, newest first" }],
  "internal_notes": [{ "…": "internal CommentSerializer objects, newest first" }]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Case belongs to a different org. |
| `403 Forbidden` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. |
| `500` | `Case.DoesNotExist` | Unknown `pk` — the view uses `Case.objects.get(...)` without a guard. |

#### `DELETE /api/cases/<pk>/`

| | |
|---|---|
| **View** | `CaseDetailView` — `backend/cases/views.py:547` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete (`self.object.delete()`). Non-admins must be the **creator** (being an assignee is not enough).

**Response `200 OK`**

```json
{ "error": false, "message": "Case Deleted Successfully." }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "User company doesnot match with header...."}` | Case belongs to a different org. |
| `403 Forbidden` | `{"error": true, "errors": "You do not have Permission to perform this action"}` | Non-admin who did not create the case. |
| `500` | `AttributeError` | Unknown `pk` — `get_object()` returns `None` and is dereferenced. |

### Cases — comments & attachments

#### `PUT /api/cases/comment/<pk>/`

| | |
|---|---|
| **View** | `CaseCommentView` — `backend/cases/views.py:982` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **Comment** id (org-scoped). Allowed for the comment's author, `profile.role == "ADMIN"` or `profile.is_admin`.

**Request body**

```json
{
  "comment": "Reproduced on staging — assigning to platform.",
  "object_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
  "org": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22",
  "is_internal": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (max 255) | Yes | If falsy the view silently skips the update and falls through to the `403` branch below. |
| `object_id` | UUID | Yes | `CommentSerializer` is used non-partial, so the model's required writable fields must be resent. |
| `org` | UUID | Yes | Same reason as `object_id`. |
| `is_internal` | boolean | No | Defaults `false`. |

`content_type`, `commented_by` and `commented_on` are read-only on this serializer.

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Submitted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"object_id": ["This field is required."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Caller is not the author/admin — **or** `comment` was empty/omitted (falls through the same return). |
| `500` | `Comment.DoesNotExist` | Unknown `pk` — `get_object()` uses `.get()` without a guard. |

#### `PATCH /api/cases/comment/<pk>/`

| | |
|---|---|
| **View** | `CaseCommentView` — `backend/cases/views.py:1025` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update; unlike `PUT` it does not require `comment` to be present.

**Request body**

```json
{ "comment": "Updated: platform team confirmed the regression.", "is_internal": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string (max 255) | No | |
| `is_internal` | boolean | No | Flips the note between the public thread and internal notes. |
| `object_id` | UUID | No | Writable but normally omitted. |
| `org` | UUID | No | Writable but normally omitted. |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Updated" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"comment": ["Ensure this field has no more than 255 characters."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Caller is not the author and not an admin. |

#### `DELETE /api/cases/comment/<pk>/`

| | |
|---|---|
| **View** | `CaseCommentView` — `backend/cases/views.py:1066` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You do not have permission to perform this action"}` | Caller is not the author and not an admin. |
| `500` | `Comment.DoesNotExist` | Unknown `pk`. |

#### `DELETE /api/cases/attachment/<pk>/`

| | |
|---|---|
| **View** | `CaseAttachmentView` — `backend/cases/views.py:1104` |
| **URL name** | — (unnamed) |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is the **Attachments** id. Allowed for the uploader (`created_by`), `profile.role == "ADMIN"` or `profile.is_admin`. Note the lookup is `Attachments.objects.get(pk=pk)` with **no org filter**.

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment Deleted Successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "You don't have permission to perform this action."}` | Caller is not the uploader and not an admin. |
| `500` | `Attachments.DoesNotExist` | Unknown `pk`. |

### Cases — solution (KB) linking

#### `POST /api/cases/<pk>/solutions/`

| | |
|---|---|
| **View** | `CaseSolutionLinkView` — `backend/cases/views.py:1143` |
| **URL name** | `api_cases:case_solution_link` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Links an existing `Solution` to the case (M2M `case.solutions`). Idempotent: re-linking returns `200` instead of `201`.

**Request body**

```json
{ "solution_id": "50111111-2222-4333-8444-555566667777" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `solution_id` | UUID | Yes | Must resolve to a `Solution` in the caller's org. |

**Response `201 Created`** (newly linked) / **`200 OK`** (already linked)

```json
{
  "error": false,
  "solution": {
    "id": "50111111-2222-4333-8444-555566667777",
    "title": "Clearing a stale session cookie",
    "description": "Steps to clear …",
    "status": "approved",
    "is_published": true,
    "org": { "id": "3c9f1a76-2b44-4d0e-8f11-77a0c3e91b22", "name": "Acme Support", "api_key": "8f0c…" },
    "case_count": 5,
    "created_at": "2026-01-12T09:00:00Z",
    "updated_at": "2026-05-02T15:30:00Z",
    "created_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d",
    "updated_by": "0b1c2d3e-4f50-4a6b-8c9d-0e1f2a3b4c5d"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "solution_id required"}` | `solution_id` missing/empty. |
| `404 Not Found` | `{"error": true, "errors": "Case not found"}` | No case with that id in the org. |
| `404 Not Found` | `{"error": true, "errors": "Solution not found"}` | No solution with that id in the org. |

#### `DELETE /api/cases/<pk>/solutions/<solution_pk>/`

| | |
|---|---|
| **View** | `CaseSolutionLinkView` — `backend/cases/views.py:1176` |
| **URL name** | `api_cases:case_solution_unlink` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Removes the M2M link. Succeeds even if the solution was not linked.

**Response `204 No Content`**

Empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Case not found"}` | No case with that id in the org. |
| `404 Not Found` | `{"error": true, "errors": "Solution not found"}` | No solution with that id in the org. |

> The class also defines `post(self, request, pk)`; on the two-argument route (`<pk>/solutions/<solution_pk>/`) a `POST` raises `TypeError` (`500`) because `solution_pk` is an unexpected kwarg. Use `POST` only on `<pk>/solutions/`.

### Cases — activity feed

#### `GET /api/cases/<pk>/activities/`

| | |
|---|---|
| **View** | `CaseActivityListView` — `backend/cases/views.py:1212` |
| **URL name** | `api_cases:case_activities` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Paginated, newest-first audit log (`common.Activity` rows with `entity_type="Case"`). Non-admins must be the creator or an assignee.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | `LimitOffsetPagination` page size (default `PAGE_SIZE = 10`). |
| `offset` | integer | No | Start index. |

**Response `200 OK`**

```json
{
  "activities": [
    {
      "id": "ac000001-1111-4222-8333-444455556666",
      "action": "STATUS_CHANGED",
      "user": {
        "id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e",
        "user_details": { "email": "dana@acme-support.com", "profile_pic": null }
      },
      "entity_type": "Case",
      "entity_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
      "entity_name": "Login page returns 500",
      "description": "Status changed from New to Assigned",
      "metadata": { "from": "New", "to": "Assigned" },
      "created_at": "2026-07-20T09:30:00Z"
    }
  ],
  "count": 17,
  "offset": 10
}
```

`offset` follows the same "rows remaining after the last returned id" convention as the case list: `null` on the final page, `0` when empty.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Case not found"}` | No case with that id in the org. |
| `403 Forbidden` | `{"error": true, "errors": "You don't have Permission to perform this action"}` | Non-admin who is neither creator nor assignee. |

### Cases — reopen policy (admin singleton)

#### `GET /api/cases/reopen-policy/`

| | |
|---|---|
| **View** | `ReopenPolicyView` — `backend/cases/views.py:1270` |
| **URL name** | `api_cases:reopen_policy` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `profile.is_admin`) |

One `ReopenPolicy` row per org; the view auto-creates it with model defaults on first read.

**Response `200 OK`**

```json
{
  "is_enabled": true,
  "reopen_window_days": 7,
  "reopen_to_status": "Pending",
  "notify_assigned": true
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Admin access required"}` | Caller is not an org admin. |

#### `PUT /api/cases/reopen-policy/`

| | |
|---|---|
| **View** | `ReopenPolicyView` — `backend/cases/views.py:1285` |
| **URL name** | `api_cases:reopen_policy` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only |

Despite the `PUT` verb the serializer runs with `partial=True`, so any subset of fields is accepted.

**Request body**

```json
{
  "is_enabled": true,
  "reopen_window_days": 14,
  "reopen_to_status": "Assigned",
  "notify_assigned": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `is_enabled` | boolean | No | Master switch for auto-reopen on customer reply. |
| `reopen_window_days` | integer | No | Must be between `1` and `365`. |
| `reopen_to_status` | enum | No | Must be one of `New`, `Assigned`, `Pending` (non-terminal). |
| `notify_assigned` | boolean | No | Email the assignees when a case reopens. |

**Response `200 OK`**

```json
{
  "is_enabled": true,
  "reopen_window_days": 14,
  "reopen_to_status": "Assigned",
  "notify_assigned": false
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"reopen_to_status": ["reopen_to_status must be one of ('New', 'Assigned', 'Pending')"]}}` | Terminal status supplied. |
| `400 Bad Request` | `{"error": true, "errors": {"reopen_window_days": ["reopen_window_days must be between 1 and 365"]}}` | Out-of-range window. |
| `403 Forbidden` | `{"error": true, "errors": "Admin access required"}` | Caller is not an org admin. |

### Cases — Kanban board

#### `GET /api/cases/kanban/`

| | |
|---|---|
| **View** | `CaseKanbanView` — `backend/cases/kanban_views.py:83` |
| **URL name** | `api_cases:case_kanban` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Two modes. Without `pipeline_id` the columns are the six `Case.status` values; with `pipeline_id` the columns are that pipeline's `CaseStage` rows (ordered by `order`) and the queryset is restricted to cases whose stage belongs to the pipeline. Only `is_active=True` cases are returned, each column caps its `cases` array at 100 rows (while `case_count` is the true total), and cards are ordered by `kanban_order`, then `-created_at`. Non-admins (`profile.role != "ADMIN"` and not `user.is_superuser`) only see cases they created or are assigned to.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pipeline_id` | UUID | No | Switches to pipeline mode. Must be an active pipeline in the org. |
| `assigned_to` | UUID | No | Single assignee id (`assigned_to__id`). |
| `priority` | string | No | `Low` \| `Normal` \| `High` \| `Urgent`. |
| `case_type` | string | No | `Question` \| `Incident` \| `Problem`. |
| `search` | string | No | `name__icontains` OR `description__icontains`. |
| `account` | UUID | No | `account_id` exact match. |
| `tags` | UUID | No | Single tag id (`tags__id`). |
| `created_at__gte` | ISO-8601 datetime | No | Lower bound on `created_at`. |
| `created_at__lte` | ISO-8601 datetime | No | Upper bound on `created_at`. |
| `show_merged` | `"true"` | No | Include merged duplicates (hidden by default). |

**Response `200 OK`** — status mode (no `pipeline_id`)

```json
{
  "mode": "status",
  "pipeline": null,
  "columns": [
    {
      "id": "New",
      "name": "New",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "is_status_column": true,
      "wip_limit": null,
      "case_count": 12,
      "cases": [
        {
          "id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
          "name": "Login page returns 500",
          "status": "New",
          "priority": "High",
          "case_type": "Incident",
          "stage": null,
          "kanban_order": "2000.000000",
          "account_name": "Globex Ltd",
          "assigned_to": [
            {
              "id": "5d4c3b2a-1908-4776-b5e4-3f2a1b0c9d8e",
              "user_details": { "email": "dana@acme-support.com", "profile_pic": null },
              "role": "USER",
              "address": null,
              "has_marketing_access": false,
              "has_sales_access": true,
              "phone": "+14155550111",
              "date_of_joining": "2025-02-01",
              "is_active": true,
              "created_at": "2025-02-01T10:00:00Z"
            }
          ],
          "is_sla_breached": true,
          "is_sla_first_response_breached": true,
          "is_sla_resolution_breached": false,
          "escalation_count": 1,
          "last_escalation_fired_at": "2026-07-21T13:00:00Z",
          "created_at": "2026-07-20T09:14:03.482000Z"
        }
      ]
    }
  ],
  "total_cases": 37
}
```

Column order/colors are fixed: `New` (1, `#3B82F6`, open), `Assigned` (2, `#8B5CF6`, open), `Pending` (3, `#F59E0B`, open), `Closed` (4, `#22C55E`, closed), `Rejected` (5, `#EF4444`, rejected), `Duplicate` (6, `#6B7280`, rejected).

**Response `200 OK`** — pipeline mode (`?pipeline_id=…`)

```json
{
  "mode": "pipeline",
  "pipeline": {
    "id": "70000000-1111-4222-8333-444455556666",
    "name": "Support",
    "description": "Default support workflow",
    "is_default": true,
    "is_active": true,
    "stage_count": 5,
    "case_count": 37,
    "created_at": "2026-03-01T08:00:00Z"
  },
  "columns": [
    {
      "id": "80000000-1111-4222-8333-444455556666",
      "name": "In Progress",
      "order": 3,
      "color": "#F59E0B",
      "stage_type": "open",
      "wip_limit": 5,
      "maps_to_status": "Pending",
      "is_status_column": false,
      "case_count": 4,
      "cases": [{ "…": "CaseKanbanCardSerializer objects, same shape as above" }]
    }
  ],
  "total_cases": 21
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | `pipeline_id` does not match an active pipeline in the org. |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails. |

#### `PATCH /api/cases/<pk>/move/`

| | |
|---|---|
| **View** | `CaseMoveView` — `backend/cases/kanban_views.py:230` |
| **URL name** | `api_cases:case_move` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Runs inside `transaction.atomic`. Non-admins (`profile.role != "ADMIN"` and not `user.is_superuser`) must be the creator or an assignee. Moving into a stage with `maps_to_status` set also rewrites `Case.status`; sending `stage_id: null` detaches the case from its pipeline stage.

**Request body**

```json
{
  "stage_id": "80000000-1111-4222-8333-444455556666",
  "above_case_id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
  "below_case_id": "9a9a9a9a-0000-4111-8222-333344445555"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_id` | UUID or `null` | Conditional | Pipeline mode target stage. **At least one of `stage_id` / `status` must be truthy** (`CaseMoveSerializer.validate`). |
| `status` | enum | Conditional | Status-mode target column: `New` \| `Assigned` \| `Pending` \| `Closed` \| `Rejected` \| `Duplicate`. |
| `kanban_order` | decimal (max 15 digits, 6 dp) | No | Explicit ordering value; when present it wins over the `above`/`below` hints. |
| `above_case_id` | UUID or `null` | No | Card directly above the drop position. |
| `below_case_id` | UUID or `null` | No | Card directly below the drop position. |

Ordering resolution (`_calculate_order`): explicit `kanban_order` → midpoint of `above`+`below` → midpoint of `above` and the next card in the column (or `above + 1000` if it is last) → `below - 1000` → otherwise appended as `last + 1000`, or `1000` in an empty column.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Case moved successfully",
  "case": {
    "id": "6f6d9b0e-1e2a-4f5b-9c1d-3a7e8b2c4d51",
    "name": "Login page returns 500",
    "status": "Pending",
    "priority": "High",
    "case_type": "Incident",
    "stage": "80000000-1111-4222-8333-444455556666",
    "kanban_order": "3000.000000",
    "account_name": "Globex Ltd",
    "assigned_to": [{ "…": "ProfileSerializer objects" }],
    "is_sla_breached": false,
    "is_sla_first_response_breached": false,
    "is_sla_resolution_breached": false,
    "escalation_count": 0,
    "last_escalation_fired_at": null,
    "created_at": "2026-07-20T09:14:03.482000Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"non_field_errors": ["Either stage_id or status must be provided"]}}` | Neither target supplied. |
| `400 Bad Request` | `{"error": "Stage 'In Progress' has reached its WIP limit of 5"}` | Target stage's `wip_limit` is already met by other cases. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Non-admin who is neither creator nor assignee. |
| `404 Not Found` | `{"detail": "No Case matches the given query."}` | Unknown case id for the org. |
| `404 Not Found` | `{"detail": "No CaseStage matches the given query."}` | `stage_id` does not exist in the org. |

### Cases — pipelines

#### `GET /api/cases/pipelines/`

| | |
|---|---|
| **View** | `CasePipelineListCreateView` — `backend/cases/kanban_views.py:374` |
| **URL name** | `api_cases:pipeline_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Lists active pipelines for the org (no pagination, no filters).

**Response `200 OK`**

```json
{
  "pipelines": [
    {
      "id": "70000000-1111-4222-8333-444455556666",
      "name": "Support",
      "description": "Default support workflow",
      "is_default": true,
      "is_active": true,
      "stage_count": 5,
      "case_count": 37,
      "created_at": "2026-03-01T08:00:00Z"
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` fails. |

#### `POST /api/cases/pipelines/`

| | |
|---|---|
| **View** | `CasePipelineListCreateView` — `backend/cases/kanban_views.py:386` |
| **URL name** | `api_cases:pipeline_list_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Unless `create_default_stages` is explicitly `false`, five stages are auto-created: New (1, `#3B82F6`, open→`New`), Assigned (2, `#8B5CF6`, open→`Assigned`), In Progress (3, `#F59E0B`, open→`Pending`), Resolved (4, `#22C55E`, closed→`Closed`), Rejected (5, `#EF4444`, rejected→`Rejected`).

**Request body**

```json
{
  "name": "Engineering escalations",
  "description": "Tickets handed to the platform team",
  "is_default": false,
  "is_active": true,
  "create_default_stages": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (max 255) | Yes | |
| `description` | string | No | Nullable. |
| `is_default` | boolean | No | Defaults `false`. A partial unique constraint allows only one default pipeline per org. |
| `is_active` | boolean | No | Defaults `true`. |
| `create_default_stages` | boolean | No | Read straight off `request.data` (not part of the serializer). Defaults `true`. |

**Response `201 Created`**

```json
{
  "id": "70000000-1111-4222-8333-444455556666",
  "name": "Engineering escalations",
  "description": "Tickets handed to the platform team",
  "is_default": false,
  "is_active": true,
  "stages": [
    {
      "id": "80000000-1111-4222-8333-444455556666",
      "name": "New",
      "order": 1,
      "color": "#3B82F6",
      "stage_type": "open",
      "maps_to_status": "New",
      "wip_limit": null,
      "case_count": 0,
      "created_at": "2026-07-24T10:00:00Z",
      "updated_at": "2026-07-24T10:00:00Z"
    }
  ],
  "stage_count": 5,
  "case_count": 0,
  "created_at": "2026-07-24T10:00:00Z",
  "updated_at": "2026-07-24T10:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": "Only admins can create pipelines"}` | Caller is not `ADMIN` / superuser. |

#### `GET /api/cases/pipelines/<pk>/`

| | |
|---|---|
| **View** | `CasePipelineDetailView` — `backend/cases/kanban_views.py:465` |
| **URL name** | `api_cases:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns inactive pipelines too (the lookup only filters on `pk` + `org`).

**Response `200 OK`**

```json
{
  "id": "70000000-1111-4222-8333-444455556666",
  "name": "Support",
  "description": "Default support workflow",
  "is_default": true,
  "is_active": true,
  "stages": [
    {
      "id": "80000000-1111-4222-8333-444455556666",
      "name": "In Progress",
      "order": 3,
      "color": "#F59E0B",
      "stage_type": "open",
      "maps_to_status": "Pending",
      "wip_limit": 5,
      "case_count": 4,
      "created_at": "2026-03-01T08:00:00Z",
      "updated_at": "2026-06-10T12:00:00Z"
    }
  ],
  "stage_count": 5,
  "case_count": 37,
  "created_at": "2026-03-01T08:00:00Z",
  "updated_at": "2026-06-10T12:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | Unknown id for the org. |

#### `PUT /api/cases/pipelines/<pk>/`

| | |
|---|---|
| **View** | `CasePipelineDetailView` — `backend/cases/kanban_views.py:474` |
| **URL name** | `api_cases:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Runs the serializer with `partial=True`, so a subset of fields is accepted; `updated_by` is stamped with the caller. Stages are read-only here — use the stage endpoints.

**Request body**

```json
{ "name": "Support (EMEA)", "is_default": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (max 255) | No | |
| `description` | string | No | |
| `is_default` | boolean | No | Only one default per org (DB constraint). |
| `is_active` | boolean | No | |

**Response `200 OK`**

Same body as `GET /api/cases/pipelines/<pk>/`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["Ensure this field has no more than 255 characters."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | Unknown id for the org. |

#### `DELETE /api/cases/pipelines/<pk>/`

| | |
|---|---|
| **View** | `CasePipelineDetailView` — `backend/cases/kanban_views.py:493` |
| **URL name** | `api_cases:pipeline_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Soft delete — sets `is_active = False`; the row is not removed. Blocked while any case still sits in one of the pipeline's stages.

**Response `204 No Content`**

Empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": "Cannot delete pipeline with 12 cases. Move cases first."}` | Cases still reference stages in this pipeline. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | Unknown id for the org. |

### Cases — pipeline stages

#### `POST /api/cases/pipelines/<pipeline_pk>/stages/`

| | |
|---|---|
| **View** | `CaseStageCreateView` — `backend/cases/kanban_views.py:525` |
| **URL name** | `api_cases:stage_create` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

`pipeline`, `org` and `created_by` are injected by the view. `(pipeline, name)` is unique.

**Request body**

```json
{
  "name": "Waiting on customer",
  "order": 4,
  "color": "#F59E0B",
  "stage_type": "open",
  "maps_to_status": "Pending",
  "wip_limit": 10
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (max 100) | Yes | Unique per pipeline. |
| `order` | integer ≥ 0 | No | Defaults `0`; columns render ascending. |
| `color` | string (max 7) | No | Hex colour, defaults `#6B7280`. |
| `stage_type` | enum | No | `open` \| `closed` \| `rejected`; defaults `open`. |
| `maps_to_status` | enum or `null` | No | `New` \| `Assigned` \| `Pending` \| `Closed` \| `Rejected` \| `Duplicate`. When set, moving a case here also rewrites `Case.status`. |
| `wip_limit` | integer or `null` | No | `null` = unlimited; enforced by `PATCH /api/cases/<pk>/move/`. |

**Response `201 Created`**

```json
{
  "id": "80000000-1111-4222-8333-444455556666",
  "name": "Waiting on customer",
  "order": 4,
  "color": "#F59E0B",
  "stage_type": "open",
  "maps_to_status": "Pending",
  "wip_limit": 10,
  "case_count": 0,
  "created_at": "2026-07-24T10:05:00Z",
  "updated_at": "2026-07-24T10:05:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | Unknown `pipeline_pk` for the org. |

#### `POST /api/cases/pipelines/<pipeline_pk>/stages/reorder/`

| | |
|---|---|
| **View** | `CaseStageReorderView` — `backend/cases/kanban_views.py:608` |
| **URL name** | `api_cases:stage_reorder` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Runs inside `transaction.atomic`. Every id must belong to the pipeline; `order` is rewritten to the array index (**0-based**).

**Request body**

```json
{
  "stage_ids": [
    "80000000-1111-4222-8333-444455556666",
    "80000000-1111-4222-8333-444455556677",
    "80000000-1111-4222-8333-444455556688"
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `stage_ids` | array of UUID | Yes | Defaults to `[]` when omitted, which reorders nothing and still returns `200`. New `order` = index in the array. |

**Response `200 OK`**

```json
{ "message": "Stages reordered successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": "Invalid stage IDs provided"}` | The number of matching stages in this pipeline ≠ `len(stage_ids)` (unknown id, duplicate id, or a stage from another pipeline). |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CasePipeline matches the given query."}` | Unknown `pipeline_pk` for the org. |

#### `PUT /api/cases/stages/<pk>/`

| | |
|---|---|
| **View** | `CaseStageDetailView` — `backend/cases/kanban_views.py:555` |
| **URL name** | `api_cases:stage_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Runs the serializer with `partial=True`, so a subset of fields is accepted; `updated_by` is stamped with the caller. The stage's `pipeline` cannot be changed here.

**Request body**

```json
{ "name": "Waiting on customer", "wip_limit": 15, "color": "#F97316" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (max 100) | No | Unique per pipeline. |
| `order` | integer ≥ 0 | No | |
| `color` | string (max 7) | No | Hex colour. |
| `stage_type` | enum | No | `open` \| `closed` \| `rejected`. |
| `maps_to_status` | enum or `null` | No | Any `STATUS_CHOICE` value. |
| `wip_limit` | integer or `null` | No | |

**Response `200 OK`**

```json
{
  "id": "80000000-1111-4222-8333-444455556666",
  "name": "Waiting on customer",
  "order": 4,
  "color": "#F97316",
  "stage_type": "open",
  "maps_to_status": "Pending",
  "wip_limit": 15,
  "case_count": 4,
  "created_at": "2026-07-24T10:05:00Z",
  "updated_at": "2026-07-24T11:20:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"color": ["Ensure this field has no more than 7 characters."]}}` | Serializer validation failure. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CaseStage matches the given query."}` | Unknown id for the org. |

#### `DELETE /api/cases/stages/<pk>/`

| | |
|---|---|
| **View** | `CaseStageDetailView` — `backend/cases/kanban_views.py:574` |
| **URL name** | `api_cases:stage_detail` |
| **Auth** | JWT / PAT / API key (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Extra** | Admin only (`profile.role == "ADMIN"` or `user.is_superuser`) |

Hard delete, blocked while any case still sits in the stage.

**Response `204 No Content`**

Empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": "Cannot delete stage with 4 cases. Move cases first."}` | The stage still has cases. |
| `403 Forbidden` | `{"error": "Permission denied"}` | Caller is not `ADMIN` / superuser. |
| `404 Not Found` | `{"detail": "No CaseStage matches the given query."}` | Unknown id for the org. |


---

### Solutions / Knowledge Base

> Org context is never taken from a client header. `common.middleware.get_company.GetProfileAndOrg`
> reads the `org_id` claim out of the signed JWT (or resolves a PAT / `Token:` org API key) and sets
> `request.profile` / `request.org`. `common.middleware.rls_context.RequireOrgContext` then rejects any
> non-exempt path with `403 {"detail": "Organization context is required. Please login again."}` when
> org context is missing.

#### `GET /api/cases/solutions/`

| | |
|---|---|
| **View** | `SolutionListView.get` — `backend/cases/solution_views.py:20` |
| **URL name** | `api_cases:solutions_list` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Results are scoped to `request.profile.org` and ordered by `-created_at`. Pagination is
`LimitOffsetPagination`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `status` | string | no | Exact match on `status` — one of `draft`, `reviewed`, `approved` |
| `is_published` | string | no | `"true"` (case-insensitive) → published only; any other value → unpublished only |
| `search` | string | no | Case-insensitive match on `title` OR `description` |
| `limit` | int | no | DRF `LimitOffsetPagination` page size |
| `offset` | int | no | DRF `LimitOffsetPagination` offset |

**Response `200 OK`**

```json
{
  "count": 37,
  "next": "http://api.example.com/api/cases/solutions/?limit=10&offset=10",
  "previous": null,
  "results": [
    {
      "id": "8f0b7f2e-2c1a-4f0d-9a3b-1c4e5d6f7a80",
      "title": "How to reset a locked account",
      "description": "1. Open Admin > Users\n2. Select the user\n3. Click Unlock",
      "status": "approved",
      "is_published": true,
      "org": {
        "id": "0b6f0d10-6a1f-4d2e-8f3c-2a9b1c0d3e4f",
        "name": "Acme Inc",
        "api_key": "d1f8a2c4e6b0..."
      },
      "case_count": 12,
      "created_at": "2026-07-01T09:12:44.120000Z",
      "updated_at": "2026-07-12T14:03:02.881000Z",
      "created_by": "6c2b8a10-4c3d-4a1e-9f2b-8d7c6e5f4a3b",
      "updated_by": null
    }
  ]
}
```

---

#### `POST /api/cases/solutions/`

| | |
|---|---|
| **View** | `SolutionListView.post` — `backend/cases/solution_views.py:77` |
| **URL name** | `api_cases:solutions_list` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`org` is forced to `request.profile.org` and `created_by` to `request.user` — both are ignored if sent.

**Request body** (`SolutionCreateUpdateSerializer` — `backend/cases/solution_serializers.py:48`)

```json
{
  "title": "How to reset a locked account",
  "description": "1. Open Admin > Users\n2. Select the user\n3. Click Unlock",
  "status": "draft",
  "is_published": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤255) | yes | |
| `description` | string | yes | `TextField`, no length cap |
| `status` | enum | no | `draft` \| `reviewed` \| `approved`; model default `draft` |
| `is_published` | bool | no | Model default `false`. `validate_is_published` only blocks `true` when there is an existing instance whose status is not `approved` — so on **create** a `true` value is accepted even for a draft |

**Response `201 Created`** — `SolutionSerializer` (same object shape as the list `results[]` element above).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"title": ["This field is required."]}` | Serializer validation failure (DRF field-error dict) |
| `401` | `{"detail": "Authentication credentials were not provided."}` | No/invalid JWT |
| `403` | `{"detail": "Organization context is required. Please login again."}` | Missing org context (middleware) |

---

#### `GET /api/cases/solutions/<pk>/`

| | |
|---|---|
| **View** | `SolutionDetailView.get` — `backend/cases/solution_views.py:102` |
| **URL name** | `api_cases:solution_detail` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`** (`SolutionDetailSerializer` — `backend/cases/solution_serializers.py:70`; `linked_cases`
is the first **10** related cases serialized with the full `CaseSerializer`)

```json
{
  "id": "8f0b7f2e-2c1a-4f0d-9a3b-1c4e5d6f7a80",
  "title": "How to reset a locked account",
  "description": "1. Open Admin > Users ...",
  "status": "approved",
  "is_published": true,
  "org": { "id": "0b6f0d10-...", "name": "Acme Inc", "api_key": "d1f8a2c4e6b0..." },
  "linked_cases": [
    {
      "id": "b2c3d4e5-...",
      "name": "Cannot log in after password change",
      "status": "Closed",
      "priority": "High",
      "case_type": "Incident",
      "account": { "id": "…", "name": "Globex" },
      "assigned_to": [ { "id": "…", "user_details": { "email": "agent@acme.com" }, "role": "USER" } ],
      "teams": [],
      "tags": [],
      "org": { "id": "0b6f0d10-…", "name": "Acme Inc", "api_key": "…" },
      "first_response_at": "2026-07-02T10:00:00Z",
      "resolved_at": "2026-07-03T16:20:00Z",
      "child_count": 0,
      "time_summary": { "total_minutes": 45, "billable_minutes": 45, "last_entry_at": "…", "by_profile": [] }
    }
  ],
  "created_at": "2026-07-01T09:12:44.120000Z",
  "updated_at": "2026-07-12T14:03:02.881000Z",
  "created_by": "6c2b8a10-...",
  "updated_by": null
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Solution not found"}` | No `Solution` with that pk in the caller's org |

---

#### `PUT /api/cases/solutions/<pk>/`

| | |
|---|---|
| **View** | `SolutionDetailView.put` — `backend/cases/solution_views.py:119` |
| **URL name** | `api_cases:solution_detail` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Full replace (`partial=False`) — `title` and `description` must be present. `updated_by` is set to
`request.user`.

**Request body**

```json
{
  "title": "How to reset a locked account (v2)",
  "description": "Updated steps ...",
  "status": "approved",
  "is_published": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤255) | yes | |
| `description` | string | yes | |
| `status` | enum | no | `draft` \| `reviewed` \| `approved` |
| `is_published` | bool | no | `true` rejected unless the **stored** status is already `approved` |

**Response `200 OK`** — `SolutionSerializer` (list-element shape).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"is_published": ["Only approved solutions can be published. Please set status to 'approved' first."]}` | Publishing a non-approved solution |
| `400` | `{"description": ["This field is required."]}` | Missing required field |
| `404` | `{"error": "Solution not found"}` | Unknown pk / other org |

---

#### `PATCH /api/cases/solutions/<pk>/`

| | |
|---|---|
| **View** | `SolutionDetailView.patch` — `backend/cases/solution_views.py:142` |
| **URL name** | `api_cases:solution_detail` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Identical to `PUT` but `partial=True`, so every field is optional.

**Request body**

```json
{ "status": "approved" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string (≤255) | no | |
| `description` | string | no | |
| `status` | enum | no | `draft` \| `reviewed` \| `approved` |
| `is_published` | bool | no | Same approved-only guard as `PUT` |

**Response `200 OK`** — `SolutionSerializer`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"is_published": ["Only approved solutions can be published. Please set status to 'approved' first."]}` | Publish attempt on a non-approved row |
| `404` | `{"error": "Solution not found"}` | Unknown pk / other org |

---

#### `DELETE /api/cases/solutions/<pk>/`

| | |
|---|---|
| **View** | `SolutionDetailView.delete` — `backend/cases/solution_views.py:166` |
| **URL name** | `api_cases:solution_detail` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete of the `Solution` row (the M2M links to cases go with it).

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Solution not found"}` | Unknown pk / other org |

---

#### `POST /api/cases/solutions/<pk>/publish/`

| | |
|---|---|
| **View** | `SolutionPublishView.post` — `backend/cases/solution_views.py:178` |
| **URL name** | `api_cases:solution_publish` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body is read. Calls `Solution.publish()` (`backend/cases/models.py:486`), which sets
`is_published = True` only when `status == "approved"`.

**Response `200 OK`** — `SolutionSerializer` with `"is_published": true`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Only approved solutions can be published. Please approve it first."}` | `status != "approved"` |
| `404` | `{"error": "Solution not found"}` | Unknown pk / other org |

---

#### `POST /api/cases/solutions/<pk>/unpublish/`

| | |
|---|---|
| **View** | `SolutionUnpublishView.post` — `backend/cases/solution_views.py:214` |
| **URL name** | `api_cases:solution_unpublish` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. Calls `Solution.unpublish()` — unconditionally sets `is_published = False`.

**Response `200 OK`** — `SolutionSerializer` with `"is_published": false`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Solution not found"}` | Unknown pk / other org |

---

#### `GET /api/cases/<pk>/solution-suggestions/`

| | |
|---|---|
| **View** | `SolutionSuggestionsView.get` — `backend/cases/kb_views.py:53` |
| **URL name** | `api_cases:case_solution_suggestions` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

KB typeahead for the comment composer. Only **published** solutions in the caller's org are returned.
When `q` is blank the view seeds the search from the case's own `name` + `description` (up to 6 words
of ≥4 alphanumeric chars); if that yields nothing it falls back to the most recently updated published
solutions, so the list is never empty when the org has published KB content.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `q` | string | no | Case-insensitive match on `title` OR `description`. Blank → seeded from the case |
| `limit` | int | no | Default `5`, clamped to `1..20`. A non-integer value silently falls back to `5` |

**Response `200 OK`**

```json
{
  "results": [
    {
      "id": "8f0b7f2e-2c1a-4f0d-9a3b-1c4e5d6f7a80",
      "title": "How to reset a locked account",
      "snippet": "1. Open Admin > Users 2. Select the user 3. Click Unlock",
      "body": "1. Open Admin > Users\n2. Select the user\n3. Click Unlock",
      "updated_at": "2026-07-12T14:03:02.881000+00:00"
    }
  ],
  "count": 1,
  "q": "locked"
}
```

`snippet` is `description` truncated at 200 chars with a trailing `…`; `body` is the full description.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": "Case not found"}` | Case pk not in the caller's org |

---

### Escalation policies

#### `GET /api/cases/escalation-policies/`

| | |
|---|---|
| **View** | `EscalationPolicyListCreateView.get` — `backend/cases/escalation_views.py:28` |
| **URL name** | `api_cases:escalation_policy_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Readable by any authenticated org member (only writes are admin-gated). Ordered by `priority`.

**Response `200 OK`**

```json
{
  "policies": [
    {
      "id": "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d",
      "priority": "Urgent",
      "first_response_action": "notify_and_reassign",
      "resolution_action": "notify",
      "first_response_target": {
        "id": "6d5c4b3a-...",
        "user_details": { "email": "lead@acme.com", "id": "…", "profile_pic": null },
        "role": "ADMIN",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": false,
        "phone": null,
        "date_of_joining": null,
        "is_active": true,
        "created_at": "2026-01-04T08:00:00Z"
      },
      "resolution_target": null,
      "notify_team": {
        "id": "7e6d5c4b-...",
        "name": "Tier 2 Support",
        "description": "",
        "users": [],
        "created_at": "2026-01-04T08:00:00Z",
        "created_by": { "id": "…", "email": "owner@acme.com" }
      },
      "is_active": true,
      "created_at": "2026-02-11T11:30:00Z",
      "updated_at": "2026-05-02T09:15:00Z"
    }
  ]
}
```

---

#### `POST /api/cases/escalation-policies/`

| | |
|---|---|
| **View** | `EscalationPolicyListCreateView.post` — `backend/cases/escalation_views.py:50` |
| **URL name** | `api_cases:escalation_policy_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** (`profile.role == "ADMIN"` or `profile.is_admin`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body** (`EscalationPolicySerializer` — `backend/cases/serializer.py:381`)

```json
{
  "priority": "Urgent",
  "first_response_action": "notify_and_reassign",
  "resolution_action": "notify",
  "first_response_target_id": "6d5c4b3a-1234-4567-89ab-cdef01234567",
  "resolution_target_id": null,
  "notify_team_id": "7e6d5c4b-1234-4567-89ab-cdef01234567",
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `priority` | enum | yes | `Low` \| `Normal` \| `High` \| `Urgent`. Unique per org (DB constraint + serializer check) |
| `first_response_action` | enum | no | `notify` \| `reassign` \| `notify_and_reassign`; default `notify` |
| `resolution_action` | enum | no | Same enum; default `notify` |
| `first_response_target_id` | uuid \| null | no | Write-only; `Profile` pk, queryset scoped to the caller's org |
| `resolution_target_id` | uuid \| null | no | Write-only; org-scoped `Profile` pk |
| `notify_team_id` | uuid \| null | no | Write-only; org-scoped `Teams` pk |
| `is_active` | bool | no | Default `true` |

`org` is set server-side. The read-side counterparts (`first_response_target`, `resolution_target`,
`notify_team`) are nested read-only objects.

**Response `201 Created`** — the serialized policy (same shape as the `policies[]` element above).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"priority": ["Policy already exists for priority Urgent."]}}` | Duplicate `(org, priority)` |
| `400` | `{"error": true, "errors": {"priority": ["\"Critical\" is not a valid choice."]}}` | Bad enum value |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |

---

#### `GET /api/cases/escalation-policies/<pk>/`

| | |
|---|---|
| **View** | `EscalationPolicyDetailView.get` — `backend/cases/escalation_views.py:75` |
| **URL name** | `api_cases:escalation_policy_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`** — a single policy object (unwrapped, not under `policies`).

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "errors": "Escalation policy not found"}` | Unknown pk / other org |

---

#### `PUT /api/cases/escalation-policies/<pk>/`

| | |
|---|---|
| **View** | `EscalationPolicyDetailView.put` — `backend/cases/escalation_views.py:93` |
| **URL name** | `api_cases:escalation_policy_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Despite the `PUT` verb the serializer runs with `partial=True`, so this is a partial update.
**`priority` is stripped from `request.data` before validation** — it is the natural key and cannot be
changed after create (a sent `priority` is silently ignored, not rejected).

**Request body**

```json
{
  "first_response_action": "reassign",
  "first_response_target_id": "6d5c4b3a-1234-4567-89ab-cdef01234567",
  "is_active": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `first_response_action` | enum | no | `notify` \| `reassign` \| `notify_and_reassign` |
| `resolution_action` | enum | no | Same enum |
| `first_response_target_id` | uuid \| null | no | Org-scoped `Profile` pk |
| `resolution_target_id` | uuid \| null | no | Org-scoped `Profile` pk |
| `notify_team_id` | uuid \| null | no | Org-scoped `Teams` pk |
| `is_active` | bool | no | |
| ~~`priority`~~ | — | — | Silently discarded by the view |

**Response `200 OK`** — the updated policy object.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"first_response_target_id": ["Invalid pk \"…\" - object does not exist."]}}` | Target profile outside the org |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Escalation policy not found"}` | Unknown pk / other org |

---

#### `DELETE /api/cases/escalation-policies/<pk>/`

| | |
|---|---|
| **View** | `EscalationPolicyDetailView.delete` — `backend/cases/escalation_views.py:132` |
| **URL name** | `api_cases:escalation_policy_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete — policies are configuration, not audited records.

**Response `200 OK`** (note: `200`, not `204`)

```json
{ "error": false, "message": "Escalation policy deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Escalation policy not found"}` | Unknown pk / other org |

---

### Routing rules

#### `GET /api/cases/routing-rules/`

| | |
|---|---|
| **View** | `RoutingRuleListCreateView.get` — `backend/cases/routing_views.py:29` |
| **URL name** | `api_cases:routing_rule_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Ordered by `priority_order`, then `created_at` (lower `priority_order` evaluates first).

**Response `200 OK`**

```json
{
  "rules": [
    {
      "id": "c3d4e5f6-a7b8-4c9d-8e0f-1a2b3c4d5e6f",
      "name": "Urgent billing → finance pod",
      "priority_order": 10,
      "is_active": true,
      "conditions": [
        { "field": "priority", "op": "eq", "value": "Urgent" },
        { "field": "from_email_domain", "op": "in", "value": ["globex.com", "initech.com"] }
      ],
      "strategy": "round_robin",
      "stop_processing": true,
      "target_assignees": [
        { "id": "6d5c4b3a-…", "user_details": { "email": "agent1@acme.com" }, "role": "USER", "is_active": true }
      ],
      "target_team": null,
      "created_at": "2026-03-01T12:00:00Z",
      "updated_at": "2026-06-19T08:41:00Z"
    }
  ]
}
```

---

#### `POST /api/cases/routing-rules/`

| | |
|---|---|
| **View** | `RoutingRuleListCreateView.post` — `backend/cases/routing_views.py:55` |
| **URL name** | `api_cases:routing_rule_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Request body** (`RoutingRuleSerializer` — `backend/cases/serializer.py:535`)

```json
{
  "name": "Urgent billing → finance pod",
  "priority_order": 10,
  "is_active": true,
  "conditions": [
    { "field": "priority", "op": "eq", "value": "Urgent" },
    { "field": "custom_fields.region", "op": "contains", "value": "EU" }
  ],
  "strategy": "round_robin",
  "stop_processing": true,
  "target_assignee_ids": ["6d5c4b3a-1234-4567-89ab-cdef01234567"],
  "target_team_id": null
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string (≤255) | yes | |
| `priority_order` | int ≥0 | no | Default `100`; lower runs first |
| `is_active` | bool | no | Default `true` |
| `conditions` | list of objects | no | Default `[]`; `null`/`""` coerced to `[]`. AND across entries |
| `conditions[].field` | string | yes | One of `priority`, `case_type`, `account`, `tags`, `from_email_domain`, `mailbox_id`, or any `custom_fields.<key>` |
| `conditions[].op` | enum | no | `eq` \| `in` \| `contains` \| `regex`; default `eq` |
| `conditions[].value` | any | yes | Key must be present (any JSON value, including `null`) |
| `strategy` | enum | no | `round_robin` \| `least_busy` \| `direct` \| `by_team`; default `direct` |
| `stop_processing` | bool | no | Default `true` — skip lower-priority rules on match |
| `target_assignee_ids` | list[uuid] | conditional | Write-only; required on create for `direct`/`round_robin`/`least_busy`. Org-scoped `Profile` pks |
| `target_team_id` | uuid \| null | conditional | Write-only; required when `strategy == "by_team"`. Org-scoped `Teams` pk |

**Response `201 Created`** — the serialized rule (same shape as the `rules[]` element above).

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"conditions": ["conditions[0].field 'foo' is not supported."]}}` | Unsupported condition field |
| `400` | `{"error": true, "errors": {"conditions": ["conditions[0].op 'gt' is not supported."]}}` | Unsupported operator |
| `400` | `{"error": true, "errors": {"conditions": ["conditions[1].value is required."]}}` | Condition missing `value` |
| `400` | `{"error": true, "errors": {"target_team_id": ["by_team strategy requires target_team_id."]}}` | `by_team` without a team |
| `400` | `{"error": true, "errors": {"target_assignee_ids": ["round_robin strategy requires at least one target assignee."]}}` | Assignee-based strategy with no pool |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |

---

#### `GET /api/cases/routing-rules/<pk>/`

| | |
|---|---|
| **View** | `RoutingRuleDetailView.get` — `backend/cases/routing_views.py:80` |
| **URL name** | `api_cases:routing_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`** — a single rule object (unwrapped).

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "errors": "Routing rule not found"}` | Unknown pk / other org |

---

#### `PUT /api/cases/routing-rules/<pk>/`

| | |
|---|---|
| **View** | `RoutingRuleDetailView.put` — `backend/cases/routing_views.py:98` |
| **URL name** | `api_cases:routing_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Runs with `partial=True`, so all fields are optional (unlike `POST`, `target_assignee_ids` is not
re-required for assignee strategies when the rule already has a pool).

**Request body**

```json
{ "is_active": false, "priority_order": 20 }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string | no | |
| `priority_order` | int | no | |
| `is_active` | bool | no | |
| `conditions` | list | no | Same validation as `POST` |
| `strategy` | enum | no | `round_robin` \| `least_busy` \| `direct` \| `by_team` |
| `stop_processing` | bool | no | |
| `target_assignee_ids` | list[uuid] | no | Replaces the M2M set |
| `target_team_id` | uuid \| null | no | Required if switching to `by_team` and none is stored |

**Response `200 OK`** — the updated rule.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"conditions": ["conditions must be a list of objects."]}}` | Malformed conditions |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Routing rule not found"}` | Unknown pk / other org |

---

#### `DELETE /api/cases/routing-rules/<pk>/`

| | |
|---|---|
| **View** | `RoutingRuleDetailView.delete` — `backend/cases/routing_views.py:134` |
| **URL name** | `api_cases:routing_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Routing rule deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Routing rule not found"}` | Unknown pk / other org |

---

#### `POST /api/cases/routing-rules/<pk>/test/`

| | |
|---|---|
| **View** | `RoutingRuleTestView.post` — `backend/cases/routing_views.py:150` |
| **URL name** | `api_cases:routing_rule_test` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Dry-runs `cases.routing.evaluate(case, dry_run=True)` against a real case — no state is mutated, no
assignment is written, no `RoutingRuleState` cursor is advanced.

> **The `<pk>` in the URL is ignored.** The handler signature is `post(self, request, *args, **kwargs)`,
> so the rule pk lands in `kwargs` and is never read. The engine always evaluates the **whole active
> rule set** for the org and reports the first match. Any syntactically valid path segment works.

**Request body**

```json
{ "case_id": "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `case_id` | uuid | yes | Must resolve to a `Case` in the caller's org |

**Response `200 OK`**

```json
{
  "matched": true,
  "rule_id": "c3d4e5f6-a7b8-4c9d-8e0f-1a2b3c4d5e6f",
  "rule_name": "Urgent billing → finance pod",
  "strategy": "round_robin",
  "would_assign_profile_ids": ["6d5c4b3a-1234-4567-89ab-cdef01234567"],
  "would_assign_team_id": null,
  "reason": ""
}
```

| Field | Type | Notes |
|---|---|---|
| `matched` | bool | `true` when `matched_rule_id is not None` |
| `rule_id` | uuid \| null | First matching rule |
| `rule_name` | string | `""` when nothing matched |
| `strategy` | string | `""` when nothing matched |
| `would_assign_profile_ids` | list[uuid-string] | Empty when the strategy is `by_team` or the pool was empty |
| `would_assign_team_id` | uuid-string \| null | Set only for `by_team` |
| `reason` | string | `""` on success; `"empty_pool"` when a rule matched but had no eligible assignee; `"missing_team"` for a `by_team` rule with no team |

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "case_id is required"}` | Missing/falsy `case_id` |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Case not found"}` | `case_id` not in the caller's org |

---

### Inbound email

#### `POST /api/cases/inbound/<mailbox_id>/`

| | |
|---|---|
| **View** | `InboundMailboxWebhookView.post` — `backend/cases/inbound_views.py:46` |
| **URL name** | `api_cases:inbound_webhook` |
| **Auth** | `authentication_classes = ()`, `permission_classes = (AllowAny,)` — trust anchored on AWS SNS signature verification, not on a session |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

AWS SNS delivery endpoint for one configured mailbox. Flow: load active mailbox → set RLS context →
require `provider == "ses"` → parse JSON body → `verify_sns_message(payload)` → dispatch on `Type` →
for `Notification`, `parse_raw_email` + `ingest` (see `backend/cases/inbound/pipeline.py:70`).

> **Deployment caveat:** `common.middleware.rls_context.RequireOrgContext` is active in
> `backend/crm/settings.py:63` and its `EXEMPT_PATHS` list (`backend/common/middleware/rls_context.py:109`)
> does **not** include `/api/cases/inbound/`. A genuinely anonymous SNS POST is therefore rejected with
> `403 {"detail": "Organization context is required. Please login again."}` before the view runs — the
> test suite only exercises this endpoint with an authenticated client
> (`backend/cases/tests/test_inbound_email.py:562`).

**Request body** — the raw SNS envelope (verified against the AWS signing certificate; the
`SigningCertURL` host must match `sns[.region].amazonaws.com[.cn]`, be `https`, and end in `.pem`)

```json
{
  "Type": "Notification",
  "MessageId": "22b280fc-8a6f-5f0e-9f9a-1f0c4d8e5b21",
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:ses-inbound",
  "Subject": "Amazon SES Email Receipt",
  "Message": "From: customer@globex.com\r\nTo: support@acme.com\r\nSubject: Cannot log in\r\nMessage-ID: <abc@globex.com>\r\n\r\nMy password stopped working.",
  "Timestamp": "2026-07-24T09:00:00.000Z",
  "SignatureVersion": "1",
  "Signature": "cGxhY2Vob2xkZXItYmFzZTY0LXNpZ25hdHVyZQ==",
  "SigningCertURL": "https://sns.us-east-1.amazonaws.com/SimpleNotificationService-abc123.pem"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `Type` | enum | yes | `Notification` \| `SubscriptionConfirmation` \| `UnsubscribeConfirmation` |
| `Message` | string | yes for `Notification` | Raw RFC-5322 email, or a `{"notificationType":"Received","content":"…"}` envelope which is peeled off automatically |
| `MessageId`, `TopicArn`, `Subject`, `Timestamp` | string | — | Part of the canonical signing string |
| `SignatureVersion` | `"1"` \| `"2"` | yes | `1` → SHA-1, `2` → SHA-256 |
| `Signature` | base64 string | yes | RSA PKCS#1 v1.5 |
| `SigningCertURL` | https url | yes | Host-pinned to the AWS SNS family; must end `.pem` |
| `SubscribeURL`, `Token` | string | yes for `SubscriptionConfirmation` | `SubscribeURL` is fetched once to confirm the subscription |

**Response `200 OK`** — `Type: Notification`

```json
{
  "ok": true,
  "case_id": "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e",
  "dropped": false,
  "reason": "",
  "created_case": true
}
```

`case_id` is `null` and `dropped` is `true` with a `reason` such as `"spam"`, `"bounce"`,
`"auto_reply"` or `"missing_message_id"` when the pipeline rejects the mail. Provider retries of an
already-processed `Message-ID` return `created_case: false` with the original case id (idempotent).

**Response `200 OK`** — `Type: SubscriptionConfirmation`

```json
{ "ok": true, "subscribed": true }
```

**Response `200 OK`** — `Type: UnsubscribeConfirmation`

```json
{ "ok": true, "unsubscribed": true }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": "Body is not valid JSON"}` | Body isn't parseable JSON |
| `400` | `{"error": true, "errors": "Unsupported SNS Type: 'Foo'"}` | `Type` outside the three handled values |
| `400` | `{"error": true, "errors": "SNS Message body is empty"}` | `Notification` with an empty `Message` |
| `403` | `{"error": true, "errors": "Signature verification failed"}` | `verify_sns_message` raised (bad signature, bad cert host, unsupported `SignatureVersion`, missing signature fields) |
| `404` | `{"error": true, "errors": "Mailbox not found"}` | No **active** `InboundMailbox` with that id (deliberately generic — doesn't leak which UUIDs exist) |
| `501` | `{"error": true, "errors": "Provider 'mailgun' not yet supported"}` | Mailbox `provider != "ses"` |
| `502` | `{"error": true, "errors": "SubscribeURL fetch failed"}` | `confirm_subscription` raised while fetching the `SubscribeURL` |

---

#### `GET /api/cases/mailboxes/`

| | |
|---|---|
| **View** | `InboundMailboxListCreateView.get` — `backend/cases/inbound_views.py:181` |
| **URL name** | `api_cases:inbound_mailbox_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Ordered by `address`. Note `webhook_secret` is returned in plaintext to any authenticated org member.

**Response `200 OK`**

```json
{
  "mailboxes": [
    {
      "id": "d4e5f6a7-b8c9-4d0e-8f1a-2b3c4d5e6f70",
      "address": "support@acme.com",
      "provider": "ses",
      "webhook_secret": "Zx7q1a9d0K5m2Pf8sL3tR6uY4wB1nC0v",
      "default_priority": "Normal",
      "default_case_type": "Incident",
      "default_assignee": {
        "id": "6d5c4b3a-…",
        "user_details": { "email": "agent1@acme.com" },
        "role": "USER",
        "is_active": true
      },
      "is_active": true,
      "created_at": "2026-04-02T10:00:00Z",
      "updated_at": "2026-04-02T10:00:00Z"
    }
  ]
}
```

---

#### `POST /api/cases/mailboxes/`

| | |
|---|---|
| **View** | `InboundMailboxListCreateView.post` — `backend/cases/inbound_views.py:195` |
| **URL name** | `api_cases:inbound_mailbox_list_create` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

If `webhook_secret` is absent or empty the view generates one with `secrets.token_urlsafe(32)`.

**Request body** (`InboundMailboxSerializer` — `backend/cases/serializer.py:457`)

```json
{
  "address": "support@acme.com",
  "provider": "ses",
  "default_priority": "High",
  "default_case_type": "Incident",
  "default_assignee_id": "6d5c4b3a-1234-4567-89ab-cdef01234567",
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `address` | email | yes | Unique per org (case-insensitive check in `validate_address`) |
| `provider` | enum | no | `ses` \| `mailgun` \| `postmark` \| `imap`; default `ses`. Only `ses` is wired to the webhook |
| `webhook_secret` | string (≤128) | no | Auto-generated when blank/omitted |
| `default_priority` | enum | no | `Low` \| `Normal` \| `High` \| `Urgent`; default `Normal` |
| `default_case_type` | enum \| null | no | `Question` \| `Incident` \| `Problem` |
| `default_assignee_id` | uuid \| null | no | Write-only; org-scoped `Profile` pk |
| `is_active` | bool | no | Default `true` |

**Response `201 Created`** — the serialized mailbox including the generated `webhook_secret`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"address": ["A mailbox with address 'support@acme.com' already exists for this org."]}}` | Duplicate address |
| `400` | `{"error": true, "errors": {"address": ["Enter a valid email address."]}}` | Malformed address |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |

---

#### `GET /api/cases/mailboxes/<pk>/`

| | |
|---|---|
| **View** | `InboundMailboxDetailView.get` — `backend/cases/inbound_views.py:220` |
| **URL name** | `api_cases:inbound_mailbox_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`** — a single mailbox object (unwrapped).

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "errors": "Mailbox not found"}` | Unknown pk / other org |

---

#### `PUT /api/cases/mailboxes/<pk>/`

| | |
|---|---|
| **View** | `InboundMailboxDetailView.put` — `backend/cases/inbound_views.py:234` |
| **URL name** | `api_cases:inbound_mailbox_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Runs with `partial=True` — every field optional. On update `validate_address` skips the duplicate
check (`self.instance is not None`), so the DB unique constraint is the only backstop.

**Request body**

```json
{ "default_priority": "Urgent", "is_active": false }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `address` | email | no | |
| `provider` | enum | no | `ses` \| `mailgun` \| `postmark` \| `imap` |
| `webhook_secret` | string | no | Not auto-generated on update |
| `default_priority` | enum | no | `Low` \| `Normal` \| `High` \| `Urgent` |
| `default_case_type` | enum \| null | no | `Question` \| `Incident` \| `Problem` |
| `default_assignee_id` | uuid \| null | no | Org-scoped `Profile` pk |
| `is_active` | bool | no | `false` makes the webhook 404 |

**Response `200 OK`** — the updated mailbox.

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"provider": ["\"gmail\" is not a valid choice."]}}` | Bad enum |
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Mailbox not found"}` | Unknown pk / other org |

---

#### `DELETE /api/cases/mailboxes/<pk>/`

| | |
|---|---|
| **View** | `InboundMailboxDetailView.delete` — `backend/cases/inbound_views.py:267` |
| **URL name** | `api_cases:inbound_mailbox_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Mailbox deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "errors": "Admin access required"}` | Non-admin caller |
| `404` | `{"error": true, "errors": "Mailbox not found"}` | Unknown pk / other org |

---

### Watchers

Visibility rule shared by all three endpoints (`_visible_cases_qs`, `backend/cases/watcher_views.py:26`):
admins see every case in the org; everyone else sees cases they created **or** are assigned to **or**
already watch — so a watcher who loses assignment can still unsubscribe.

#### `POST /api/cases/<pk>/watch/`

| | |
|---|---|
| **View** | `WatchView.post` — `backend/cases/watcher_views.py:47` |
| **URL name** | `api_cases:case_watch` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Idempotent subscribe via `get_or_create` (unique on `(case, profile)`); an `IntegrityError` race falls
back to a plain fetch. No request body is read.

**Response `201 Created`** (newly subscribed)

```json
{ "watching": true, "subscribed_via": "manual" }
```

**Response `200 OK`** (already watching — `subscribed_via` reflects the stored row, e.g. `"mention"`,
`"auto_assignee"`, `"auto_team"`)

```json
{ "watching": true, "subscribed_via": "mention" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No Case matches the given query."}` | Case outside the caller's visible set (`get_object_or_404`) |

---

#### `DELETE /api/cases/<pk>/watch/`

| | |
|---|---|
| **View** | `WatchView.delete` — `backend/cases/watcher_views.py:66` |
| **URL name** | `api_cases:case_watch` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Deletes the caller's `CaseWatcher` row. Idempotent — unsubscribing when not watching still returns `204`.

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No Case matches the given query."}` | Case outside the caller's visible set |

---

#### `GET /api/cases/<pk>/watchers/`

| | |
|---|---|
| **View** | `WatchersListView.get` — `backend/cases/watcher_views.py:72` |
| **URL name** | `api_cases:case_watchers` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hand-rolled payload (no serializer), ordered by `created_at` ascending. `name` is the watcher's email
(there is no separate display-name field on `Profile`).

**Response `200 OK`**

```json
{
  "watchers": [
    {
      "id": "e5f6a7b8-c9d0-4e1f-8a2b-3c4d5e6f7a81",
      "profile_id": "6d5c4b3a-1234-4567-89ab-cdef01234567",
      "user_id": "9a8b7c6d-1234-4567-89ab-cdef01234567",
      "name": "agent1@acme.com",
      "email": "agent1@acme.com",
      "subscribed_via": "manual",
      "created_at": "2026-07-20T11:04:31.552000Z"
    }
  ],
  "count": 1
}
```

`subscribed_via` ∈ `manual` \| `mention` \| `auto_assignee` \| `auto_team`.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"detail": "No Case matches the given query."}` | Case outside the caller's visible set |

---

#### `GET /api/cases/watching/`

| | |
|---|---|
| **View** | `WatchingListView.get` — `backend/cases/watcher_views.py:99` |
| **URL name** | `api_cases:cases_watching` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Cases the calling profile watches, base-ordered `-created_at`, then passed through
`apply_case_list_filters` (`backend/cases/views.py:68`) so the same filter chips as the main case list
work here. **Not paginated** — the whole filtered set is serialized.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `name` | string | no | `name__icontains` |
| `status` | string (repeatable) | no | Single value → exact; repeated → `status__in`. Values: `New`, `Assigned`, `Pending`, `Closed`, `Rejected`, `Duplicate` |
| `priority` | string | no | `Low` \| `Normal` \| `High` \| `Urgent` |
| `account` | uuid | no | Account pk |
| `case_type` | string | no | `Question` \| `Incident` \| `Problem` |
| `assigned_to` | uuid (repeatable) | no | `assigned_to__id__in` |
| `tags` | uuid (repeatable) | no | `tags__id__in` |
| `search` | string | no | `name` OR `description` icontains |
| `created_at__gte` | ISO datetime | no | |
| `created_at__lte` | ISO datetime | no | |
| `sla_breached` | `"true"` | no | Wall-clock FRT-or-resolution breach filter (Postgres-only `INTERVAL` SQL) |
| `cf_<key>` | string | no | Any param prefixed `cf_` filters `custom_fields` containment on `<key>` |
| `ordering` | string | no | Whitelisted: `created_at`, `-created_at`, `priority`, `-priority`, `id`, `-id`, `name`, `-name`. Anything else is ignored |

**Response `200 OK`**

```json
{
  "cases": [
    {
      "id": "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e",
      "name": "Cannot log in after password change",
      "status": "Pending",
      "priority": "High",
      "case_type": "Incident",
      "closed_on": null,
      "description": "Customer reports repeated 401s.",
      "created_by": { "id": "9a8b7c6d-…", "email": "agent1@acme.com" },
      "created_at": "2026-07-19T08:22:10Z",
      "is_active": true,
      "account": { "id": "…", "name": "Globex" },
      "contacts": [],
      "teams": [],
      "assigned_to": [ { "id": "6d5c4b3a-…", "user_details": { "email": "agent1@acme.com" }, "role": "USER" } ],
      "tags": [],
      "org": { "id": "0b6f0d10-…", "name": "Acme Inc", "api_key": "…" },
      "custom_fields": { "region": "EU" },
      "escalation_count": 1,
      "last_escalation_fired_at": "2026-07-21T09:00:00Z",
      "sla_first_response_hours": 4,
      "sla_resolution_hours": 48,
      "first_response_at": "2026-07-19T10:02:00Z",
      "resolved_at": null,
      "sla_paused_at": null,
      "first_response_sla_deadline": "2026-07-19T12:22:10Z",
      "resolution_sla_deadline": "2026-07-23T08:22:10Z",
      "is_sla_first_response_breached": false,
      "is_sla_resolution_breached": false,
      "parent": null,
      "is_problem": false,
      "parent_summary": null,
      "child_count": 0,
      "time_summary": {
        "total_minutes": 45,
        "billable_minutes": 30,
        "last_entry_at": "2026-07-20T14:00:00Z",
        "by_profile": [ { "profile_id": "6d5c4b3a-…", "name": "agent1@acme.com", "minutes": 45 } ]
      }
    }
  ],
  "count": 1
}
```

---

### Analytics

All seven endpoints share `_AnalyticsBaseView` (`backend/cases/analytics_views.py:96`) —
`permission_classes = (IsAuthenticated, HasOrgContext)` — and the same filter parsing in
`_filtered_qs` (`backend/cases/analytics_views.py:49`).

Base queryset: `org=profile.org`, `is_active=True`, `merged_into IS NULL`, `status != "Duplicate"`.
Non-admins are further restricted to cases they created / are assigned to / watch. An unparseable
`from`/`to` is silently treated as absent; the default window is the **last 30 days**
(`analytics._coerce_window`). A date-only `to` is pushed to the next UTC midnight (`[from, to)`).

**Shared query params** (every endpoint below)

| Name | Type | Required | Description |
|---|---|---|---|
| `from` | `YYYY-MM-DD` or ISO-8601 | no | Window start; date-only → UTC midnight. Default `to - 30 days` |
| `to` | `YYYY-MM-DD` or ISO-8601 | no | Window end (exclusive); date-only → next UTC midnight. Default `now` |
| `team` | uuid | no | `teams=<id>` |
| `agent` | uuid | no | `assigned_to=<profile_id>` |
| `priority` | string | no | `Low` \| `Normal` \| `High` \| `Urgent` |

#### `GET /api/cases/analytics/frt/`

| | |
|---|---|
| **View** | `AnalyticsFrtView.get` — `backend/cases/analytics_views.py:100` |
| **URL name** | `api_cases:analytics_frt` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

First-response time; window scopes on `created_at`. A case with no `first_response_at` counts as a
breach once `now - created_at` exceeds its SLA.

**Query params** — the shared set above.

**Response `200 OK`** (`analytics.compute_frt`, `backend/cases/analytics.py:88`)

```json
{
  "median_hours": 3.25,
  "p90_hours": 11.4,
  "count": 128,
  "breach_count": 17,
  "series": [
    { "bucket": "2026-06-24", "median": 2.5, "count": 4 },
    { "bucket": "2026-06-25", "median": null, "count": 0 }
  ],
  "case_ids": ["b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"],
  "breach_case_ids": ["c3d4e5f6-a7b8-4c9d-8e0f-1a2b3c4d5e6f"]
}
```

`median_hours` / `p90_hours` are `null` when no case in the window has a first response. `series` has
one entry per UTC day in the window.

---

#### `GET /api/cases/analytics/mttr/`

| | |
|---|---|
| **View** | `AnalyticsMttrView.get` — `backend/cases/analytics_views.py:107` |
| **URL name** | `api_cases:analytics_mttr` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Mean time to resolution; window scopes on `resolved_at` (unresolved cases are excluded entirely).

**Query params** — the shared set above.

**Response `200 OK`** (`analytics.compute_mttr`, `backend/cases/analytics.py:165`)

```json
{
  "mean_hours": 26.8,
  "median_hours": 18.2,
  "p90_hours": 71.5,
  "count": 94,
  "by_priority": {
    "Urgent": { "mean_hours": 6.1, "median_hours": 5.0, "p90_hours": 12.4, "count": 11 },
    "Normal": { "mean_hours": 31.7, "median_hours": 24.0, "p90_hours": 80.2, "count": 83 }
  },
  "case_ids": ["b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"]
}
```

All hour figures are `null` and `by_priority` is `{}` on an empty window.

---

#### `GET /api/cases/analytics/backlog/`

| | |
|---|---|
| **View** | `AnalyticsBacklogView.get` — `backend/cases/analytics_views.py:114` |
| **URL name** | `api_cases:analytics_backlog` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Open + urgent counts at UTC end-of-day for each day in the window.

**Query params** — the shared set above.

**Response `200 OK`** (`analytics.compute_backlog`, `backend/cases/analytics.py:209`)

```json
{
  "series": [
    { "date": "2026-06-24", "open_count": 42, "urgent_count": 5 },
    { "date": "2026-06-25", "open_count": 39, "urgent_count": 4 }
  ]
}
```

---

#### `GET /api/cases/analytics/agents/`

| | |
|---|---|
| **View** | `AnalyticsAgentsView.get` — `backend/cases/analytics_views.py:121` |
| **URL name** | `api_cases:analytics_agents` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Per-assignee rollup; window scopes on `created_at`. A case with N assignees counts once per agent.
`breach_rate` denominator is `2 × handled` (one FRT check + one resolution check per case). Sorted by
`handled` descending, then `email`.

**Query params** — the shared set above.

**Response `200 OK`** (`analytics.compute_agents`, `backend/cases/analytics.py:257`)

```json
{
  "results": [
    {
      "profile_id": "6d5c4b3a-1234-4567-89ab-cdef01234567",
      "name": "agent1@acme.com",
      "email": "agent1@acme.com",
      "handled": 37,
      "avg_frt_hours": 4.2,
      "csat_avg": 4.5,
      "breach_rate": 0.0945945945945946
    }
  ]
}
```

`avg_frt_hours` and `csat_avg` are `null` when there is no data for that agent.

---

#### `GET /api/cases/analytics/sla/`

| | |
|---|---|
| **View** | `AnalyticsSlaView.get` — `backend/cases/analytics_views.py:128` |
| **URL name** | `api_cases:analytics_sla` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Org-wide breach rates; window scopes on `created_at`. Open cases past SLA count as in-flight breaches.

**Query params** — the shared set above.

**Response `200 OK`** (`analytics.compute_sla`, `backend/cases/analytics.py:358`)

```json
{
  "total": 128,
  "frt_breach_count": 17,
  "resolution_breach_count": 9,
  "frt_breach_rate": 0.1328125,
  "resolution_breach_rate": 0.0703125,
  "by_priority": {
    "Urgent": { "total": 11, "frt_breach_rate": 0.2727272727272727, "resolution_breach_rate": 0.09090909090909091 },
    "Normal": { "total": 117, "frt_breach_rate": 0.11965811965811966, "resolution_breach_rate": 0.06837606837606838 }
  },
  "frt_breach_case_ids": ["c3d4e5f6-a7b8-4c9d-8e0f-1a2b3c4d5e6f"],
  "resolution_breach_case_ids": []
}
```

`frt_breach_rate` / `resolution_breach_rate` are `null` when `total == 0`.

---

#### `GET /api/cases/analytics/drilldown/`

| | |
|---|---|
| **View** | `AnalyticsDrilldownView.get` — `backend/cases/analytics_views.py:139` |
| **URL name** | `api_cases:analytics_drilldown` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Expands a metric/bucket into the underlying cases (full `CaseSerializer` rows, ordered `-created_at`).
Not paginated.

**Query params** — the shared set, plus:

| Name | Type | Required | Description |
|---|---|---|---|
| `metric` | enum | yes | `frt` \| `mttr` \| `sla` \| `backlog` \| `agents` (a missing/unknown value → 400) |
| `bucket` | string | metric-dependent | `frt` → `breach` (else all in-window); `sla` → `frt_breach` \| `resolution_breach` (else all); `backlog` → **required** `YYYY-MM-DD`; `agents` → **required** profile uuid; `mttr` → ignored |

**Response `200 OK`**

```json
{
  "count": 17,
  "results": [ { "id": "c3d4e5f6-…", "name": "Cannot log in after password change", "status": "Pending", "priority": "High", "…": "full CaseSerializer object" } ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "unknown metric: ''"}` | `metric` missing or not one of the five |
| `400` | `{"error": "backlog drilldown requires a bucket=YYYY-MM-DD"}` | `metric=backlog` without `bucket` |
| `400` | `{"error": "agents drilldown requires a bucket=<profile_id>"}` | `metric=agents` without `bucket` |
| `400` | `{"error": "Invalid isoformat string: '24-06-2026'"}` | `metric=backlog` with an unparseable `bucket` date |

---

#### `GET /api/cases/analytics/export/`

| | |
|---|---|
| **View** | `AnalyticsExportView.get` — `backend/cases/analytics_views.py:190` |
| **URL name** | `api_cases:analytics_export` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Non-JSON response.** Returns a `StreamingHttpResponse` with `Content-Type: text/csv` and
`Content-Disposition: attachment; filename="cases-<metric>-<bucket or 'all'>.csv"`. Rows are streamed
from a `.iterator(chunk_size=200)` queryset.

**Query params** — the shared set, plus:

| Name | Type | Required | Description |
|---|---|---|---|
| `metric` | enum | yes | Same five values as the drilldown |
| `bucket` | string | metric-dependent | Same semantics as the drilldown |
| `fmt` | string | no | Default `csv`; **only** `csv` is accepted. Deliberately named `fmt` — DRF's `?format=` would break content negotiation |

**Response `200 OK`** (`text/csv`, streamed)

```csv
ID,Name,Status,Priority,Created,First response,Resolved,FRT SLA hrs,Resolution SLA hrs
b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e,Cannot log in after password change,Pending,High,2026-07-19T08:22:10+00:00,2026-07-19T10:02:00+00:00,,4,48
```

Empty datetime cells mean the timestamp is `NULL`.

**Errors** (these are ordinary JSON responses, not CSV)

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "only fmt=csv is supported"}` | `fmt` set to anything other than `csv` |
| `400` | `{"error": "unknown metric: 'foo'"}` | Missing/unknown `metric` |
| `400` | `{"error": "backlog drilldown requires a bucket=YYYY-MM-DD"}` | `metric=backlog` without `bucket` |
| `400` | `{"error": "agents drilldown requires a bucket=<profile_id>"}` | `metric=agents` without `bucket` |

---

### CSAT (internal)

#### `GET /api/cases/csat/aggregate/`

| | |
|---|---|
| **View** | `CsatAggregateView.get` — `backend/cases/csat_views.py:145` |
| **URL name** | `api_cases:csat_aggregate` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Org-wide CSAT tile. Counts only surveys with a non-null `rating`. **Reads no query params** — there is
no date-window or agent filter here (unlike the analytics endpoints).

**Response `200 OK`**

```json
{
  "average": 4.375,
  "count": 48,
  "distribution": { "1": 1, "2": 2, "3": 5, "4": 15, "5": 25 }
}
```

**Response `200 OK`** (no responded surveys)

```json
{
  "average": null,
  "count": 0,
  "distribution": { "1": 0, "2": 0, "3": 0, "4": 0, "5": 0 }
}
```

---

### Public CSAT (anonymous)

Mounted outside `cases/urls.py`, at `backend/common/app_urls/__init__.py:32`. The path prefix
`/api/public/csat/` is listed in `RequireOrgContext.EXEMPT_PATHS`
(`backend/common/middleware/rls_context.py:123`), so it really is reachable anonymously; the view sets
the RLS context itself from the survey's own `org_id`.

The `<token>` is a `django.core.signing` value emailed to the customer; the DB stores only its SHA-256
(`token_hash`). Both methods re-verify the signature, re-load the row by hash, and re-check
`expires_at` on every call — no client-side state is trusted. Token TTL is
`cases.tasks.CSAT_TOKEN_TTL_DAYS`.

#### `GET /api/public/csat/<token>/`

| | |
|---|---|
| **View** | `PublicCsatView.get` — `backend/cases/csat_views.py:69` |
| **URL name** | `common_urls:public_csat` |
| **Auth** | None — `authentication_classes = []`, `permission_classes = (AllowAny,)`. Authorization is the signed token alone |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Renders the survey page: case subject, org name, agent, and any rating already submitted.

**Response `200 OK`**

```json
{
  "case_subject": "Cannot log in after password change",
  "org_name": "Acme Inc",
  "agent_name": "agent1@acme.com",
  "rating": 5,
  "comment": "Fixed in minutes, thanks!",
  "responded_at": "2026-07-23T15:40:12.001000+00:00",
  "edit_window_closes_at": "2026-07-24T15:40:12.001000+00:00"
}
```

| Field | Type | Notes |
|---|---|---|
| `case_subject` | string | `Case.name` |
| `org_name` | string | |
| `agent_name` | string | Email of the first assignee, or the literal `"your support team"` when there is none |
| `rating` | int \| null | `null` until the customer responds |
| `comment` | string | `""` until the customer responds |
| `responded_at` | ISO datetime \| null | |
| `edit_window_closes_at` | ISO datetime \| null | `responded_at + 24h` (`EDIT_WINDOW_HOURS`); `null` before the first response |

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "Invalid survey link."}` | Token fails signature verification (`BadSignature`) |
| `410` | `{"error": "Survey link has expired."}` | Signature older than the TTL (`SignatureExpired`), or `now >= survey.expires_at` |
| `410` | `{"error": "Survey link is no longer valid."}` | Signature valid but no `CsatSurvey` matches the `token_hash` |

---

#### `POST /api/public/csat/<token>/`

| | |
|---|---|
| **View** | `PublicCsatView.post` — `backend/cases/csat_views.py:98` |
| **URL name** | `common_urls:public_csat` |
| **Auth** | None — `authentication_classes = []`, `permission_classes = (AllowAny,)` |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Submits or edits the rating. The first submit is always allowed; later submits only within
24 h (`EDIT_WINDOW_HOURS`) of the first `responded_at`. `responded_at` is set once and never moved.

**Request body**

```json
{ "rating": 5, "comment": "Fixed in minutes, thanks!" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `rating` | int | yes | Coerced with `int()`; must be `1..5` |
| `comment` | string | no | `null`/missing → `""`; whitespace-stripped. No length limit (`TextField`) |

**Response `200 OK`**

```json
{
  "rating": 5,
  "comment": "Fixed in minutes, thanks!",
  "responded_at": "2026-07-23T15:40:12.001000+00:00"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": "rating must be an integer 1-5"}` | `rating` missing or not int-coercible |
| `400` | `{"error": "rating must be 1..5"}` | Integer outside `1..5` |
| `400` | `{"error": "Invalid survey link."}` | `BadSignature` |
| `409` | `{"error": "Survey is locked — edit window has closed."}` | More than 24 h after the first response |
| `410` | `{"error": "Survey link has expired."}` | `SignatureExpired`, or `now >= survey.expires_at` |
| `410` | `{"error": "Survey link is no longer valid."}` | No `CsatSurvey` for the `token_hash` |


---

### Bulk operations

All bulk endpoints are org-scoped: `request.profile.org` is derived from the signed JWT `org_id` claim by `common.middleware.get_company.GetProfileAndOrg`, and `HasOrgContext` rejects the request when no profile/org could be resolved. There is no client-supplied `org` header — sending one has no effect.

#### `POST /api/cases/bulk/update/`

| | |
|---|---|
| **View** | `BulkUpdateCasesView` — `backend/cases/bulk_views.py:18` |
| **URL name** | `api_cases:cases_bulk_update` |
| **Auth** | JWT `Authorization: Bearer <access>` (also accepts a PAT `bcrm_pat_…` bearer or an org API key via the `Token` header) — `IsAuthenticated` |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Notes** | Whole run is wrapped in `transaction.atomic()`. Cases outside the caller's org are silently skipped (filtered by `org`). |

**Request body**

```json
{
  "ids": [
    "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
    "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"
  ],
  "fields": {
    "status": "Closed",
    "priority": "High",
    "case_type": "Incident",
    "closed_on": "2026-07-24",
    "assigned_to": ["a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b"],
    "tags": ["7c8d9e0f-1a2b-4c3d-8e9f-0a1b2c3d4e5f"]
  }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `ids` | array of case UUID strings | Yes | Empty/missing → `400`. Filtered to `org=request.profile.org`. |
| `fields` | object | No | Defaults to `{}` (then nothing changes; `updated` is `0`). Any key not in the allow-list → `400`. |
| `fields.status` | string | No | Scalar field. Choices: `New`, `Assigned`, `Pending`, `Closed`, `Rejected`, `Duplicate`. |
| `fields.priority` | string | No | Scalar field. Choices: `Low`, `Normal`, `High`, `Urgent`. |
| `fields.case_type` | string | No | Scalar field. Choices: `Question`, `Incident`, `Problem`. |
| `fields.closed_on` | date `YYYY-MM-DD` | No | Scalar field. |
| `fields.assigned_to` | array of Profile UUIDs | No | M2M `.set()`; related rows filtered to the caller's org. `null`/`[]` clears the relation. |
| `fields.tags` | array of Tags UUIDs | No | M2M `.set()`; related rows filtered to the caller's org. |

Allow-lists are literal in the source: `ALLOWED_FIELDS = {"status", "priority", "case_type", "closed_on"}`, `ALLOWED_M2M = {"assigned_to": Profile, "tags": Tags}`.

**Response `200 OK`**

```json
{ "error": false, "updated": 2 }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "ids required"}` | `ids` missing or empty |
| `400 Bad Request` | `{"error": true, "errors": "Unsupported fields: ['owner', 'sla_resolution_hours']"}` | Any key of `fields` outside the allow-lists |
| `400 Bad Request` | `{"error": true, "errors": {"status": ["Value 'Foo' is not a valid choice."]}}` | Django `ValidationError` raised by `case.save()` (`message_dict` when present, else `messages` list) |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/cases/bulk/delete/`

| | |
|---|---|
| **View** | `BulkDeleteCasesView` — `backend/cases/bulk_views.py:82` |
| **URL name** | `api_cases:cases_bulk_delete` |
| **Auth** | JWT (`IsAuthenticated`) |
| **Org context** | Required (`HasOrgContext`) — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |
| **Notes** | Soft delete: `is_active=False` via `queryset.update()`. Because `.update()` bypasses signals, the view snapshots the rows first and bulk-creates one `common.Activity` row per case with `action="DELETE"`, `entity_type="Case"`, `metadata={"bulk": true}`. |

**Request body**

```json
{
  "ids": [
    "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
    "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `ids` | array of case UUID strings | Yes | Scoped to `org=…, is_active=True`; already-deleted or out-of-org ids do not count toward `deleted`. |

**Response `200 OK`**

```json
{ "error": false, "deleted": 2 }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "ids required"}` | `ids` missing or empty |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

### CSV import

Both endpoints accept **`multipart/form-data` only** (`parser_classes = (MultiPartParser,)`) with a single file part named `file`. A JSON body will be rejected by the parser with `415 Unsupported Media Type`.

Extra gate on top of `IsAuthenticated + HasOrgContext` (`_can_import`, `backend/cases/import_views.py:23`): the caller must have `profile.role == "ADMIN"`, or `profile.is_admin` (i.e. `is_organization_admin`), or `profile.has_sales_access`.

Upload constraints (`_read_upload`, `backend/cases/import_views.py:34`): filename must end in `.csv`, size ≤ `MAX_UPLOAD_BYTES` = 5 MB.

CSV contract (`backend/cases/services/csv_import.py`):

* Required headers: `name`, `status`, `priority`.
* Optional headers: `description`, `case_type`, `account_name`, `contact_emails`, `assigned_emails`, `team_names`, `tags`, `closed_on`.
* Headers are lowercased/trimmed; any header outside the known set aborts the whole file with a `header_error`.
* Max `5000` data rows; file must decode as UTF-8 (BOM allowed).
* Multi-value cells (`contact_emails`, `assigned_emails`, `team_names`, `tags`) are `;`-separated.
* `name` ≤ 64 chars, must be unique within the file and not collide with an existing case name in the org.
* `closed_on` must match `YYYY-MM-DD`.

#### `POST /api/cases/import/preview/`

| | |
|---|---|
| **View** | `CaseImportPreviewView` — `backend/cases/import_views.py:56` |
| **URL name** | `api_cases:cases_import_preview` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` + admin **or** `has_sales_access` |
| **Content type** | `multipart/form-data` (required) |
| **Notes** | Read-only. Runs `parse_and_validate(file_bytes, request.profile.org)`; no DB writes. |

**Request body** (multipart form fields)

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file (`.csv`, ≤ 5 MB, UTF-8) | Yes | Sent as `request.FILES["file"]` |

**Response `200 OK`**

```json
{
  "header_error": null,
  "valid": [
    {
      "row": 1,
      "name": "Printer jammed on floor 3",
      "status": "New",
      "priority": "High",
      "description": "Paper tray 2 keeps jamming",
      "case_type": "Incident",
      "closed_on": null,
      "account_id": "3f2a1b0c-9d8e-4f70-b1a2-c3d4e5f60718",
      "contact_ids": ["8a7b6c5d-4e3f-4021-9384-a5b6c7d8e9f0"],
      "assigned_ids": ["a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b"],
      "team_ids": ["5d4c3b2a-1f0e-4987-a6b5-c4d3e2f10987"],
      "tag_names": ["hardware", "onsite"]
    }
  ],
  "errors": [
    { "row": 2, "field": "status", "message": "Status must be one of: New, Assigned, Pending, Closed, Rejected, Duplicate" },
    { "row": 3, "field": "assigned_emails", "message": "No active member with email 'ghost@example.com'" }
  ],
  "summary": { "total": 3, "valid": 1, "invalid": 2 }
}
```

`header_error` is a string (and `valid`/`errors` are empty) when the file itself is unusable — e.g. `"CSV is empty"`, `"Missing required header(s): priority"`, `"Unknown header(s): owner"`, `"Too many rows (7000); limit is 5000"`, `"File could not be decoded as UTF-8. Save your CSV as UTF-8 and try again."`. Note this is still returned with HTTP `200`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "message": "No file uploaded (expected field 'file')"}` | No `file` part |
| `400 Bad Request` | `{"error": true, "message": "File must have a .csv extension"}` | Filename does not end in `.csv` |
| `400 Bad Request` | `{"error": true, "message": "File exceeds the 5 MB upload limit"}` | `upload.size > 5242880` |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"error": true, "message": "Permission denied"}` | Not admin and no `has_sales_access` |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |
| `415 Unsupported Media Type` | `{"detail": "Unsupported media type \"application/json\" in request."}` | Non-multipart body |

---

#### `POST /api/cases/import/commit/`

| | |
|---|---|
| **View** | `CaseImportCommitView` — `backend/cases/import_views.py:91` |
| **URL name** | `api_cases:cases_import_commit` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` + admin **or** `has_sales_access` |
| **Content type** | `multipart/form-data` (required) |
| **Notes** | Re-runs the full validation, then writes inside one `@transaction.atomic` (`commit_rows`). **All-or-nothing**: if any row is invalid, nothing is created. Tags are `get_or_create`d by `slug + org`. Created cases get `created_by = profile.user`. |

**Request body** (multipart form fields)

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file (`.csv`, ≤ 5 MB, UTF-8) | Yes | Same contract as preview |

**Response `200 OK`**

```json
{
  "error": false,
  "created": 12,
  "ids": [
    "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
    "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "header_error": "Missing required header(s): priority", "created": 0}` | File-level problem (bad headers, empty, non-UTF-8, > 5000 rows) |
| `400 Bad Request` | `{"error": true, "message": "Fix the invalid rows before importing", "errors": [{"row": 2, "field": "status", "message": "…"}], "created": 0}` | At least one row failed validation — nothing was written |
| `400 Bad Request` | `{"error": true, "message": "No file uploaded (expected field 'file')"}` / `"File must have a .csv extension"` / `"File exceeds the 5 MB upload limit"` | Upload-level problems |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"error": true, "message": "Permission denied"}` | Not admin and no `has_sales_access` |
| `415 Unsupported Media Type` | `{"detail": "Unsupported media type \"application/json\" in request."}` | Non-multipart body |

---

### Merge / unmerge

#### `POST /api/cases/{pk}/merge/{into_id}/`

| | |
|---|---|
| **View** | `CaseMergeView` — `backend/cases/merge_views.py:36` |
| **URL name** | `api_cases:case_merge` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | `_can_merge` (`backend/cases/merge_views.py:28`): caller must be an admin (`profile.is_admin` or `profile.role == "ADMIN"`) **or** the `created_by` of **both** cases |
| **Path params** | `pk` = source (duplicate) case UUID; `into_id` = target (primary) case UUID |
| **Request body** | None — the view reads no `request.data` keys |

Behaviour: both rows are `select_for_update()`-locked in sorted-id order inside one transaction. Comments (`common.Comment` via ContentType), attachments (`common.Attachments`) and `cases.EmailMessage` rows are re-pointed source → target and their IDs recorded on `source.merge_record` so unmerge can reverse them. The source's `external_thread_id` + `alt_thread_ids` are appended to the target's `alt_thread_ids`. The source becomes `status="Duplicate"`, `closed_on=today`, `merged_into=target`, `merged_at`, `merged_by`. Two audit rows are written: `MERGE_TARGET` on the target and `MERGED` on the source.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Tickets merged",
  "target_case": {
    "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
    "name": "Printer jammed on floor 3",
    "status": "Assigned",
    "priority": "High",
    "case_type": "Incident",
    "closed_on": null,
    "description": "Paper tray 2 keeps jamming",
    "created_by": {
      "id": "6b5a4938-2716-4c05-9d8e-7f6a5b4c3d2e",
      "email": "agent@example.com",
      "profile_pic": null
    },
    "created_at": "2026-07-20T09:14:22.113Z",
    "is_active": true,
    "account": {
      "id": "3f2a1b0c-9d8e-4f70-b1a2-c3d4e5f60718",
      "name": "Acme Corp"
    },
    "contacts": [],
    "teams": [],
    "assigned_to": [
      {
        "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b",
        "user_details": {
          "email": "agent@example.com",
          "id": "6b5a4938-2716-4c05-9d8e-7f6a5b4c3d2e",
          "name": "Ada Agent",
          "is_active": true,
          "profile_pic": null,
          "last_login": "2026-07-24T08:02:11.400Z"
        },
        "role": "USER",
        "address": null,
        "has_marketing_access": false,
        "has_sales_access": true,
        "phone": "+15551234567",
        "date_of_joining": "2025-03-01",
        "is_active": true,
        "created_at": "2025-03-01T10:00:00Z"
      }
    ],
    "tags": [],
    "org": { "id": "9e8d7c6b-5a49-4382-9170-6f5e4d3c2b1a", "name": "Acme" },
    "custom_fields": {},
    "escalation_count": 0,
    "last_escalation_fired_at": null,
    "sla_first_response_hours": 4,
    "sla_resolution_hours": 24,
    "first_response_at": "2026-07-20T10:01:00Z",
    "resolved_at": null,
    "sla_paused_at": null,
    "first_response_sla_deadline": "2026-07-20T13:14:22Z",
    "resolution_sla_deadline": "2026-07-21T09:14:22Z",
    "is_sla_first_response_breached": false,
    "is_sla_resolution_breached": false,
    "parent": null,
    "is_problem": false,
    "parent_summary": null,
    "child_count": 0,
    "time_summary": {
      "total_minutes": 95,
      "billable_minutes": 60,
      "last_entry_at": "2026-07-23T16:20:00Z",
      "by_profile": [
        { "profile_id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "name": "agent@example.com", "minutes": 95 }
      ]
    }
  },
  "source_case_id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
  "redirected_url": "/cases/1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"
}
```

`target_case` is the full `CaseSerializer` envelope (`backend/cases/serializer.py:33`) — the shape above is the complete field list.

**Response `200 OK` (idempotent replay)** — when `pk` is already merged into `into_id`:

```json
{
  "error": false,
  "message": "Tickets already merged.",
  "already_merged": true,
  "target_case": { "...": "CaseSerializer, as above" },
  "source_case_id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
  "redirected_url": "/cases/1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "Cannot merge a ticket into itself."}` | `pk == into_id` |
| `400 Bad Request` | `{"error": true, "errors": "Source ticket is already merged into a different ticket."}` | `source.merged_into_id` points elsewhere |
| `400 Bad Request` | `{"error": true, "errors": "Target ticket has already been merged elsewhere."}` | Target is itself a duplicate (no merge chains) |
| `403 Forbidden` | `{"error": true, "errors": "You must be an admin, or the creator of both tickets, to merge them."}` | `_can_merge` failed |
| `404 Not Found` | `{"error": true, "errors": "Ticket not found."}` | Either id missing from the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/{pk}/unmerge/`

| | |
|---|---|
| **View** | `CaseUnmergeView` — `backend/cases/unmerge_views.py:32` |
| **URL name** | `api_cases:case_unmerge` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Same `_can_merge` check as merge: admin, or the creator of both the source and its merge target |
| **Path params** | `pk` = the merged (duplicate) case UUID |
| **Request body** | None — the view reads no `request.data` keys |

Behaviour: reverses the merge using `source.merge_record`. Comments / attachments / emails whose IDs were recorded at merge time and that are *currently* parented to the target are moved back to the source (rows moved elsewhere or deleted are silently skipped). Thread IDs inherited during merge are stripped from `target.alt_thread_ids`. The source's `status` / `closed_on` are restored from `source_prior_status` / `source_prior_closed_on` (`status` falls back to `"New"`), and `merged_into`/`merged_at`/`merged_by`/`merge_record` are cleared. Writes `UNMERGED` on the source and `UNMERGE_TARGET` on the target.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Tickets unmerged",
  "source_case": { "...": "full CaseSerializer envelope — same shape as target_case above" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "This ticket is not currently merged."}` | `source.merged_into_id is None` |
| `400 Bad Request` | `{"error": true, "errors": "Unmerge metadata is missing for this ticket (it was merged before unmerge tracking was added). Please restore manually."}` | `merge_record` empty or has no `target_id` |
| `400 Bad Request` | `{"error": true, "errors": "Target ticket no longer exists; cannot unmerge."}` | Target row deleted |
| `403 Forbidden` | `{"error": true, "errors": "You must be an admin, or the creator of both tickets, to unmerge them."}` | `_can_merge` failed |
| `404 Not Found` | `{"error": true, "errors": "Ticket not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

### Parent / child cases

Tree depth is capped at `Case.PARENT_MAX_DEPTH = 3` (`backend/cases/models.py:178`).

#### `GET /api/cases/{pk}/tree/`

| | |
|---|---|
| **View** | `CaseTreeView` — `backend/cases/parent_views.py:69` |
| **URL name** | `api_cases:case_tree` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Path params** | `pk` — any case in the tree; the response is rooted at the highest ancestor inside the same org |

**Response `200 OK`**

```json
{
  "root": {
    "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
    "name": "Site-wide outage",
    "status": "Assigned",
    "priority": "Urgent",
    "is_problem": true,
    "is_active": true,
    "assigned_to": ["a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b"],
    "children": [
      {
        "id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
        "name": "Floor 3 printers offline",
        "status": "New",
        "priority": "High",
        "is_problem": false,
        "is_active": true,
        "assigned_to": [],
        "children": []
      }
    ]
  },
  "focus_id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8"
}
```

Nodes at depth `3` are returned with `"children": []` and an extra `"truncated": true` flag.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org (`get_object_or_404`) |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/cases/{pk}/link/`

| | |
|---|---|
| **View** | `CaseLinkParentView` — `backend/cases/parent_views.py:92` |
| **URL name** | `api_cases:case_link_parent` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` — no additional role check |
| **Path params** | `pk` — the child case whose `parent` is being set or cleared |
| **Notes** | `@transaction.atomic`; both the case and the prospective parent are `select_for_update()`-locked so concurrent links cannot build a cycle. Writes an `Activity` row: `LINKED_PARENT` or `UNLINKED_PARENT`. |

**Request body**

```json
{ "parent_id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809" }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `parent_id` | case UUID string, or `null`/omitted | No | Falsy (`null`, `""`, absent) means **detach** — clears `case.parent`. Otherwise the target must exist in the caller's org. |

**Response `200 OK` (linked)**

```json
{
  "id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
  "parent": {
    "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
    "name": "Site-wide outage",
    "status": "Assigned"
  }
}
```

**Response `200 OK` (detached)**

```json
{ "id": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8", "parent": null }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"detail": "Case is not linked to a parent."}` | Detach requested but `case.parent_id` is already `null` |
| `400 Bad Request` | `{"parent_id": "Parent case not found in this organization."}` | `parent_id` not resolvable inside the org |
| `400 Bad Request` | `{"parent_id": "A case cannot be its own parent."}` | `parent_id == pk` |
| `400 Bad Request` | `{"parent_id": "Cannot link to or from a merged case."}` | Either case has `status == "Duplicate"` |
| `400 Bad Request` | `{"parent_id": "Linking would create a cycle."}` | `pk` appears in the prospective parent's ancestor chain |
| `400 Bad Request` | `{"parent_id": "Case tree is limited to 3 levels."}` | `parent_depth + 1 + child_subtree_depth > 3` |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/{pk}/close-with-children/`

| | |
|---|---|
| **View** | `CaseCloseWithChildrenView` — `backend/cases/parent_views.py:234` |
| **URL name** | `api_cases:case_close_with_children` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` — no additional role check |
| **Path params** | `pk` — the parent case to close |
| **Notes** | `@transaction.atomic`; parent row is `select_for_update()`-locked. Parent is set to `status="Closed"`, `closed_on=today`, and `resolved_at=now()` if not already set. Each cascaded child gets the same treatment plus a `PARENT_CLOSED_CASCADE` `Activity` row carrying `{"parent_id", "acted_via_cascade": true, "resolution_comment"}` (comment truncated to 1000 chars). |

**Request body**

```json
{
  "resolution_comment": "Root cause fixed — replaced the switch on floor 3.",
  "cascade": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `resolution_comment` | string | No | Trimmed; defaults to `""`. Echoed back in the response and stored (first 1000 chars) in each cascade `Activity.metadata`. Not written to the case itself. |
| `cascade` | boolean | No | When omitted/`null` the org default `Org.auto_close_children_on_parent_close` is used. When present it is coerced with `bool()` and overrides the org default. |

Cascade closes **all** open descendants recursively (`status != "Closed"` and `is_active`), not just direct children.

**Response `200 OK`**

```json
{
  "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
  "status": "Closed",
  "cascaded_case_ids": [
    "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
    "7c8d9e0f-1a2b-4c3d-8e9f-0a1b2c3d4e5f"
  ],
  "resolution_comment": "Root cause fixed — replaced the switch on floor 3."
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"detail": "Cannot close a merged case."}` | `case.status == "Duplicate"` |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

### Time tracking (case-scoped)

Visibility helper `_visible_entry_qs` (`backend/cases/time_views.py:44`): entries are always org-scoped; **non-admins only see their own entries**. Admin here means `profile.role == "ADMIN"` or `profile.is_organization_admin` (`_is_admin`, `backend/cases/time_views.py:40`).

DB invariants that surface as API errors: `one_active_timer_per_profile` (partial unique on `profile` where `ended_at IS NULL`) and `time_entry_end_after_start` (`CheckConstraint`). `duration_minutes` is recomputed on every save and is `0` while a timer runs.

#### `GET /api/cases/{pk}/time-entries/`

| | |
|---|---|
| **View** | `TimeEntryListCreateView.get` — `backend/cases/time_views.py:52` |
| **URL name** | `api_cases:case_time_entries` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Path params** | `pk` — case UUID |
| **Notes** | Ordered by `-started_at`. Unpaginated plain list (no envelope). Non-admins receive only their own entries. |

**Response `200 OK`**

```json
[
  {
    "id": "c3d4e5f6-0718-4293-a4b5-c6d7e8f90a1b",
    "case": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
    "profile": {
      "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b",
      "user_details": {
        "email": "agent@example.com",
        "id": "6b5a4938-2716-4c05-9d8e-7f6a5b4c3d2e",
        "name": "Ada Agent",
        "is_active": true,
        "profile_pic": null,
        "last_login": "2026-07-24T08:02:11.400Z"
      },
      "role": "USER",
      "address": null,
      "has_marketing_access": false,
      "has_sales_access": true,
      "phone": "+15551234567",
      "date_of_joining": "2025-03-01",
      "is_active": true,
      "created_at": "2025-03-01T10:00:00Z"
    },
    "started_at": "2026-07-23T15:00:00Z",
    "ended_at": "2026-07-23T16:20:00Z",
    "duration_minutes": 80,
    "description": "Swapped the fuser unit",
    "billable": true,
    "hourly_rate": "125.00",
    "currency": "USD",
    "invoice": null,
    "auto_stopped": false,
    "created_at": "2026-07-23T15:00:01Z",
    "updated_at": "2026-07-23T16:20:02Z"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/cases/{pk}/time-entries/`

| | |
|---|---|
| **View** | `TimeEntryListCreateView.post` — `backend/cases/time_views.py:62` |
| **URL name** | `api_cases:case_time_entries` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Body serializer** | `TimeEntryCreateSerializer` — `backend/cases/serializer.py:688` |
| **Notes** | `org`, `case` and `profile` are injected by the view — they are **not** accepted from the client. Manual log for another user is not possible. |

**Request body**

```json
{
  "started_at": "2026-07-23T15:00:00Z",
  "ended_at": "2026-07-23T16:20:00Z",
  "description": "Swapped the fuser unit",
  "billable": true,
  "hourly_rate": "125.00",
  "currency": "USD"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `started_at` | ISO-8601 datetime | Yes | Model field is non-null |
| `ended_at` | ISO-8601 datetime or `null` | No | Omit/`null` creates a *running* entry (subject to the one-active-timer unique index). Must be ≥ `started_at`. |
| `description` | string | Yes | `validate_description` rejects empty/whitespace: `"Description is required when logging time manually."` |
| `billable` | boolean | No | Model default `false` |
| `hourly_rate` | decimal string (max 10 digits, 2 dp) or `null` | No | Must be ≥ 0 |
| `currency` | string (3 chars) | No | Default `"USD"`. Choices: `USD`, `EUR`, `GBP`, `INR`, `CAD`, `AUD`, `JPY`, `CNY`, `CHF`, `SGD`, `AED`, `BRL`, `MXN`. |

**Response `201 Created`** — a single `TimeEntrySerializer` object (same shape as the list element above).

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"description": ["Description is required when logging time manually."]}` | Blank description |
| `400 Bad Request` | `{"ended_at": ["ended_at must be on or after started_at."]}` | Inverted window |
| `400 Bad Request` | `{"hourly_rate": ["hourly_rate cannot be negative."]}` | Negative rate |
| `400 Bad Request` | `{"detail": "duplicate key value violates unique constraint \"one_active_timer_per_profile\""}` | `IntegrityError` — first line of the DB message, truncated to 200 chars (typically: creating a second running entry) |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/{pk}/time-entries/start/`

| | |
|---|---|
| **View** | `TimeEntryStartView` — `backend/cases/time_views.py:85` |
| **URL name** | `api_cases:case_time_entry_start` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Notes** | `@transaction.atomic`; takes `select_for_update()` on any existing running entry for the caller. `started_at` is set server-side to `timezone.now()`; `ended_at` stays `null`. |

**Request body**

```json
{ "description": "Investigating on site", "billable": true }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `description` | string | No | Read directly off `request.data`; trimmed, defaults to `""` (unlike the manual-create path, blank is allowed here) |
| `billable` | boolean | No | Coerced with `bool()`, defaults to `false` |

**Response `201 Created`** — the new `TimeEntrySerializer` object with `"ended_at": null` and `"duration_minutes": 0`.

**Errors**

| Status | Body | When |
|---|---|---|
| `409 Conflict` | `{"detail": "You already have a running timer.", "running_entry_id": "c3d4e5f6-0718-4293-a4b5-c6d7e8f90a1b", "running_case_id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809"}` | Caller already has an entry with `ended_at IS NULL` (on **any** case) |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `GET /api/cases/{pk}/time-summary/`

| | |
|---|---|
| **View** | `TimeSummaryView` — `backend/cases/time_views.py:124` |
| **URL name** | `api_cases:case_time_summary` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Notes** | Aggregates **all** stopped entries on the case (`ended_at IS NOT NULL`) regardless of owner — this endpoint does not apply the agent-vs-admin visibility filter. Running timers are excluded. Identical shape to `CaseSerializer.time_summary`. |

**Response `200 OK`**

```json
{
  "total_minutes": 95,
  "billable_minutes": 60,
  "last_entry_at": "2026-07-23T15:00:00Z",
  "by_profile": [
    { "profile_id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "name": "agent@example.com", "minutes": 80 },
    { "profile_id": "b2c3d4e5-f607-4829-a0b1-c2d3e4f5a6b7", "name": "lead@example.com", "minutes": 15 }
  ]
}
```

`by_profile[].name` is the profile's user email (`""` when unset); `by_profile` is ordered by descending minutes. `last_entry_at` is `null` when there are no stopped entries.

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

### Time entries (standalone — /api/time-entries/)

Second URLconf `backend/cases/time_entry_urls.py` (namespace `api_time_entries`), mounted at `/api/time-entries/` in `backend/common/app_urls/__init__.py:16`. All four views live in `backend/cases/time_views.py`. Pattern order matters: `timesheet/` and `unbilled/` are declared before the `<str:pk>/` catchall.

#### `GET /api/time-entries/timesheet/`

| | |
|---|---|
| **View** | `TimesheetView` — `backend/cases/time_views.py:270` |
| **URL name** | `api_time_entries:time_entries_timesheet` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Only admins (`role == "ADMIN"` or `is_organization_admin`) may pass a `profile` other than their own |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `profile` | Profile UUID | No | Defaults to the caller's own profile. A different value from a non-admin → `403`. |
| `start` | date `YYYY-MM-DD` | No | Inclusive lower bound on `started_at__date`. If either `start` or `end` is missing, both default to the current ISO week (Mon..Sun). |
| `end` | date `YYYY-MM-DD` | No | Inclusive upper bound. Must be ≥ `start`. |

**Response `200 OK`**

```json
{
  "profile_id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b",
  "start": "2026-07-20",
  "end": "2026-07-26",
  "days": [
    {
      "date": "2026-07-20",
      "entries": [],
      "total_minutes": 0,
      "billable_minutes": 0
    },
    {
      "date": "2026-07-23",
      "entries": [
        {
          "id": "c3d4e5f6-0718-4293-a4b5-c6d7e8f90a1b",
          "case": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
          "profile": { "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "user_details": { "email": "agent@example.com", "id": "6b5a4938-2716-4c05-9d8e-7f6a5b4c3d2e", "name": "Ada Agent", "is_active": true, "profile_pic": null, "last_login": "2026-07-24T08:02:11.400Z" }, "role": "USER", "address": null, "has_marketing_access": false, "has_sales_access": true, "phone": "+15551234567", "date_of_joining": "2025-03-01", "is_active": true, "created_at": "2025-03-01T10:00:00Z" },
          "started_at": "2026-07-23T15:00:00Z",
          "ended_at": "2026-07-23T16:20:00Z",
          "duration_minutes": 80,
          "description": "Swapped the fuser unit",
          "billable": true,
          "hourly_rate": "125.00",
          "currency": "USD",
          "invoice": null,
          "auto_stopped": false,
          "created_at": "2026-07-23T15:00:01Z",
          "updated_at": "2026-07-23T16:20:02Z",
          "is_running": false
        },
        {
          "id": "d4e5f607-1829-4a3b-b5c6-d7e8f90a1b2c",
          "case": "0f1a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8",
          "profile": { "...": "ProfileSerializer" },
          "started_at": "2026-07-23T17:00:00Z",
          "ended_at": null,
          "duration_minutes": 0,
          "description": "On-site diagnostics",
          "billable": false,
          "hourly_rate": null,
          "currency": "USD",
          "invoice": null,
          "auto_stopped": false,
          "created_at": "2026-07-23T17:00:01Z",
          "updated_at": "2026-07-23T17:00:01Z",
          "is_running": true,
          "live_duration_minutes": 42
        }
      ],
      "total_minutes": 122,
      "billable_minutes": 80
    }
  ],
  "total_minutes": 122,
  "billable_minutes": 80,
  "running_count": 1,
  "server_now": "2026-07-24T09:12:33.410215+00:00"
}
```

Notes on the day buckets: every date between `start` and `end` is present, even with no entries. Running timers **are** included, annotated with `is_running: true` + a server-computed `live_duration_minutes` that also feeds the day/week totals. Unlike the other time endpoints this view queries `TimeEntry` directly on `(org, profile_id)` rather than through `_visible_entry_qs`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"detail": "Invalid date '2026-13-40'; expected YYYY-MM-DD."}` | Unparseable `start` or `end` |
| `400 Bad Request` | `{"detail": "end must be on or after start."}` | `end < start` |
| `403 Forbidden` | `{"detail": "Only admins can view another profile's timesheet."}` | Non-admin passed a foreign `profile` |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `GET /api/time-entries/unbilled/`

| | |
|---|---|
| **View** | `UnbilledEntriesView` — `backend/cases/time_views.py:250` |
| **URL name** | `api_time_entries:time_entries_unbilled` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Notes** | Fixed filter `billable=True, invoice__isnull=True, ended_at__isnull=False`, ordered `-started_at`. Admins see all org entries; agents only their own (`_visible_entry_qs`). Powers the invoice line-item picker. |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `account` | Account UUID | No | Restricts to entries whose `case.account_id` matches |

**Response `200 OK`** — a plain unpaginated array of `TimeEntrySerializer` objects (same shape as `GET /api/cases/{pk}/time-entries/`).

```json
[
  {
    "id": "c3d4e5f6-0718-4293-a4b5-c6d7e8f90a1b",
    "case": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
    "profile": { "...": "ProfileSerializer" },
    "started_at": "2026-07-23T15:00:00Z",
    "ended_at": "2026-07-23T16:20:00Z",
    "duration_minutes": 80,
    "description": "Swapped the fuser unit",
    "billable": true,
    "hourly_rate": "125.00",
    "currency": "USD",
    "invoice": null,
    "auto_stopped": false,
    "created_at": "2026-07-23T15:00:01Z",
    "updated_at": "2026-07-23T16:20:02Z"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/time-entries/{pk}/stop/`

| | |
|---|---|
| **View** | `TimeEntryStopView` — `backend/cases/time_views.py:219` |
| **URL name** | `api_time_entries:time_entry_stop` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Entry owner (`entry.profile_id == request.profile.id`) or an admin |
| **Path params** | `pk` — time entry UUID |
| **Request body** | None — no `request.data` keys are read |
| **Notes** | `@transaction.atomic` with `select_for_update()`. Sets `ended_at = timezone.now()`; `duration_minutes` is recomputed in `TimeEntry.save()`. |

**Response `200 OK`** — the updated `TimeEntrySerializer` object with a non-null `ended_at` and computed `duration_minutes`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"detail": "Timer is already stopped."}` | `entry.ended_at` is not null |
| `403 Forbidden` | `{"detail": "Not authorized to stop this entry."}` | Caller is neither owner nor admin |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` missing from the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `PUT /api/time-entries/{pk}/`

| | |
|---|---|
| **View** | `TimeEntryDetailView.put` — `backend/cases/time_views.py:180` |
| **URL name** | `api_time_entries:time_entry_detail` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Entry owner or admin |
| **Body serializer** | `TimeEntryUpdateSerializer` — `backend/cases/serializer.py:730` |
| **Notes** | Despite the `PUT` verb the serializer is instantiated with `partial=True`, so this behaves as a PATCH — omitted fields are left untouched. Only the whitelisted fields are assigned; `case`, `profile`, `org` and `invoice` can never be changed through this endpoint. No `PATCH`, `GET` or other methods are implemented on this URL. |

**Request body**

```json
{
  "started_at": "2026-07-23T15:05:00Z",
  "ended_at": "2026-07-23T16:20:00Z",
  "description": "Swapped the fuser unit and recalibrated",
  "billable": false,
  "hourly_rate": "140.00",
  "currency": "EUR"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `started_at` | ISO-8601 datetime | No | Falls back to the stored value in cross-field validation |
| `ended_at` | ISO-8601 datetime or `null` | No | Must be ≥ the effective `started_at` |
| `description` | string | No | Cannot be set to blank/whitespace; omitting it is fine |
| `billable` | boolean | No | |
| `hourly_rate` | decimal string or `null` | No | Must be ≥ 0 |
| `currency` | 3-char currency code | No | Same choice list as create |

**Response `200 OK`** — the updated `TimeEntrySerializer` object.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"description": ["Description cannot be empty."]}` | Explicitly blank description |
| `400 Bad Request` | `{"ended_at": ["ended_at must be on or after started_at."]}` | Inverted window |
| `400 Bad Request` | `{"hourly_rate": ["hourly_rate cannot be negative."]}` | Negative rate |
| `403 Forbidden` | `{"detail": "Not authorized to edit this entry."}` | Row exists in the org but caller is neither owner nor admin |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` missing from the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `DELETE /api/time-entries/{pk}/`

| | |
|---|---|
| **View** | `TimeEntryDetailView.delete` — `backend/cases/time_views.py:199` |
| **URL name** | `api_time_entries:time_entry_detail` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Entry owner or admin |
| **Notes** | Hard delete (`entry.delete()`), not a soft delete. Blocked once the entry has been attached to an invoice. |

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"detail": "Cannot delete an entry that has been invoiced."}` | `entry.invoice_id` is not null |
| `403 Forbidden` | `{"detail": "Not authorized to delete this entry."}` | Row exists in the org but caller is neither owner nor admin |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` missing from the caller's org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

### Approval rules

Admin here is `_is_admin` in `backend/cases/approval_views.py:38`: `profile.role == "ADMIN"` or `profile.is_admin` (`is_organization_admin`). Note this differs from the time-tracking module only in the attribute alias used.

`ApprovalRuleSerializer` (`backend/cases/serializer.py:801`) is asymmetric: `approvers` / `match_team` are read-only computed shapes, while writes go through `approver_ids` / `match_team_id`.

#### `GET /api/cases/approval-rules/`

| | |
|---|---|
| **View** | `ApprovalRuleListCreateView.get` — `backend/cases/approval_views.py:68` |
| **URL name** | `api_cases:approval_rule_list_create` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` — **any** org member may read the rules |
| **Notes** | Returns every rule in the org (active and inactive), ordered `-created_at` per `ApprovalRule.Meta.ordering`. Unpaginated. |

**Response `200 OK`**

```json
{
  "rules": [
    {
      "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4",
      "name": "Urgent incidents need a manager sign-off",
      "trigger_event": "pre_close",
      "match_priority": "Urgent",
      "match_case_type": "Incident",
      "match_team": { "id": "5d4c3b2a-1f0e-4987-a6b5-c4d3e2f10987", "name": "Tier 2 Support" },
      "approver_role": "ADMIN",
      "approvers": [
        { "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "email": "lead@example.com" }
      ],
      "is_active": true,
      "created_at": "2026-06-01T12:00:00Z",
      "updated_at": "2026-07-01T09:30:00Z"
    }
  ]
}
```

`match_team` is `null` when unset.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/cases/approval-rules/`

| | |
|---|---|
| **View** | `ApprovalRuleListCreateView.post` — `backend/cases/approval_views.py:78` |
| **URL name** | `api_cases:approval_rule_list_create` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` + **admin only** |
| **Notes** | `org` is injected from the caller's profile. Every referenced approver profile and the `match_team` are re-checked to belong to the caller's org (the serializer's querysets are unscoped, so this view-level check is the actual tenant guard). |

**Request body**

```json
{
  "name": "Urgent incidents need a manager sign-off",
  "trigger_event": "pre_close",
  "match_priority": "Urgent",
  "match_case_type": "Incident",
  "match_team_id": "5d4c3b2a-1f0e-4987-a6b5-c4d3e2f10987",
  "approver_role": "ADMIN",
  "approver_ids": ["a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b"],
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string ≤ 128 | Yes | |
| `trigger_event` | string | No | Only choice today: `pre_close`. Model default `pre_close`. |
| `match_priority` | string or `null` | No | `Low` / `Normal` / `High` / `Urgent`. `null` = matches any priority. |
| `match_case_type` | string or `null` | No | `Question` / `Incident` / `Problem`. `null` = matches any type. |
| `match_team_id` | Teams UUID or `null` | No | Write-only alias for `match_team`. Rule matches only cases whose `teams` include this team. |
| `approver_role` | string | No | `ADMIN` or `MANAGER`. Default `ADMIN`. (`MANAGER` currently matches no profile since `Profile.role` is `ADMIN`/`USER`.) |
| `approver_ids` | array of Profile UUIDs | No | Write-only alias for the `approvers` M2M. Explicit approver pool, in addition to `approver_role`. |
| `is_active` | boolean | No | Default `true` |

**Response `201 Created`** — the created rule serialized with `ApprovalRuleSerializer` (same object shape as a `rules[]` element above).

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure |
| `400 Bad Request` | `{"error": true, "errors": "Approver is outside this org."}` | An `approver_ids` entry belongs to another org |
| `400 Bad Request` | `{"error": true, "errors": "Team is outside this org."}` | `match_team_id` belongs to another org |
| `403 Forbidden` | `{"error": true, "errors": "Admin access required"}` | Caller is not an admin |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `GET /api/cases/approval-rules/{pk}/`

| | |
|---|---|
| **View** | `ApprovalRuleDetailView.get` — `backend/cases/approval_views.py:115` |
| **URL name** | `api_cases:approval_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` — any org member may read |
| **Path params** | `pk` — approval rule UUID (scoped to the caller's org) |

**Response `200 OK`** — a bare `ApprovalRuleSerializer` object (no `rules` wrapper):

```json
{
  "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4",
  "name": "Urgent incidents need a manager sign-off",
  "trigger_event": "pre_close",
  "match_priority": "Urgent",
  "match_case_type": "Incident",
  "match_team": { "id": "5d4c3b2a-1f0e-4987-a6b5-c4d3e2f10987", "name": "Tier 2 Support" },
  "approver_role": "ADMIN",
  "approvers": [{ "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "email": "lead@example.com" }],
  "is_active": true,
  "created_at": "2026-06-01T12:00:00Z",
  "updated_at": "2026-07-01T09:30:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404 Not Found` | `{"error": true, "errors": "Rule not found"}` | Unknown id or a rule in another org |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `PUT /api/cases/approval-rules/{pk}/`

| | |
|---|---|
| **View** | `ApprovalRuleDetailView.put` — `backend/cases/approval_views.py:124` |
| **URL name** | `api_cases:approval_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` + **admin only** |
| **Notes** | Serializer runs with `partial=True`, so `PUT` behaves as a PATCH. Unlike the create path, this method does **not** re-check that `approver_ids` / `match_team_id` belong to the caller's org. No `PATCH` handler is defined. |

**Request body** — same field set as `POST /api/cases/approval-rules/`, all optional:

```json
{ "is_active": false, "approver_ids": ["a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b"] }
```

**Response `200 OK`** — the updated `ApprovalRuleSerializer` object.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"approver_role": ["\"OWNER\" is not a valid choice."]}}` | Serializer validation failure |
| `403 Forbidden` | `{"error": true, "errors": "Admin access required"}` | Caller is not an admin |
| `404 Not Found` | `{"error": true, "errors": "Rule not found"}` | Unknown id or other-org rule |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `DELETE /api/cases/approval-rules/{pk}/`

| | |
|---|---|
| **View** | `ApprovalRuleDetailView.delete` — `backend/cases/approval_views.py:142` |
| **URL name** | `api_cases:approval_rule_detail` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` + **admin only** |
| **Notes** | Two outcomes: if the rule has any `Approval` history (`rule.requests.exists()`) it is **soft-disabled** (`is_active=False`) and returns `200`; otherwise it is hard-deleted and returns `204`. |

**Response `200 OK`** (rule had history — soft-disabled)

```json
{ "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4", "is_active": false }
```

**Response `204 No Content`** (no history — hard deleted) — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `403 Forbidden` | `{"error": true, "errors": "Admin access required"}` | Caller is not an admin |
| `404 Not Found` | `{"error": true, "errors": "Rule not found"}` | Unknown id or other-org rule |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

### Approvals (inbox + decisions)

`Approval` state machine: `pending` → `approved` | `rejected` | `cancelled`. Every transition runs inside `@transaction.atomic` with `select_for_update()` on the approval row, so two approvers cannot double-decide.

Who may act (`Approval.can_be_acted_on_by`, `backend/cases/approvals.py:188`): the caller's profile is in `rule.approvers`, **or** `profile.role == rule.approver_role`.

Each transition also writes a `common.Activity` row on the case: `APPROVAL_REQUESTED`, `APPROVED`, `REJECTED`, `APPROVAL_CANCELLED`.

#### `GET /api/cases/approvals/`

| | |
|---|---|
| **View** | `ApprovalInboxView` — `backend/cases/approval_views.py:250` |
| **URL name** | `api_cases:approval_inbox` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Notes** | Org-scoped, ordered `-created_at`, unpaginated. Without `mine=true` **every** approval in the org is visible to any member. |

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `state` | string | No | Defaults to `pending`. Lowercased. Pass `all` to drop the state filter. Other values are used verbatim as an exact `state` filter (`pending`, `approved`, `rejected`, `cancelled`); an unrecognised value simply yields an empty list. |
| `case` | case UUID | No | Restrict to approvals for one case |
| `mine` | `true`/`1`/`yes` (case-insensitive) | No | Post-filters in Python to only the approvals the caller may act on (`can_be_acted_on_by`). Any other value is treated as false. |

**Response `200 OK`**

```json
{
  "approvals": [
    {
      "id": "f6071829-3a4b-4c5d-9e8f-90a1b2c3d4e5",
      "state": "pending",
      "note": "Customer confirmed the fix over the phone.",
      "reason": "",
      "decided_at": null,
      "case_summary": {
        "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809",
        "name": "Printer jammed on floor 3",
        "status": "Assigned",
        "priority": "Urgent"
      },
      "rule_summary": {
        "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4",
        "name": "Urgent incidents need a manager sign-off",
        "trigger_event": "pre_close",
        "approver_role": "ADMIN"
      },
      "requested_by": { "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "email": "agent@example.com" },
      "approver": null,
      "created_at": "2026-07-24T08:40:00Z",
      "updated_at": "2026-07-24T08:40:00Z"
    }
  ]
}
```

`approver` is `null` until a decision is made; `reason` is only populated on rejection.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | `HasOrgContext` failed |

---

#### `POST /api/cases/approvals/{pk}/approve/`

| | |
|---|---|
| **View** | `ApprovalApproveView` — `backend/cases/approval_views.py:314` |
| **URL name** | `api_cases:approval_approve` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | `approval.can_be_acted_on_by(request.profile)` — in `rule.approvers` or `profile.role == rule.approver_role` |
| **Path params** | `pk` — approval UUID |
| **Notes** | Sets `state="approved"`, `approver=caller`, `decided_at=now()`; writes an `APPROVED` activity on the case. |

**Request body**

```json
{ "note": "Verified with the customer — OK to close." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `note` | string | No | Read straight off `request.data`. Falsy/absent keeps the requester's original `note`. Truncated to 4096 chars. |

**Response `200 OK`** — the updated `ApprovalSerializer` object:

```json
{
  "id": "f6071829-3a4b-4c5d-9e8f-90a1b2c3d4e5",
  "state": "approved",
  "note": "Verified with the customer — OK to close.",
  "reason": "",
  "decided_at": "2026-07-24T09:05:11Z",
  "case_summary": { "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809", "name": "Printer jammed on floor 3", "status": "Assigned", "priority": "Urgent" },
  "rule_summary": { "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4", "name": "Urgent incidents need a manager sign-off", "trigger_event": "pre_close", "approver_role": "ADMIN" },
  "requested_by": { "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "email": "agent@example.com" },
  "approver": { "id": "b2c3d4e5-f607-4829-a0b1-c2d3e4f5a6b7", "email": "lead@example.com" },
  "created_at": "2026-07-24T08:40:00Z",
  "updated_at": "2026-07-24T09:05:11Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "Approval already approved."}` (also `rejected` / `cancelled`) | `state != "pending"` |
| `403 Forbidden` | `{"error": true, "errors": "You are not an approver for this rule."}` | `can_be_acted_on_by` returned false |
| `404 Not Found` | `{"error": true, "errors": "Approval not found"}` | Unknown id or other-org approval |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/approvals/{pk}/reject/`

| | |
|---|---|
| **View** | `ApprovalRejectView` — `backend/cases/approval_views.py:360` |
| **URL name** | `api_cases:approval_reject` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Same approver check as approve |
| **Notes** | The `reason` check runs **before** the approval is loaded, so a missing reason yields `400` even for an unknown `pk`. Sets `state="rejected"`, `approver=caller`, `reason`, `decided_at`; writes a `REJECTED` activity carrying the first 1000 chars of the reason. |

**Request body**

```json
{ "reason": "Customer has not confirmed the fix yet." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `reason` | string | **Yes** | Trimmed; must be non-empty. Stored truncated to 4096 chars. |

**Response `200 OK`** — the updated `ApprovalSerializer` object with `"state": "rejected"`, a populated `reason`, `approver` set and `decided_at` stamped.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "Rejection reason is required."}` | `reason` missing/blank |
| `400 Bad Request` | `{"error": true, "errors": "Approval already approved."}` | `state != "pending"` |
| `403 Forbidden` | `{"error": true, "errors": "You are not an approver for this rule."}` | `can_be_acted_on_by` returned false |
| `404 Not Found` | `{"error": true, "errors": "Approval not found"}` | Unknown id or other-org approval |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/approvals/{pk}/cancel/`

| | |
|---|---|
| **View** | `ApprovalCancelView` — `backend/cases/approval_views.py:419` |
| **URL name** | `api_cases:approval_cancel` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` |
| **Extra permission** | Only the original requester (`approval.requested_by_id == request.profile.id`) or an admin — **not** the approver pool |
| **Request body** | None — no `request.data` keys are read (no note/reason is captured) |
| **Notes** | Sets `state="cancelled"` and `decided_at=now()`; `approver` stays `null`. Writes an `APPROVAL_CANCELLED` activity. |

**Response `200 OK`** — the updated `ApprovalSerializer` object with `"state": "cancelled"`, `"approver": null` and a stamped `decided_at`.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": "Approval already approved."}` (also `rejected` / `cancelled`) | `state != "pending"` |
| `403 Forbidden` | `{"error": true, "errors": "Only the requester can cancel."}` | Caller is neither requester nor admin |
| `404 Not Found` | `{"error": true, "errors": "Approval not found"}` | Unknown id or other-org approval |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |

---

#### `POST /api/cases/{pk}/request-approval/`

| | |
|---|---|
| **View** | `CaseRequestApprovalView` — `backend/cases/approval_views.py:169` |
| **URL name** | `api_cases:case_request_approval` |
| **Auth** | JWT (`IsAuthenticated`) + `HasOrgContext` — any org member may raise a request |
| **Body serializer** | `ApprovalRequestSerializer` — `backend/cases/serializer.py:911` |
| **Path params** | `pk` — case UUID |
| **Notes** | `@transaction.atomic`. With no `rule_id`, `find_matching_rule(case, trigger_event="pre_close")` picks the most-specific active matching rule (most filters set wins; ties break on `-created_at`). Duplicate open requests for the same `(case, rule)` are rejected with `409`. |

**Request body**

```json
{
  "rule_id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4",
  "note": "Customer signed off on the RMA."
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `rule_id` | UUID or `null` | No | When given, the rule must exist in the org, be `is_active`, and `rule.matches(case)` must hold. When omitted, the matching rule is auto-selected for `trigger_event="pre_close"`. |
| `note` | string | No | Defaults to `""`; blank allowed. Stored on `Approval.note`. |

**Response `201 Created`** — the new `ApprovalSerializer` object:

```json
{
  "id": "f6071829-3a4b-4c5d-9e8f-90a1b2c3d4e5",
  "state": "pending",
  "note": "Customer signed off on the RMA.",
  "reason": "",
  "decided_at": null,
  "case_summary": { "id": "1a2b3c4d-5e6f-7081-92a3-b4c5d6e7f809", "name": "Printer jammed on floor 3", "status": "Assigned", "priority": "Urgent" },
  "rule_summary": { "id": "e5f60718-293a-4b5c-8d7e-8f90a1b2c3d4", "name": "Urgent incidents need a manager sign-off", "trigger_event": "pre_close", "approver_role": "ADMIN" },
  "requested_by": { "id": "a1b2c3d4-e5f6-4718-9a0b-1c2d3e4f5a6b", "email": "agent@example.com" },
  "approver": null,
  "created_at": "2026-07-24T08:40:00Z",
  "updated_at": "2026-07-24T08:40:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": true, "errors": {"rule_id": ["Must be a valid UUID."]}}` | Serializer validation failure |
| `400 Bad Request` | `{"error": true, "errors": "Rule not found or inactive."}` | `rule_id` unknown, inactive, or in another org |
| `400 Bad Request` | `{"error": true, "errors": "Rule does not match this case."}` | Explicit `rule_id` whose filters don't match the case |
| `400 Bad Request` | `{"error": true, "errors": "No active approval rule matches this case."}` | No `rule_id` given and auto-matching found nothing |
| `409 Conflict` | `{"error": true, "errors": "An approval is already pending for this case.", "approval_id": "f6071829-3a4b-4c5d-9e8f-90a1b2c3d4e5"}` | A `pending` approval already exists for this `(case, rule)` |
| `404 Not Found` | `{"detail": "Not found."}` | `pk` not in the caller's org (`get_object_or_404`) |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | No/invalid token |


---

## Invoices (`/api/invoices/`, `/api/public/`)

**URLconfs:** `backend/invoices/api_urls.py`, `backend/invoices/public_urls.py` · **Namespaces:** `api_invoices`, `public_invoices`

The invoices app exposes 32 authenticated URL patterns under `/api/invoices/` (mounted in `backend/common/app_urls/__init__.py:20`) covering invoices, line items, payments, comments, attachments, estimates, recurring invoices, products, PDF templates, three reporting endpoints, and two "create invoice from another record" endpoints. Every authenticated view is a plain `APIView` with `permission_classes = (IsAuthenticated, HasOrgContext)`; there are no ViewSets, so each URL supports only the HTTP methods explicitly defined on its class (notably, invoices themselves have **no `DELETE`** — only cancel). All querysets are filtered by `request.profile.org`, and several invoice views additionally restrict non-`ADMIN`, non-superuser profiles to invoices they created or are assigned to. Separately, 6 URL patterns under `/api/public/` (mounted in `backend/crm/urls.py:23`) form the unauthenticated customer portal: each view sets `authentication_classes = []` and `permission_classes = []` and is scoped solely by a random `secrets.token_urlsafe(32)` value stored on `Invoice.public_token` / `Estimate.public_token`, further gated by `public_link_enabled=True`. List endpoints use DRF `LimitOffsetPagination` (`PAGE_SIZE = 10`, `backend/crm/settings.py:256`), so `limit`/`offset` are accepted everywhere a paginated envelope is returned. `backend/invoices/urls.py` is an empty `urlpatterns = []` and `backend/invoices/views.py` contains only comments — neither contributes routes. `backend/invoices/swagger_params.py` still defines legacy `OpenApiParameter` lists (`invoice_list_get_params`, `invoice_create_post_params`, …) that describe an older flat-address invoice payload; **none of them are imported by `api_views.py`** and they do not reflect the current request shape — the `org` header parameter is the only piece still accurate.

### Invoices

#### `GET /api/invoices/`

| | |
|---|---|
| **View** | `InvoiceListView` — `backend/invoices/api_views.py:73` |
| **URL name** | `api_invoices:invoice_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-`ADMIN` profiles (and non-superusers) only see invoices where they are `created_by` or in `assigned_to`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | Page size (default 10) |
| `offset` | integer | No | Row offset |
| `search` | string | No | Truncated to 100 chars; `icontains` over `invoice_title`, `invoice_number`, `client_name`, `client_email` |
| `status` | string | No | Exact match: `Draft`, `Sent`, `Viewed`, `Paid`, `Partially_Paid`, `Overdue`, `Pending`, `Cancelled` |
| `account` | uuid | No | `account_id` exact |
| `contact` | uuid | No | `contact_id` exact |
| `opportunity` | uuid | No | `opportunity_id` exact |
| `assigned_to` | uuid | No | Profile id in `assigned_to` |
| `created_by` | uuid | No | `created_by__id` |
| `issue_date_gte` | date (`YYYY-MM-DD`) | No | `issue_date >=` |
| `issue_date_lte` | date | No | `issue_date <=` |
| `due_date_gte` | date | No | `due_date >=` |
| `due_date_lte` | date | No | `due_date <=` |
| `cf_<key>` | string | No | Custom-field filter; `custom_fields__contains={"<key>": "<value>"}` |
| `sort` | string | No | Default `-created_at`; whitelist `created_at`, `due_date`, `issue_date`, `total_amount`, `status`, each optionally `-`-prefixed |

**Response `200 OK`**

```json
{
  "count": 42,
  "next": "http://localhost:8000/api/invoices/?limit=10&offset=10",
  "previous": null,
  "results": [
    {
      "id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
      "invoice_number": "INV-20260724-0007",
      "invoice_title": "Q3 Consulting Retainer",
      "status": "Sent",
      "account": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
      "account_name": "Acme Corp",
      "contact": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112",
      "contact_name": "Jane Doe",
      "client_name": "Acme Corp",
      "client_email": "ap@acme.example",
      "issue_date": "2026-07-24",
      "due_date": "2026-08-23",
      "total_amount": "5400.00",
      "amount_due": "5400.00",
      "amount_paid": "0.00",
      "currency": "USD",
      "is_overdue": false,
      "line_items_count": 3,
      "created_at": "2026-07-24T09:14:22.113Z"
    }
  ]
}
```

#### `POST /api/invoices/`

| | |
|---|---|
| **View** | `InvoiceListView` — `backend/invoices/api_views.py:73` |
| **URL name** | `api_invoices:invoice_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Body is validated by `InvoiceCreateSerializer` (`backend/invoices/serializer.py:430`), except `custom_fields`, which the view pops out of `request.data` first and validates against `common.CustomFieldDefinition` for `target_model="Invoice"` (a JSON string is accepted and parsed). On success the view queues `create_invoice_history` and, if `assigned_to` is non-empty, `send_email`.

**Request body**

```json
{
  "invoice_title": "Q3 Consulting Retainer",
  "status": "Draft",
  "account_id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
  "contact_id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112",
  "opportunity_id": null,
  "client_name": "Acme Corp",
  "client_email": "ap@acme.example",
  "client_phone": "+1-415-555-0142",
  "billing_address_line": "500 Market St, Suite 300",
  "billing_city": "San Francisco",
  "billing_state": "CA",
  "billing_postcode": "94105",
  "billing_country": "US",
  "client_address_line": "77 Client Way",
  "client_city": "Austin",
  "client_state": "TX",
  "client_postcode": "78701",
  "client_country": "US",
  "discount_type": "PERCENTAGE",
  "discount_value": "10.00",
  "tax_rate": "8.25",
  "shipping_amount": "0.00",
  "currency": "USD",
  "issue_date": "2026-07-24",
  "due_date": "2026-08-23",
  "payment_terms": "NET_30",
  "reminder_enabled": true,
  "reminder_days_before": 3,
  "reminder_days_after": 7,
  "reminder_frequency": "ONCE",
  "public_link_enabled": true,
  "template_id": "d4c9e1f3-5066-4c77-9e88-99f00a112b23",
  "notes": "Thanks for your business.",
  "terms": "Late payments accrue 1.5% monthly.",
  "billing_period": "2026-Q3",
  "po_number": "PO-88213",
  "custom_fields": { "cost_center": "CC-14" },
  "line_items": [
    {
      "product": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
      "name": "Senior Consultant",
      "description": "Discovery workshop",
      "quantity": "20.00",
      "unit_price": "250.00",
      "discount_type": "FIXED",
      "discount_value": "0.00",
      "tax_rate": "0.00",
      "order": 0
    }
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `invoice_title` | string(100) | Yes | Model field is non-blank |
| `status` | string | No | `INVOICE_STATUS` choices; model default `Draft` |
| `account_id` | uuid | **Yes** | `write_only`; validated to exist in caller's org |
| `contact_id` | uuid | **Yes** | `write_only`; must exist in org and, if the contact has an account, must match `account_id` |
| `opportunity_id` | uuid \| null | No | `write_only`; validated against org when non-null |
| `template_id` | uuid \| null | No | `write_only`; `InvoiceTemplate` FK |
| `client_name` | string(255) | No | Denormalized for PDF |
| `client_email` | email | No | |
| `client_phone` | string(25) | No | |
| `billing_address_line` / `billing_city` / `billing_state` / `billing_postcode` | string | No | Sender ("From") address |
| `billing_country` | string(3) | No | `COUNTRIES` choices |
| `client_address_line` / `client_city` / `client_state` / `client_postcode` | string | No | "Bill To" address |
| `client_country` | string(3) | No | `COUNTRIES` choices |
| `discount_type` | string | No | `PERCENTAGE` \| `FIXED` |
| `discount_value` | decimal(12,2) | No | Default `0` |
| `tax_rate` | decimal(5,2) | No | Percent; applied after discount |
| `shipping_amount` | decimal(12,2) | No | Added after tax |
| `currency` | string(3) | No | `CURRENCY_CODES`; default `USD` |
| `issue_date` | date | No | Default today |
| `due_date` | date | No | Auto-derived from `payment_terms` on save when omitted |
| `payment_terms` | string | No | `DUE_ON_RECEIPT`, `NET_15`, `NET_30`, `NET_45`, `NET_60`, `CUSTOM`; default `NET_30` |
| `reminder_enabled` | boolean | No | Default `true` |
| `reminder_days_before` | integer | No | Default `3` |
| `reminder_days_after` | integer | No | Default `7` |
| `reminder_frequency` | string | No | `ONCE` \| `WEEKLY` \| `CUSTOM` |
| `public_link_enabled` | boolean | No | Default `true`; gates the `/api/public/` portal |
| `notes` / `terms` | string | No | Rendered on the PDF |
| `billing_period` / `po_number` | string(100) | No | |
| `custom_fields` | object \| JSON string | No | Read directly from `request.data`, not the serializer |
| `line_items` | array | No | Nested `InvoiceLineItemCreateSerializer`; see below |
| `line_items[].product` | uuid | No | `Product` FK |
| `line_items[].name` | string(255) | No | |
| `line_items[].description` | string(500) | No | |
| `line_items[].quantity` | decimal(10,2) | No | Default `1` |
| `line_items[].unit_price` | decimal(12,2) | No | Default `0` |
| `line_items[].discount_type` | string | No | `PERCENTAGE` \| `FIXED` |
| `line_items[].discount_value` | decimal(12,2) | No | |
| `line_items[].tax_rate` | decimal(5,2) | No | Per-item tax |
| `line_items[].order` | integer | No | Defaults to array index |

**Response `201 Created`**

Full `InvoiceSerializer` payload — nested `account`, `contact`, `opportunity`, `template`, `line_items`, `payments`, `assigned_to`, `teams`, `org`, `created_by` are all read-only expansions.

```json
{
  "error": false,
  "message": "Invoice created successfully",
  "invoice": {
    "id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
    "invoice_number": "INV-20260724-0007",
    "invoice_title": "Q3 Consulting Retainer",
    "status": "Draft",
    "account": { "id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001", "name": "Acme Corp" },
    "contact": { "id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112", "first_name": "Jane", "last_name": "Doe" },
    "opportunity": null,
    "client_name": "Acme Corp",
    "client_email": "ap@acme.example",
    "client_phone": "+1-415-555-0142",
    "billing_address_line": "500 Market St, Suite 300",
    "billing_city": "San Francisco",
    "billing_state": "CA",
    "billing_postcode": "94105",
    "billing_country": "US",
    "client_address_line": "77 Client Way",
    "client_city": "Austin",
    "client_state": "TX",
    "client_postcode": "78701",
    "client_country": "US",
    "subtotal": "5000.00",
    "discount_type": "PERCENTAGE",
    "discount_value": "10.00",
    "discount_amount": "500.00",
    "tax_rate": "8.25",
    "tax_amount": "371.25",
    "shipping_amount": "0.00",
    "total_amount": "4871.25",
    "currency": "USD",
    "amount_paid": "0.00",
    "amount_due": "4871.25",
    "issue_date": "2026-07-24",
    "due_date": "2026-08-23",
    "payment_terms": "NET_30",
    "sent_at": null,
    "viewed_at": null,
    "paid_at": null,
    "reminder_enabled": true,
    "reminder_days_before": 3,
    "reminder_days_after": 7,
    "reminder_frequency": "ONCE",
    "last_reminder_sent": null,
    "reminder_count": 0,
    "public_token": "Zx9qP3vLm2K7sT1uW4yA8bC0dE6fG5hJ",
    "public_link_enabled": true,
    "public_url": "/portal/invoice/Zx9qP3vLm2K7sT1uW4yA8bC0dE6fG5hJ",
    "template": { "id": "d4c9e1f3-5066-4c77-9e88-99f00a112b23", "name": "Default", "primary_color": "#3B82F6" },
    "notes": "Thanks for your business.",
    "terms": "Late payments accrue 1.5% monthly.",
    "details": null,
    "billing_period": "2026-Q3",
    "po_number": "PO-88213",
    "custom_fields": { "cost_center": "CC-14" },
    "line_items": [
      {
        "id": "11223344-5566-4778-8899-aabbccddeeff",
        "product": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
        "product_name": "Consulting Hour",
        "name": "Senior Consultant",
        "description": "Discovery workshop",
        "quantity": "20.00",
        "unit_price": "250.00",
        "discount_type": "FIXED",
        "discount_value": "0.00",
        "discount_amount": "0.00",
        "tax_rate": "0.00",
        "tax_amount": "0.00",
        "subtotal": "5000.00",
        "total": "5000.00",
        "order": 0,
        "formatted_unit_price": "USD 250.00",
        "formatted_total": "USD 5000.00"
      }
    ],
    "payments": [],
    "assigned_to": [],
    "teams": [],
    "is_overdue": false,
    "created_at": "2026-07-24T09:14:22.113Z",
    "updated_at": "2026-07-24T09:14:22.113Z",
    "created_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" },
    "org": { "id": "0a1b2c3d-4e5f-4061-8273-849506172839", "name": "Acme Sales" }
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field payload fails `validate_payload` |
| `400` | `{"error": true, "errors": {"account_id": ["Account not found or does not belong to your organization"]}}` | Serializer validation failure (missing `account_id`/`contact_id`, cross-account contact, bad choices) |
| `403` | DRF permission body | Missing/invalid org context (`HasOrgContext`) |

#### `GET /api/invoices/{pk}/`

| | |
|---|---|
| **View** | `InvoiceDetailView` — `backend/invoices/api_views.py:241` |
| **URL name** | `api_invoices:invoice_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`pk` is a UUID. Non-`ADMIN`, non-superuser profiles must be the invoice's `created_by` or in `assigned_to`.

**Response `200 OK`**

```json
{
  "invoice": { "id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30", "invoice_number": "INV-20260724-0007", "...": "full InvoiceSerializer, as in POST /api/invoices/" },
  "attachments": [
    {
      "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
      "file_name": "signed-sow.pdf",
      "attachment_url": "/media/attachments/signed-sow.pdf",
      "created_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" },
      "created_at": "2026-07-24T10:02:00Z"
    }
  ],
  "comments": [
    {
      "id": "bb22cc33-dd44-4e55-8f66-001122334455",
      "comment": "Client asked to split billing.",
      "commented_on": "2026-07-24T10:05:00Z",
      "commented_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" }
    }
  ],
  "history": [
    {
      "id": "cc33dd44-ee55-4f66-8071-112233445566",
      "invoice": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
      "invoice_title": "Q3 Consulting Retainer",
      "invoice_number": "INV-20260724-0007",
      "status": "Draft",
      "client_name": "Acme Corp",
      "client_email": "ap@acme.example",
      "total_amount": "4871.25",
      "amount_due": "4871.25",
      "currency": "USD",
      "due_date": "2026-08-23",
      "details": "Invoice created",
      "updated_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "user_details": { "email": "rep@example.com" } },
      "created_at": "2026-07-24T09:14:23.001Z"
    }
  ],
  "custom_field_definitions": [
    {
      "id": "dd44ee55-ff66-4071-8223-334455667788",
      "target_model": "Invoice",
      "key": "cost_center",
      "label": "Cost Center",
      "field_type": "text",
      "is_required": false,
      "is_active": true,
      "display_order": 1
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin who neither created nor is assigned to the invoice |
| `404` | `{"error": true, "message": "Invoice not found"}` | No invoice with that id in the caller's org |

#### `PUT /api/invoices/{pk}/`

| | |
|---|---|
| **View** | `InvoiceDetailView` — `backend/invoices/api_views.py:241` |
| **URL name** | `api_invoices:invoice_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Uses `InvoiceCreateSerializer(..., partial=True)`, so despite `account_id`/`contact_id` being declared `required=True`, a partial update may omit them. `custom_fields` is only re-validated when the key is present in the body, and is merged against the invoice's existing values. **Supplying `line_items` deletes and recreates all existing line items** (`InvoiceCreateSerializer.update`, `backend/invoices/serializer.py:577`). There is no `DELETE` on this URL — use `/cancel/`.

**Request body**

Same field set as `POST /api/invoices/`; all fields optional.

```json
{
  "invoice_title": "Q3 Consulting Retainer (revised)",
  "tax_rate": "9.00",
  "custom_fields": { "cost_center": "CC-22" },
  "line_items": [
    { "name": "Senior Consultant", "quantity": "24.00", "unit_price": "250.00", "order": 0 }
  ]
}
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Invoice updated successfully",
  "invoice": { "...": "full InvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field validation failure |
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin, not creator/assignee |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |

#### `POST /api/invoices/{pk}/send/`

| | |
|---|---|
| **View** | `InvoiceSendView` — `backend/invoices/api_views.py:378` |
| **URL name** | `api_invoices:invoice_send` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. Promotes `Draft` → `Sent`, stamps `sent_at`, sets `is_email_sent = True`, and dispatches `send_invoice_to_client` via Celery. No per-object role check beyond org scoping.

**Response `200 OK`**

```json
{ "error": false, "message": "Invoice sent successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |

#### `POST /api/invoices/{pk}/mark-paid/`

| | |
|---|---|
| **View** | `InvoiceMarkPaidView` — `backend/invoices/api_views.py:410` |
| **URL name** | `api_invoices:invoice_mark_paid` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Creates a `Payment` directly from `request.data` (no serializer validation). `Payment.save()` then recomputes `amount_paid`/`amount_due` and flips the invoice status to `Paid` or `Partially_Paid`.

**Request body**

```json
{
  "amount": "4871.25",
  "payment_method": "BANK_TRANSFER",
  "payment_date": "2026-07-30",
  "reference_number": "WIRE-99120",
  "notes": "Received in full"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `amount` | decimal | No | Defaults to the invoice's current `amount_due` |
| `payment_method` | string | No | Defaults to `"OTHER"`; `PAYMENT_METHODS` choices |
| `payment_date` | date | No | Defaults to today |
| `reference_number` | string | No | Defaults to `""` |
| `notes` | string | No | Defaults to `""` |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Payment recorded successfully",
  "invoice": { "...": "full InvoiceSerializer, refreshed with status Paid and amount_due 0.00" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |

#### `POST /api/invoices/{pk}/duplicate/`

| | |
|---|---|
| **View** | `InvoiceDuplicateView` — `backend/invoices/api_views.py:451` |
| **URL name** | `api_invoices:invoice_duplicate` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. Copies client details, addresses, financial settings, reminders, template, notes and all line items into a new `Draft` invoice titled `"Copy of <original title>"` with today's `issue_date`. Payments, `assigned_to` and `teams` are **not** copied.

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Invoice duplicated successfully",
  "invoice": { "invoice_title": "Copy of Q3 Consulting Retainer", "status": "Draft", "...": "full InvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |

#### `GET /api/invoices/{pk}/pdf/`

| | |
|---|---|
| **View** | `InvoicePDFView` — `backend/invoices/api_views.py:587` |
| **URL name** | `api_invoices:invoice_pdf` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Non-JSON success response.** Rendered by WeasyPrint via `generate_invoice_pdf` (`backend/invoices/pdf.py:335`), which includes payment history by default and styles the document with the invoice's template or the org default.

**Response `200 OK`** — `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="Invoice_INV-20260724-0007.pdf"`, body is raw PDF bytes.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin, not creator/assignee |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |
| `500` | `{"error": true, "message": "Failed to generate PDF"}` | Any rendering exception |
| `503` | `{"error": true, "message": "PDF generation unavailable"}` | WeasyPrint not installed (`ImportError`) |

#### `POST /api/invoices/{pk}/cancel/`

| | |
|---|---|
| **View** | `InvoiceCancelView` — `backend/invoices/api_views.py:533` |
| **URL name** | `api_invoices:invoice_cancel` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. Sets `status = "Cancelled"` and stamps `cancelled_at`. This is the closest thing to a delete for invoices — there is no `DELETE` method anywhere in `api_urls.py` for `Invoice`.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Invoice cancelled successfully",
  "invoice": { "status": "Cancelled", "...": "full InvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Invoice is already cancelled"}` | `status == "Cancelled"` |
| `400` | `{"error": true, "message": "Cannot cancel a paid invoice"}` | `status == "Paid"` |
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin, not creator/assignee |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown id for this org |

### Invoice line items

#### `GET /api/invoices/{invoice_id}/line-items/`

| | |
|---|---|
| **View** | `InvoiceLineItemListView` — `backend/invoices/api_views.py:639` |
| **URL name** | `api_invoices:invoice_line_items` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns a bare JSON array (no pagination envelope), ordered by `order`.

**Response `200 OK`**

```json
[
  {
    "id": "11223344-5566-4778-8899-aabbccddeeff",
    "product": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
    "product_name": "Consulting Hour",
    "name": "Senior Consultant",
    "description": "Discovery workshop",
    "quantity": "20.00",
    "unit_price": "250.00",
    "discount_type": "FIXED",
    "discount_value": "0.00",
    "discount_amount": "0.00",
    "tax_rate": "0.00",
    "tax_amount": "0.00",
    "subtotal": "5000.00",
    "total": "5000.00",
    "order": 0,
    "formatted_unit_price": "USD 250.00",
    "formatted_total": "USD 5000.00"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `POST /api/invoices/{invoice_id}/line-items/`

| | |
|---|---|
| **View** | `InvoiceLineItemListView` — `backend/invoices/api_views.py:639` |
| **URL name** | `api_invoices:invoice_line_items` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `InvoiceLineItemCreateSerializer`; `invoice` and `org` are injected by the view. Invoice totals are recalculated and saved afterwards.

**Request body**

```json
{
  "product": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
  "name": "Project Manager",
  "description": "Weekly status coordination",
  "quantity": "10.00",
  "unit_price": "180.00",
  "discount_type": "PERCENTAGE",
  "discount_value": "5.00",
  "tax_rate": "8.25",
  "order": 1
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `product` | uuid | No | `Product` FK; nullable |
| `name` | string(255) | No | |
| `description` | string(500) | No | |
| `quantity` | decimal(10,2) | No | Model default `1` |
| `unit_price` | decimal(12,2) | No | Model default `0` |
| `discount_type` | string | No | `PERCENTAGE` \| `FIXED` |
| `discount_value` | decimal(12,2) | No | |
| `tax_rate` | decimal(5,2) | No | Applied to the discounted subtotal |
| `order` | integer | No | Model default `0` |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Line item added",
  "line_item": { "id": "22334455-6677-4889-9aab-bbccddeeff00", "subtotal": "1800.00", "discount_amount": "90.00", "tax_amount": "141.08", "total": "1851.08", "...": "InvoiceLineItemSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `PUT /api/invoices/{invoice_id}/line-items/{pk}/`

| | |
|---|---|
| **View** | `InvoiceLineItemDetailView` — `backend/invoices/api_views.py:693` |
| **URL name** | `api_invoices:invoice_line_item_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Partial update (`partial=True`) using the same field set as the create call. Parent invoice totals are recalculated.

**Request body**

```json
{ "quantity": "12.00", "unit_price": "195.00" }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Line item updated",
  "line_item": { "...": "InvoiceLineItemSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Line item not found"}` | No line item with that id on that invoice in this org |

#### `DELETE /api/invoices/{invoice_id}/line-items/{pk}/`

| | |
|---|---|
| **View** | `InvoiceLineItemDetailView` — `backend/invoices/api_views.py:693` |
| **URL name** | `api_invoices:invoice_line_item_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Line item deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Line item not found"}` | Unknown id for that invoice/org |

### Payments

#### `GET /api/invoices/{invoice_id}/payments/`

| | |
|---|---|
| **View** | `PaymentListView` — `backend/invoices/api_views.py:762` |
| **URL name** | `api_invoices:invoice_payments` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns a bare array ordered by `-payment_date`. The class mixes in `LimitOffsetPagination` but this method does not paginate.

**Response `200 OK`**

```json
[
  {
    "id": "33445566-7788-499a-abbc-cddeeff00112",
    "invoice": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
    "amount": "2000.00",
    "payment_date": "2026-07-30",
    "payment_method": "BANK_TRANSFER",
    "reference_number": "WIRE-99120",
    "notes": "Partial payment",
    "created_at": "2026-07-30T11:20:00Z"
  }
]
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `POST /api/invoices/{invoice_id}/payments/`

| | |
|---|---|
| **View** | `PaymentListView` — `backend/invoices/api_views.py:762` |
| **URL name** | `api_invoices:invoice_payments` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `PaymentCreateSerializer`. Saving the payment cascades into `Payment.update_invoice_payment()`, which rewrites the invoice's `amount_paid`, `amount_due`, `status` and `paid_at`.

**Request body**

```json
{
  "amount": "2000.00",
  "payment_date": "2026-07-30",
  "payment_method": "BANK_TRANSFER",
  "reference_number": "WIRE-99120",
  "notes": "Partial payment"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `amount` | decimal(12,2) | **Yes** | Model field has no default |
| `payment_date` | date | **Yes** | Model field has no default |
| `payment_method` | string | **Yes** | `CASH`, `CHECK`, `CREDIT_CARD`, `BANK_TRANSFER`, `PAYPAL`, `STRIPE`, `OTHER` |
| `reference_number` | string(100) | No | Blank allowed |
| `notes` | string | No | Blank allowed |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Payment recorded",
  "payment": {
    "id": "33445566-7788-499a-abbc-cddeeff00112",
    "invoice": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
    "amount": "2000.00",
    "payment_date": "2026-07-30",
    "payment_method": "BANK_TRANSFER",
    "reference_number": "WIRE-99120",
    "notes": "Partial payment",
    "created_at": "2026-07-30T11:20:00Z"
  },
  "invoice": { "...": "InvoiceListSerializer (lightweight); note this instance is not refreshed from DB, so amount_paid may lag" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"amount": ["This field is required."]}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `DELETE /api/invoices/{invoice_id}/payments/{pk}/`

| | |
|---|---|
| **View** | `PaymentDetailView` — `backend/invoices/api_views.py:807` |
| **URL name** | `api_invoices:invoice_payment_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Only method on this URL. `Payment.delete()` recomputes the parent invoice's totals and status.

**Response `200 OK`**

```json
{ "error": false, "message": "Payment deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin who is neither the invoice's creator nor an assignee |
| `404` | `{"error": true, "message": "Payment not found"}` | Unknown payment id for that invoice/org |

### Invoice comments and attachments

#### `POST /api/invoices/{invoice_id}/comments/`

| | |
|---|---|
| **View** | `InvoiceCommentView` — `backend/invoices/api_views.py:1650` |
| **URL name** | `api_invoices:invoice_comments` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Only method on this URL — comments are read back via `GET /api/invoices/{pk}/`. Stored as a generic `common.Comment` against the `Invoice` content type.

**Request body**

```json
{ "comment": "Client asked to split billing across two POs." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string | **Yes** | Read straight off `request.data`; empty/missing → 400 |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Comment added",
  "comment": {
    "id": "bb22cc33-dd44-4e55-8f66-001122334455",
    "comment": "Client asked to split billing across two POs.",
    "commented_on": "2026-07-24T10:05:00Z",
    "commented_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" }
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Comment text required"}` | `comment` missing or empty |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `PUT /api/invoices/comments/{pk}/`

| | |
|---|---|
| **View** | `InvoiceCommentDetailView` — `backend/invoices/api_views.py:1690` |
| **URL name** | `api_invoices:invoice_comment_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Note the URL shape: this is `/api/invoices/comments/<uuid:pk>/`, **not** nested under an invoice. Only the comment author or an `ADMIN` may edit.

**Request body**

```json
{ "comment": "Updated: client will pay via two POs." }
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `comment` | string | No | Falls back to the existing text when absent |

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Comment updated",
  "comment": { "...": "CommentSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Caller is neither the author nor `ADMIN` |
| `404` | `{"error": true, "message": "Comment not found"}` | Unknown comment id in this org |

#### `DELETE /api/invoices/comments/{pk}/`

| | |
|---|---|
| **View** | `InvoiceCommentDetailView` — `backend/invoices/api_views.py:1690` |
| **URL name** | `api_invoices:invoice_comment_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Comment deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Caller is neither the author nor `ADMIN` |
| `404` | `{"error": true, "message": "Comment not found"}` | Unknown comment id in this org |

#### `POST /api/invoices/{invoice_id}/attachments/`

| | |
|---|---|
| **View** | `InvoiceAttachmentView` — `backend/invoices/api_views.py:1749` |
| **URL name** | `api_invoices:invoice_attachments` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**`multipart/form-data` request.** The view reads `request.FILES["file"]` only; `file_name` is taken from the uploaded file's own name.

**Request body**

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file (multipart) | **Yes** | Missing → 400. Stored as a generic `common.Attachments` row against the `Invoice` content type |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Attachment uploaded",
  "attachment": {
    "id": "aa11bb22-cc33-4d44-8e55-ff6677889900",
    "file_name": "signed-sow.pdf",
    "attachment_url": "/media/attachments/signed-sow.pdf",
    "created_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" },
    "created_at": "2026-07-24T10:02:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "File required"}` | No `file` part in the upload |
| `404` | `{"error": true, "message": "Invoice not found"}` | Unknown `invoice_id` for this org |

#### `DELETE /api/invoices/attachments/{pk}/`

| | |
|---|---|
| **View** | `InvoiceAttachmentDetailView` — `backend/invoices/api_views.py:1789` |
| **URL name** | `api_invoices:invoice_attachment_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Top-level URL (not nested under an invoice). The lookup filters only by `id` and `org` — it does **not** verify the attachment belongs to an `Invoice`, so any org attachment id is deletable here by its uploader or an `ADMIN`.

**Response `200 OK`**

```json
{ "error": false, "message": "Attachment deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Caller is neither the uploader nor `ADMIN` |
| `404` | `{"error": true, "message": "Attachment not found"}` | Unknown attachment id in this org |

### Estimates

#### `GET /api/invoices/estimates/`

| | |
|---|---|
| **View** | `EstimateListView` — `backend/invoices/api_views.py:977` |
| **URL name** | `api_invoices:estimate_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Non-`ADMIN` profiles only see estimates they created or are assigned to. Ordered `-created_at`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | Page size (default 10) |
| `offset` | integer | No | Row offset |
| `status` | string | No | `Draft`, `Sent`, `Viewed`, `Accepted`, `Declined`, `Expired` |
| `account` | uuid | No | `account_id` exact |
| `search` | string | No | `icontains` over `estimate_number`, `title`, `client_name` |
| `cf_<key>` | string | No | Custom-field filter on `custom_fields` |

**Response `200 OK`**

```json
{
  "count": 8,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "77889900-aabb-4ccd-8eef-001122334455",
      "estimate_number": "EST-20260724-0003",
      "title": "Website Redesign Proposal",
      "status": "Sent",
      "account": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
      "account_name": "Acme Corp",
      "contact": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112",
      "contact_name": "Jane Doe",
      "client_name": "Acme Corp",
      "issue_date": "2026-07-24",
      "expiry_date": "2026-08-24",
      "total_amount": "12500.00",
      "currency": "USD",
      "is_expired": false,
      "created_at": "2026-07-24T08:00:00Z"
    }
  ]
}
```

#### `POST /api/invoices/estimates/`

| | |
|---|---|
| **View** | `EstimateListView` — `backend/invoices/api_views.py:977` |
| **URL name** | `api_invoices:estimate_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `EstimateCreateSerializer` (`backend/invoices/serializer.py:715`); `custom_fields` is validated separately against `target_model="Estimate"`.

**Request body**

```json
{
  "title": "Website Redesign Proposal",
  "status": "Draft",
  "account_id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
  "contact_id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112",
  "opportunity_id": null,
  "client_name": "Acme Corp",
  "client_email": "ap@acme.example",
  "client_phone": "+1-415-555-0142",
  "client_address_line": "77 Client Way",
  "client_city": "Austin",
  "client_state": "TX",
  "client_postcode": "78701",
  "client_country": "US",
  "discount_type": "FIXED",
  "discount_value": "500.00",
  "tax_rate": "8.25",
  "currency": "USD",
  "issue_date": "2026-07-24",
  "expiry_date": "2026-08-24",
  "public_link_enabled": true,
  "notes": "Valid for 30 days.",
  "terms": "50% deposit on acceptance.",
  "custom_fields": { "lead_source": "referral" },
  "line_items": [
    {
      "product": null,
      "name": "UX Discovery",
      "description": "Research and wireframes",
      "quantity": "1.00",
      "unit_price": "12000.00",
      "discount_type": "",
      "discount_value": "0.00",
      "tax_rate": "0.00",
      "order": 0
    }
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string(100) | Yes | |
| `status` | string | No | `ESTIMATE_STATUS` choices; default `Draft` |
| `account_id` | uuid | **Yes** | `write_only`; must exist in org |
| `contact_id` | uuid | **Yes** | `write_only`; must exist in org and match `account_id` if the contact has an account |
| `opportunity_id` | uuid \| null | No | `write_only` |
| `client_name` / `client_email` / `client_phone` | string | No | Denormalized |
| `client_address_line` / `client_city` / `client_state` / `client_postcode` / `client_country` | string | No | `client_country` uses `COUNTRIES` |
| `discount_type` | string | No | `PERCENTAGE` \| `FIXED` |
| `discount_value` | decimal(12,2) | No | |
| `tax_rate` | decimal(5,2) | No | |
| `currency` | string(3) | No | Default `USD` |
| `issue_date` | date | No | Default today |
| `expiry_date` | date | No | Drives `is_expired` |
| `public_link_enabled` | boolean | No | Default `true`; gates `/api/public/estimate/<token>/` |
| `notes` / `terms` | string | No | |
| `custom_fields` | object \| JSON string | No | Read off `request.data`, validated against `CustomFieldDefinition` |
| `line_items` | array | No | `EstimateLineItemCreateSerializer`; identical shape to invoice line items |

**Response `201 Created`**

`EstimateSerializer` uses `fields = "__all__"`, so the payload is the full `Estimate` model with `account`, `contact`, `opportunity`, `converted_to_invoice`, `line_items`, `created_by`, `assigned_to`, `teams` expanded.

```json
{
  "error": false,
  "message": "Estimate created",
  "estimate": {
    "id": "77889900-aabb-4ccd-8eef-001122334455",
    "estimate_number": "EST-20260724-0003",
    "title": "Website Redesign Proposal",
    "status": "Draft",
    "account": { "id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001", "name": "Acme Corp" },
    "contact": { "id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112", "first_name": "Jane", "last_name": "Doe" },
    "opportunity": null,
    "converted_to_invoice": null,
    "client_name": "Acme Corp",
    "client_email": "ap@acme.example",
    "client_phone": "+1-415-555-0142",
    "client_address_line": "77 Client Way",
    "client_city": "Austin",
    "client_state": "TX",
    "client_postcode": "78701",
    "client_country": "US",
    "subtotal": "12000.00",
    "discount_type": "FIXED",
    "discount_value": "500.00",
    "discount_amount": "500.00",
    "tax_rate": "8.25",
    "tax_amount": "948.75",
    "total_amount": "12448.75",
    "currency": "USD",
    "issue_date": "2026-07-24",
    "expiry_date": "2026-08-24",
    "sent_at": null,
    "viewed_at": null,
    "accepted_at": null,
    "declined_at": null,
    "public_token": "Qa4rT8yU1iO5pS9dF3gH7jK2lZ6xC0vB",
    "public_link_enabled": true,
    "public_url": "/portal/estimate/Qa4rT8yU1iO5pS9dF3gH7jK2lZ6xC0vB",
    "notes": "Valid for 30 days.",
    "terms": "50% deposit on acceptance.",
    "custom_fields": { "lead_source": "referral" },
    "is_expired": false,
    "line_items": [
      {
        "id": "88990011-bbcc-4dde-8ff0-112233445566",
        "product": null,
        "product_name": null,
        "name": "UX Discovery",
        "description": "Research and wireframes",
        "quantity": "1.00",
        "unit_price": "12000.00",
        "discount_type": "",
        "discount_value": "0.00",
        "discount_amount": "0.00",
        "tax_rate": "0.00",
        "tax_amount": "0.00",
        "subtotal": "12000.00",
        "total": "12000.00",
        "order": 0
      }
    ],
    "assigned_to": [],
    "teams": [],
    "created_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" },
    "created_at": "2026-07-24T08:00:00Z",
    "updated_at": "2026-07-24T08:00:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field validation failure |
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |

#### `GET /api/invoices/estimates/{pk}/`

| | |
|---|---|
| **View** | `EstimateDetailView` — `backend/invoices/api_views.py:1071` |
| **URL name** | `api_invoices:estimate_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Org-scoped only; no per-object creator/assignee check.

**Response `200 OK`**

```json
{
  "estimate": { "...": "full EstimateSerializer" },
  "custom_field_definitions": [
    {
      "id": "ee55ff66-0071-4823-9344-556677889900",
      "target_model": "Estimate",
      "key": "lead_source",
      "label": "Lead Source",
      "field_type": "text",
      "is_required": false,
      "is_active": true,
      "display_order": 1
    }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |

#### `PUT /api/invoices/estimates/{pk}/`

| | |
|---|---|
| **View** | `EstimateDetailView` — `backend/invoices/api_views.py:1071` |
| **URL name** | `api_invoices:estimate_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`partial=True`. Supplying `line_items` deletes and recreates the estimate's line items.

**Request body**

Same fields as `POST /api/invoices/estimates/`, all optional.

```json
{ "status": "Sent", "expiry_date": "2026-09-01" }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Estimate updated",
  "estimate": { "...": "full EstimateSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field validation failure |
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |

#### `DELETE /api/invoices/estimates/{pk}/`

| | |
|---|---|
| **View** | `EstimateDetailView` — `backend/invoices/api_views.py:1071` |
| **URL name** | `api_invoices:estimate_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete; cascades to `EstimateLineItem`. Any org member may delete.

**Response `200 OK`**

```json
{ "error": false, "message": "Estimate deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |

#### `POST /api/invoices/estimates/{pk}/convert/`

| | |
|---|---|
| **View** | `EstimateConvertView` — `backend/invoices/api_views.py:1169` |
| **URL name** | `api_invoices:estimate_convert` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. In one transaction: creates a `Draft` invoice carrying the estimate's client details, addresses, discount/tax and currency with today's `issue_date`; copies every `EstimateLineItem` into `InvoiceLineItem`; recalculates totals; then marks the estimate `Accepted`, stamps `accepted_at` and links `converted_to_invoice`.

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Estimate converted to invoice",
  "invoice": { "status": "Draft", "invoice_title": "Website Redesign Proposal", "...": "full InvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Estimate already converted to invoice"}` | `converted_to_invoice` already set |
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |

#### `POST /api/invoices/estimates/{pk}/send/`

| | |
|---|---|
| **View** | `EstimateSendView` — `backend/invoices/api_views.py:1252` |
| **URL name** | `api_invoices:estimate_send` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body. Promotes `Draft` → `Sent`, stamps `sent_at`, and queues `send_estimate_to_client`.

**Response `200 OK`**

```json
{ "error": false, "message": "Estimate sent successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |

#### `GET /api/invoices/estimates/{pk}/pdf/`

| | |
|---|---|
| **View** | `EstimatePDFView` — `backend/invoices/api_views.py:1280` |
| **URL name** | `api_invoices:estimate_pdf` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Non-JSON success response.** Rendered by `generate_estimate_pdf` (`backend/invoices/pdf.py:438`) using the org's default `InvoiceTemplate` for styling.

**Response `200 OK`** — `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="Estimate_EST-20260724-0003.pdf"`, raw PDF bytes.

**Errors**

| Status | Body | When |
|---|---|---|
| `403` | `{"error": true, "message": "Permission denied"}` | Non-admin, not creator/assignee |
| `404` | `{"error": true, "message": "Estimate not found"}` | Unknown id for this org |
| `500` | `{"error": true, "message": "Failed to generate PDF"}` | Rendering exception |
| `503` | `{"error": true, "message": "PDF generation unavailable"}` | WeasyPrint not installed |

### Recurring invoices

#### `GET /api/invoices/recurring/`

| | |
|---|---|
| **View** | `RecurringInvoiceListView` — `backend/invoices/api_views.py:1332` |
| **URL name** | `api_invoices:recurring_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Org-scoped; no creator/assignee narrowing. Ordered `-created_at`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | Page size (default 10) |
| `offset` | integer | No | Row offset |
| `is_active` | string | No | Compared case-insensitively to `"true"`; any other non-empty value filters `is_active=False` |
| `cf_<key>` | string | No | Custom-field filter on `custom_fields` |

**Response `200 OK`**

```json
{
  "count": 3,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "99001122-ccdd-4eef-9001-223344556677",
      "title": "Monthly Hosting",
      "account": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
      "account_name": "Acme Corp",
      "client_name": "Acme Corp",
      "frequency": "MONTHLY",
      "start_date": "2026-01-01",
      "end_date": null,
      "next_generation_date": "2026-08-01",
      "is_active": true,
      "auto_send": false,
      "total_amount": "299.00",
      "currency": "USD",
      "invoices_generated": 7,
      "created_at": "2026-01-01T00:00:00Z"
    }
  ]
}
```

#### `POST /api/invoices/recurring/`

| | |
|---|---|
| **View** | `RecurringInvoiceListView` — `backend/invoices/api_views.py:1332` |
| **URL name** | `api_invoices:recurring_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Validated by `RecurringInvoiceCreateSerializer` (`backend/invoices/serializer.py:914`); `custom_fields` validated against `target_model="RecurringInvoice"`.

**Request body**

```json
{
  "title": "Monthly Hosting",
  "is_active": true,
  "account_id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
  "contact_id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112",
  "opportunity_id": null,
  "client_name": "Acme Corp",
  "client_email": "ap@acme.example",
  "frequency": "MONTHLY",
  "custom_days": null,
  "start_date": "2026-01-01",
  "end_date": null,
  "next_generation_date": "2026-08-01",
  "payment_terms": "NET_30",
  "auto_send": false,
  "currency": "USD",
  "discount_type": "",
  "discount_value": "0.00",
  "tax_rate": "0.00",
  "notes": "Auto-billed monthly.",
  "terms": "Cancel with 30 days notice.",
  "custom_fields": {},
  "line_items": [
    { "product": null, "name": "Managed hosting", "description": "Tier 2", "quantity": "1.00", "unit_price": "299.00", "discount_type": "", "discount_value": "0.00", "tax_rate": "0.00", "order": 0 }
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string(100) | Yes | |
| `is_active` | boolean | No | Default `true` |
| `account_id` | uuid | **Yes** | `write_only`; org-validated |
| `contact_id` | uuid | **Yes** | `write_only`; org-validated and account-consistent |
| `opportunity_id` | uuid \| null | No | `write_only` |
| `client_name` / `client_email` | string | No | |
| `frequency` | string | No | `WEEKLY`, `BIWEEKLY`, `MONTHLY`, `QUARTERLY`, `SEMI_ANNUALLY`, `YEARLY`, `CUSTOM`; default `MONTHLY` |
| `custom_days` | integer \| null | No | Interval when `frequency == "CUSTOM"` |
| `start_date` | date | No | Default today |
| `end_date` | date \| null | No | |
| `next_generation_date` | date | No | Default today; driven forward by `calculate_next_date()` |
| `payment_terms` | string | No | `PAYMENT_TERMS` choices; default `NET_30` |
| `auto_send` | boolean | No | Default `false` |
| `currency` | string(3) | No | Default `USD` |
| `discount_type` / `discount_value` / `tax_rate` | string / decimal / decimal | No | Used by the serializer's private `_recalculate_totals` |
| `notes` / `terms` | string | No | |
| `custom_fields` | object \| JSON string | No | Read off `request.data` |
| `line_items` | array | No | `RecurringInvoiceLineItemCreateSerializer` — same shape as invoice line items, but the model stores no computed `subtotal`/`total` |

**Response `201 Created`**

`RecurringInvoiceSerializer` uses `fields = "__all__"` with nested `account`, `contact`, `opportunity`, `line_items`, `created_by`, `assigned_to`, `teams`.

```json
{
  "error": false,
  "message": "Recurring invoice created",
  "recurring_invoice": {
    "id": "99001122-ccdd-4eef-9001-223344556677",
    "title": "Monthly Hosting",
    "is_active": true,
    "account": { "id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001", "name": "Acme Corp" },
    "contact": { "id": "c3b8d0e2-4f55-4b66-8d77-88e99f00a112", "first_name": "Jane", "last_name": "Doe" },
    "opportunity": null,
    "client_name": "Acme Corp",
    "client_email": "ap@acme.example",
    "frequency": "MONTHLY",
    "custom_days": null,
    "start_date": "2026-01-01",
    "end_date": null,
    "next_generation_date": "2026-08-01",
    "payment_terms": "NET_30",
    "auto_send": false,
    "currency": "USD",
    "subtotal": "299.00",
    "discount_type": "",
    "discount_value": "0.00",
    "tax_rate": "0.00",
    "total_amount": "299.00",
    "notes": "Auto-billed monthly.",
    "terms": "Cancel with 30 days notice.",
    "custom_fields": {},
    "invoices_generated": 0,
    "line_items": [
      {
        "id": "00112233-ddee-4ff0-9112-334455667788",
        "product": null,
        "product_name": null,
        "name": "Managed hosting",
        "description": "Tier 2",
        "quantity": "1.00",
        "unit_price": "299.00",
        "discount_type": "",
        "discount_value": "0.00",
        "tax_rate": "0.00",
        "order": 0
      }
    ],
    "assigned_to": [],
    "teams": [],
    "created_by": { "id": "9f8e7d6c-5b4a-4392-8180-7f6e5d4c3b2a", "email": "rep@example.com" },
    "created_at": "2026-07-24T09:30:00Z",
    "updated_at": "2026-07-24T09:30:00Z"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field validation failure |
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |

#### `GET /api/invoices/recurring/{pk}/`

| | |
|---|---|
| **View** | `RecurringInvoiceDetailView` — `backend/invoices/api_views.py:1405` |
| **URL name** | `api_invoices:recurring_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{
  "recurring_invoice": { "...": "full RecurringInvoiceSerializer" },
  "custom_field_definitions": [
    { "id": "ff660071-8223-4445-9566-778899001122", "target_model": "RecurringInvoice", "key": "contract_id", "label": "Contract ID", "field_type": "text", "is_required": false, "is_active": true, "display_order": 1 }
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Recurring invoice not found"}` | Unknown id for this org |

#### `PUT /api/invoices/recurring/{pk}/`

| | |
|---|---|
| **View** | `RecurringInvoiceDetailView` — `backend/invoices/api_views.py:1405` |
| **URL name** | `api_invoices:recurring_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`partial=True`. Supplying `line_items` deletes and recreates them.

**Request body**

Same fields as the create call, all optional.

```json
{ "frequency": "QUARTERLY", "next_generation_date": "2026-10-01" }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Recurring invoice updated",
  "recurring_invoice": { "...": "full RecurringInvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"custom_fields": {...}}}` | Custom-field validation failure |
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Recurring invoice not found"}` | Unknown id for this org |

#### `DELETE /api/invoices/recurring/{pk}/`

| | |
|---|---|
| **View** | `RecurringInvoiceDetailView` — `backend/invoices/api_views.py:1405` |
| **URL name** | `api_invoices:recurring_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Response `200 OK`**

```json
{ "error": false, "message": "Recurring invoice deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Recurring invoice not found"}` | Unknown id for this org |

#### `POST /api/invoices/recurring/{pk}/toggle/`

| | |
|---|---|
| **View** | `RecurringInvoicePauseView` — `backend/invoices/api_views.py:1505` |
| **URL name** | `api_invoices:recurring_toggle` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body — this is a pure flip of `is_active`, not a set-to-value. The response uses the lightweight `RecurringInvoiceListSerializer`.

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Recurring invoice paused",
  "recurring_invoice": {
    "id": "99001122-ccdd-4eef-9001-223344556677",
    "title": "Monthly Hosting",
    "account": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
    "account_name": "Acme Corp",
    "client_name": "Acme Corp",
    "frequency": "MONTHLY",
    "start_date": "2026-01-01",
    "end_date": null,
    "next_generation_date": "2026-08-01",
    "is_active": false,
    "auto_send": false,
    "total_amount": "299.00",
    "currency": "USD",
    "invoices_generated": 7,
    "created_at": "2026-01-01T00:00:00Z"
  }
}
```

`message` is `"Recurring invoice resumed"` when the flip turns it on.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Recurring invoice not found"}` | Unknown id for this org |

### Products

#### `GET /api/invoices/products/`

| | |
|---|---|
| **View** | `ProductListView` — `backend/invoices/api_views.py:852` |
| **URL name** | `api_invoices:product_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Ordered by `name`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | Page size (default 10) |
| `offset` | integer | No | Row offset |
| `is_active` | string | No | Compared case-insensitively to `"true"`; any other non-empty value filters `is_active=False` |
| `search` | string | No | `icontains` over `name`, `sku`, `description` |
| `category` | string | No | Exact match on `category` |

**Response `200 OK`**

```json
{
  "count": 12,
  "next": "http://localhost:8000/api/invoices/products/?limit=10&offset=10",
  "previous": null,
  "results": [
    {
      "id": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
      "name": "Consulting Hour",
      "description": "Senior consultant, billed hourly",
      "sku": "SVC-CONS-1",
      "price": "250.00",
      "currency": "USD",
      "category": "Services",
      "is_active": true,
      "created_at": "2026-02-11T12:00:00Z",
      "updated_at": "2026-02-11T12:00:00Z"
    }
  ]
}
```

#### `POST /api/invoices/products/`

| | |
|---|---|
| **View** | `ProductListView` — `backend/invoices/api_views.py:852` |
| **URL name** | `api_invoices:product_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`ProductCreateSerializer.create` injects `org` and falls back to `org.default_currency` (then `"USD"`) when `currency` is omitted. `sku` is unique per org (`unique_together = [["sku", "org"]]`).

**Request body**

```json
{
  "name": "Consulting Hour",
  "description": "Senior consultant, billed hourly",
  "sku": "SVC-CONS-1",
  "price": "250.00",
  "currency": "USD",
  "category": "Services",
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string(255) | Yes | |
| `description` | string | No | Nullable |
| `sku` | string(100) | No | Nullable; unique together with `org` |
| `price` | decimal(12,2) | No | Default `0` |
| `currency` | string(3) | No | `CURRENCY_CODES`; defaults from the org |
| `category` | string(100) | No | Nullable |
| `is_active` | boolean | No | Default `true` |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Product created",
  "product": { "id": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff", "name": "Consulting Hour", "sku": "SVC-CONS-1", "price": "250.00", "currency": "USD", "category": "Services", "is_active": true, "created_at": "2026-07-24T09:40:00Z", "updated_at": "2026-07-24T09:40:00Z" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure (including duplicate `sku` in the org) |

#### `GET /api/invoices/products/{pk}/`

| | |
|---|---|
| **View** | `ProductDetailView` — `backend/invoices/api_views.py:911` |
| **URL name** | `api_invoices:product_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns the bare serializer output — no `error`/`message` envelope.

**Response `200 OK`**

```json
{
  "id": "a1b2c3d4-e5f6-4711-8899-aabbccddeeff",
  "name": "Consulting Hour",
  "description": "Senior consultant, billed hourly",
  "sku": "SVC-CONS-1",
  "price": "250.00",
  "currency": "USD",
  "category": "Services",
  "is_active": true,
  "created_at": "2026-02-11T12:00:00Z",
  "updated_at": "2026-02-11T12:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Product not found"}` | Unknown id for this org |

#### `PUT /api/invoices/products/{pk}/`

| | |
|---|---|
| **View** | `ProductDetailView` — `backend/invoices/api_views.py:911` |
| **URL name** | `api_invoices:product_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`partial=True`.

**Request body**

```json
{ "price": "275.00", "is_active": false }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Product updated",
  "product": { "...": "ProductSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Product not found"}` | Unknown id for this org |

#### `DELETE /api/invoices/products/{pk}/`

| | |
|---|---|
| **View** | `ProductDetailView` — `backend/invoices/api_views.py:911` |
| **URL name** | `api_invoices:product_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard delete. Line items referencing the product keep their denormalized `name`/`unit_price` because the FK is `SET_NULL`.

**Response `200 OK`**

```json
{ "error": false, "message": "Product deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Product not found"}` | Unknown id for this org |

### Invoice templates

#### `GET /api/invoices/templates/`

| | |
|---|---|
| **View** | `InvoiceTemplateListView` — `backend/invoices/api_views.py:1539` |
| **URL name** | `api_invoices:template_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Ordered `-is_default`, then `name` — the org default sorts first.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `limit` | integer | No | Page size (default 10) |
| `offset` | integer | No | Row offset |

**Response `200 OK`**

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "d4c9e1f3-5066-4c77-9e88-99f00a112b23",
      "name": "Default",
      "logo": "/media/invoice_templates/logos/acme.png",
      "primary_color": "#3B82F6",
      "secondary_color": "#1E40AF",
      "template_html": "",
      "template_css": "",
      "default_notes": "Thanks for your business.",
      "default_terms": "Net 30.",
      "footer_text": "Acme Sales · billing@acme.example",
      "is_default": true,
      "created_at": "2026-01-05T10:00:00Z",
      "updated_at": "2026-01-05T10:00:00Z"
    }
  ]
}
```

#### `POST /api/invoices/templates/`

| | |
|---|---|
| **View** | `InvoiceTemplateListView` — `backend/invoices/api_views.py:1539` |
| **URL name** | `api_invoices:template_list` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Send as `multipart/form-data` when uploading `logo`. `InvoiceTemplate.save()` enforces one default per org: setting `is_default: true` clears the flag on every other template in the org.

**Request body**

```json
{
  "name": "Minimal",
  "primary_color": "#111827",
  "secondary_color": "#6B7280",
  "template_html": "",
  "template_css": ".invoice { font-family: Inter; }",
  "default_notes": "Thanks!",
  "default_terms": "Net 15.",
  "footer_text": "Acme Sales",
  "is_default": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string(100) | Yes | |
| `logo` | file (multipart) | No | `ImageField`, uploaded to `invoice_templates/logos/` |
| `primary_color` | string(7) | No | Default `#3B82F6` |
| `secondary_color` | string(7) | No | Default `#1E40AF` |
| `template_html` | string | No | Overrides the built-in PDF body |
| `template_css` | string | No | Extra CSS for WeasyPrint |
| `default_notes` / `default_terms` / `footer_text` | string | No | |
| `is_default` | boolean | No | Setting `true` demotes the previous default |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Template created",
  "template": { "...": "InvoiceTemplateSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {"name": ["This field is required."]}}` | Serializer validation failure |

#### `GET /api/invoices/templates/{pk}/`

| | |
|---|---|
| **View** | `InvoiceTemplateDetailView` — `backend/invoices/api_views.py:1582` |
| **URL name** | `api_invoices:template_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Bare serializer output — no envelope.

**Response `200 OK`**

```json
{
  "id": "d4c9e1f3-5066-4c77-9e88-99f00a112b23",
  "name": "Default",
  "logo": "/media/invoice_templates/logos/acme.png",
  "primary_color": "#3B82F6",
  "secondary_color": "#1E40AF",
  "template_html": "",
  "template_css": "",
  "default_notes": "Thanks for your business.",
  "default_terms": "Net 30.",
  "footer_text": "Acme Sales · billing@acme.example",
  "is_default": true,
  "created_at": "2026-01-05T10:00:00Z",
  "updated_at": "2026-01-05T10:00:00Z"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Template not found"}` | Unknown id for this org |

#### `PUT /api/invoices/templates/{pk}/`

| | |
|---|---|
| **View** | `InvoiceTemplateDetailView` — `backend/invoices/api_views.py:1582` |
| **URL name** | `api_invoices:template_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`partial=True`.

**Request body**

```json
{ "primary_color": "#0F766E", "is_default": true }
```

**Response `200 OK`**

```json
{
  "error": false,
  "message": "Template updated",
  "template": { "...": "InvoiceTemplateSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "errors": {...}}` | Serializer validation failure |
| `404` | `{"error": true, "message": "Template not found"}` | Unknown id for this org |

#### `DELETE /api/invoices/templates/{pk}/`

| | |
|---|---|
| **View** | `InvoiceTemplateDetailView` — `backend/invoices/api_views.py:1582` |
| **URL name** | `api_invoices:template_detail` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Invoices referencing the template keep working — `Invoice.template` is `SET_NULL` and PDF generation falls back to the org default.

**Response `200 OK`**

```json
{ "error": false, "message": "Template deleted" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Template not found"}` | Unknown id for this org |

### Reports

#### `GET /api/invoices/reports/dashboard/`

| | |
|---|---|
| **View** | `InvoiceDashboardView` — `backend/invoices/api_views.py:1822` |
| **URL name** | `api_invoices:reports_dashboard` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No query params. Aggregates across every invoice in the org (not narrowed by the caller's role). "Recent" means the last 30 days; overdue means `status in (Sent, Viewed, Partially_Paid)` with `due_date < today`. All money values are stringified.

**Response `200 OK`**

```json
{
  "summary": {
    "total_invoiced": "184320.50",
    "total_paid": "121000.00",
    "total_due": "63320.50"
  },
  "status_counts": {
    "Draft": 4,
    "Sent": 11,
    "Viewed": 6,
    "Paid": 19,
    "Partially_Paid": 2,
    "Cancelled": 1
  },
  "overdue": {
    "count": 5,
    "amount": "18740.00"
  },
  "recent_activity": {
    "revenue_30d": "24500.00",
    "invoiced_30d": "31200.00",
    "invoices_created_30d": 9,
    "invoices_paid_30d": 6
  },
  "estimates": {
    "pending": 3,
    "accepted": 12,
    "declined": 2
  }
}
```

#### `GET /api/invoices/reports/revenue/`

| | |
|---|---|
| **View** | `RevenueReportView` — `backend/invoices/api_views.py:1902` |
| **URL name** | `api_invoices:reports_revenue` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Reads params from `request.GET`. Only invoices with a `paid_at` inside the range are counted, summing `amount_paid`.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `start_date` | date `YYYY-MM-DD` | No | Defaults to 365 days ago. Parsed with `strptime` — a malformed value raises `ValueError` (HTTP 500) |
| `end_date` | date `YYYY-MM-DD` | No | Defaults to today; same strict parsing |
| `group_by` | string | No | `day`, `week`, `month`, `year`; anything else falls through to `month` (the default) |

**Response `200 OK`**

```json
{
  "start_date": "2026-01-01",
  "end_date": "2026-07-24",
  "group_by": "month",
  "data": [
    { "period": "2026-01-01", "revenue": "18000.00", "count": 4 },
    { "period": "2026-02-01", "revenue": "22500.00", "count": 5 }
  ],
  "total": {
    "revenue": "121000.00",
    "count": 19
  }
}
```

#### `GET /api/invoices/reports/aging/`

| | |
|---|---|
| **View** | `AgingReportView` — `backend/invoices/api_views.py:2015` |
| **URL name** | `api_invoices:reports_aging` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No query params. Buckets unpaid invoices (`status in (Sent, Viewed, Partially_Paid, Overdue)` and `amount_due > 0`) by days past `due_date`. Invoices with no `due_date` land in `current`. **Each bucket's `invoices` array is truncated to 10 entries**, while `count`/`amount` reflect the full bucket.

**Response `200 OK`**

```json
{
  "current": {
    "count": 6,
    "amount": "28400.00",
    "invoices": [
      {
        "id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
        "invoice_number": "INV-20260724-0007",
        "client_name": "Acme Corp",
        "due_date": "2026-08-23",
        "amount_due": "4871.25",
        "days_overdue": -30
      }
    ]
  },
  "1_30_days":   { "count": 3, "amount": "9200.00",  "invoices": [] },
  "31_60_days":  { "count": 1, "amount": "3400.00",  "invoices": [] },
  "61_90_days":  { "count": 0, "amount": "0",        "invoices": [] },
  "over_90_days":{ "count": 1, "amount": "6140.00",  "invoices": [] },
  "total": {
    "count": 11,
    "amount": "47140.00"
  }
}
```

### Invoice generation from other records

#### `POST /api/invoices/from-opportunity/{opportunity_id}/`

| | |
|---|---|
| **View** | `InvoiceFromOpportunityView` — `backend/invoices/api_views.py:2099` |
| **URL name** | `api_invoices:invoice_from_opportunity` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

No request body — everything is derived from the opportunity. Preconditions: the opportunity must be in the caller's org, be `CLOSED_WON`, have at least one line item, have an `account`, and have at least one contact. The first contact becomes the invoice's `contact`, the opportunity's `assigned_to` is copied over, and each opportunity line item is copied with `tax_rate = 0`.

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Invoice created successfully from opportunity",
  "invoice": { "invoice_number": "INV-000001", "status": "DRAFT", "...": "full InvoiceSerializer" }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Invoice can only be created from CLOSED_WON opportunities"}` | `opportunity.stage != "CLOSED_WON"` |
| `400` | `{"error": true, "message": "Opportunity has no products/line items to invoice"}` | Opportunity has zero line items |
| `400` | `{"error": true, "message": "Opportunity must have an account to create an invoice"}` | `opportunity.account` is null |
| `400` | `{"error": true, "message": "Opportunity must have at least one contact to create an invoice"}` | No related contacts |
| `403` | `{"error": true, "message": "You do not have permission to create invoice from this opportunity"}` | Non-admin who neither created nor is assigned to the opportunity |
| `404` | `{"error": true, "message": "Opportunity not found"}` | Unknown opportunity id for this org |

This view diverges from the rest of the module and looks unmaintained: it builds its own `INV-%06d` number instead of the model's `INV-YYYYMMDD-%04d` scheme, passes `title=` (the `Invoice` model field is `invoice_title`), sets `status="DRAFT"` (not a member of `INVOICE_STATUS`, which uses `"Draft"`), reads `org.default_currency`, and calls `create_invoice_history.delay(invoice_id, profile_id, "created", "<message>")` where the task signature is `(invoice_id, updated_by_user_id, changed_fields, org_id)` (`backend/invoices/tasks.py:151`).

#### `POST /api/invoices/from-time-entries/`

| | |
|---|---|
| **View** | `InvoiceFromTimeEntriesView` — `backend/invoices/api_views.py:2268` |
| **URL name** | `api_invoices:invoice_from_time_entries` |
| **Auth** | JWT (`IsAuthenticated`, `HasOrgContext`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Tier-3 time-tracking bridge. Locks the referenced `cases.TimeEntry` rows (`select_for_update`), converts them to invoice lines via `cases.services.billing.build_invoice_lines_from_entries`, creates a `Draft` invoice titled `"Time entries — YYYY-MM-DD"` on the given account (first account contact becomes `contact`), then calls `attach_entries_to_invoice` so the entries are marked as invoiced. The whole thing runs in one transaction. Unlike every other invoice-returning endpoint, the response is a small summary, **not** a serialized invoice.

**Request body**

```json
{
  "account_id": "b2a7c9d1-3e44-4a55-9c66-77d88e99f001",
  "entry_ids": [
    "aa000111-2223-4445-8667-889900aabbcc",
    "bb111222-3334-4556-8778-99aabbccddee"
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `account_id` | uuid | **Yes** | Must resolve to an `Account` in the caller's org |
| `entry_ids` | array of uuid | **Yes** | Must be a non-empty list; every id must resolve to a `TimeEntry` in the org |

**Response `201 Created`**

```json
{
  "error": false,
  "message": "Draft invoice created from time entries.",
  "invoice_id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
  "invoice_number": "INV-20260724-0008",
  "currency": "USD",
  "line_count": 2,
  "entry_ids": [
    "aa000111-2223-4445-8667-889900aabbcc",
    "bb111222-3334-4556-8778-99aabbccddee"
  ]
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "account_id is required."}` | `account_id` missing/falsy |
| `400` | `{"error": true, "message": "entry_ids must be a non-empty list."}` | `entry_ids` absent, not a list, or empty |
| `400` | `{"error": true, "message": "<TimeEntryInvoicingError message>"}` | Entries are non-billable, already invoiced, or mix currencies |
| `404` | `{"error": true, "message": "Account not found."}` | Unknown/invalid `account_id` for this org |
| `404` | `{"error": true, "message": "One or more time entries were not found."}` | Fewer entries resolved than distinct ids supplied |

### Public customer portal (no auth)

All six endpoints set `authentication_classes = []` and `permission_classes = []` — **no JWT, no session, and no `org` header**. The sole access control is the URL's `<str:token>` segment, matched against `Invoice.public_token` / `Estimate.public_token`: a 43-character URL-safe value from `secrets.token_urlsafe(32)`, unique per record and regenerated only if a collision is detected on save. The lookup additionally requires `public_link_enabled=True`, so an org can revoke a shared link by flipping that boolean (via `PUT /api/invoices/{pk}/` or `PUT /api/invoices/estimates/{pk}/`). Tokens do not expire and are not org-scoped in the query — a valid token grants access to that one record from anywhere. Every failure mode collapses to the same 404 body, so an invalid token and a disabled link are indistinguishable to the caller. The record's `org.name` is exposed to the visitor, as is the org's default `InvoiceTemplate` branding.

#### `GET /api/public/invoice/{token}/`

| | |
|---|---|
| **View** | `PublicInvoiceView` — `backend/invoices/public_views.py:28` |
| **URL name** | `public_invoices:public_invoice` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

Side effect: on the first ever view, stamps `viewed_at` and promotes `Sent` → `Viewed`. The response is a hand-built dict (not a serializer — `PublicInvoiceSerializer` exists in `backend/invoices/serializer.py:1063` but is unused), with all money values stringified.

**Response `200 OK`**

```json
{
  "id": "6f1c0d4a-1b2e-4f3c-9a10-8e7d6c5b4a30",
  "invoice_number": "INV-20260724-0007",
  "invoice_title": "Q3 Consulting Retainer",
  "status": "Viewed",
  "client_name": "Acme Corp",
  "client_email": "ap@acme.example",
  "issue_date": "2026-07-24",
  "due_date": "2026-08-23",
  "subtotal": "5000.00",
  "discount_amount": "500.00",
  "tax_amount": "371.25",
  "total_amount": "4871.25",
  "amount_paid": "2000.00",
  "amount_due": "2871.25",
  "currency": "USD",
  "notes": "Thanks for your business.",
  "terms": "Late payments accrue 1.5% monthly.",
  "billing_address": {
    "line": "500 Market St, Suite 300",
    "city": "San Francisco",
    "state": "CA",
    "postcode": "94105",
    "country": "US"
  },
  "line_items": [
    {
      "name": "Senior Consultant",
      "description": "Discovery workshop",
      "quantity": "20.00",
      "unit_price": "250.00",
      "total": "5000.00"
    }
  ],
  "payments": [
    {
      "amount": "2000.00",
      "payment_date": "2026-07-30",
      "payment_method": "BANK_TRANSFER"
    }
  ],
  "org": { "name": "Acme Sales" },
  "template": {
    "primary_color": "#3B82F6",
    "secondary_color": "#1E40AF",
    "footer_text": "Acme Sales · billing@acme.example"
  }
}
```

`template` falls back to `{"primary_color": "#3B82F6", "secondary_color": "#1E40AF", "footer_text": ""}` when the invoice has no template and the org has no default.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found or link expired"}` | Unknown token **or** `public_link_enabled=False` |

#### `GET /api/public/invoice/{token}/pdf/`

| | |
|---|---|
| **View** | `PublicInvoicePDFView` — `backend/invoices/public_views.py:128` |
| **URL name** | `public_invoices:public_invoice_pdf` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

**Non-JSON success response.** Calls `generate_invoice_pdf(invoice, include_payments=True)`, so the customer-facing PDF includes the full payment history. Unlike the authenticated `GET`, this view does not touch `viewed_at`.

**Response `200 OK`** — `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="Invoice_INV-20260724-0007.pdf"`, raw PDF bytes.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Invoice not found or link expired"}` | Unknown token or link disabled |
| `500` | `{"error": true, "message": "Failed to generate PDF"}` | Rendering exception |
| `503` | `{"error": true, "message": "PDF generation unavailable"}` | WeasyPrint not installed |

#### `GET /api/public/estimate/{token}/`

| | |
|---|---|
| **View** | `PublicEstimateView` — `backend/invoices/public_views.py:170` |
| **URL name** | `public_invoices:public_estimate` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

Side effect: on first view, stamps `viewed_at` and promotes `Sent` → `Viewed`. Hand-built dict; `PublicEstimateSerializer` (`backend/invoices/serializer.py:1106`) is unused. Note there is no `payments` key and the address block is named `client_address` rather than `billing_address`.

**Response `200 OK`**

```json
{
  "id": "77889900-aabb-4ccd-8eef-001122334455",
  "estimate_number": "EST-20260724-0003",
  "title": "Website Redesign Proposal",
  "status": "Viewed",
  "client_name": "Acme Corp",
  "client_email": "ap@acme.example",
  "issue_date": "2026-07-24",
  "expiry_date": "2026-08-24",
  "subtotal": "12000.00",
  "discount_amount": "500.00",
  "tax_amount": "948.75",
  "total_amount": "12448.75",
  "currency": "USD",
  "notes": "Valid for 30 days.",
  "terms": "50% deposit on acceptance.",
  "client_address": {
    "line": "77 Client Way",
    "city": "Austin",
    "state": "TX",
    "postcode": "78701",
    "country": "US"
  },
  "line_items": [
    {
      "name": "UX Discovery",
      "description": "Research and wireframes",
      "quantity": "1.00",
      "unit_price": "12000.00",
      "total": "12000.00"
    }
  ],
  "org": { "name": "Acme Sales" },
  "template": {
    "primary_color": "#3B82F6",
    "secondary_color": "#1E40AF",
    "footer_text": "Acme Sales · billing@acme.example"
  }
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Estimate not found or link expired"}` | Unknown token or `public_link_enabled=False` |

#### `GET /api/public/estimate/{token}/pdf/`

| | |
|---|---|
| **View** | `PublicEstimatePDFView` — `backend/invoices/public_views.py:261` |
| **URL name** | `public_invoices:public_estimate_pdf` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

**Non-JSON success response.** Calls `generate_estimate_pdf(estimate)`; does not update `viewed_at`.

**Response `200 OK`** — `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="Estimate_EST-20260724-0003.pdf"`, raw PDF bytes.

**Errors**

| Status | Body | When |
|---|---|---|
| `404` | `{"error": true, "message": "Estimate not found or link expired"}` | Unknown token or link disabled |
| `500` | `{"error": true, "message": "Failed to generate PDF"}` | Rendering exception |
| `503` | `{"error": true, "message": "PDF generation unavailable"}` | WeasyPrint not installed |

#### `POST /api/public/estimate/{token}/accept/`

| | |
|---|---|
| **View** | `PublicEstimateAcceptView` — `backend/invoices/public_views.py:303` |
| **URL name** | `public_invoices:public_estimate_accept` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

**No request body** — anyone holding the token can accept. Requires the estimate to be in `Sent` or `Viewed`; sets `status = "Accepted"` and stamps `accepted_at`. This does **not** create an invoice; conversion is a separate authenticated step (`POST /api/invoices/estimates/{pk}/convert/`).

**Response `200 OK`**

```json
{ "error": false, "message": "Estimate accepted successfully" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Estimate cannot be accepted in current state"}` | `status` is not `Sent` or `Viewed` (e.g. already `Accepted`, `Declined`, `Draft`, `Expired`) |
| `404` | `{"error": true, "message": "Estimate not found or link expired"}` | Unknown token or link disabled |

#### `POST /api/public/estimate/{token}/decline/`

| | |
|---|---|
| **View** | `PublicEstimateDeclineView` — `backend/invoices/public_views.py:340` |
| **URL name** | `public_invoices:public_estimate_decline` |
| **Auth** | **None** — token in path only |
| **Org context** | Not required |

**No request body.** Mirror of the accept endpoint: requires `Sent` or `Viewed`, sets `status = "Declined"` and stamps `declined_at`. No decline reason is captured.

**Response `200 OK`**

```json
{ "error": false, "message": "Estimate declined" }
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400` | `{"error": true, "message": "Estimate cannot be declined in current state"}` | `status` is not `Sent` or `Viewed` |
| `404` | `{"error": true, "message": "Estimate not found or link expired"}` | Unknown token or link disabled |


---

## Business Hours (`/api/business-hours/`)

URLconf: `backend/business_hours/urls.py` (`app_name = "api_business_hours"`), mounted at `/api/business-hours/` by `backend/common/app_urls/__init__.py`.

All four patterns use plain `rest_framework.views.APIView` with `permission_classes = (IsAuthenticated,)` and no explicit `authentication_classes`, so the project defaults from `backend/crm/settings.py` apply: `common.pat_auth.PATAuthentication`, `rest_framework_simplejwt.authentication.JWTAuthentication`, `common.external_auth.APIKeyAuthentication`.

**Org context**: there is no `org` request header. `backend/common/middleware/get_company.py` (`GetProfileAndOrg`) resolves `request.profile` / `request.org` from the *signed* JWT `org_id` claim (or from a `bcrm_pat_…` PAT, or from a `Token:` org API key). `backend/common/middleware/rls_context.py` (`RequireOrgContext`) then rejects any request with no org context before the view runs. Every endpoint below scopes its queries by `request.profile.org`.

**Admin check** used by the write endpoints (`_is_admin`, `backend/business_hours/views.py:30`): `profile.is_admin` (property → `Profile.is_organization_admin`) **or** `profile.role == "ADMIN"`.

---

#### `GET /api/business-hours/calendar/`

| | |
|---|---|
| **View** | `BusinessCalendarView.get` — `backend/business_hours/views.py:77` (class at `backend/business_hours/views.py:72`) |
| **URL name** | `api_business_hours:calendar_default` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns the org's default `BusinessCalendar` with its holidays. If the org has none, one is **created on demand** (`_get_or_create_default`, `backend/business_hours/views.py:38`) with `name="Default"`, `timezone="UTC"`, `is_default=True`, Mon–Fri `09:00`–`17:00` and Sat/Sun null. Available to any authenticated member, not only admins.

**Response `200 OK`**

```json
{
  "id": "5f1b1b6e-3f2a-4c0f-9a2c-1d1f6c9a77a1",
  "name": "Default",
  "timezone": "America/New_York",
  "is_default": true,
  "monday_open": "09:00:00",
  "monday_close": "17:00:00",
  "tuesday_open": "09:00:00",
  "tuesday_close": "17:00:00",
  "wednesday_open": "09:00:00",
  "wednesday_close": "17:00:00",
  "thursday_open": "09:00:00",
  "thursday_close": "17:00:00",
  "friday_open": "09:00:00",
  "friday_close": "17:00:00",
  "saturday_open": null,
  "saturday_close": null,
  "sunday_open": null,
  "sunday_close": null,
  "holidays": [
    {
      "id": "b0c4f8d2-9e77-4a1e-8a1f-2c3d4e5f6a7b",
      "date": "2026-01-01",
      "name": "New Year's Day"
    }
  ]
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | uuid | read-only |
| `name` | string(100) | calendar label |
| `timezone` | string(64) | IANA name, e.g. `America/New_York` |
| `is_default` | bool | read-only; always `true` for this endpoint |
| `<weekday>_open` / `<weekday>_close` | `"HH:MM:SS"` or `null` | 14 fields, `monday_*` … `sunday_*`; `null` = closed that day |
| `holidays` | array | read-only, nested `BusinessHolidaySerializer` (`id`, `date`, `name`), ordered by `date` |

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | JWT has no `org_id` claim (`RequireOrgContext`) |

> **Note** — the same view class is bound to this pattern, so a `PUT /api/business-hours/calendar/` *is* dispatched to `BusinessCalendarView.put`, whose signature requires a positional `pk`. With no `pk` in the URL it raises `TypeError` → `500`. Use `PUT /api/business-hours/calendar/<pk>/` instead.

---

#### `GET /api/business-hours/calendar/<pk>/`

| | |
|---|---|
| **View** | `BusinessCalendarView.get` — `backend/business_hours/views.py:77` |
| **URL name** | `api_business_hours:calendar_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | **Ignored by `get()`** — the handler takes `*args, **kwargs` and always returns the org's *default* calendar, whatever `pk` is passed. |

**Response `200 OK`** — identical payload to `GET /api/business-hours/calendar/` above.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |

---

#### `PUT /api/business-hours/calendar/<pk>/`

| | |
|---|---|
| **View** | `BusinessCalendarView.put` — `backend/business_hours/views.py:81` |
| **URL name** | `api_business_hours:calendar_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) **+ org admin** (`profile.is_admin` or `role == "ADMIN"`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Holidays are **not** editable here (`holidays` is read-only) — use the nested holiday endpoints. The serializer is instantiated with `partial=True` even for `PUT`, so every field is optional and omitted fields keep their stored value.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `BusinessCalendar.id`, must belong to the caller's org |

**Request body**

```json
{
  "name": "Support hours",
  "timezone": "Europe/Berlin",
  "monday_open": "08:30:00",
  "monday_close": "18:00:00",
  "saturday_open": null,
  "saturday_close": null
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string(100) | no | |
| `timezone` | string(64) | no | validated against `zoneinfo.available_timezones()` |
| `monday_open`, `monday_close` | `"HH:MM:SS"` \| null | no | |
| `tuesday_open`, `tuesday_close` | `"HH:MM:SS"` \| null | no | |
| `wednesday_open`, `wednesday_close` | `"HH:MM:SS"` \| null | no | |
| `thursday_open`, `thursday_close` | `"HH:MM:SS"` \| null | no | |
| `friday_open`, `friday_close` | `"HH:MM:SS"` \| null | no | |
| `saturday_open`, `saturday_close` | `"HH:MM:SS"` \| null | no | |
| `sunday_open`, `sunday_close` | `"HH:MM:SS"` \| null | no | |
| `id`, `is_default`, `holidays` | — | — | read-only, silently ignored if sent |

Cross-field rules (`BusinessCalendarSerializer.validate`, `backend/business_hours/serializers.py:56`), evaluated per weekday against the merged (payload + stored) values:
- open and close must be **both set or both null**;
- `close` must be **strictly after** `open`.

**Response `200 OK`** — the full calendar payload (same shape as `GET`), re-read from the DB so `holidays` is included.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"timezone": ["Not a valid IANA timezone."]}` | unknown timezone name |
| `400 Bad Request` | `{"monday_open": ["Open and close must be both set or both null."]}` | only one side of a weekday pair supplied/nulled |
| `400 Bad Request` | `{"friday_close": ["Close time must be after open time."]}` | `close <= open` |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can update business hours."}` | caller is not an org admin |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No BusinessCalendar matches the given query."}` | unknown `pk`, or calendar belongs to another org |

---

#### `POST /api/business-hours/calendar/<pk>/holidays/`

| | |
|---|---|
| **View** | `BusinessHolidayListView.post` — `backend/business_hours/views.py:105` (class at `backend/business_hours/views.py:100`) |
| **URL name** | `api_business_hours:holiday_list` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Adds one full-day holiday to the calendar. Idempotent on `(calendar, date)`: an existing row for that date is returned with `200` instead of creating a duplicate (the model also has a `uniq_business_holiday_per_calendar_date` constraint). The new row's `org` is copied from the calendar. Only `POST` is implemented — there is no `GET` list handler on this pattern despite the name (`GET` → `405 Method Not Allowed`).

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `BusinessCalendar.id`, must belong to the caller's org |

**Request body**

```json
{
  "date": "2026-12-25",
  "name": "Christmas Day"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `date` | `"YYYY-MM-DD"` | yes | full day off in the calendar's timezone |
| `name` | string(100) | yes | |
| `id` | — | — | read-only |

**Response `201 Created`**

```json
{
  "id": "b0c4f8d2-9e77-4a1e-8a1f-2c3d4e5f6a7b",
  "date": "2026-12-25",
  "name": "Christmas Day"
}
```

**Response `200 OK`** — same shape, returned when a holiday already exists on that `date` (the stored `name` is returned unchanged; the request's `name` is discarded).

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"date": ["This field is required."]}` / `{"name": ["This field is required."]}` | missing field |
| `400 Bad Request` | `{"date": ["Date has wrong format. Use one of these formats instead: YYYY-MM-DD."]}` | unparseable date |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can update business hours."}` | caller is not an org admin |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No BusinessCalendar matches the given query."}` | unknown `pk` / other org |

---

#### `DELETE /api/business-hours/calendar/<pk>/holidays/<hid>/`

| | |
|---|---|
| **View** | `BusinessHolidayDetailView.delete` — `backend/business_hours/views.py:141` (class at `backend/business_hours/views.py:136`) |
| **URL name** | `api_business_hours:holiday_detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) **+ org admin** |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Hard-deletes the holiday. Lookup is triple-scoped: `pk=hid`, `calendar_id=pk`, `org=request.profile.org`. This is the only method on the pattern — `GET`/`PUT`/`PATCH` return `405 Method Not Allowed`.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `BusinessCalendar.id` |
| `hid` | string (uuid) | yes | `BusinessHoliday.id` |

**Response `204 No Content`** — empty body.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can update business hours."}` | caller is not an org admin |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No BusinessHoliday matches the given query."}` | unknown `hid`, holiday not on that calendar, or other org |

---

**Related, not an endpoint** — `backend/business_hours/calendar.py` is the consumer of this data: `add_business_hours(start_dt, hours, calendar)` walks forward over the weekday windows, skipping closed days and `holidays` dates in the calendar's timezone (falling back to plain 24/7 wall-clock arithmetic when `calendar is None` or no day has an open window), and `get_default_calendar(org_id)` fetches the org default with holidays prefetched. SLA timers call these; nothing there is exposed over HTTP.

## Macros (`/api/macros/`)

URLconf: `backend/macros/urls.py` (`app_name = "api_macros"`), mounted at `/api/macros/`.

All three patterns are `APIView` with `permission_classes = (IsAuthenticated,)` and the project-default authentication classes (PAT / JWT / org API key). Org context comes from the JWT `org_id` claim via `GetProfileAndOrg`; `RequireOrgContext` 403s requests without it. There is no `org` request header.

**Scope model** (`backend/macros/models.py:7`): a `Macro` is either `scope="org"` (`owner` must be `NULL`, visible to the whole org, admin-managed) or `scope="personal"` (`owner` = a `Profile`, visible only to that profile). A DB `CheckConstraint` (`macro_scope_owner_consistent`) enforces the pairing.

**Visibility** (`_visible_qs`, `backend/macros/views.py:39`): `org=profile.org AND (scope="org" OR (scope="personal" AND owner=profile))`.

**Write authority** (`_resolve_scope_and_owner`, `backend/macros/views.py:47`): admins (`profile.is_admin` or `role == "ADMIN"`) may create/manage both scopes; non-admins may only manage `scope="personal"` rows they own. Note the resolver reads the **raw `request.data`**, not `validated_data`, and defaults to `scope="org"` when the key is absent on create — so a non-admin who omits `scope` gets a `403`, contrary to the module docstring's "Non-admins forced into personal scope".

---

#### `GET /api/macros/`

| | |
|---|---|
| **View** | `MacroListCreateView.get` — `backend/macros/views.py:72` (class at `backend/macros/views.py:69`) |
| **URL name** | `api_macros:list_create` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Returns every macro visible to the caller, ordered by `-updated_at`. **Not paginated** — the view builds the envelope by hand, so there are no `count`/`next`/`previous` keys and the global `LimitOffsetPagination` default does not apply.

**Query params**

| Name | Type | Required | Description |
|---|---|---|---|
| `active` | string | no | Filters `is_active`. Compared as `value.lower() == "true"`, so `active=true` → active only; **any other value** (`false`, `0`, `no`, …) → inactive only. Omit for both. |
| `search` | string | no | Case-insensitive `icontains` over `title` **or** `body`. Empty string is treated as absent. |

**Response `200 OK`**

```json
{
  "results": [
    {
      "id": "3a9c1f52-8b41-4a7e-9c3d-6f0e2b7a41cd",
      "title": "Password reset instructions",
      "body": "Hi %customer_name%, here is how to reset your password for case #%case_id%. — %agent_name%, %org_name%",
      "scope": "org",
      "owner": null,
      "owner_name": null,
      "is_active": true,
      "usage_count": 42,
      "unknown_placeholders": [],
      "created_at": "2026-05-14T09:12:03.114512Z",
      "updated_at": "2026-07-02T16:40:55.902331Z"
    },
    {
      "id": "c71d0e88-2f6b-4d19-b0aa-5e8c9d3f1207",
      "title": "My follow-up snippet",
      "body": "Following up on %case_subject% — %priority%",
      "scope": "personal",
      "owner": "9f2a7c31-55d8-4b0e-a1c6-77e4b2a0d913",
      "owner_name": "agent@example.com",
      "is_active": true,
      "usage_count": 3,
      "unknown_placeholders": ["%priority%"],
      "created_at": "2026-06-30T11:02:44.001220Z",
      "updated_at": "2026-07-01T08:15:12.774090Z"
    }
  ]
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | uuid | read-only |
| `title` | string(255) | |
| `body` | string | may contain `%token%` placeholders |
| `scope` | `"org"` \| `"personal"` | |
| `owner` | uuid \| null | `Profile.id`; read-only, `null` for org scope |
| `owner_name` | string \| null | read-only, `SerializerMethodField` → `owner.user.email` (`User` has no first/last name) |
| `is_active` | bool | |
| `usage_count` | int | read-only, incremented by the render endpoint |
| `unknown_placeholders` | string[] | read-only; `%token%` occurrences in `body` outside the supported set, de-duplicated in first-appearance order (`find_unknown_placeholders`, `backend/macros/render.py:96`). Supported tokens: `customer_name`, `customer_email`, `case_id`, `case_subject`, `agent_name`, `agent_email`, `org_name` |
| `created_at`, `updated_at` | ISO-8601 datetime | read-only |

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |

---

#### `POST /api/macros/`

| | |
|---|---|
| **View** | `MacroListCreateView.post` — `backend/macros/views.py:83` |
| **URL name** | `api_macros:list_create` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`); `scope="org"` additionally requires org admin |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

`owner` is set by the server (`None` for org scope, the caller's profile for personal scope) and cannot be supplied. Only `title`, `body` and `is_active` are read from `validated_data`; `scope` is read from raw `request.data`.

**Request body**

```json
{
  "title": "Password reset instructions",
  "body": "Hi %customer_name%, here is how to reset your password. — %agent_name%",
  "scope": "personal",
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string(255) | yes | |
| `body` | string | yes | non-blank |
| `scope` | `"org"` \| `"personal"` | no | **defaults to `"org"`** in the authority resolver when omitted, which 403s non-admins — send `"personal"` explicitly as a non-admin |
| `is_active` | bool | no | defaults to `true` |
| `owner`, `usage_count`, `unknown_placeholders`, `created_at`, `updated_at`, `id` | — | — | read-only, ignored if sent |

**Response `201 Created`** — the created macro, same object shape as the list rows above (`usage_count: 0`).

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"title": ["This field is required."]}` / `{"body": ["This field may not be blank."]}` | serializer validation |
| `400 Bad Request` | `{"scope": ["\"foo\" is not a valid choice."]}` | invalid `scope` value (serializer rejects before the resolver) |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can manage org-scope macros."}` | non-admin creating (or defaulting to) `scope="org"` |
| `403 Forbidden` | `{"error": "scope must be 'org' or 'personal'."}` | resolver guard (unreachable in practice — the serializer's choice validation fires first) |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |

---

#### `GET /api/macros/<pk>/`

| | |
|---|---|
| **View** | `MacroDetailView.get` — `backend/macros/views.py:125` (class at `backend/macros/views.py:103`) |
| **URL name** | `api_macros:detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored (object lookup is additionally filtered on `org=request.profile.org`) |

Read-only retrieve, using the same visibility rule as the list: another user's personal macro is reported as `404`, not `403`. Org-scope macros are readable by any member (no admin check on read).

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `Macro.id` |

**Response `200 OK`** — a single macro object (same fields as the list rows).

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No Macro matches the given query."}` | unknown `pk` or macro in another org |
| `404 Not Found` | `{"detail": "Not found."}` | personal macro owned by someone else |

---

#### `PUT /api/macros/<pk>/`

| | |
|---|---|
| **View** | `MacroDetailView.put` → `MacroDetailView._update(partial=False)` — `backend/macros/views.py:134` / `backend/macros/views.py:140` |
| **URL name** | `api_macros:detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`); org-scope rows require org admin, personal rows require ownership |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored (object lookup is additionally filtered on `org=request.profile.org`) |

Full update: `title` and `body` are required. Writable fields applied from `validated_data` are `title`, `body`, `is_active`; `scope`/`owner` are re-derived by `_resolve_scope_and_owner` from raw `request.data`, defaulting to the instance's current scope when `scope` is omitted. An admin can therefore flip a macro between `org` and `personal` (flipping to `personal` re-owns it to the acting admin); a non-admin promoting their personal macro to `org` is rejected.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `Macro.id` |

**Request body**

```json
{
  "title": "Password reset instructions (v2)",
  "body": "Hi %customer_name%, use this link to reset your password. — %agent_name%",
  "scope": "org",
  "is_active": true
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string(255) | yes | |
| `body` | string | yes | |
| `scope` | `"org"` \| `"personal"` | no | falls back to the stored scope; changing it requires the matching authority |
| `is_active` | bool | no | left unchanged when omitted |

**Response `200 OK`** — the updated macro object.

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"body": ["This field is required."]}` | missing required field on full update |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can edit org-scope macros."}` | non-admin targeting an org-scope macro |
| `403 Forbidden` | `{"error": "You can only edit your own personal macros."}` | personal macro owned by someone else |
| `403 Forbidden` | `{"error": "Only admins can manage org-scope macros."}` | non-admin setting `scope="org"` |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No Macro matches the given query."}` | unknown `pk` or another org |

---

#### `PATCH /api/macros/<pk>/`

| | |
|---|---|
| **View** | `MacroDetailView.patch` → `MacroDetailView._update(partial=True)` — `backend/macros/views.py:137` / `backend/macros/views.py:140` |
| **URL name** | `api_macros:detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`); org-scope rows require org admin, personal rows require ownership |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored (object lookup is additionally filtered on `org=request.profile.org`) |

Identical to `PUT` except the serializer runs with `partial=True`, so every field is optional; only keys present in `validated_data` are written.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `Macro.id` |

**Request body**

```json
{
  "is_active": false
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string(255) | no | |
| `body` | string | no | |
| `scope` | `"org"` \| `"personal"` | no | omitted → stored scope retained (and `owner` recomputed accordingly) |
| `is_active` | bool | no | |

**Response `200 OK`** — the updated macro object.

**Errors** — same table as `PUT`, minus the required-field `400`s.

---

#### `DELETE /api/macros/<pk>/`

| | |
|---|---|
| **View** | `MacroDetailView.delete` — `backend/macros/views.py:164` |
| **URL name** | `api_macros:detail` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`); org-scope rows require org admin, personal rows require ownership |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored (object lookup is additionally filtered on `org=request.profile.org`) |

Asymmetric semantics by design: an **org-scope** macro is *soft*-deleted (`is_active=False`, saved with `update_fields=["is_active", "updated_at"]`, so it still appears in `GET /api/macros/` unless `?active=true` is used); a **personal** macro is hard-deleted.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `Macro.id` |

**Response `204 No Content`** — empty body in both branches.

**Errors**

| Status | Body | When |
|---|---|---|
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"error": "Only admins can edit org-scope macros."}` | non-admin targeting an org-scope macro |
| `403 Forbidden` | `{"error": "You can only edit your own personal macros."}` | personal macro owned by someone else |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No Macro matches the given query."}` | unknown `pk` or another org |

---

#### `POST /api/macros/<pk>/render/`

| | |
|---|---|
| **View** | `MacroRenderView.post` — `backend/macros/views.py:182` (class at `backend/macros/views.py:177`) |
| **URL name** | `api_macros:render` |
| **Auth** | JWT / PAT / org API key (`IsAuthenticated`) |
| **Org context** | Required — resolved from the JWT `org_id` claim; the `org` header is OpenAPI-only and ignored |

Server-side placeholder substitution against a case (`render_macro`, `backend/macros/render.py:118`). No admin check — any member may render any macro they can see. Side effect: `usage_count` is incremented with `F("usage_count") + 1` inside a transaction (the increment is *not* reflected in this response body).

Supported `%token%` substitutions:

| Token | Resolves to |
|---|---|
| `%customer_name%` | first contact on the case: `"first last"`, falling back to the contact's email |
| `%customer_email%` | first contact's email |
| `%case_id%` | `case.id` |
| `%case_subject%` | `case.name` |
| `%agent_name%` | local part of the requesting profile's user email (e.g. `alex` from `alex@example.com`) |
| `%agent_email%` | requesting profile's user email |
| `%org_name%` | `case.org.name`, falling back to `profile.org.name` |

Missing data renders as `""`; unknown tokens (e.g. `%priority%`) are left **literal** so the agent can spot the typo.

**Path params**

| Name | Type | Required | Description |
|---|---|---|---|
| `pk` | string (uuid) | yes | `Macro.id` |

**Request body**

```json
{
  "case_id": "7d2e5a90-4c1b-41f8-9b6e-0a3c8d5f2e14"
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `case_id` | string (uuid) | yes | `Case.id`; read via `request.data.get("case_id")`, additionally filtered by the caller's org |

**Response `200 OK`**

```json
{
  "rendered_body": "Hi Jane Doe, here is how to reset your password for case #7d2e5a90-4c1b-41f8-9b6e-0a3c8d5f2e14. — alex, Acme Inc"
}
```

**Errors**

| Status | Body | When |
|---|---|---|
| `400 Bad Request` | `{"error": "Macro is inactive."}` | `macro.is_active` is `False` |
| `400 Bad Request` | `{"error": "case_id is required."}` | `case_id` missing, `null`, or empty string |
| `401 Unauthorized` | `{"detail": "Authentication credentials were not provided."}` | no/invalid credentials |
| `403 Forbidden` | `{"detail": "Organization context is required. Please login again."}` | no org context |
| `404 Not Found` | `{"detail": "No Macro matches the given query."}` | unknown macro `pk` or another org |
| `404 Not Found` | `{"detail": "Not found."}` | personal macro owned by someone else |
| `404 Not Found` | `{"detail": "No Case matches the given query."}` | unknown `case_id` or a case in another org |

## Project-level & utility routes

Root URLconf: `backend/crm/urls.py` (`app_name = "crm"`, `ROOT_URLCONF = "crm.urls"`). These are HTML/redirect/tooling routes, not JSON APIs.

| Route | View | URL name | Purpose |
|---|---|---|---|
| `^healthz/$` | `django.views.generic.TemplateView` (`template_name="healthz.html"`) | `healthz` | Liveness probe; renders `backend/templates/healthz.html`. |
| `api/` | `include("common.app_urls", namespace="common_urls")` | — | All authenticated REST APIs (see mount table below). |
| `api/public/` | `include("invoices.public_urls", namespace="public_invoices")` | — | Public/unauthenticated invoice portal endpoints. |
| `logout/` | `django.contrib.auth.views.LogoutView`, extra kwargs `{"next_page": "/login/"}` | `logout` | Django session logout, redirecting to `/login/`. Session-based only — it does not revoke JWTs. |
| `admin/` | `django.contrib.admin.site.urls` | — | Django admin site (all registered models; single mount). |
| `schema/` | `drf_spectacular.views.SpectacularAPIView` | `schema` | Generated OpenAPI 3 document (`TITLE: "BottleCRM API"`, `VERSION: "1.0.0"`). |
| `swagger-ui/` | `drf_spectacular.views.SpectacularSwaggerView` (`url_name="schema"`) | `swagger-ui` | Swagger UI page, loading the document from the `schema` route. |
| `api/schema/redoc/` | `drf_spectacular.views.SpectacularRedocView` (`url_name="schema"`) | `redoc` | ReDoc rendering of the same document. |

**DEBUG-only static/media serving** (`backend/crm/urls.py:43`): when `settings.DEBUG` is true, the urlconf is extended with `staticfiles_urlpatterns()` (serves `STATIC_URL` from the staticfiles finders) and `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` (serves uploaded media). Neither is registered in production, where WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`) handles static assets and media must be served by the storage backend/web server.

**Org-context caveat** — `common.middleware.rls_context.RequireOrgContext` runs on *every* resolvable path and returns `403 {"detail": "Organization context is required. Please login again."}` unless the path starts with one of its `EXEMPT_PATHS` (`/api/auth/refresh-token/`, `/api/auth/me/`, `/api/auth/switch-org/`, `/api/auth/google/`, `/api/auth/magic-link/request/`, `/api/auth/magic-link/verify/`, `/api/auth/magic-link/verify-code/`, `/api/org/`, `/admin/`, `/swagger-ui/`, `/api/schema/`, `/api/public/csat/`). Of the routes above, `admin/`, `swagger-ui/` and `api/schema/redoc/` are exempt; `healthz/`, `logout/`, `schema/` and the DEBUG static/media routes are **not**, so anonymous requests to them are answered with that 403 (`backend/common/middleware/rls_context.py:109`).

### Top-level API mount table (`backend/common/app_urls/__init__.py`)

Everything below is additionally prefixed with `api/` by `backend/crm/urls.py`.

| URL prefix | Included urlconf | Namespace |
|---|---|---|
| `/api/` | `common.urls` (mounted at the empty prefix) | `api_common` |
| `/api/accounts/` | `accounts.urls` | `api_accounts` |
| `/api/contacts/` | `contacts.urls` | `api_contacts` |
| `/api/leads/` | `leads.urls` | `api_leads` |
| `/api/opportunities/` | `opportunity.urls` | `api_opportunities` |
| `/api/tasks/` | `tasks.urls` | `api_tasks` |
| `/api/cases/` | `cases.urls` | `api_cases` |
| `/api/time-entries/` | `cases.time_entry_urls` | `api_time_entries` |
| `/api/invoices/` | `invoices.api_urls` | `api_invoices` |
| `/api/boards/` | `tasks.urls.board_urlpatterns` (Kanban boards, merged into the tasks app) | `api_boards` |
| `/api/business-hours/` | `business_hours.urls` | `api_business_hours` |
| `/api/macros/` | `macros.urls` | `api_macros` |
| `/api/public/csat/<str:token>/` | `cases.csat_views.PublicCsatView` (direct `path()`, not an include) | — (name `public_csat`) |

Teams endpoints live inside the `common` app at `/api/teams/` rather than in a separate include. The public CSAT route is deliberately outside any app namespace: the customer arrives from an emailed token link with no auth context, and the view sets the RLS org context itself from the survey's `org_id`.


---

