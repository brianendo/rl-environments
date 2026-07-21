# Senior-SWE-Bench-style environment: real repo at the pre-fix commit,
# history scrubbed so the upstream fix is unreachable from inside the box.
FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
# pandera uses setuptools_scm; with history scrubbed the version is underivable.
ENV SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PANDERA=0.32.2

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates curl build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/unionai-oss/pandera.git /repo/pandera
WORKDIR /repo/pandera

# Rewind to the commit before the fix (parent of squash-merge 334067992, PR #2354)
RUN git reset --hard e8705718a5dbc54e2de6be70cfd2ff8b08f0d234

# Bulletproof scrub: remove ALL history and re-init a fresh baseline holding
# only the pre-fix tree. (remote-remove + reflog + gc LEAKS the fix via
# packed-refs — `git show <fix-sha>` still works. Verified 2026-07-10.)
RUN rm -rf .git && git init -q && git add -A && \
    git -c user.email=dev@localhost -c user.name=devcontainer commit -qm baseline && \
    git rev-parse HEAD > /var/lib/devcontainer_base_ref
