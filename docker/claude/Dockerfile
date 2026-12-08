# Claude Code on the NAS (container wh-worlds-sim-claude): the watchdog (ops/watchdog.sh) runs as the main process; the user
# works in tmux (`docker exec -it wh-worlds-sim-claude tmux new -A -s main`) and starts Remote Control there before travelling.
# Modelled on the reference devcontainer of Claude Code: non-root user, egress firewall (init-firewall.sh, needs
# NET_ADMIN + NET_RAW), the login kept in a mounted CLAUDE_CONFIG_DIR. See docs/nas.md.
FROM python:3.13-slim-bookworm

# git/ssh: the development copy; lftp: publish tests; nodejs: `node --check` of web/*.js; tmux: sessions that
# survive ssh; iptables/ipset/dnsutils/jq/curl/sudo/tinyproxy: the firewall and its domain-filtering proxy
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl dnsutils git ipset iptables jq less lftp nodejs \
      openssh-client procps sudo tinyproxy tmux tzdata vim-tiny \
 && rm -rf /var/lib/apt/lists/*

# Numba: the compiled simulation (whsim/sim_fast.py); without it predict.py falls back to sim.py
RUN pip install --no-cache-dir numba==0.68.1

ARG USER_ID=1000
ARG GROUP_ID=10
ARG HOME_DIR=/home/jsk
RUN (getent group "${GROUP_ID}" >/dev/null || groupadd --gid "${GROUP_ID}" worlds) \
 && useradd --uid "${USER_ID}" --gid "${GROUP_ID}" --home-dir "${HOME_DIR}" --create-home --shell /bin/bash worlds

COPY init-firewall.sh /usr/local/bin/init-firewall.sh
RUN chmod 755 /usr/local/bin/init-firewall.sh \
 && echo "worlds ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh" > /etc/sudoers.d/worlds-firewall \
 && chmod 440 /etc/sudoers.d/worlds-firewall

ARG TZ=Europe/Prague
ENV TZ=${TZ} LANG=C.UTF-8 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 PATH=${HOME_DIR}/.local/bin:${PATH}
USER ${USER_ID}:${GROUP_ID}
WORKDIR ${HOME_DIR}
# The native installer (into ~/.local of the image; it updates itself there)
RUN curl -fsSL https://claude.ai/install.sh | bash \
 && printf 'set -g history-limit 50000\n' > .tmux.conf

COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
