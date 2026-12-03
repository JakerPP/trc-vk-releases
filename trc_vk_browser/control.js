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

async function command(request) {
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
    result.textContent = JSON.stringify(await response.json(), null, 2);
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
