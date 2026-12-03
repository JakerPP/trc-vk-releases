'use strict';

const page = new URL('.', window.location.href);
const vnc = new URL('vnc.html', page);
vnc.search = new URLSearchParams({
  autoconnect: 'true', resize: 'scale', path: page.pathname.slice(1) + 'websockify'
});
document.getElementById('open-browser').href = vnc.href;
const result = document.getElementById('result');
const form = document.getElementById('dialog');
const buttons = document.querySelectorAll('button');

let pendingTest = null;
function clearTest() {
  pendingTest = null;
  document.getElementById("owner-test-confirmation").hidden = true;
  document.getElementById("owner-test-consent").checked = false;
}

async function command(request) {
  clearTest();
  result.textContent = 'Проверяю…';
  buttons.forEach(button => { button.disabled = true; });
  try {
    const response = await fetch(new URL('control/command', page), {
      method: 'POST',
      credentials: 'same-origin',
      cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-TRC-Control': '1' },
      body: JSON.stringify(request)
    });
    const data = await response.json();
    if (request.action === "owner_test_preview" && data.ok === true) {
      const {confirmation, conversation, dialog_url, text} = data;
      if (typeof confirmation !== "string" || conversation !== "Избранное" || text !== "TRC VK TEST 002" || dialog_url !== "https://vk.ru/im/convo/55747495?entrypoint=list_all") {
        result.textContent = "Проверка тестового получателя не пройдена.";
        return;
      }
      pendingTest = confirmation;
      document.getElementById("owner-test-details").textContent = `${conversation}\n${dialog_url}\n${text}`;
      document.getElementById("owner-test-confirmation").hidden = false;
      result.textContent = "Проверено. Сообщение ещё не отправлено. Подтверждение действует 5 минут.";
      return;
    }
    result.textContent = JSON.stringify(data, null, 2);
  } catch {
    result.textContent = 'Не удалось получить ответ от Home Assistant.';
  } finally {
    buttons.forEach(button => { button.disabled = false; });
  }
}

document.getElementById('status').addEventListener('click', () => command({ action: 'status' }));
document.getElementById('diagnose').addEventListener('click', () => command({ action: 'diagnose_ui' }));
document.getElementById('current-dialog').addEventListener('click', () => command({ action: 'current_dialog' }));
form.addEventListener('submit', (event) => {
  event.preventDefault();
  const fields = new FormData(form);
  const marker = fields.get('marker').trim();
  const request = {
    action: marker ? 'check_marker' : 'read_visible_dialog',
    conversation: fields.get('conversation').trim(),
    dialog_url: fields.get('dialog_url').trim()
  };
  const action = event.submitter?.value;
  if (action === 'open') {
    request.action = 'open_dialog';
  } else if (action === 'inspect') {
    request.action = 'inspect_dialog';
  } else if (action === 'inspect-receipt') {
    request.action = 'inspect_sent_marker';
    request.text = fields.get('draft');
  } else if (action === 'inspect-send') {
    request.action = 'inspect_send_button';
    request.text = fields.get('draft');
  } else if (action === 'draft') {
    request.action = 'prepare_draft';
    request.text = fields.get('draft');
  } else if (action === 'history' || action === 'search') {
    request.action = action === 'search' ? 'search_history' : 'read_history';
    request.pages = Number(fields.get('pages'));
    if (action === 'search') request.query = fields.get('query').trim();
  } else if (marker) {
    request.marker = marker;
  }
  command(request);
});

document.getElementById('vk-search').addEventListener('submit', (event) => {
  event.preventDefault();
  const action = event.submitter?.value === 'results' ? 'read_vk_search_results' : 'prepare_vk_search';
  command({ action, query: new FormData(event.currentTarget).get('query').trim() });
});

document.getElementById("owner-test-preview").addEventListener("click", () => command({action:"owner_test_preview"}));
document.getElementById("owner-test-status").addEventListener("click", () => command({action:"owner_test_status"}));

document.getElementById("owner-test-cancel").addEventListener("click", () => { clearTest(); result.textContent = "Отменено. Сообщение не отправлено."; });
document.getElementById("owner-test-submit").addEventListener("click", () => {
  if (!pendingTest || !document.getElementById("owner-test-consent").checked) { result.textContent = "Сначала подтвердите условия теста."; return; }
  const confirmation = pendingTest;
  command({action:"owner_test_submit", confirmation});
});
