# Runtime of the live update on the NAS (ops/update-loop.sh → update.py every minute): the interpreter and tools only.
# The code, data and secrets stay in the mounted production checkout, so a `git pull` deploys new code without a rebuild.
# Build and start: docker/compose.yml (see docs/nas.md).
FROM python:3.13-slim-bookworm

# git + openssh-client: the loop pulls new commits; lftp: whsim/publish.py; tzdata: local time in the logs
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates git lftp openssh-client tzdata \
 && rm -rf /var/lib/apt/lists/*

# Numba: the compiled simulation (whsim/sim_fast.py); without it predict.py falls back to sim.py
RUN pip install --no-cache-dir numba==0.68.1

# The user that owns the mounted files (ssh needs a passwd entry for it)
ARG USER_ID=1000
ARG GROUP_ID=10
ARG HOME_DIR=/home/jsk
RUN (getent group "${GROUP_ID}" >/dev/null || groupadd --gid "${GROUP_ID}" worlds) \
 && useradd --uid "${USER_ID}" --gid "${GROUP_ID}" --home-dir "${HOME_DIR}" --no-create-home worlds

ARG TZ=Europe/Prague
ENV TZ=${TZ} LANG=C.UTF-8 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
USER ${USER_ID}:${GROUP_ID}
