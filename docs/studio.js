'use strict';

const $ = id => document.getElementById(id);
const local = document.documentElement.dataset.mode === 'local';
const github = 'https://github.com/andxsexai/ANDXGAME';
const paths = {
  down: 'm6 9 6 6 6-6',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4.3 2.7Q12 12.4 12 14m0 3h.01',
  plus: 'M5 12h14M12 5v14',
  cpu: 'M6 5h12q1 0 1 1v12q0 1-1 1H6q-1 0-1-1V6q0-1 1-1M9 5V2m6 3V2M9 22v-3m6 3v-3M5 9H2m3 6H2m20-6h-3m3 6h-3M9 9h6v6H9z',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.5',
  expand: 'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5',
  image: 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M3 17l5-5 4 4 4-5 5 5M10 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
  palette: 'M12 3a9 9 0 1 0 0 18c5 0-1-6 4-6h1a4 4 0 0 0 4-4c0-4-4-8-9-8M7.5 11h.2M10 7.5h.2M15 8h.2M17 11h.2',
  sliders: 'M4 7h3m5 0h8M4 17h8m5 0h3M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0m5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  spark: 'M10 5q.7 8 8 8-7.3.8-8 9-.8-8.2-8-9 7.2-.5 8-8zM18 2v6m-3-3h6m-2 12v4m-2-2h4',
  x: 'M6 6l12 12M6 18 18 6',
  user: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  external: 'M6 18 18 6M6 6h12v12',
  folder: 'M3 7V5q0-1 1-1h5l3 3h8q1 0 1 1v10q0 2-2 2H5q-2 0-2-2V7zm0 3h18',
  up: 'M12 20V4m-6 6 6-6 6 6', lower: 'M12 4v16m-6-6 6 6 6-6',
  bin: 'M4 6h16M9 6V3h6v3m-9 0 1 15h10l1-15m-8 4v7m4-7v7',
  check: 'M4 12l5 5L20 6',
  more: 'M5 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0m7.8 0a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0m7.8 0a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0',
  play: 'M6 4v16l14-8z', stop: 'M5 5h14v14H5z',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
};
const icon = key => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + paths[key] + '"/></svg>';
document.querySelectorAll('[data-icon]').forEach(node => node.innerHTML = icon(node.dataset.icon));
const esc = value => String(value).replace(/[&<>"']/g, char => '&#' + char.charCodeAt(0) + ';');
const number = n => String(n).padStart(2, '0');
const styles = {
  cinema: ['Кино', 'Атмосферный свет, глубина резкости'],
  natural: ['Реализм', 'Естественные цвета и дневной свет'],
  noir: ['Нуар', 'Чёрно-белый кадр и глубокие тени'],
  neon: ['Неон', 'Яркие блики и холодный свет'],
  film: ['Плёнка', 'Тёплый свет и фактура 35 мм'],
  none: ['Без стиля', 'Только ваше описание'],
};
const demo = {
  id: 'demo', title: 'За горизонтом', scenes: [
    {id: 'eclipse', title: 'Затмение', video: 'example', style: 'cinema', prompt: 'Камера медленно приближается к путнику. Ветер колышет плащ, по воде расходится рябь. Фиолетовое кольцо мерцает в отражении.'},
    {id: 'orbit', title: 'Орбита', style: 'neon', prompt: 'Камера плавно поднимается к далёкой планете. Холодный свет скользит по скалам, над водой плывёт туман.'},
    {id: 'sunset', title: 'Закат', style: 'film', prompt: 'Солнце медленно опускается за горы. Путник делает шаг вперёд, ветер развевает края плаща.'}
  ]
};
let state = {}, project = demo, scene = demo.scenes[0], showingFilm = false;
let timer, toastTimer, lastMedia, refreshing = 0, pending = false;
const drafts = new Map();
const busy = s => ['queued', 'waiting', 'running', 'stopping'].includes(s?.status);
const sample = () => project === demo;
const photo = s => sample() ? s.id + '.webp' : '/media/' + s.id + '.png';
const movie = s => sample() ? 'eclipse.mp4' : '/media/' + s.id + '.mp4?v=' + s.video;
const index = s => project.scenes.indexOf(s) + 1;
const choice = (action, symbol, label, detail = '') =>
  '<button class="choice" data-action="' + action + '">' + icon(symbol) +
  '<span class="truncate">' + esc(label) + (detail ? '<small>' + esc(detail) + '</small>' : '') + '</span></button>';

function toast(message) {
  clearTimeout(toastTimer);
  $('toast').textContent = message;
  $('toast').hidden = false;
  toastTimer = setTimeout(() => $('toast').hidden = true, 4600);
}
function report(error) {
  const message = error.message || 'Ошибка соединения с локальной студией.';
  if ($('modal').open) $('error').textContent = message;
  else toast(message);
}
function invoke(fn) {
  return (...args) => Promise.resolve().then(() => fn(...args)).catch(report);
}
function modal(title, content, actions = {}) {
  $('modalTitle').textContent = title;
  $('content').innerHTML = content;
  $('error').textContent = '';
  $('content').onclick = invoke(event => {
    const target = event.target.closest('[data-action]');
    if (target && !target.disabled) return actions[target.dataset.action]?.(target);
  });
  if (!$('modal').open) $('modal').showModal();
  $('modal').scrollTop = 0;
}
const closeModal = () => $('modal').close();
$('close').onclick = closeModal;
$('modal').onclick = e => {
  const box = $('modal').getBoundingClientRect();
  if (e.target === $('modal') && (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)) closeModal();
};

async function api(action, data) {
  if (!local) throw new Error('Для этого нужна локальная студия.');
  const options = {cache: 'no-store'};
  if (data !== undefined) {
    const binary = data instanceof Blob;
    options.method = 'POST';
    options.headers = {'X-Studio':'1', 'Content-Type':binary ? 'application/octet-stream' : 'application/json'};
    options.body = binary ? data : JSON.stringify(data);
  }
  let response;
  try { response = await fetch('/api/' + action, options); }
  catch { throw new Error('Нет связи со студией. Проверьте, запущен ли Start.command.'); }
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && state.user) {
      reset();
      auth();
    }
    throw new Error(result.error || 'Сервер отклонил запрос.');
  }
  return result;
}
function reset() {
  refreshing++;
  clearTimeout(timer);
  drafts.clear();
  state = {};
  project = demo;
  select(demo.scenes[0]);
}
async function refresh(pid, sid) {
  const counter = ++refreshing;
  const data = await api('state');
  if (counter !== refreshing) return;
  if (!data.user) { reset(); return; }
  state = data;
  const prev = scene;
  const prevPid = project?.id;
  project = data.projects.find(p => p.id === (pid ?? prevPid)) || data.projects[0] ||
    {id:'', title:'Новый проект', scenes:[]};
  const next = project.scenes.find(s => s.id === (sid ?? prev?.id)) || project.scenes[0];
  const changed = next?.id !== prev?.id || prevPid !== project.id;
  if (changed || next?.video !== prev?.video || (busy(next) && !busy(prev))) showingFilm = !!next?.video && !busy(next);
  scene = next;
  draw(changed);
}
function select(next) {
  scene = next;
  showingFilm = !sample() && !!scene?.video && !busy(scene);
  draw(true);
}
function rail() {
  $('count').textContent = project.scenes.length + ' / 10';
  $('add').disabled = project.scenes.length >= 10 || pending;
  $('scenes').innerHTML = project.scenes.map(s => {
    const n = number(index(s));
    const badge = busy(s) ? 'clock' : s.status === 'failed' ? 'info' : s.video ? 'play' : '';
    return '<div class="tile' + (s === scene ? ' current' : '') + '">' +
      '<button data-id="' + s.id + '" aria-label="Сцена ' + n + '" aria-pressed="' + (s === scene) + '">' +
      '<img alt="" src="' + photo(s) + '"><small>' + n + '</small><strong>' +
      esc(s.title || (busy(s) ? 'В работе' : s.video ? 'Видео' : 'Кадр')) + '</strong>' +
      (badge ? '<span class="state">' + icon(badge) + '</span>' : '') + '</button>' +
      (sample() ? '' : '<button class="icon" data-menu="' + s.id + '" aria-label="Действия со сценой ' + n + '">' + icon('more') + '</button>') +
      '</div>';
  }).join('');
}
function draw(changed = false) {
  $('title').textContent = project.title;
  $('sample').hidden = !sample();
  $('profile').innerHTML = state.user ? icon('user') + '<span class="truncate">' + esc(state.user) + '</span>' + (state.requests.length ? '<b class="dot"></b>' : '') :
    local ? icon('user') + 'Войти' : 'Как запустить' + icon('external');
  $('connection').textContent = !local ? 'Демопроект' : !state.user ? 'Локальная студия' :
    !state.ready ? 'Нет модели' : state.free < state.minimum ? 'Свободно ' + state.free + ' ГиБ' : 'На этом Mac';
  $('export').disabled = !scene || pending;
  $('profile').disabled = $('projects').disabled = $('pick').disabled = $('example').disabled = pending;
  $('empty').hidden = !!scene;
  $('composer').hidden = !scene;
  document.querySelector('.overlay').hidden = !scene;
  $('job').hidden = !busy(scene);
  rail();
  if (!scene) {
    $('media').replaceChildren();
    lastMedia = null;
    return;
  }
  const current = drafts.get(scene.id) || scene;
  if (changed) {
    $('prompt').value = current.prompt;
    $('saved').textContent = '';
    $('scenes').querySelector('.current')?.scrollIntoView({block:'nearest',inline:'nearest'});
  }
  $('style').querySelector('span').textContent = styles[current.style][0];
  $('style').disabled = $('prompt').disabled = busy(scene) || pending;
  $('animate').disabled = pending || scene.status === 'stopping';
  $('animate').innerHTML = busy(scene) ? icon('stop') + (scene.status === 'stopping' ? 'Остановка…' : 'Остановить') : icon('spark') + 'Оживить видео';
  $('notice').textContent = scene.status === 'failed' ? scene.error :
    scene.status === 'cancelled' ? 'Генерация остановлена.' :
    !sample() && scene.video && !busy(scene) && (current.prompt !== scene.rendered_prompt || current.style !== scene.rendered_style) ? 'Показано видео из предыдущей версии сцены.' : '';
  $('notice').hidden = !$('notice').textContent;
  if (busy(scene)) {
    const seconds = Math.max(0, Math.floor(state.now - scene.started));
    const job = scene.status === 'waiting' ? 'Ждём место · ' + state.free + ' / ' + state.minimum + ' ГиБ' :
      scene.status === 'queued' ? 'В очереди · ' + scene.place :
      scene.status === 'stopping' ? 'Остановка…' : 'Генерация · ' + number(Math.floor(seconds / 60)) + ':' + number(seconds % 60);
    $('job').innerHTML = '<i class="spin"></i>' + job;
  }
  drawMedia();
}
function drawMedia() {
  const isVideo = showingFilm && scene.video;
  const src = isVideo ? movie(scene) : photo(scene);
  $('label').innerHTML = icon(isVideo ? 'play' : 'image') + (isVideo ? 'Видео ' : 'Кадр ') + number(index(scene));
  $('switch').hidden = !scene.video || busy(scene);
  $('switch').innerHTML = isVideo ? icon('image') + 'Кадр' : icon('play') + (sample() ? 'Смотреть пример' : 'Видео');
  if (src === lastMedia) return;
  lastMedia = src;
  $('media').innerHTML = sample() && !isVideo ? '<img class="sampleArt" alt="Пейзаж — ' + scene.title + '" src="' + src + '">' :
    '<img class="blur" alt="" src="' + photo(scene) + '">' + (isVideo ?
      '<video controls loop muted playsinline preload="metadata" src="' + src + '"></video>' :
      '<img alt="Стартовый кадр" src="' + src + '">');
}
$('switch').onclick = () => {
  showingFilm = !showingFilm;
  drawMedia();
  if (showingFilm) $('media').querySelector('video')?.play().catch(() => {});
 };
