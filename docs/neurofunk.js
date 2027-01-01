'use strict';

const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"']/g, char => '&#' + char.charCodeAt(0) + ';');
let clip = null, themeId = 1, current = 1;

function stats() {
  const t = clip.timing;
  $('stats').innerHTML = [
    t.scene_count + ' сцен',
    t.theme_count + ' тем',
    'цвет каждые ' + t.color_shift_sec + ' с',
    t.bpm + ' BPM',
    'полный монтаж ' + (t.full_cut_sec / 60) + ' мин'
  ].map(text => '<span>' + esc(text) + '</span>').join('');
}

function drawThemes() {
  $('themes').innerHTML = clip.themes.map(theme =>
    '<button data-theme="' + theme.id + '" class="' + (theme.id === themeId ? 'active' : '') + '">' +
    esc(theme.id + '. ' + theme.title) + '<small>сцены ' + theme.scene_from + '–' + theme.scene_to + '</small></button>'
  ).join('');
}

function visibleScenes() {
  const query = $('search').value.trim().toLowerCase();
  return clip.scenes.filter(scene => {
    if (!query && scene.theme_id !== themeId) return false;
    if (!query) return true;
    return String(scene.number) === query ||
      scene.title.toLowerCase().includes(query) ||
      scene.meaning.toLowerCase().includes(query) ||
      scene.theme_title.toLowerCase().includes(query);
  });
}

function pluralScenes(count) {
  const n10 = count % 10, n100 = count % 100;
  if (n10 === 1 && n100 !== 11) return count + ' сцена в выборке';
  if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return count + ' сцены в выборке';
  return count + ' сцен в выборке';
}

function paintSwatches(root) {
  root.querySelectorAll('[data-color]').forEach(node => {
    node.style.background = node.dataset.color;
  });
}

function drawScenes() {
  const scenes = visibleScenes();
  $('status').textContent = pluralScenes(scenes.length);
  $('scenes').innerHTML = scenes.map(scene =>
    '<li><button data-scene="' + scene.number + '" class="' + (scene.number === current ? 'active' : '') + '">' +
    '<b>' + String(scene.number).padStart(3, '0') + '</b>' +
    '<i class="swatch" data-color="' + esc(scene.palette.primary) + '"></i>' +
    '<span>' + esc(scene.title) + '<small class="meta"> · ' + esc(scene.palette.mood) + '</small></span>' +
    '</button></li>'
  ).join('');
  paintSwatches($('scenes'));
}

function drawDetail() {
  const scene = clip.scenes[current - 1];
  if (!scene) return;
  $('detail').hidden = false;
  $('detail').innerHTML =
    '<p class="meta">Сцена ' + scene.number + ' · тема ' + scene.theme_id + ' · ' + esc(scene.theme_title) +
    ' · блок ' + scene.palette.block + ' · ' + scene.start_sec + '–' + scene.palette.end_sec + ' с</p>' +
    '<h2>' + esc(scene.title) + '</h2>' +
    '<div class="palette">' + scene.palette.colors.map(color => '<i data-color="' + esc(color) + '" title="' + esc(color) + '"></i>').join('') + '</div>' +
    '<p><b>Визуал.</b> ' + esc(scene.visual) + '</p>' +
    '<p><b>Смысл.</b> ' + esc(scene.meaning) + '</p>' +
    '<p><b>Палитра.</b> ' + esc(scene.palette.name) + ' · ' + esc(scene.palette.mood) + '</p>' +
    '<p><b>Оживление.</b> ' + esc(scene.animation.duration_sec) + ' с, до ' + esc(scene.animation.max_duration_sec) +
    ' с · ' + esc(scene.animation.camera) + ' · ' + esc(scene.animation.motion) + '</p>' +
    '<p><b>Переход.</b> ' + esc(scene.transition.title) + '</p>' +
    '<p><b>Промпт.</b></p><code>' + esc(scene.prompt) + '</code>' +
    '<p><b>Prompt EN.</b></p><code>' + esc(scene.prompt_en) + '</code>';
  paintSwatches($('detail'));
}

function draw() {
  drawThemes();
  drawScenes();
  drawDetail();
}

$('themes').onclick = event => {
  const button = event.target.closest('[data-theme]');
  if (!button) return;
  themeId = Number(button.dataset.theme);
  current = clip.themes[themeId - 1].scene_from;
  $('search').value = '';
  draw();
};
$('scenes').onclick = event => {
  const button = event.target.closest('[data-scene]');
  if (!button) return;
  current = Number(button.dataset.scene);
  themeId = clip.scenes[current - 1].theme_id;
  draw();
  if (window.matchMedia('(max-width:860px)').matches) $('detail').scrollIntoView({behavior:'smooth', block:'start'});
};
$('search').oninput = () => {
  const scenes = visibleScenes();
  if (scenes.length) current = scenes[0].number;
  drawScenes();
  drawDetail();
};

fetch('neurofunk-clip.json').then(response => {
  if (!response.ok) throw new Error('Каталог недоступен');
  return response.json();
}).then(data => {
  clip = data;
  stats();
  draw();
}).catch(error => {
  $('status').textContent = error.message;
});
