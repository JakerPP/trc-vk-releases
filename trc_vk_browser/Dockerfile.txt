FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends firefox-esr xvfb x11vnc novnc websockify nginx fonts-dejavu-core ca-certificates util-linux x11-utils python3-websocket && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 -s /bin/bash browser
COPY nginx.conf /etc/nginx/nginx.conf
COPY --chmod=0644 index.html control.js vk_readonly.py vk_control.py vk_bridge.py vk_owner_test.py vk_send_guard.py receipt_observation.py /opt/trc-vk/
RUN chmod 0755 /opt/trc-vk && chmod 0644 /opt/trc-vk/index.html /opt/trc-vk/control.js /opt/trc-vk/vk_readonly.py /opt/trc-vk/vk_control.py /opt/trc-vk/vk_bridge.py && runuser -u browser -- test -r /opt/trc-vk/vk_control.py && runuser -u www-data -- test -r /opt/trc-vk/index.html
COPY run.sh /usr/local/bin/trc-vk-run
RUN chmod 0755 /usr/local/bin/trc-vk-run
CMD ["/usr/local/bin/trc-vk-run"]

