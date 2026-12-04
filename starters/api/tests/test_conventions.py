"""Project conventions a check can verify, so CLAUDE.md need not state them.

Static (ast only): no app imports, so this runs without the app's dependencies.
A failure message says what to fix.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
TESTS = ROOT / "tests"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

# Routers mounted at the root, without a prefix.
ROOT_ROUTERS = {"health", "schema"}
# Endpoints without a test yet. Remove an entry when you add its test;
# the check fails if it is stale.
UNTESTED_ROUTES = {"/schema"}


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def modules(folder: str) -> list[Path]:
    return sorted(p for p in (SRC / folder).glob("*.py") if p.name != "__init__.py")


def route_decorators(path: Path):
    """Yield (function name, route path or None, keywords) per @router.<method>(...)."""
    for node in ast.walk(parse(path)):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for dec in node.decorator_list:
            if (
                isinstance(dec, ast.Call)
                and isinstance(dec.func, ast.Attribute)
                and dec.func.attr in HTTP_METHODS
                and isinstance(dec.func.value, ast.Name)
                and dec.func.value.id == "router"
            ):
                first = dec.args[0] if dec.args else None
                route = first.value if isinstance(first, ast.Constant) else None
                yield node.name, route, {k.arg for k in dec.keywords if k.arg}


def test_every_endpoint_has_the_required_metadata():
    required = {"status_code", "summary", "description", "responses", "openapi_extra"}
    problems = []
    for path in modules("routers"):
        for name, _route, kwargs in route_decorators(path):
            missing = sorted(required - kwargs)
            if not ({"response_model", "response_class"} & kwargs):
                missing.append("response_model")
            if missing:
                problems.append(f"{path.name}:{name} lacks {', '.join(missing)}")
    assert not problems, (
        "Every endpoint needs these (see the example in CLAUDE.md):\n"
        + "\n".join(problems)
    )


def has_router(path: Path) -> bool:
    return any(
        isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "router" for t in n.targets)
        for n in parse(path).body
    )


def test_every_router_is_registered_in_main_with_a_prefix():
    main = parse(SRC / "main.py")
    registered: dict[str, bool] = {}  # module name -> has prefix
    for node in ast.walk(main):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "include_router"
            and node.args
            and isinstance(node.args[0], ast.Attribute)
            and isinstance(node.args[0].value, ast.Name)
        ):
            registered[node.args[0].value.id] = any(
                k.arg == "prefix" for k in node.keywords
            )
    problems = []
    for path in modules("routers"):
        if not has_router(path):
            continue  # a factory such as versions.py
        stem = path.stem
        if stem not in registered:
            problems.append(
                f"src/routers/{stem}.py is not registered: "
                f"app.include_router({stem}.router, prefix=...) in src/main.py"
            )
        elif not registered[stem] and stem not in ROOT_ROUTERS:
            problems.append(f"src/routers/{stem}.py is registered without a prefix")
    assert not problems, "\n".join(problems)


def test_every_endpoint_has_a_test():
    tested_text = "\n".join(
        p.read_text() for p in TESTS.glob("test_*.py") if p.name != Path(__file__).name
    )
    untested = set()
    for path in modules("routers"):
        if not has_router(path):
            continue  # a factory such as versions.py: routes exist once mounted
        for _name, route, _kwargs in route_decorators(path):
            if route and f'"{route}"' not in tested_text:
                untested.add(route)
    new = sorted(untested - UNTESTED_ROUTES)
    assert not new, (
        f"Endpoints without a test (add one using the client fixture): {new}"
    )
    stale = sorted(UNTESTED_ROUTES - untested)
    assert not stale, (
        f"UNTESTED_ROUTES lists endpoints that now have a test; remove them: {stale}"
    )


def table_models(path: Path):
    for node in parse(path).body:
        if isinstance(node, ast.ClassDef) and any(
            isinstance(s, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id == "__tablename__" for t in s.targets
            )
            for s in node.body
        ):
            yield node


def columns(cls: ast.ClassDef) -> dict[str, str]:
    return {
        s.target.id: ast.unparse(s.annotation)
        for s in cls.body
        if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)
    }


def test_models_follow_the_table_conventions():
    problems = []
    for path in modules("models"):
        classes = list(table_models(path))
        if len(classes) > 1:
            problems.append(
                f"{path.name} defines {len(classes)} tables; one model per file"
            )
        for cls in classes:
            bases = {ast.unparse(b) for b in cls.bases}
            if "VersionedMixin" in bases:
                continue  # the mixin carries identity and timestamps (versioned.py)
            cols = columns(cls)
            for needed in ("id", "created_at", "updated_at"):
                if needed not in cols:
                    problems.append(f"{cls.name} lacks {needed}")
            if "id" in cols and "UUID" not in cols["id"]:
                problems.append(f"{cls.name}.id must be a UUID, not {cols['id']}")
    assert not problems, "\n".join(problems)


def test_every_model_is_exported_from_models_init():
    exported: set[str] = set()
    for node in parse(SRC / "models" / "__init__.py").body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            exported = {e.value for e in node.value.elts if isinstance(e, ast.Constant)}  # type: ignore[attr-defined]
    defined = {cls.name for path in modules("models") for cls in table_models(path)}
    missing = sorted(defined - exported)
    assert not missing, f"Export these from src/models/__init__.py (__all__): {missing}"
