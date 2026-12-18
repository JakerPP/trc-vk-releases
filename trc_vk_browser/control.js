'use strict';

function readingSummary(action, data) {
  const supported = ['status','owner_text_preflight','owner_structured_history','owner_send_text','owner_send_status','owner_find_dialog','owner_recipient_details','owner_inspect_candidate','owner_inspect_local_candidate','owner_contact_lookup','owner_contact_save','owner_contact_open','check_marker','read_visible_dialog','read_history','search_history','current_dialog','inspect_sent_marker','inspect_dialog','read_vk_search_results','read_vk_search_candidates','list_visible_dialogs','owner_test_status','inspect_attachment','document_job_status','document_job_cancel'];
  if (!supported.includes(action)) return '';
  if (action === 'owner_send_text' || action === 'owner_send_status') {
    if(!data||data.automatic_retry_allowed!==false||data.delivery_confirmed!==false)return 'Результат не подтверждён. Не повторяйте отправку; проверьте журнал.';
    if(data.state==='observed'&&data.history_observed===true)return 'Сообщение обнаружено в исходящей истории. Доставка сервером отдельно не подтверждена. Повтор запрещён.';
    if(['attempting','uncertain','attempting_or_terminal'].includes(data.state)||data.clicked===null||data.click_invoked===true)return 'Результат неоднозначен. Повтор запрещён; проверьте историю VK и статус операции.';
    if(data.state==='prepared')return 'Операция подготовлена, подтверждённой попытки отправки нет.';
    return 'Отправка не подтверждена. Проверьте код ошибки, журнал и черновик; не повторяйте автоматически.';
  }
  if(data&&['owner_find_dialog','owner_recipient_details','owner_inspect_candidate','owner_inspect_local_candidate'].includes(action)&&['candidate_set_unstable','candidate_set_changed'].includes(data.error))return 'Список совпадений изменился. Открытие остановлено; найдено: '+(Number.isInteger(data.exact_count)?data.exact_count:'неизвестно')+'. Отправка не выполнялась.';
  if(action==='owner_find_dialog'){
    if(data?.error==='recency_tied')return 'В нескольких чатах последние сообщения пришли в одно время. Выберите контакт вручную.';
    if(['recency_unverified','ambiguous_recipient'].includes(data?.error))return 'Не удалось сравнить последние сообщения во всех чатах. Диалог не выбран.';
    if(data?.ok===true&&data.scope==='owner_dialog_opened_only'&&data.selection_rule==='latest_verified_message'&&data.send_authorized===false)
      return 'Открыт чат с самой свежей перепиской. Последнее сообщение '+data.last_message_at+'. Сравнено чатов — '+data.compared_count+'. Отправка не выполнялась.';
  }
  if (!data || typeof data !== 'object' || data.ok !== true) return 'Проверка не подтверждена. Подробности в JSON ниже.';
  if(['owner_inspect_candidate','owner_inspect_local_candidate'].includes(action))return data.scope==='owner_candidate_inspection_only'?'Диалог открыт только для проверки. Видимых сообщений: '+data.visible_message_count+'. Отправка не выполнялась.':'Проверка кандидата не подтверждена.';
  if(action==='owner_recipient_details')return data.scope==='recipient_choices_only'?'Кандидаты: '+data.candidates.length+(data.local_boundary_verified===true?' (локальные совпадения: '+data.local_exact_count+')':'')+'. Проверьте имя, аватар и последние сообщения.':'Данные кандидатов не подтверждены.';
  if(action==='owner_contact_open')return data.scope==='owner_saved_contact_opened_only'?'Сохранённый контакт открыт, профиль совпал. Отправка не выполнялась.':'Сохранённый диалог не подтверждён.';
  if(action==='owner_contact_lookup'||action==='owner_contact_save')return 'Локальная адресная книга: '+(data.scope==='owner_contact_book_only'?'запись подтверждена':'результат не подтверждён');
  if(action==='owner_find_dialog')return data.scope==='owner_dialog_opened_only'&&data.send_authorized===false?'Диалог открыт. Профиль получателя ещё нужно подтвердить перед отправкой.':'Поиск не подтверждён.';
  if (action === 'owner_text_preflight') return data.scope==='owner_text_preflight_only'&&data.send_authorized===false&&data.account_profile_matches===true&&data.recipient_profile_matches===true ? 'Профили совпали. Черновик пуст: '+(data.draft_empty?'да':'нет')+'. Совпадение в истории: '+(data.duplicate_visible?'есть':'нет')+'. Вложение: '+(data.attachment_present?'есть':'нет')+'. Отправка не выполнялась.' : 'Условия отправки не подтверждены.';
  if (action === 'owner_structured_history') return data.scope==='structured_visible_history_only'&&Array.isArray(data.messages)&&data.complete===false ? 'Прочитано видимых сообщений: '+data.messages.length+'. Полная история и принадлежность аккаунта не подтверждены.' : 'История не подтверждена.';
  if (action === 'document_job_status' || action === 'document_job_cancel') {
    if (data.scope !== 'owner_document_job_metadata_only' || data.send_authorized !== false || data.automatic_replay_allowed !== false) return 'Статус операции не подтверждён.';
    if (data.state === 'running') return 'Операция выполняется. Отправка сообщения не разрешена.';
    if (data.state === 'cancel_requested') return 'Запрошена отмена. Уже начатое действие может завершиться; дождитесь итогового статуса.';
    if (data.state === 'uncertain') return 'Результат операции не подтверждён. Автоматическое возобновление запрещено.';
    const r=data.result;
    if (data.state !== 'finished' || !r || !Number.isInteger(r.attempts) || r.attempts < 0 || r.attempts > 3 || r.send_authorized !== false || r.delivery_confirmed !== false || r.automatic_replay_allowed !== false) return 'Статус операции не подтверждён.';
    const states={ui_ready:'Вложение было готово по интерфейсу.',cancelled:'Дальнейшие попытки остановлены.',uncertain:'Результат неизвестен.',unverified:'Состояние не подтверждено.',browser_busy:'Браузер был занят.',retry_limit:'Лимит попыток исчерпан.',loading:'Загрузка ещё выполнялась.',loading_timeout:'Время ожидания истекло.',selection_timeout:'Выбор файла не подтверждён.',previous_plan_reserved:'Повторный запуск заблокирован.',not_authorized:'Нет разрешения.',unsafe_storage:'Хранилище не подтверждено.',unsafe_lock:'Блокировка не подтверждена.'};
    if (!Object.hasOwn(states,r.state)) return 'Статус операции не подтверждён.';
    return states[r.state] + ' Попыток Retry: ' + r.attempts + '. Это сохранённый результат, не текущее состояние VK; доставка не подтверждена.';
  }
  if (action === 'inspect_attachment') {
    if (data.scope !== 'live_attachment_preview_only' || data.send_authorized !== false || data.upload_integrity_verified !== false || data.delivery_confirmed !== false) return 'Состояние вложения не подтверждено.';
    const messages = {absent:'Вложение отсутствует.',loading:'Загрузка продолжается.',failed:'VK показывает ошибку загрузки.',ui_ready:'Интерфейс показывает готовность вложения.',unverified:'Состояние неоднозначно.'};
    return (messages[data.state] || 'Состояние вложения не подтверждено.') + ' Отправка не выполнялась; целостность на сервере не подтверждена.';
  }
  if (action === 'owner_test_status') return data.scope === 'legacy_single_journal_record_only' && data.automatic_retry_allowed === false && data.delivery_confirmed === false ? 'Сохранённый статус предыдущей операции. Доставка не подтверждена. Повтор запрещён.' : 'Запись журнала не подтверждена.';
  if (action === 'status') {
    const valid = Number.isInteger(data.messenger_tabs) && data.messenger_tabs >= 0;
    const tabs = valid ? data.messenger_tabs : null;
    const login = data.login_verified === true ? 'Авторизация подтверждена проверкой.' : 'Авторизация не подтверждена проверкой.';
    return 'Ответ Firefox получен. Вкладки VK: ' + (tabs === null ? 'неизвестно' : tabs) + '. ' +
      (tabs === 0 ? 'Откройте VK в Firefox. ' : tabs > 1 ? 'Для проверки нужен один открытый диалог VK. ' : '') + login;
  }
  if (action === 'list_visible_dialogs') {
    if (!['visible_dialog_links_only','visible_dialog_row_candidates_only'].includes(data.scope) || data.complete !== false || !Array.isArray(data.dialogs) || !data.dialogs.every(row => row && ['visible','ambiguous','not_observed'].includes(row.unread))) return 'Список диалогов не подтверждён.';
    const unread = data.dialogs.filter(row => row.unread === 'visible').length;
    return (data.scope === 'visible_dialog_row_candidates_only' ? 'Видимых строк-кандидатов (адреса не подтверждены): ' : 'Видимых проверенных ссылок: ') + data.dialogs.length + '. С явным признаком непрочитанного: ' + unread + '. Остальные не подтверждены. Это не полный список VK.';
  }
  if (action === 'current_dialog') return data.scope === 'verified_dialog_identity' && typeof data.conversation === 'string' && data.conversation.trim() ? 'Открытый диалог определён. Название в JSON ниже.' : 'Диалог не подтверждён.';
  if (action === 'inspect_sent_marker') return data.scope === 'owner_test_message_structure_only' && data.marker_unique === true ? 'Структура уникального видимого сообщения обнаружена. Принадлежность операции и доставка не подтверждены.' : 'Структура сообщения не подтверждена.';
  if (action === 'inspect_dialog') {
    if (data.scope !== 'verified_dialog_ui_only' || !['visible','ambiguous','not_observed'].includes(data.unread)) return 'Признаки непрочитанных сообщений не подтверждены.';
    const count = Number.isInteger(data.unread_count) && data.unread_count > 0 ? data.unread_count : null;
    if (data.unread === 'visible') return 'Видимый признак непрочитанных сообщений найден. ' + (count === null ? 'Количество не подтверждено.' : 'Отображаемое количество: ' + count + '.') + ' Это не общий счётчик VK.';
    return data.unread === 'ambiguous' ? 'Признак непрочитанных сообщений неоднозначен.' : 'В видимой области признак непрочитанных сообщений не обнаружен; это не означает, что их нет.';
  }
  if (action === 'read_vk_search_candidates' || action === 'read_vk_search_results') {
    const candidates = action === 'read_vk_search_candidates';
    const items = candidates ? data.candidates : data.matches;
    if (data.scope !== (candidates ? 'visible_vk_local_search_candidates' : 'visible_vk_search_dialog_links') || !Array.isArray(items) || !items.every(x => x && typeof x.conversation === 'string' && x.conversation.trim() && (candidates || typeof x.dialog_url === 'string'))) return 'Результаты поиска не подтверждены.';
    return (candidates ? 'Видимых кандидатов поиска: ' : 'Проверенных видимых ссылок на диалоги: ') + items.length + '. ' + (candidates ? 'Адреса диалогов не определены. ' : '') + 'Это не полный список диалогов.';
  }
  if (action === 'check_marker') {
    if (data.scope !== 'visible_message_log_only') return 'Область чтения не подтверждена.';
    if (data.marker_present === true) return 'Контрольный текст найден в видимой истории. Это результат чтения, а не подтверждение доставки или конкретной операции.';
    if (data.marker_present === false) return 'Контрольный текст не найден в видимой истории. Полная история не проверена.';
    return 'Наличие контрольного текста не подтверждено.';
  }
  if (action === 'read_visible_dialog') return data.scope === 'visible_message_log_only' && typeof data.visible_text === 'string' ? 'Прочитана видимая часть диалога. Полная история не проверена.' : 'Область чтения не подтверждена.';
  if (data.scope !== 'scrolled_visible_message_log_only') return 'Область чтения не подтверждена.';
  if (action === 'read_history' && Array.isArray(data.pages) && data.pages.every(p => typeof p === 'string')) return 'Прочитано областей истории: ' + data.pages.length + '. Полная история не гарантирована.';
  if (action === 'search_history' && Array.isArray(data.matches) && Number.isInteger(data.pages_scanned) && data.pages_scanned >= 0) return 'Совпадений в прочитанных областях: ' + data.matches.length + '. Областей проверено: ' + data.pages_scanned + '. Полная история не проверена.';
  return 'Формат результата чтения не подтверждён.';
}

