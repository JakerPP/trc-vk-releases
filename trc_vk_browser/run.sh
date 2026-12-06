#!/bin/bash
set -euo pipefail
mkdir -p /data/browser/profile /run/nginx
chown browser:browser /data/browser /data/browser/profile
chmod 0700 /data/browser /data/browser/profile
as_browser() { runuser -u browser -- env -i HOME=/data/browser PATH=/usr/local/bin:/usr/bin:/bin DISPLAY=:99 LANG=C.UTF-8 "$@"; }
as_browser Xvfb :99 -screen 0 1280x800x24 -nolisten tcp &
xvfb_pid=$!
for i in $(seq 1 30); do if as_browser xdpyinfo >/dev/null 2>&1; then break; fi; sleep 1; done
as_browser xdpyinfo >/dev/null
as_browser x11vnc -display :99 -localhost -rfbport 5900 -forever -shared -nopw &
vnc_pid=$!
as_browser websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5900 &
websockify_pid=$!
control_user_id="$(python3 /opt/trc-vk/vk_control.py --configured-user)"
firefox_args=(--no-remote --profile /data/browser/profile)
if [[ -n "$control_user_id" ]]; then
    install -d -m 2750 -o browser -g www-data /run/trc-vk
    control_args=("$control_user_id")
    if [[ "$(python3 /opt/trc-vk/vk_control.py --bridge-enabled)" == "true" ]]; then
        if [[ ! -L /config/trc-vk-bridge ]] && install -d -m 0700 -o browser -g browser /config/trc-vk-bridge; then
            control_args+=(--enable-bridge)
            if [[ "$(python3 /opt/trc-vk/vk_control.py --navigation-enabled)" == "true" ]]; then
                control_args+=(--enable-navigation)
                if [[ "$(python3 /opt/trc-vk/vk_control.py --search-enabled)" == "true" ]]; then
                    control_args+=(--enable-search)
                fi
            fi
        else
            echo "TRC VK local bridge directory unavailable; Ingress unchanged" >&2
        fi
    fi
    as_browser python3 /opt/trc-vk/vk_control.py "${control_args[@]}" &
    firefox_args+=(--remote-debugging-port 9222)
fi
# Start with the canonical messenger URL observed in the authenticated UI.
# Keep the existing Firefox profile, permissions and debugging options unchanged.
as_browser firefox-esr "${firefox_args[@]}" https://vk.ru/im &
firefox_pid=$!
nginx -t
nginx -g 'daemon off;' &
nginx_pid=$!
echo "TRC VK browser started; use Home Assistant Ingress"
wait -n "$xvfb_pid" "$vnc_pid" "$websockify_pid" "$firefox_pid" "$nginx_pid"

