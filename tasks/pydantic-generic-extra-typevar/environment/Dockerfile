# Senior-SWE-Bench-style environment: real repo at the pre-fix commit,
# history scrubbed so the upstream fix is unreachable from inside the box.
# Build with `--network none` at GRADE time to also close the upstream-fetch
# leak (agents can curl raw.githubusercontent.com/.../main for a post-cutoff fix).
FROM python:3.11-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates curl build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/pydantic/pydantic.git /repo/pydantic
WORKDIR /repo/pydantic

# Rewind to the commit before the fix (parent of squash-merge 85b70e91, PR #13391)
RUN git reset --hard 9dc25d6b97303ad9587051e90584489b16fa54c5

# Bulletproof scrub: remove ALL history and re-init a fresh baseline holding
# only the pre-fix tree. (remote-remove + reflog + gc leaks the fix via
# packed-refs.) pydantic's version is static in pydantic/version.py, so no
# setuptools_scm workaround is needed.
RUN rm -rf .git && git init -q && git add -A && \
    git -c user.email=dev@localhost -c user.name=devcontainer commit -qm baseline && \
    git rev-parse HEAD > /var/lib/devcontainer_base_ref