if (typeof module !== 'undefined' && module.exports) module.exports = {readingSummary};
if (typeof window !== 'undefined' && typeof document !== 'undefined') {
const page = new URL('.', window.location.href);
const vnc = new URL('vnc.html', page);
vnc.search = new URLSearchParams({
  autoconnect: 'true', resize: 'scale', path: page.pathname.slice(1) + 'websockify'
});
document.getElementById('open-browser').href = vnc.href;
const result = document.getElementById('result');
const form = document.getElementById('dialog');
const summary = document.getElementById('reading-summary');
const buttons = document.querySelectorAll('button');
let intakeReceipt=null;
let intakeBusy=false;
const discardDocument=document.getElementById('discard-document');
const intakeStatus=document.getElementById('document-intake-status');


async function command(request) {
  summary.textContent = '';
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
    result.textContent = JSON.stringify(data, null, 2);
    const choices=document.getElementById('recipient-choices');
    if(choices){
      choices.replaceChildren();
      if(request.action==='owner_recipient_details'&&data.ok===true&&data.scope==='recipient_choices_only'&&data.send_authorized===false&&Array.isArray(data.candidates)){
        data.candidates.forEach((candidate,i)=>{
          const card=document.createElement('div');
          const title=document.createElement('strong');
          title.textContent=(i+1)+'. '+candidate.conversation+(data.preferred_index===i?' — последняя подтверждённая переписка':'');
          card.append(title);
          if(typeof candidate.avatar_url==='string'){
            try{const u=new URL(candidate.avatar_url);if(u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&/^(?:[a-z0-9-]+\.)*(?:userapi\.com|vkuserphoto\.ru|vk-cdn\.net)$/.test(u.hostname)){
              const img=document.createElement('img');img.src=u.href;img.alt='Аватар';img.width=64;img.height=64;img.referrerPolicy='no-referrer';card.append(img);
            }}catch{}
          }
          const details=document.createElement('p');
          details.textContent='VK ID: '+(candidate.profile_path||'не подтверждён')+'; последнее сообщение: '+(candidate.last_message_at||'не подтверждено');
          card.append(details);
          if(candidate.visible===true&&typeof candidate.profile_path==='string'&&typeof candidate.dialog_url==='string'){
            const select=document.createElement('button');select.type='button';select.textContent='Выбрать контакт';
            select.addEventListener('click',()=>{
              const book=document.getElementById('contact-book');
              if(!book)return;
              book.elements.alias.value=request.conversation;
              book.elements.recipient_profile.value=candidate.profile_path;
              book.elements.conversation.value=candidate.conversation;
              book.elements.dialog_url.value=candidate.dialog_url;
              book.elements.confirmed.checked=false;
              book.scrollIntoView({block:'nearest'});
            });
            card.append(select);
          }
          choices.append(card);
        });
      }
    }
    summary.textContent = response.ok ? readingSummary(request.action, data) : 'Home Assistant вернул HTTP ' + response.status + '. Проверка не подтверждена.';
  } catch {
    result.textContent = 'Не удалось получить ответ от Home Assistant.';
  } finally {
    buttons.forEach(button => { button.disabled = false; });
    discardDocument.disabled=!intakeReceipt||intakeBusy;
  }
}


