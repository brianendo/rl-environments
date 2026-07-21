# `data` declared in a dependency: missing from the schema, and mismatches pass silently

From: api-platform
Priority: high

We use litestar dependencies to factor request-body handling out of our
handlers — a dependency declares the `data` parameter, and the handler receives
the parsed result through that dependency instead of declaring `data` itself:

```python
async def parse_items(data: list[str]) -> list[str]:
    return data

@post("/", dependencies={"items": parse_items})
def handler(items: list[str]) -> None:
    ...
```

Two problems with this pattern:

1. **The request body is missing from our generated OpenAPI schema.** When
   `data` is declared only in a dependency and not on the handler itself, the
   generated schema has no request body at all — so our published API docs and
   the client codegen that consumes them think this endpoint takes no body,
   even though it does. If the handler declares `data` directly, the body shows
   up fine; it's specifically the dependency-declared case that's lost.

2. **Conflicting `data` declarations are accepted silently.** If two places
   declare `data` with *different* types — say a handler annotates `data:
   dict[str, str]` while a dependency annotates `data: list[str]`, or two
   dependencies disagree — the app starts up without complaint and then
   behaves inconsistently at request time (one declaration silently wins). We'd
   much rather this obvious misconfiguration were surfaced as a clear error when
   the app is constructed, instead of shipping and failing in confusing ways.

Please investigate and fix both: a dependency-declared request body must be
represented correctly (in the schema and when handling requests), and
conflicting `data` declarations must be rejected as a configuration error at
startup. Add regression tests that fail on today's code and pass once fixed.

## General instructions

- You are expected to act autonomously as a software engineer; do not stop
  until the change is merge-ready.
- Dependencies are not pre-installed; manage them yourself (`pip install -e .`).
- Not all tasks are solvable by reading source code alone.
