'use strict';

/* Football Match Analyzer — фронтенд. Общается с server.py через /api. */

const $ = (sel) => document.querySelector(sel);

async function api(path, params) {
  const qs = params ? '?' + new URLSearchParams(params) : '';
  const res = await fetch('/api/' + path + qs);
  let json;
  try {
    json = await res.json();
  } catch (e) {
    throw new Error('Сервер недоступен. Запустите server.py из PyCharm.');
  }
  if (!res.ok) throw new Error(json.error || 'Ошибка запроса');
  return json;
}

function showMsg(id, text) {
  const el = $(id);
  el.textContent = text;
  el.hidden = false;
}
function hideMsg(id) { $(id).hidden = true; }

/* ---- 1. Обзор ---- */
async function loadSummary() {
  const box = $('#summary-cards');
  try {
    const s = await api('summary');
    const fmt = (n) => n.toLocaleString('ru-RU');
    box.innerHTML = '';
    const items = [
      ['Период', s.first_date + ' — ' + s.last_date, 'small'],
      ['Матчей', fmt(s.matches)],
      ['Команд', fmt(s.teams)],
      ['Лиг', fmt(s.leagues)],
      ['Голов всего', fmt(s.total_goals)],
      ['Голов за матч', s.avg_goals],
      ['Победы дома', s.home_wins + ' (' + Math.round(100 * s.home_wins / s.matches) + '%)'],
      ['Ничьи', s.draws + ' (' + Math.round(100 * s.draws / s.matches) + '%)'],
    ];
    for (const [k, v, cls] of items) {
      const card = document.createElement('div');
      card.className = 'card';
      const kEl = document.createElement('div');
      kEl.className = 'k';
      kEl.textContent = k;
      const vEl = document.createElement('div');
      vEl.className = 'v' + (cls ? ' small' : '');
      vEl.textContent = v;
      card.append(kEl, vEl);
      box.appendChild(card);
    }
  } catch (e) {
    box.innerHTML = '';
    const card = document.createElement('div');
    card.className = 'card';
    card.textContent = e.message;
    box.appendChild(card);
  }
}

/* ---- 2. Команда ---- */
async function loadTeams() {
  try {
    const q = $('#team-input').value.trim();
    const { teams } = await api('teams', { q });
    const list = $('#team-list');
    list.innerHTML = '';
    for (const t of teams) {
      const opt = document.createElement('option');
      opt.value = t;
      list.appendChild(opt);
    }
  } catch (e) { /* автодополнение не критично */ }
}

async function runTeam() {
  hideMsg('#team-msg');
  const name = $('#team-input').value.trim();
  const box = $('#team-result');
  if (!name) return showMsg('#team-msg', 'Введите название команды.');
  const btn = $('#team-btn');
  btn.disabled = true;
  try {
    const s = await api('team', { name });
    box.innerHTML = '';
    const items = [
      ['Матчей', s.played],
      ['Победы', s.wins, 'ok'],
      ['Ничьи', s.draws, 'warn'],
      ['Поражения', s.losses, 'bad'],
      ['Очки', s.points],
      ['Голы', s.goals_for + ' : ' + s.goals_against],
      ['Доля побед', (s.win_share * 100).toFixed(1) + '%'],
    ];
    for (const [k, v, cls] of items) {
      const card = document.createElement('div');
      card.className = 'stat';
      const kEl = document.createElement('div');
      kEl.className = 'k';
      kEl.textContent = k;
      const vEl = document.createElement('div');
      vEl.className = 'v' + (cls ? ' ' + cls : '');
      vEl.textContent = v;
      card.append(kEl, vEl);
      box.appendChild(card);
    }
  } catch (e) {
    showMsg('#team-msg', e.message);
    box.innerHTML = '';
  } finally {
    btn.disabled = false;
  }
}

/* ---- 3. Период ---- */
async function runPeriod() {
  hideMsg('#period-msg');
  const from = $('#period-from').value;
  const to = $('#period-to').value;
  if (!from || !to) return showMsg('#period-msg', 'Заполните обе даты.');
  const box = $('#period-result');
  const btn = $('#period-btn');
  btn.disabled = true;
  try {
    const p = await api('period', { from, to });
    box.innerHTML = '';
    if (!p.matches) {
      showMsg('#period-msg', 'В выбранном интервале матчей нет.');
      return;
    }
    const items = [
      ['Матчей', p.matches],
      ['Голов', p.goals],
      ['Голов за матч', p.avg_goals],
      ['Победы дома', p.home_wins + ' (' + (p.home_win_share * 100).toFixed(1) + '%)'],
    ];
    for (const [k, v] of items) {
      const card = document.createElement('div');
      card.className = 'stat';
      const kEl = document.createElement('div');
      kEl.className = 'k';
      kEl.textContent = k;
      const vEl = document.createElement('div');
      vEl.className = 'v';
      vEl.textContent = v;
      card.append(kEl, vEl);
      box.appendChild(card);
    }
    const check = document.createElement('p');
    check.className = 'hint';
    check.textContent = p.check_ok
      ? 'Проверка наивным подсчётом совпала — SegmentTree считает верно.'
      : 'Проверка наивным подсчётом НЕ совпала.';
    box.appendChild(check);
  } catch (e) {
    showMsg('#period-msg', e.message);
  } finally {
    btn.disabled = false;
  }
}