async function intakeRequest(request) {
  const response=await fetch(new URL('control/document',page),{
    method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'Content-Type':'application/json','X-TRC-Control':'1'},body:JSON.stringify(request)
  });
  if(!response.ok)throw Error('intake_http');
  return response.json();
}
document.getElementById('document-intake').addEventListener('submit',async event=>{
  event.preventDefault();
  if(intakeBusy||intakeReceipt)return;
  const f=new FormData(event.currentTarget),file=f.get('document');
  const conversation=f.get('conversation').trim(),dialog_url=f.get('dialog_url').trim();
  if(!f.get('confirmed')||!file||!file.size||file.size>5*1024*1024||!crypto.subtle){
    intakeStatus.textContent='Нужен подтверждённый файл до 5 MiB и защищённый контекст HTTPS для SHA-256.';return;
  }
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$/.test(file.name)||file.name.includes('..')||!/\.(pdf|txt)$/.test(file.name)||!/^https:\/\/(?:vk\.ru|vk\.com)\/im\/convo\/[0-9]{1,20}$/.test(dialog_url)){
    intakeStatus.textContent='Проверьте имя файла и точный адрес диалога.';return;
  }
  if(!window.confirm('Проверить в HA файл '+file.name+' ('+file.size+' байт), диалог '+conversation+'? В VK файл не передаётся.'))return;
  intakeBusy=true;buttons.forEach(button=>{button.disabled=true;});
  try{
    const bytes=new Uint8Array(await file.arrayBuffer());
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
    let binary='';
    for(let offset=0;offset<bytes.length;offset+=16384)binary+=String.fromCharCode(...bytes.subarray(offset,offset+16384));
    const data=await intakeRequest({action:'prepare_document',conversation,dialog_url,filename:file.name,size:file.size,sha256:digest,base64:btoa(binary),confirmed:true});
    if(data.ok!==true||data.scope!=='owner_local_document_intake_only'||data.state!=='prepared'||data.sha256!==digest||data.size!==file.size||data.send_authorized!==false||data.vk_upload_authorized!==false||typeof data.receipt!=='string'||!/^[0-9a-f]{32}$/.test(data.receipt))throw Error('intake_unverified');
    intakeReceipt=data.receipt;
    intakeStatus.textContent='Файл проверен в HA. VK не получил файл. Срок подготовки — 120 секунд.';
    const bound=intakeReceipt;
    window.setTimeout(()=>{if(intakeReceipt===bound){intakeReceipt=null;discardDocument.disabled=true;intakeStatus.textContent='Срок подготовки истёк.';}},120000);
  }catch{intakeStatus.textContent='Подготовка не подтверждена. Не повторяйте автоматически; возможная подготовка истечёт через 120 секунд.';}
  finally{intakeBusy=false;buttons.forEach(button=>{button.disabled=false;});discardDocument.disabled=!intakeReceipt;}
});
discardDocument.addEventListener('click',async()=>{
  if(intakeBusy||!intakeReceipt)return;
  intakeBusy=true;buttons.forEach(button=>{button.disabled=true;});
  try{
    const data=await intakeRequest({action:'discard_document',receipt:intakeReceipt});
    if(data.ok!==true||data.state!=='discarded'||data.send_authorized!==false||data.vk_upload_authorized!==false)throw Error('discard_unverified');
    intakeReceipt=null;intakeStatus.textContent='Подготовка отменена.';
  }catch{intakeStatus.textContent='Отмена не подтверждена. Подготовка автоматически истечёт.';}
  finally{intakeBusy=false;buttons.forEach(button=>{button.disabled=false;});discardDocument.disabled=!intakeReceipt;}
});

