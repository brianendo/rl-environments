# Senior-SWE-Bench-style environment: real repo at the pre-fix commit, history
# scrubbed. Build with `--network none` at grade time to close the upstream-fetch leak.
FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates curl build-essential && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/litestar-org/litestar.git /repo/litestar
WORKDIR /repo/litestar

# Rewind to the commit before the fix (parent of merge a51555af, PR #4833)
RUN git reset --hard 7d7eba6cdfded5a3113d383bf8f95440346d1cb9

# Bulletproof scrub: remove ALL history and re-init a fresh baseline.
RUN rm -rf .git && git init -q && git add -A && \
    git -c user.email=dev@localhost -c user.name=devcontainer commit -qm baseline && \
    git rev-parse HEAD > /var/lib/devcontainer_base_ref
