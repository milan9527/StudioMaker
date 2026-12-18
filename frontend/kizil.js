'use strict';

const find = selector => document.querySelector(selector);
const film = find('#film');
const drawer = find('dialog');
const search = find('#search');
const rows = find('#rows');
const seconds = 6;
let caves = [];
let files = {};
let active = -1;
let resume = false;
let repeat = null;
let hideTimer;

const panorama = find('#panorama');
const cube = find('#cube');
const hint = find('#hint');
const look = find('#look');
let yaw = 0, pitch = 0, zoom = 1;
let drag, atlas;

// Project a view through the six faces of the atlas in panorama.py.
// Sampling the same ray on either side of a corner avoids CSS 3D clipping.
const context = cube.getContext('2d', {alpha:false});
let pixels, frame, pending;

function focalLength() {
  return Math.max(panorama.clientWidth * .39, panorama.clientHeight * .49) * zoom;
}

function orient() {
  pitch = Math.max(-90, Math.min(90, pitch));
  if (pending || panorama.hidden || cube.hidden) return;
  pending = requestAnimationFrame(drawView);
}

function drawView() {
  pending = null;
  if (panorama.hidden || !pixels || cube.hidden) return;
  const ratio = Math.min(devicePixelRatio, 2, Math.sqrt(2073600 / (cube.clientWidth * cube.clientHeight)));
  const w = Math.round(cube.clientWidth * ratio), h = Math.round(cube.clientHeight * ratio);
  if (!w || !h) return;
  if (!frame || w !== cube.width || h !== cube.height) {
    cube.width = w;
    cube.height = h;
    frame = context.createImageData(w, h);
  }
  const output = new Uint32Array(frame.data.buffer);
  const angle = Math.PI / 180;
  const cy = Math.cos(yaw * angle), sy = Math.sin(yaw * angle);
  const cp = Math.cos(pitch * angle), sp = Math.sin(pitch * angle);
  const f = focalLength() * ratio;
  let i = 0;
  for (let row = 0; row < h; row++) {
    const dy = (h - 1) / 2 - row;
    const y = dy * cp + f * sp, ay = Math.abs(y);
    const depth = f * cp - dy * sp;
    for (let col = 0; col < w; col++) {
      const dx = col - (w - 1) / 2;
      const x = dx * cy + depth * sy, z = depth * cy - dx * sy;
      const ax = Math.abs(x), az = Math.abs(z);
      let u, v, offset;
      if (az >= ax && az >= ay) {
        offset = z > 0 ? 0 : 2048;
        u = x / z;
        v = -y / az;
      } else if (ax >= ay) {
        offset = x > 0 ? 1024 : 3072 * 1024;
        u = -z / x;
        v = -y / ax;
      } else {
        offset = 3072 * 1024 + (y > 0 ? 1024 : 2048);
        u = x / ay;
        v = z / y;
      }
      const a = Math.min(1023, Math.floor(512 * (u + 1)));
      const b = Math.min(1023, Math.floor(512 * (v + 1)));
      output[i++] = pixels[offset + a + b * 3072];
    }
  }
  context.putImageData(frame, 0, 0);
}

function visit(index) {
  if (panorama.hidden) return play(index);
  if (drawer.open) drawer.close();
  if (index !== active) {
    film.currentTime = index * seconds;
    position();
  }
  panorama.focus();
  cube.hidden = true;
  hint.textContent = '正在载入全景…';
  yaw = 0;
  pitch = 8;
  zoom = 1;
  const image = atlas = new Image();
  image.onload = () => {
    if (image !== atlas) return;
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0);
    pixels = new Uint32Array(ctx.getImageData(0, 0, image.width, image.height).data.buffer);
    canvas.width = 0;
    atlas = null;
    cube.hidden = false;
    orient();
    hint.textContent = '拖动或用方向键环顾';
  };
  image.onerror = () => {
    if (image === atlas) hint.textContent = '全景加载失败，请返回影片后重试';
  };
  image.src = '/media/jobs/kizil-reborn-v2/panorama/' + index + '.jpg';
}

