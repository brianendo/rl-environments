# prefect #22441 — Senior-SWE-Bench environment, CONTAINER-NATIVE (the host Mac
# can't run prefect: its compiled deps — asyncpg, pydantic-core — hit x86_64/arm64
# mismatches under the universal2 python3.11; a Linux container has consistent
# arch). The world, agent run, and grade all happen in-container.
#
# The bug (issue #21057): TaskRunRecorder.flush_periodically() wrapped `while
# True` inside `try/except CancelledError`, so when flush() re-raises on a
# dropped event the never-awaited periodic task dies silently and every future
# task-run event is stranded → "random missing task runs."
FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PIP_NO_INPUT=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates build-essential && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 60 https://github.com/PrefectHQ/prefect.git /repo
WORKDIR /repo

# Rewind to the commit before the fix (parent of squash-merge ac993cbe, PR #22441)
RUN git reset --hard 013ae5c0f2eacadd8e72558ad1e9f4206fcf56bc

# Anti-leak: remove ALL history and re-init a fresh baseline so the upstream fix
# is unreachable in-container. Build/grade with `--network none` to also close
# the upstream-fetch leak.
RUN rm -rf .git && git init -q && git add -A && \
    git -c user.email=dev@localhost -c user.name=devcontainer commit -qm baseline

# prefect (editable) + the standalone contract's deps. The grader mounts the
# agent's src over /repo/src and runs the hidden contract with --noconftest, so
# prefect's heavy tests/conftest.py chain (numpy, asyncpg, respx, ...) is skipped.
RUN pip install --quiet -e . && pip install --quiet pytest pytest-asyncio
