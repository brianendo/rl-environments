# Task environment (Harbor-style): a pinned, reproducible world.
# Build context = the task directory (tasks/partial-refund-cent-loss).
#
#   docker build -t refund-task -f environment/Dockerfile .
#   docker run --rm -it refund-task            # explore the world
#   docker run --rm -v "$PWD:/task" refund-task \
#     python3 /task/grade.py --solution /repo/storefront
#
# Mirrors the Senior SWE-Bench / Terminal-Bench recipe: pinned base image,
# tools preinstalled, world copied in, baseline git commit for diffing.
FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ripgrep curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /repo/storefront

COPY world/ /repo/storefront/

RUN pip install --no-cache-dir -r requirements.txt

# Baseline commit so agent changes are diffable inside the container.
RUN git init -q \
    && git add -A \
    && git -c user.email=task@env -c user.name=task commit -qm baseline

CMD ["bash"]