$('full').onclick = async () => {
  const el = $('stage');
  if (document.fullscreenElement) return document.exitFullscreen();
  if (el.requestFullscreen) {
    try { await el.requestFullscreen(); return; } catch {}
  }
  el.classList.toggle('wide');
};
document.addEventListener('keydown', e => { if (e.key === 'Escape') $('stage').classList.remove('wide'); });

function guide() {
  modal('Как создать видео', '<p>1. Добавьте до 10 фото в проект. Каждое фото станет стартовым кадром отдельной сцены. Студия обрежет его по центру до вертикального формата.</p>' +
    '<p>2. Выберите стиль и опишите движение. Например, «Камера плавно приближается, ветер колышет ветви».</p>' +
    '<p>3. Нажмите «Оживить видео». Сцены обрабатываются по очереди. Готовый MP4 можно посмотреть и скачать через «Экспорт».</p>' +
    (sample() ? '<p>В демопроекте доступны примеры, выбор стиля и экспорт раскадровки. Ролик первой сцены создан заранее. Изменения хранятся до перезагрузки страницы.</p>' : '') +
    '<p>Раскадровка философского нейрофонк-клипа на 750 сцен открывается отдельно: 15 тем, смена палитры каждые 3 секунды.</p>' +
    choice('clip','play','Открыть раскадровку клипа') +
    choice('format','sliders','Параметры видео') + (sample() ? choice('open','arrow',local ? 'Войти в студию' : 'Запустить на Mac') : ''),
    {format: settings, open: access, clip: () => { location.href = 'neurofunk.html'; }});
}
function settings() {
  modal('Параметры видео', '<p>Локальная модель LTX 2.3 · MLX Q4</p>' +
    [['Размер','384 × 704 px'],['Длительность','2,04 с · 49 кадров'],['Частота','24 кадра/с'],['Экспорт','MP4 без звука'],
    ['Стартовый кадр','1 фото на сцену']].map(([k,v]) => '<div class="row"><p>' + k + '</p><span>' + v + '</span></div>').join('') +
    '<p>Параметры фиксированы. Стиль дополняет текст запроса и применяется при генерации. Рендер занимает несколько минут.</p>' +
    (state.user ? '<p>Свободно ' + state.free + ' ГиБ. При остатке меньше ' + state.minimum + ' ГиБ задание подождёт до 30 минут.</p><p>Медиафайлы студии занимают ' + state.mediaMB + ' из ' + state.maxMB + ' МБ.</p>' : '') +
    '<button class="button secondary" data-action="ok">Понятно</button>', {ok:closeModal});
}
function access() {
  if (local) return auth();
  modal('Запуск на Mac', '<p>Это публичный демопроект. Для работы со своими фото, входа и генерации запустите студию на Mac с установленной LTX 2.3 MLX.</p>' +
    '<p>Откройте Start.command в папке ANDXGAME. Студия запустится на этом компьютере по адресу 127.0.0.1:4387.</p>' +
    '<a class="button primary" href="' + github + '#readme" target="_blank" rel="noopener">Инструкция на GitHub ' + icon('external') + '</a>');
}
function auth(register = false) {
  if (!local) return access();
  modal(register ? 'Регистрация' : 'Вход в студию',
    '<form><label>Логин<input name="username" autocomplete="username" maxlength="40" autocapitalize="off" required></label>' +
    '<label>Пароль<input type="password" name="password" maxlength="256" autocomplete="' + (register ? 'new-password' : 'current-password') + '" required></label>' +
    (register ? '<p>Пароль от 10 символов. Администратор должен одобрить вашу заявку.</p>' : '') +
    '<button class="button primary" type="submit">' + (register ? 'Отправить заявку' : 'Войти') + '</button></form>' +
    '<button class="link" data-action="alternate">' + (register ? 'Уже есть аккаунт' : 'Зарегистрироваться') + '</button>',
    {alternate: () => auth(!register)});
  const form = $('content').querySelector('form');
  form.onsubmit = event => {
    event.preventDefault();
    const button = form.querySelector('button');
    button.disabled = true;
    const values = Object.fromEntries(new FormData(form));
    form.elements.password.value = '';
    api(register ? 'register' : 'login', values).then(async () => {
      if (register) {
        modal('Заявка отправлена', '<p>Войти можно будет после одобрения администратором.</p>' + choice('login','user','Вернуться ко входу'), {login:()=>auth()});
      } else {
        closeModal();
        await refresh();
      }
    }).catch(report).finally(() => button.disabled = false);
  };
  form.elements.username.focus();
}
async function account() {
  if (!state.user) return access();
  await refresh();
  if (!state.user) return auth();
  const actions = {logout: async () => {
    await flush();
    await api('logout', {});
    closeModal();
    reset();
  }};
  let list = '';
  if (state.admin) {
    list += '<p>Заявки на регистрацию · ' + state.requests.length + '</p>';
    state.requests.forEach((name, i) => {
      list += '<div class="row"><span>' + esc(name) + '</span>' +
        '<button class="link" data-action="approve' + i + '">Одобрить</button><button class="link danger" data-action="reject' + i + '">Отклонить</button></div>';
      for (const action of ['approve', 'reject']) actions[action + i] = async () => {
        await api(action, {username:name});
        await account();
      };
    });
  }
  modal(state.user, list + choice('logout','arrow','Выйти из студии'), actions);
}
$('profile').onclick = invoke(account);
$('format').onclick = $('engine').onclick = settings;
$('guide').onclick = guide;

