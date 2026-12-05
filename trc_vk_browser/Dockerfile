FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends firefox-esr xvfb x11vnc novnc websockify nginx fonts-dejavu-core ca-certificates util-linux x11-utils python3-websocket && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 -s /bin/bash browser
COPY nginx.conf /etc/nginx/nginx.conf
COPY --chmod=0644 index.html control.js vk_readonly.py vk_control.py vk_bridge.py legacy_test_status.py attachment_preview.py attachment_preview.js attachment_stage.py document_selection_tracker.js document_entry.js bidi_document_tracker.py document_recovery.py recovery_job.py browser_gate.py recovery_ledger.py recovery_owner.py document_intake.py fixture_intake_handoff.py send_journal.py send_coordinator.py history_scan.js fixture_send_dom.js bidi_fixture_text.py conversation_evidence.js live_text_dom.js live_text.py recipient_search.py recipient_search.js contacts_book.py /opt/trc-vk/
RUN chmod 0755 /opt/trc-vk && chmod 0644 /opt/trc-vk/index.html /opt/trc-vk/control.js /opt/trc-vk/vk_readonly.py /opt/trc-vk/vk_control.py /opt/trc-vk/vk_bridge.py && runuser -u browser -- test -r /opt/trc-vk/vk_control.py && runuser -u www-data -- test -r /opt/trc-vk/index.html
COPY run.sh /usr/local/bin/trc-vk-run
RUN chmod 0755 /usr/local/bin/trc-vk-run
CMD ["/usr/local/bin/trc-vk-run"]