document.getElementById('status').addEventListener('click', () => command({ action: 'status' }));
document.getElementById('list-dialogs').addEventListener('click', () => command({action:'list_visible_dialogs'}));
document.getElementById('legacy-status').addEventListener('click', () => command({action:'owner_test_status'}));
document.getElementById('document-job').addEventListener('submit', event => {
  event.preventDefault();
  const operation_id=new FormData(event.currentTarget).get('operation_id').trim();
  if (!/^[A-Za-z0-9_-]{16,128}$/.test(operation_id)) return;
  const action=event.submitter?.value==='cancel'?'document_job_cancel':'document_job_status';
  command({action,operation_id});
});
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
  } else if (action === 'structured') {
    request.action = 'owner_structured_history';
  } else if (action === 'inspect') {
    request.action = 'inspect_dialog';
  } else if (action === 'attachment') {
    request.action = 'inspect_attachment';
    request.filename = fields.get('filename').trim();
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

document.getElementById('text-preflight')?.addEventListener('submit', event => {
  event.preventDefault();
  const f=new FormData(event.currentTarget);
  if(!f.get('confirmed'))return;
  const action=event.submitter?.value==='send'?'owner_send_text':'owner_text_preflight';
  const request={action,operation_id:f.get('operation_id').trim(),conversation:f.get('conversation').trim(),dialog_url:f.get('dialog_url').trim(),text:f.get('text'),owner_profile:f.get('owner_profile').trim(),recipient_profile:f.get('recipient_profile').trim(),confirmed:true};
  if(new TextEncoder().encode(JSON.stringify(request)).length>2048||new TextEncoder().encode(request.text).length>1000){summary.textContent='Текст слишком длинный для одной операции.';return;}
  if(action==='owner_send_text'&&!window.confirm('Отправить одно сообщение в VK?\nПолучатель: '+request.conversation+'\nПрофиль: '+request.recipient_profile+'\nТекст: '+request.text+'\nОперация: '+request.operation_id+'\nНе повторяйте при неопределённом результате.'))return;
  command(request);
});

document.getElementById('text-send-status')?.addEventListener('submit',event=>{
  event.preventDefault();
  const operation_id=new FormData(event.currentTarget).get('operation_id').trim();
  if(/^[A-Za-z0-9_-]{16,128}$/.test(operation_id))command({action:'owner_send_status',operation_id});
});
document.getElementById('find-dialog')?.addEventListener('submit',event=>{
  event.preventDefault();
  const f=new FormData(event.currentTarget);
  command({action:event.submitter?.value==='details'?'owner_recipient_details':'owner_find_dialog',query:f.get('query').trim(),conversation:f.get('conversation').trim()});
});
document.getElementById('candidate-inspect')?.addEventListener('submit',event=>{
  event.preventDefault();
  const f=new FormData(event.currentTarget),candidate_index=Number(f.get('candidate_number'))-1,expected_count=Number(f.get('expected_count'));
  if(!Number.isInteger(candidate_index)||!Number.isInteger(expected_count)||candidate_index<0||candidate_index>=expected_count||expected_count>10)return;
  command({action:event.submitter?.value==='local'?'owner_inspect_local_candidate':'owner_inspect_candidate',query:f.get('query').trim(),conversation:f.get('conversation').trim(),candidate_index,expected_count});
});
document.getElementById('contact-book')?.addEventListener('submit',event=>{
  event.preventDefault();
  const f=new FormData(event.currentTarget),choice=event.submitter?.value;
  const request={action:choice==='save'?'owner_contact_save':choice==='open'?'owner_contact_open':'owner_contact_lookup',owner_profile:f.get('owner_profile').trim(),alias:f.get('alias').trim()};
  if(choice==='save'){
    if(!f.get('confirmed')){summary.textContent='Подтвердите выбранный VK ID.';return;}
    Object.assign(request,{recipient_profile:f.get('recipient_profile').trim(),conversation:f.get('conversation').trim(),dialog_url:f.get('dialog_url').trim(),confirmed:true});
    if(!window.confirm('Сохранить выбранный профиль '+request.recipient_profile+' как '+request.alias+'?'))return;
  }
  command(request);
});
document.getElementById('vk-search').addEventListener('submit', (event) => {
  event.preventDefault();
  const choice = event.submitter?.value;
  const action = choice === 'results' ? 'read_vk_search_results' : choice === 'candidates' ? 'read_vk_search_candidates' : 'prepare_vk_search';
  command({ action, query: new FormData(event.currentTarget).get('query').trim() });
});

}