let saving = Promise.resolve();
function edit(style) {
  if (!scene || busy(scene)) return;
  const draft = {id:scene.id, prompt:$('prompt').value, style:style || drafts.get(scene.id)?.style || scene.style};
  if (sample()) Object.assign(scene, draft);
  else {
    drafts.set(scene.id, draft);
    $('saved').textContent = 'Сохраняю…';
    clearTimeout(timer);
    timer = setTimeout(invoke(flush), 650);
  }
  if (style) draw();
}
function flush() {
  clearTimeout(timer);
  saving = saving.catch(() => {}).then(async () => {
    for (const [id, draft] of [...drafts]) {
      await api('save', draft);
      if (drafts.get(id) === draft) {
        drafts.delete(id);
        const item = project.scenes.find(s => s.id === id);
        if (item) Object.assign(item, draft);
        if (scene?.id === id) $('saved').textContent = 'Сохранено';
      }
    }
  });
  return saving;
}
$('prompt').oninput = () => edit();
window.addEventListener('beforeunload', e => {
  if (drafts.size) { e.preventDefault(); e.returnValue = true; }
});
$('style').onclick = () => {
  const active = drafts.get(scene.id)?.style || scene.style;
  const actions = {};
  const cards = Object.entries(styles).map(([key,[name,detail]]) => {
    actions[key] = () => { edit(key); closeModal(); };
    return choice(key, key === active ? 'check' : 'palette', name, detail).replace('class="choice"', 'class="choice' + (key === active ? ' active' : '') + '"');
  });
  modal('Стиль сцены', '<p>Стиль применяется при генерации видео.</p>' + cards.join(''), actions);
};
function confirmDelete(title, message, action) {
  modal(title,'<p>' + message + '</p><button class="button secondary danger" data-action="remove">Удалить</button>' +
    '<button class="link" data-action="cancel">Отмена</button>', {remove:async () => {await action(); closeModal();}, cancel:closeModal});
}
function nameDialog(rename = false) {
  modal(rename ? 'Переименовать проект' : 'Новый проект',
    '<form><label>Название<input name="title" value="' + (rename ? esc(project.title) : '') + '" placeholder="Мой фильм" maxlength="60" required></label>' +
    '<button class="button primary">' + (rename ? 'Сохранить' : 'Создать проект') + '</button></form>');
  const form = $('content').querySelector('form');
  form.elements.title.focus();
  form.onsubmit = e => {
    e.preventDefault();
    invoke(async () => {
      await flush();
      const result = await api(rename ? 'rename' : 'create', {id:project.id, title:form.elements.title.value});
      closeModal();
      await refresh(result.id || project.id);
    })();
  };
}
$('projects').onclick = () => {
  if (sample()) {
    modal('Проекты', choice('demo','check','За горизонтом','Демопроект · 3 сцены') +
      choice('new','plus','Создать проект',local ? 'Войдите под своим логином' : 'В локальной студии'), {demo:closeModal, new:access});
    return;
  }
  const actions = {create:() => nameDialog(), rename:() => nameDialog(true),
    delete:() => confirmDelete('Удалить проект?', 'Все его сцены и видео будут удалены с этого Mac.', async () => {
      await flush();
      await api('deleteProject', {id:project.id});
      await refresh();
    })};
  const items = state.projects.map(p => {
    actions[p.id] = async () => { await flush(); closeModal(); await refresh(p.id); };
    return choice(p.id,p.id === project.id ? 'check' : 'folder',p.title,'Сцен — ' + p.scenes.length);
  });
  modal('Мои проекты', choice('create','plus','Новый проект') + items.join('') +
    (project.id ? choice('rename','folder','Переименовать текущий') + choice('delete','bin','Удалить текущий') : ''), actions);
};
function sceneMenu(item) {
  const n = index(item);
  const move = async direction => {
    await flush();
    await api('move',{id:item.id,direction});
    closeModal();
    await refresh(project.id, item.id);
  };
  if (busy(item)) {
    modal('Сцена ' + number(n),choice('cancel','stop','Остановить генерацию'), {
      cancel:async () => {await api('cancel',{id:item.id}); closeModal(); await refresh();}
    });
    return;
  }
  modal('Сцена ' + number(n), (n > 1 ? choice('prev','up','Переместить назад') : '') +
    (n < project.scenes.length ? choice('next','lower','Переместить вперёд') : '') +
    choice('delete','bin','Удалить сцену'), {prev:()=>move(-1), next:()=>move(1),
    delete:() => confirmDelete('Удалить сцену?', 'Кадр, описание и результат будут удалены.', async () => {
      await flush();
      await api('delete',{id:item.id});
      await refresh();
    })});
}
$('scenes').onclick = invoke(async e => {
  const target = e.target.closest('button');
  if (!target || pending) return;
  const item = project.scenes.find(s => s.id === (target.dataset.id || target.dataset.menu));
  if (target.dataset.menu) return sceneMenu(item);
  await flush();
  select(project.scenes.find(s => s.id === item.id));
});

