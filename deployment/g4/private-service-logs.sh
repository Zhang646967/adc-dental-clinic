#!/bin/sh
# Native errors can contain request URLs, client addresses, SQL values or passwords.
# Allow only fixed operational categories to reach the container's log driver.
set -eu
service=$1
shift
case "$service" in gateway|database) ;; *) exit 64 ;; esac

private_dir=$(mktemp -d)
pipe=$private_dir/diagnostics
trap 'rm -f "$pipe"; rmdir "$private_dir"' EXIT
mkfifo -m 600 "$pipe"

LC_ALL=C awk -v service="$service" '
    function emit(severity, event) {
        printf "{\"v\":1,\"service\":\"%s\",\"severity\":\"%s\",\"event\":\"%s\"}\n", service, severity, event
        fflush()
    }
    service == "gateway" && /\[(warn|error|crit|alert|emerg)\]/ {
        split($0, parts, /, (client|server|request|upstream|host|referrer):/)
        message = parts[1]
        if (message ~ /upstream timed out/) emit("ERROR", "upstream_timeout")
        else if (message ~ /connect\(\) failed|no live upstreams|upstream prematurely closed/) emit("ERROR", "upstream_unavailable")
        else if (message ~ /SSL|TLS|certificate/) emit("ERROR", "tls_failure")
        else if (message ~ /limiting requests/) emit("WARN", "request_limited")
        else if (message ~ /\[(crit|alert|emerg)\]/) emit("ERROR", "gateway_critical")
        else emit("WARN", "gateway_diagnostic")
    }
    service == "database" && match($0, /(^|[[:space:]])(LOG|ERROR|FATAL|PANIC):[[:space:]]+/) {
        severity = substr($0, RSTART, RLENGTH)
        message = substr($0, RSTART + RLENGTH)
        if (message ~ /^deadlock detected/) emit("ERROR", "database_deadlock")
        else if (message ~ /^process [0-9]+ (still waiting for|acquired) .*[Ll]ock/) emit("WARN", "database_lock_wait")
        else if (message ~ /^database system is ready to accept connections/) emit("INFO", "database_ready")
        else if (message ~ /^database system is shut down/) emit("INFO", "database_shutdown")
        else if (severity ~ /ERROR|FATAL|PANIC/) emit("ERROR", "database_error")
    }
' < "$pipe" >&2 &
relay=$!

if [ "$service" = database ]; then
    "$@" > "$pipe" 2>&1 &
else
    "$@" 2> "$pipe" &
fi
child=$!
trap 'kill -TERM "$child" 2>/dev/null || :' TERM
trap 'kill -INT "$child" 2>/dev/null || :' INT
trap 'kill -QUIT "$child" 2>/dev/null || :' QUIT
trap 'kill -HUP "$child" 2>/dev/null || :' HUP

while :; do
    status=0
    wait "$child" || status=$?
    kill -0 "$child" 2>/dev/null || break
done
wait "$relay" || status=1
if [ "$status" -ne 0 ]; then
    printf '{"v":1,"service":"%s","severity":"ERROR","event":"service_exited"}\n' "$service" >&2
fi
exit "$status"
