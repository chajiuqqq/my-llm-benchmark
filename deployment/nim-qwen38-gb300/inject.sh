#!/bin/sh
# Workaround for NIM 2.1.0: the generated nginx.conf has no client_max_body_size,
# so nginx falls back to its built-in 1m default and long-context requests get 413.
# NIM_PROXY_CLIENT_MAX_BODY_SIZE only exists from NIM 2.1.4 onwards, so on 2.1.0 we
# patch the generated config and reload nginx after the entrypoint writes it.
set -eu

NGINX_DIR="${NIM_NGINX_DIR:-/opt/nim/nginx}"
CONF="$NGINX_DIR/nginx.conf"
MAX_BODY_SIZE="${NIM_INJECT_MAX_BODY_SIZE:-512M}"
BODY_BUFFER_SIZE="${NIM_INJECT_BODY_BUFFER_SIZE:-50M}"

patch_config() {
	if grep -q "client_max_body_size" "$CONF"; then
		echo "[inject] client_max_body_size already present in $CONF, nothing to do"
		return 0
	fi

	awk -v mb="$MAX_BODY_SIZE" -v bb="$BODY_BUFFER_SIZE" '
		!done && /^http[[:space:]]*\{/ {
			print
			print "    client_max_body_size " mb ";"
			print "    client_body_buffer_size " bb ";"
			done = 1
			next
		}
		{ print }
	' "$CONF" > "$CONF.inject.tmp"

	if [ ! -s "$CONF.inject.tmp" ]; then
		echo "[inject] failed to rewrite $CONF" >&2
		rm -f "$CONF.inject.tmp"
		return 1
	fi

	if ! nginx -t -c "$CONF.inject.tmp" 2>&1; then
		echo "[inject] generated config failed validation, keeping original" >&2
		rm -f "$CONF.inject.tmp"
		return 1
	fi

	mv "$CONF.inject.tmp" "$CONF"
	echo "[inject] patched $CONF with client_max_body_size $MAX_BODY_SIZE"
}

patch_and_reload() {
	patch_config || return 1

	# Reload only once nginx is actually serving; the entrypoint generates the
	# config before it starts nginx, so reloading too early fails.
	waited=0
	while ! pgrep -x nginx >/dev/null 2>&1; do
		if [ "$waited" -ge 120 ]; then
			echo "[inject] timed out waiting for nginx to start" >&2
			return 1
		fi
		waited=$((waited + 1))
		sleep 1
	done

	# nginx -s reload defaults to /etc/nginx/nginx.conf, so pass the NIM config
	# explicitly.
	if nginx -c "$CONF" -s reload; then
		echo "[inject] nginx reloaded"
	else
		echo "[inject] nginx reload failed" >&2
		return 1
	fi
}

(
	attempt=0
	while [ "$attempt" -lt 600 ]; do
		if [ -f "$CONF" ] && grep -q '^http[[:space:]]*{' "$CONF"; then
			# Let envsubst finish writing before reading the file.
			sleep 2
			patch_and_reload && exit 0
			exit 1
		fi
		attempt=$((attempt + 1))
		sleep 1
	done
	echo "[inject] timed out waiting for $CONF" >&2
	exit 1
) &

echo "[inject] watcher started, handing off to NIM entrypoint"
exec "$@"
