"""Audit backend PUT handlers for bug 11 (PUT treated as PATCH).

For every ``def put(...)`` in a class, decide whether the effective serializer
call uses ``partial=True``. Handles the common delegation pattern where ``put``
calls a private helper (``self._update(..., partial=False)``), by resolving the
``partial=`` value that ``put`` actually passes, and -- when ``put`` calls a
helper with NO explicit partial kwarg -- inspecting that helper's own body.

Run from anywhere: ``python backend/docs/put_audit.py``. ROOT is derived from
this file's location (``backend/``), so it is not machine-specific.

As of 2026-08-14 this prints 12 OFFENDERS -- the bug 11 Tier C handlers left
lenient on purpose (see docs/bugfixes_2026-08-13.md, "Bug 11 Tier C"). Tier A+B
(13 handlers) were flipped to strict PUT + PATCH and no longer register here.
"""
import ast
import os

# backend/docs/put_audit.py -> backend/
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def partial_values_in(node):
    """All literal ``partial=<X>`` keyword values in Call nodes within ``node``."""
    vals = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            for kw in n.keywords:
                if kw.arg == "partial":
                    if isinstance(kw.value, ast.Constant):
                        vals.append(kw.value.value)
                    else:
                        vals.append(f"<expr:{ast.dump(kw.value)[:30]}>")
    return vals


def self_helper_calls(node):
    """Names of ``self._x(...)`` helper methods called, with whether they passed partial."""
    calls = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if isinstance(n.func.value, ast.Name) and n.func.value.id == "self":
                has_partial = any(kw.arg == "partial" for kw in n.keywords)
                calls.append((n.func.attr, has_partial))
    return calls


results = []
for dirpath, _, files in os.walk(ROOT):
    if os.sep + "tests" in dirpath or os.sep + ".venv" in dirpath:
        continue
    for fn in files:
        if not fn.endswith(".py"):
            continue
        path = os.path.join(dirpath, fn)
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except Exception:
            continue
        for cls in ast.walk(tree):
            if not isinstance(cls, ast.ClassDef):
                continue
            methods = {m.name: m for m in cls.body if isinstance(m, ast.FunctionDef)}
            put = methods.get("put")
            if not put:
                continue
            has_patch = "patch" in methods
            direct = partial_values_in(put)
            verdict = None
            detail = ""
            if True in direct:
                verdict = "OFFENDER (put passes partial=True)"
            elif False in direct:
                verdict = "OK (put passes partial=False)"
            else:
                # No literal partial in put itself: check helper delegation.
                helper_findings = []
                for hname, passed in self_helper_calls(put):
                    if hname in methods:
                        hvals = partial_values_in(methods[hname])
                        helper_findings.append((hname, passed, hvals))
                if helper_findings:
                    detail = "; ".join(
                        f"->{h}(partial_kw={p}, helper_partials={v})"
                        for h, p, v in helper_findings
                    )
                    # If put passed no partial to a helper whose default/body uses True
                    flagged = any(
                        (not p and True in v) for _, p, v in helper_findings
                    )
                    verdict = ("MAYBE (helper default) " if flagged else "REVIEW ") + detail
                else:
                    verdict = (
                        "REVIEW (no partial kwarg anywhere in put; serializer may "
                        "default partial=False -> OK)"
                    )
            rel = os.path.relpath(path, ROOT)
            results.append((rel, put.lineno, cls.name, verdict, has_patch))

results.sort()
offenders = [r for r in results if r[3].startswith("OFFENDER")]
print(f"TOTAL put handlers: {len(results)} | OFFENDERS (put partial=True): {len(offenders)}\n")
print("=== OFFENDERS ONLY (bug 11 Tier C) ===")
for rel, line, cls, verdict, has_patch in offenders:
    print(f"  {rel}:{line}  {cls}  has_patch={has_patch}")