look.onclick = () => {
  const enter = panorama.hidden;
  panorama.hidden = !enter;
  find('#loop').hidden = enter;
  look.textContent = enter ? '返回影片' : '环顾';
  if (enter) {
    film.pause();
    film.controls = false;
    position();
    visit(active);
  } else {
    atlas = null;
    pixels = null;
    cube.hidden = true;
    play();
  }
};
panorama.onpointerdown = e => {
  if (!e.isPrimary) return;
  panorama.setPointerCapture(e.pointerId);
  drag = e;
};
panorama.onlostpointercapture = () => { drag = null; };
panorama.onpointermove = e => {
  if (!drag || drag.pointerId !== e.pointerId) return;
  const scale = 58 / focalLength();
  yaw += (drag.clientX - e.clientX) * scale;
  pitch += (e.clientY - drag.clientY) * scale;
  drag = e;
  if (!cube.hidden) hint.textContent = '';
  orient();
};
panorama.onwheel = e => {
  e.preventDefault();
  zoom = Math.max(.9, Math.min(3, zoom * Math.exp(-e.deltaY * .001)));
  orient();
};
window.addEventListener('resize', orient);
document.addEventListener('keydown', e => {
  if (panorama.hidden || drawer.open) return;
  if (e.key === 'Escape') return look.click();
  const move = {ArrowUp:[0, 7], ArrowDown:[0, -7], ArrowLeft:[-7, 0], ArrowRight:[7, 0]}[e.key];
  if (!move) return;
  e.preventDefault();
  yaw += move[0];
  pitch += move[1];
  if (!cube.hidden) hint.textContent = '';
  orient();
});

function report(message) {
  find('#error').hidden = false;
  find('#error').textContent = message;
}

function showControls() {
  document.body.classList.remove('quiet');
  clearTimeout(hideTimer);
  if (!film.paused) hideTimer = setTimeout(() => document.body.classList.add('quiet'), 2200);
}

function play(index) {
  find('#intro').hidden = true;
  find('nav').hidden = !caves.length;
  film.controls = true;
  if (index !== undefined) {
    if (repeat !== null) repeat = index;
    film.currentTime = index * seconds;
  }
  if (drawer.open) {
    resume = false;
    drawer.close();
  }
  film.focus({preventScroll:true});
  film.play().catch(e => {
    if (e.name !== 'AbortError') report('请使用播放器的播放键重试，或刷新页面。');
  });
}

function repeatScene() {
  if (repeat === null || film.paused) return;
  if (!film.seeking && film.currentTime >= (repeat + 1) * seconds - 0.018) {
    film.currentTime = repeat * seconds;
  }
  requestAnimationFrame(repeatScene);
}

find('#loop').onclick = e => {
  repeat = repeat === null ? active : null;
  e.currentTarget.setAttribute('aria-pressed', String(repeat !== null));
  e.currentTarget.blur();
  repeatScene();
};
film.onseeking = () => {
  if (repeat !== null) repeat = Math.min(caves.length - 1, Math.floor(film.currentTime / seconds));
};
film.onended = () => { if (repeat !== null) play(repeat); };

function position() {
  if (!caves.length) return;
  const i = Math.min(caves.length - 1, Math.floor(film.currentTime / seconds));
  if (active === i) return;
  active = i;
  find('#current').textContent = caves[i].n + ' 窟 · 目录';
  find('#prev').disabled = i === 0;
  find('#next').disabled = i === caves.length - 1;
}

function source(parent, url, label) {
  const a = document.createElement('a');
  a.href = url;
  a.target = '_blank';
  a.rel = 'noopener';
  a.textContent = label;
  parent.append(a, document.createElement('br'));
}