async function upload(files, example = false) {
  if (!files.length || pending) return;
  if (sample()) return access();
  if (files.length + project.scenes.length > 10) throw new Error('В одном проекте может быть до 10 фото.');
  if (files.some(file => file.size > 12 * 1024 ** 2)) throw new Error('Каждое фото должно быть не больше 12 МБ.');
  pending = true;
  draw();
  let pid = project.id, first;
  try {
    await flush();
    if (!pid) pid = (await api('create',{title:example ? demo.title : 'Мой фильм'})).id;
    for (const [i,file] of files.entries()) {
      $('add').textContent = 'Загрузка ' + (i + 1) + ' / ' + files.length;
      const {id} = await api('upload/' + pid,file);
      first ||= id;
      if (example) {
        const {prompt, style} = demo.scenes[i];
        await api('save',{id,prompt,style});
      }
    }
  } finally {
    pending = false;
    $('add').innerHTML = icon('plus') + 'Добавить фото';
    draw();
    if (state.user) await refresh(pid,first);
  }
}
$('example').onclick = invoke(async () => {
  const files = await Promise.all(demo.scenes.map(s => fetch(s.id + '.webp').then(r => r.blob())));
  await upload(files,true);
});
$('add').onclick = $('pick').onclick = () => sample() ? access() : $('files').click();
$('files').onchange = invoke(async () => {
  const files = [...$('files').files];
  $('files').value = '';
  await upload(files);
});
window.addEventListener('dragover', e => {
  e.preventDefault();
  if (state.user) document.body.classList.add('drag');
});
window.addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('drag'); });
window.addEventListener('drop', e => {
  e.preventDefault();
  document.body.classList.remove('drag');
  if ($('modal').open || sample()) return;
  invoke(upload)([...e.dataTransfer.files]);
});
$('animate').onclick = invoke(async () => {
  if (sample()) return access();
  const id = scene.id;
  const cancel = busy(scene);
  if (!cancel && !$('prompt').value.trim()) {
    $('prompt').focus();
    return toast('Опишите движение в кадре.');
  }
  pending = true;
  draw();
  try {
    await flush();
    await api(cancel ? 'cancel' : 'generate', {id, prompt:scene.prompt, style:scene.style});
  } finally {
    pending = false;
    draw();
    await refresh();
  }
});
$('export').onclick = invoke(async () => {
  await flush();
  const name = 'andxgame-' + number(index(scene));
  const file = (src,label,ext) => '<a class="choice" href="' + src + '" download="' + name + '.' + ext + '">' + icon('download') + label + '</a>';
  modal('Экспорт', (scene.video ? file(movie(scene),sample() ? 'Демонстрационное видео · MP4' : 'Видео сцены · MP4','mp4') : '<p>MP4 станет доступен после генерации в локальной студии.</p>') +
    file(photo(scene),'Стартовый кадр',sample() ? 'webp' : 'png') + choice('story','folder','Раскадровка · JSON','Порядок сцен, описания и стили'), {
      story:() => {
        const data = {title:project.title, scenes:project.scenes.map(s => ({scene:index(s),prompt:s.prompt,style:s.style}))};
        const link = document.createElement('a');
        link.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:'application/json'}));
        link.download = 'andxgame-storyboard.json';
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href),3000);
      }
    });
});
select(scene);
if (local) {
  invoke(() => refresh())();
  setInterval(() => {
    if (!pending && state.projects?.some(p => p.scenes.some(busy))) invoke(() => refresh())();
  }, 2500);
}