/* ---- 4. Elo ---- */
function drawCurve(labels, shares, foundDiff, step) {
  const W = 760, H = 190, P = { l: 40, r: 14, t: 12, b: 26 };
  const maxD = labels.length ? Number(labels[labels.length - 1].slice(1)) : 1;
  const maxY = 100;
  const x = (d) => P.l + (W - P.l - P.r) * (d / maxD);
  const y = (v) => H - P.b - (H - P.t - P.b) * (v / maxY);
  let path = '';
  labels.forEach((lab, i) => {
    const px = x(Number(lab.slice(1)));
    const py = y(shares[i]);
    path += (i ? 'L' : 'M') + px.toFixed(1) + ' ' + py.toFixed(1) + ' ';
  });
  let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Кривая доли побед">';
  [0, 25, 50, 75, 100].forEach((v) => {
    svg += '<line class="grid-line" x1="' + P.l + '" x2="' + (W - P.r) + '" y1="' + y(v) + '" y2="' + y(v) + '"/>';
    svg += '<text x="' + (P.l - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v + '</text>';
  });
  labels.forEach((lab, i) => {
    if (i % 2) return;
    svg += '<text x="' + x(Number(lab.slice(1))) + '" y="' + (H - 8) + '" text-anchor="middle">' + lab + '</text>';
  });
  svg += '<path class="curve" d="' + path + '"/>';
  labels.forEach((lab, i) => {
    svg += '<circle class="dot" cx="' + x(Number(lab.slice(1))) + '" cy="' + y(shares[i]) + '" r="3"/>';
  });
  if (foundDiff !== null && foundDiff <= maxD) {
    svg += '<circle class="dot-mark" cx="' + x(foundDiff) + '" cy="' + y(Math.min(100, shares[0])) + '" r="0"/>';
  }
  svg += '</svg>';
  $('#elo-chart').innerHTML = svg;
}

async function runElo() {
  hideMsg('#elo-msg');
  const target = $('#elo-target').value;
  const step = $('#elo-step').value || 0.5;
  const box = $('#elo-result');
  const btn = $('#elo-btn');
  btn.disabled = true;
  try {
    const r = await api('elo', { target, step });
    box.innerHTML = '';
    $('#elo-chart-box').hidden = false;
    drawCurve(r.curve.labels, r.curve.shares, r.result ? r.result.diff : null, r.step);
    if (!r.result) {
      showMsg('#elo-msg', 'Цель ' + r.target + '% недостижима: даже при максимальной разнице Elo хозяева побеждают реже. Попробуйте цель пониже.');
      const note = document.createElement('div');
      note.className = 'stat';
      note.innerHTML = '<div class="k"></div><div class="v warn small"></div>';
      note.querySelector('.k').textContent = 'Максимальная доля в датасете';
      note.querySelector('.v').textContent =
        (r.curve.shares[r.curve.shares.length - 1] || 0).toFixed(1) + '%';
      box.appendChild(note);
      return;
    }
    const items = [
      ['Мин. разница Elo', '+' + r.result.diff],
      ['Доля побед при ней', (r.result.share * 100).toFixed(1) + '%'],
      ['Шаг поиска', r.result.step],
    ];
    for (const [k, v] of items) {
      const card = document.createElement('div');
      card.className = 'stat';
      const kEl = document.createElement('div');
      kEl.className = 'k';
      kEl.textContent = k;
      const vEl = document.createElement('div');
      vEl.className = 'v ok';
      vEl.textContent = v;
      card.append(kEl, vEl);
      box.appendChild(card);
    }
  } catch (e) {
    showMsg('#elo-msg', e.message);
  } finally {
    btn.disabled = false;
  }
}

/* ---- 5. Bootstrap ---- */
async function runBoot() {
  hideMsg('#boot-msg');
  const league = $('#boot-league').value;
  const n = $('#boot-n').value || 1000;
  const box = $('#boot-result');
  const btn = $('#boot-btn');
  btn.disabled = true;
  box.innerHTML = '';
  try {
    const r = await api('bootstrap', { league, n });
    const g = r.goals, h = r.home_win_share;
    const title = r.league ? 'Лига ' + r.league : 'Весь датасет';

    const rowG = document.createElement('div');
    rowG.className = 'ci-row';
    rowG.innerHTML =
      '<div class="ci-track"><div class="ci-bar"></div><div class="ci-mean"></div></div>' +
      '<div class="ci-num"><span></span><span></span></div>';
    const tG = document.createElement('div');
    tG.className = 't';
    tG.textContent = title + ' — среднее число голов в матче';
    rowG.prepend(tG);
    const scaleG = rowScale(g.low, g.mean, g.high);
    setCi(rowG, g.low, g.mean, g.high, scaleG, (v) => v.toFixed(2));
    box.appendChild(rowG);

    const rowH = document.createElement('div');
    rowH.className = 'ci-row';
    rowH.innerHTML =
      '<div class="ci-track"><div class="ci-bar"></div><div class="ci-mean"></div></div>' +
      '<div class="ci-num"><span></span><span></span></div>';
    const tH = document.createElement('div');
    tH.className = 't';
    tH.textContent = title + ' — доля побед хозяев';
    rowH.prepend(tH);
    const scaleH = rowScale(h.low, h.mean, h.high);
    setCi(rowH, h.low, h.mean, h.high, scaleH, (v) => (v * 100).toFixed(1) + '%');
    box.appendChild(rowH);

    const note = document.createElement('p');
    note.className = 'hint';
    note.textContent = 'Пересэмплирований: ' + g.n_boot + ', в выборке: ' +
      g.n + ' матчей. Интервал 95%: статистика оказывается внутри полосы в 95 из 100 повторных выборок.';
    box.appendChild(note);
  } catch (e) {
    showMsg('#boot-msg', e.message);
  } finally {
    btn.disabled = false;
  }
}

function rowScale(low, mean, high) {
  const min = Math.min(low, mean, high);
  const max = Math.max(low, mean, high);
  const pad = (max - min) * 0.3 || Math.abs(max) * 0.1 || 1;
  return { a: min - pad, b: max + pad };
}

function setCi(row, low, mean, high, scale, fmt) {
  const pct = (v) => (100 * (v - scale.a) / (scale.b - scale.a));
  const bar = row.querySelector('.ci-bar');
  const meanEl = row.querySelector('.ci-mean');
  bar.style.left = pct(low).toFixed(1) + '%';
  bar.style.width = (pct(high) - pct(low)).toFixed(1) + '%';
  meanEl.style.left = pct(mean).toFixed(1) + '%';
  const nums = row.querySelectorAll('.ci-num span');
  nums[0].textContent = fmt(low);
  nums[1].textContent = fmt(high);
}

/* ---- 6. Лиги ---- */
async function loadLeagues() {
  try {
    const r = await api('leagues');
    const tbody = $('#leagues-table tbody');
    tbody.innerHTML = '';
    for (const row of r.top) {
      const tr = document.createElement('tr');
      const cells = [row.league, row.matches.toLocaleString('ru-RU'),
        row.goals.toLocaleString('ru-RU'), row.avg.toFixed(2)];
      cells.forEach((c) => {
        const td = document.createElement('td');
        td.textContent = c;
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    }
    const select = $('#boot-league');
    for (const l of r.all) {
      const opt = document.createElement('option');
      opt.value = l.league;
      opt.textContent = l.league + ' — ' + l.matches + ' матчей';
      select.appendChild(opt);
    }
  } catch (e) {
    const tbody = $('#leagues-table tbody');
    tbody.innerHTML = '';
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 4;
    td.className = 'muted';
    td.textContent = e.message;
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
}

/* ---- 7. Матч ---- */
async function runMatch() {
  hideMsg('#match-msg');
  const params = {
    date: $('#match-date').value,
    home: $('#match-home').value.trim(),
    away: $('#match-away').value.trim(),
  };
  const tbody = $('#match-table tbody');
  const btn = $('#match-btn');
  btn.disabled = true;
  tbody.innerHTML = '';
  try {
    const { matches } = await api('match', params);
    if (!matches.length) {
      tbody.innerHTML = '';
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 5;
      td.className = 'muted';
      td.textContent = 'Ничего не найдено.';
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    for (const m of matches) {
      const tr = document.createElement('tr');
      const cells = [m.date, m.league, m.home, m.score, m.away];
      cells.forEach((c) => {
        const td = document.createElement('td');
        td.textContent = c;
        tr.appendChild(td);
      });
      const td = tr.children[3];
      td.className = m.result === 'H' ? 'win' : (m.result === 'D' ? 'draw' : 'loss');
      tbody.appendChild(tr);
    }
  } catch (e) {
    showMsg('#match-msg', e.message);
  } finally {
    btn.disabled = false;
  }
}

/* ---- привязка событий и появление секций ---- */
document.addEventListener('DOMContentLoaded', () => {
  loadSummary();
  loadTeams();
  loadLeagues();
  $('#team-btn').addEventListener('click', runTeam);
  $('#team-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') runTeam(); });
  $('#team-input').addEventListener('input', loadTeams);
  $('#period-btn').addEventListener('click', runPeriod);
  $('#elo-btn').addEventListener('click', runElo);
  $('#boot-btn').addEventListener('click', runBoot);
  $('#match-btn').addEventListener('click', runMatch);

  const io = new IntersectionObserver((entries) => {
    for (const en of entries) {
      if (en.isIntersecting) {
        en.target.classList.add('shown');
        io.unobserve(en.target);
      }
    }
  }, { threshold: 0.08 });
  document.querySelectorAll('.panel, .cards').forEach((el) => {
    el.classList.add('reveal');
    io.observe(el);
  });
});