function showInfo(c) {
  const article = find('#info article');
  find('#info summary').textContent = c.n + ' 窟 · 复原依据';
  const known = c.measure.map(v => v || '缺').join(' × ');
  article.replaceChildren('记录　' + c.type + ' · ' + c.shape + '，宽深高 ' + known + ' 米。');
  const model = document.createElement('p');
  model.textContent = '建模　' + c.model + ' · ' + c.vault + '，宽深高 ' + c.dims.join(' × ') + ' 米。' +
    (c.donor ? '缺项参考 ' + c.donor + ' 窟补绘。' : '') +
    (c.type !== c.model ? '窟型含推测。' : '') + '造像与陈设含想象。';
  article.append(model);
  source(article, 'https://kucha.saw-leipzig.de/cave/' + c.id, '查看洞窟档案 ↗');
  if (c.figure) {
    source(article, 'https://www.clevelandart.org/art/' + c.figure,
      '造像参考（外地藏品） · 克利夫兰艺术博物馆 ' + c.figure + ' · CC0 ↗');
  }
  for (const id of c.art) {
    const [file, author, license] = files[id];
    const label = id === c.own ? '同号参考' : '纹样参考';
    source(article, 'https://commons.wikimedia.org/wiki/File:' + file,
      label + ' · ' + decodeURIComponent(file).replaceAll('_', ' ') + ' — ' + author + ' · ' + license);
  }
  article.scrollTop = 0;
}

function filter() {
  const term = search.value.trim().toLowerCase().replace(/^第|窟$/g, '');
  const match = caves.map((c, i) => ({c, i})).filter(({c}) =>
    [c.n, c.region, c.model].some(v => v.toLowerCase().includes(term)));
  if (term) match.sort((a,b) => Number(b.c.n.toLowerCase() === term) - Number(a.c.n.toLowerCase() === term));
  rows.replaceChildren();
  for (const {c,i} of match) {
    const btn = document.createElement('button');
    const thumb = document.createElement('span');
    thumb.style.backgroundSize = '1000% ' + Math.ceil(caves.length / 10) * 100 + '%';
    thumb.style.backgroundPosition = (i % 10) * 100 / 9 + '% ' +
      Math.floor(i / 10) * 100 / (Math.ceil(caves.length / 10) - 1) + '%';
    const title = document.createElement('div');
    title.textContent = c.n + ' 窟';
    const caption = document.createElement('em');
    const stamp = new Date(i * seconds * 1000).toISOString().slice(14, 19);
    caption.textContent = stamp + '　' + c.region + ' · ' + c.model;
    title.append(caption);
    btn.append(thumb, title);
    if (i === active) btn.setAttribute('aria-current', 'true');
    btn.onclick = () => visit(i);
    rows.append(btn);
  }
  if (!match.length) rows.textContent = '没有匹配的洞窟';
  rows.scrollTop = 0;
}

function openList() {
  resume = !film.paused;
  film.pause();
  search.value = '';
  drawer.showModal();
  if (caves.length) {
    showInfo(caves[active]);
    filter();
    find('[aria-current]')?.scrollIntoView({block:'center'});
  }
}

rows.textContent = '正在读取目录…';
search.oninput = filter;
find('#begin').onclick = () => play(0);
find('#close').onclick = () => drawer.close();
find('#prev').onclick = () => visit(Math.max(0, active - 1));
find('#next').onclick = () => visit(Math.min(caves.length - 1, active + 1));
document.querySelectorAll('.list').forEach(btn => btn.onclick = openList);
drawer.onclose = () => { if (resume) play(); };
drawer.onclick = e => { if (e.clientX < drawer.getBoundingClientRect().left) drawer.close(); };
film.ontimeupdate = position;
film.onplay = () => { showControls(); repeatScene(); };
film.onpause = showControls;
document.onpointermove = document.onpointerdown = document.onkeydown = showControls;
film.onerror = () => report('影片暂时无法播放，请刷新页面或更换浏览器。');
if (film.error) film.onerror();
fetch('/media/jobs/kizil-reborn-v2/tour.json').then(r => r.json()).then(tour => {
  ({caves, files} = tour);
  position();
  if (find('#intro').hidden) find('nav').hidden = false;
  if (drawer.open) {
    filter();
    showInfo(caves[active]);
  }
}).catch(() => { rows.textContent = '目录加载失败，请刷新页面。'; });
