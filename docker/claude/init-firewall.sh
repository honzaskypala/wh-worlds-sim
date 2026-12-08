#!/bin/sh
# Egress firewall of wh-worlds-sim-claude (after the reference devcontainer of Claude Code): only DNS, the hosts below, GitHub
# and the FTP of whstats.com are reachable. `--refresh` only adds the current addresses of the hosts (CDN addresses
# change); the watchdog calls it every 10 minutes.
# Hosts that rotate their addresses (the BCP API is on AWS API Gateway) go through tinyproxy (HTTPS_PROXY of the
# container): only the proxy's own user may connect to ports 80/443 anywhere, and it allows only the domains of HOSTS.
set -e
HOSTS="api.anthropic.com claude.ai claude.com platform.claude.com sso.claude.com downloads.claude.ai
 mcp-proxy.anthropic.com bridge.claudeusercontent.com code.claude.com storage.googleapis.com statsig.anthropic.com
 sentry.io hcaptcha.com api.hcaptcha.com newassets.hcaptcha.com
 newprod-api.bestcoastpairings.com www.bestcoastpairings.com
 github.com api.github.com raw.githubusercontent.com codeload.github.com objects.githubusercontent.com
 whstats.com ftp.whstats.com"
SET=allowed

add_hosts() {
  for h in $HOSTS; do
    for ip in $(dig +short A "$h" | grep -E '^[0-9.]+$'); do ipset add -exist "$SET" "$ip"; done
  done
  # GitHub publishes its ranges (git over ssh included)
  curl -fsS --max-time 10 https://api.github.com/meta | jq -r '(.web + .api + .git)[]' | grep -v ':' |
    while read -r net; do ipset add -exist "$SET" "$net"; done || true
}

if [ "$1" = "--refresh" ]; then add_hosts; exit 0; fi

# The proxy: one anchored pattern per host of HOSTS
for h in $HOSTS; do echo "^$(echo "$h" | sed 's/\./\\./g')\$"; done > /etc/tinyproxy/filter
cat > /etc/tinyproxy/tinyproxy.conf <<CONF
User tinyproxy
Group tinyproxy
Port 8888
Listen 127.0.0.1
Timeout 600
LogLevel Warning
MaxClients 50
Allow 127.0.0.1
ConnectPort 443
ConnectPort 80
Filter "/etc/tinyproxy/filter"
FilterType ere
FilterDefaultDeny Yes
CONF
pkill -x tinyproxy 2>/dev/null || true
tinyproxy -c /etc/tinyproxy/tinyproxy.conf

iptables -F OUTPUT; iptables -F INPUT
ipset destroy "$SET" 2>/dev/null || true
ipset create "$SET" hash:net
add_hosts
iptables -A INPUT -i lo -j ACCEPT
iptables -A INPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
iptables -A OUTPUT -p tcp --dport 53 -j ACCEPT
iptables -A OUTPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m owner --uid-owner tinyproxy -p tcp -m multiport --dports 80,443 -j ACCEPT
iptables -A OUTPUT -m set --match-set "$SET" dst -j ACCEPT   # any port: FTP needs its passive data ports
iptables -A OUTPUT -j REJECT --reject-with icmp-admin-prohibited
iptables -P INPUT DROP; iptables -P FORWARD DROP; iptables -P OUTPUT DROP
# Self-test
if curl -fsS --max-time 5 https://example.com >/dev/null 2>&1; then echo "firewall: example.com reachable" >&2; exit 1; fi
curl -fsS --max-time 10 https://api.github.com/zen >/dev/null
curl -fsS --max-time 10 -o /dev/null --proxy http://127.0.0.1:8888 https://newprod-api.bestcoastpairings.com/ || \
  { [ $? -eq 22 ] || { echo "firewall: BCP not reachable through the proxy" >&2; exit 1; }; }
if curl -fsS --max-time 5 --proxy http://127.0.0.1:8888 https://example.com >/dev/null 2>&1; then
  echo "firewall: the proxy lets example.com through" >&2; exit 1; fi
echo "firewall up: $(ipset list "$SET" | grep -c '^[0-9]') entries"
