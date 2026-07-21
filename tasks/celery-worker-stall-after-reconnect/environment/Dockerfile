# Senior-SWE-Bench-style environment: real repo at the pre-fix commit,
# history scrubbed so the upstream fix is unreachable from inside the box.
FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates curl build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/celery/celery.git /repo/celery
WORKDIR /repo/celery

RUN git reset --hard 74a7a63bb4844f4f8e426fa1f6b6a073a89ef01d

# Bulletproof scrub: remove ALL history and re-init a fresh baseline holding
# only the pre-fix tree. (The remote-remove + reflog + gc approach LEAKS the
# fix via packed-refs — `git show <fix-sha>` still works. Verified 2026-07-10.)
RUN rm -rf .git && git init -q && git add -A && \
    git -c user.email=dev@localhost -c user.name=devcontainer commit -qm baseline && \
    git rev-parse HEAD > /var/lib/devcontainer_base_ref
