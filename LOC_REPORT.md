# Django-CRM — Codebase Size Report

**Generated:** 2026-07-23
**Tools:** [scc](https://github.com/boyter/scc) v3.7.0 (primary — LOC + complexity + effort) · [tokei](https://github.com/XAMPPRocky/tokei) v12.1.2 (independent cross-check)
**Excluded:** `.venv` (virtualenv), `__pycache__`, `staticfiles`, `media`, `.pytest_cache`, plus everything in `.gitignore` (e.g. `.env`, `*.log`). Database migrations **are** counted (they're real source).

Commands used:
```powershell
scc --exclude-dir .venv,__pycache__,staticfiles,media,.pytest_cache backend
tokei backend -e .venv -e staticfiles -e media
```

---

## Backend (`backend/`)

### scc — primary

| Language | Files | Lines | Blanks | Comments | Code | Complexity |
|:---------|------:|------:|-------:|---------:|-----:|-----------:|
| Python   | 430   | 95,951 | 7,815 | 5,445 | 82,691 | 4,312 |
| HTML     | 25    | 1,426  | 145   | 41    | 1,240  | 0 |
| Markdown | 2     | 606    | 149   | 0     | 457    | 0 |
| TOML     | 2     | 138    | 10    | 5     | 123    | 0 |
| CSS      | 1     | 287    | 46    | 5     | 236    | 0 |
| INI      | 1     | 15     | 0     | 0     | 15     | 0 |
| **Total** | **461** | **98,423** | **8,165** | **5,496** | **84,762** | **4,312** |

**Effort estimate (COCOMO, organic model — a rough industry heuristic, not a literal figure):**
- 💵 Estimated cost to develop: **$2,858,950**
- 🗓️ Estimated schedule: **20.5 months**
- 👥 Estimated team size: **12.4 people**

### tokei — cross-check

| Language | Files | Lines | Code | Comments | Blanks |
|:---------|------:|------:|-----:|---------:|-------:|
| Python     | 430 | 95,951 | 83,028 | 2,694 | 10,229 |
| HTML¹      | 25  | 1,250  | 1,082  | 41    | 127 |
| Markdown¹  | 2   | 482    | 0      | 333   | 149 |
| CSS        | 1   | 287    | 236    | 5     | 46 |
| TOML       | 2   | 138    | 123    | 5     | 10 |
| INI        | 1   | 15     | 15     | 0     | 0 |
| **Total** | **461** | **98,123** | **84,484** | **3,078** | **10,561** |

¹ tokei reports embedded languages separately: the HTML files also contain 163 lines of embedded CSS + 13 of JS (1,426 combined); Markdown contains embedded Bash/Python/SQL snippets.

### scc vs tokei — do they agree?

| Metric | scc | tokei | Difference |
|:-------|----:|------:|-----------:|
| Total files    | 461    | 461    | 0 |
| Total lines    | 98,423 | 98,123 | ~0.3% |
| Python code    | 82,691 | 83,028 | ~0.4% |
| Python comments| 5,445  | 2,694  | large |

The two tools agree very closely on **files, total lines, and Python code** (within ~0.4%). They diverge on **comment counting** — scc classifies ~5.4k Python lines as comments vs tokei's ~2.7k. That's a *definitional* difference (how each treats docstrings and comment-adjacent lines), not an error. Treat the code total (~82.7–83.0k) as solid; treat the comment/code split as approximate.

### Highlights
- **~84,800 lines of code** across **461 files**.
- **Python is ~97.6% of the code** (82,691 of 84,762 lines, 430 files) — a Python/Django backend with a thin layer of HTML templates for emails/PDFs.
- **Complexity score: 4,312** — scc's heuristic (count of branch/loop keywords across the code); a *relative* indicator of branching logic, not per-function cyclomatic complexity.
- Non-code assets are minimal: 25 HTML templates (~1.2k code), 1 CSS file, config in TOML/INI.

---

## Frontend (`frontend/`)

**Excluded:** `node_modules`, `.svelte-kit`, `build`, `dist`, `.vercel`, `coverage`, plus `.gitignore` entries.

Commands used:
```powershell
scc --exclude-dir node_modules,.svelte-kit,build,dist,.vercel,coverage frontend
tokei frontend -e node_modules -e .svelte-kit -e build -e dist -e .vercel -e coverage
```

### scc — primary

| Language | Files | Lines | Blanks | Comments | Code | Complexity |
|:---------|------:|------:|-------:|---------:|-----:|-----------:|
| Svelte             | 231 | 46,299 | 3,102 | 4,134 | 39,063 | 3,058 |
| JavaScript         | 167 | 14,683 | 1,429 | 1,912 | 11,342 | 2,337 |
| CSS                | 1   | 1,288  | 160   | 214   | 914    | 0 |
| JSON               | 4   | 223    | 5     | 0     | 218    | 0 |
| Markdown           | 1   | 229    | 70    | 0     | 159    | 0 |
| HTML               | 1   | 30     | 1     | 2     | 27     | 0 |
| TypeScript Typings | 1   | 26     | 1     | 6     | 19     | 0 |
| Dockerfile         | 1   | 14     | 5     | 2     | 7      | 2 |
| SVG                | 1   | 9      | 0     | 0     | 9      | 0 |
| YAML               | 1   | 7      | 0     | 0     | 7      | 0 |
| TypeScript         | 1   | 5      | 1     | 0     | 4      | 0 |
| **Total** | **410** | **62,813** | **4,774** | **6,270** | **51,769** | **5,397** |

**Effort estimate (COCOMO, organic):**
- 💵 Estimated cost to develop: **$1,703,603**
- 🗓️ Estimated schedule: **16.84 months**
- 👥 Estimated team size: **8.99 people**

### tokei — cross-check

| Language | Files | Lines | Code | Comments | Blanks |
|:---------|------:|------:|-----:|---------:|-------:|
| Svelte (incl. embedded)¹ | 231 | 46,299 | 39,124 | 4,119 | 3,056 |
| JavaScript (standalone)  | 167 | 14,683 | 11,342 | 1,912 | 1,429 |
| YAML²                    | 2   | 4,154  | 3,308  | 0     | 846 |
| CSS                      | 1   | 1,288  | 914    | 214   | 160 |
| JSON                     | 4   | 223    | 218    | 0     | 5 |
| Markdown                 | 1   | 201    | 0      | 132   | 69 |
| TypeScript / HTML / SVG / Dockerfile | 5 | ~90 | ~70 | ~10 | ~7 |
| **Total (as tokei sums it)** | **411** | **45,769** | **39,437** | **2,779** | **3,553** |

¹ tokei's grand-total row counts only the Svelte *markup* (25,143 lines) and lists embedded JS (19,443) and CSS (1,713) separately; the figure shown here is tokei's **Svelte (Total)**, which matches scc.
² tokei counts the generated `pnpm-lock.yaml` (~4,147 lines) as YAML; scc excludes it.

### Why the grand totals differ (scc 51,769 code vs tokei 39,437 code)
Two reasons, both benign:
1. **Svelte embedded code** — scc counts each `.svelte` file as one unit (markup + `<script>` + `<style>` = 39,063 code). tokei splits the embedded JS/CSS out and its grand-total row keeps only the markup, so its total *undercounts* Svelte logic. Both tools agree the Svelte files total **46,299 lines**.
2. **Generated lock file** — tokei counts `pnpm-lock.yaml` (~3.3k code); scc ignores it. It's a generated dependency file, not source.

➡️ **Headline for hand-written frontend source: use scc's ~51,800 code lines** (counts Svelte whole, excludes the lock file).

### Highlights
- **~51,800 lines of hand-written code** across **410 files**.
- **Svelte components dominate**: 231 files, ~39k code (markup + embedded script/style).
- **Standalone JavaScript**: 167 files, ~11.3k code.
- Almost no TypeScript — it's a JavaScript + Svelte (SvelteKit) frontend.

---

## Combined total (backend + frontend, per scc)

| Area | Files | Code | Complexity | Est. cost (COCOMO organic) |
|:-----|------:|-----:|-----------:|---------------------------:|
| Backend  | 461 | 84,762  | 4,312 | $2,858,950 |
| Frontend | 410 | 51,769  | 5,397 | $1,703,603 |
| **Total** | **871** | **136,531** | **9,709** | **~$4.56M**¹ |

¹ Cost figures are per-area. COCOMO scales super-linearly with size, so a single estimate over the whole repo would exceed the sum — treat this as a rough order-of-magnitude only.

**Whole project in one line:** ~**136,500 lines of hand-written code** across **871 files** — a Python/Django backend (~85k, 62%) and a SvelteKit frontend (~52k, 38%).

---

## Backend composition — tests vs. migrations vs. core

The 82,629 Python lines in the backend are **not** all application logic. Broken down by category:

| Category | Files | Code | Share of Python |
|:---------|------:|-----:|----------------:|
| Tests (`test*.py`)          | 83  | 28,751 | 34.8% |
| Migrations (auto-generated) | 129 | 15,306 | 18.5% |
| Core app + project code     | 217 | 38,572 | 46.7% |
| **Total Python** | **429** | **82,629** | **100%** |

➡️ **Over half (53%) of the backend Python is tests + generated migrations, not feature code.**

Reading the numbers honestly:
- **Core application code ≈ 38,572** — the hand-written models/views/serializers/urls/tasks across all apps and the `crm` project package. (This is what genuinely "grew" — driven by new apps like `cases` with SLA/escalation/routing/approvals, `invoices` with 10 models, `orders`, `business_hours`, `macros`, boards, custom fields, etc.)
- **Tests ≈ 28,751** — real authored work (a heavily-tested codebase), but distinct from feature code.
- **Migrations ≈ 15,306** — **auto-generated** by Django; inflates LOC and the COCOMO estimate without being hand-written.

### "Include-only" run (apps + `crm` + `templates` + `manage.py`)
Counted paths: `accounts, business_hours, cases, common, contacts, invoices, leads, macros, opportunity, orders, tasks`, plus `crm/`, `templates/`, `manage.py`.

| Language | Files | Code | Complexity |
|:---------|------:|-----:|-----------:|
| Python           | 429 | 82,629 | 4,310 |
| HTML (templates) | 25  | 1,240  | 0 |
| CSS              | 1   | 236    | 0 |
| **Total** | **455** | **84,105** | **4,310** |

*(Nearly identical to the full `backend/` scan — confirms the Django apps are essentially the entire backend. Root files not in an app/project/template — e.g. `pyproject.toml`, `README.md`, `conftest.py`, root scripts — account for the small difference vs. the earlier 461-file / 84,762-code backend total.)*

### COCOMO, adjusted
The headline **~$2.84M** cost includes **~$474k** attributed to auto-generated migrations and **~$919k** to tests. A COCOMO estimate on just the **~38.6k core lines** works out to roughly **$1.25M / ~15 months / ~7 people** — a fairer "cost to rebuild the feature code from scratch" figure. *(COCOMO is line-count-driven, so this is order-of-magnitude only.)*

