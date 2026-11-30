// ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
// Page state, rendering and saved shades. State lives in the URL hash so a result can be shared.

const $ = id => document.getElementById(id);
const STORE_KEY = 'shadematcher.v1';
const MAX_SAVED = 30;

/** Build an element: h('li', {class: 'x', onclick: fn}, child, 'text'). */
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'bg') el.style.setProperty('background', v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid);
  return el;
}

const lineName = l => `${l.brand} ${l.product}`;

// ---- state ------------------------------------------------------------------------------

const state = { fromLine: '', fromShade: '', toLine: '', prefUT: false };

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const [fl, fs] = (p.get('from') || '').split('/');
  const line = findLine(DB, fl);
  if (line) {
    state.fromLine = line.id;
    state.fromShade = findShade(line, fs) ? fs : firstUsable(line).id;
  }
  const to = p.get('to');
  state.toLine = to && findLine(DB, to) ? to : '';
  state.prefUT = p.get('ut') === '1';
}

function writeHash() {
  const p = new URLSearchParams();
  if (state.fromLine) p.set('from', `${state.fromLine}/${state.fromShade}`);
  if (state.toLine) p.set('to', state.toLine);
  if (state.prefUT) p.set('ut', '1');
  const next = '#' + p.toString().replace(/%2F/g, '/');
  if (location.hash !== next) history.replaceState(null, '', next);
}

function firstUsable(line) {
  return line.shades.find(s => s.lab) || line.shades[0];
}

// ---- saved shades -------------------------------------------------------------------------

function loadSaved() {
  try {
    const v = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
    return Array.isArray(v.saved) ? v.saved.filter(x => x && findShade(findLine(DB, x.line), x.shade)) : [];
  } catch { return []; }
}

function storeSaved(list) {
  try { localStorage.setItem(STORE_KEY, JSON.stringify({ saved: list.slice(0, MAX_SAVED) })); return true; }
  catch { return false; }
}

function isSaved(lineId, shadeId) {
  return loadSaved().some(x => x.line === lineId && x.shade === shadeId);
}

function toggleSaved(lineId, shadeId) {
  const list = loadSaved();
  const i = list.findIndex(x => x.line === lineId && x.shade === shadeId);
  if (i >= 0) list.splice(i, 1); else list.unshift({ line: lineId, shade: shadeId });
  storeSaved(list);
  render();
}

// ---- rendering ----------------------------------------------------------------------------

function fillLineSelect(sel, withAll) {
  sel.replaceChildren();
  if (withAll) sel.append(h('option', { value: '' }, `Every foundation (${DB.lines.length - 1} others)`));
  const brands = [...new Set(DB.lines.map(l => l.brand))].sort((a, b) => a.localeCompare(b));
  for (const b of brands) {
    const g = h('optgroup', { label: b });
    for (const l of DB.lines.filter(l => l.brand === b)) g.append(h('option', { value: l.id }, l.product));
    sel.append(g);
  }
}

function fillShadeSelect(line) {
  const sel = $('fromShade');
  sel.replaceChildren(...line.shades.map(s => h('option', { value: s.id, disabled: !s.lab },
    s.label + (s.undertone ? ` · ${s.undertone}` : '') + (s.lab ? '' : ' (no colour data)'))));
}

function undertoneTag(s) {
  return s.undertone ? h('span', { class: 'ut' }, s.undertone) : null;
}

function renderFrom(line, shade) {
  const saved = isSaved(line.id, shade.id);
  $('fromCard').replaceChildren(
    h('span', { class: 'chip', bg: shade.hex, role: 'img', 'aria-label': `Swatch of ${shade.label}` }),
    h('div', { class: 'meta' },
      h('div', { class: 'lbl' }, shade.label, undertoneTag(shade)),
      h('div', { class: 'line' }, lineName(line)),
      shade.desc ? h('div', { class: 'desc' }, shade.desc) : null),
    h('button', { type: 'button', id: 'saveBtn', class: saved ? 'ghost' : '', 'aria-pressed': String(saved),
      onclick: () => toggleSaved(line.id, shade.id) }, saved ? 'Saved' : 'Save'));
}

function resultItem(from, line, m, alt) {
  const c = closeness(m.dE);
  const hints = describeDiff(from.lab, m.shade.lab);
  return h('li', { 'data-line': line.id, 'data-shade': m.shade.id },
    h('span', { class: 'pair', role: 'img', 'aria-label': `${from.label} beside ${m.shade.label}` },
      h('span', { bg: from.hex }), h('span', { bg: m.shade.hex })),
    h('div', { class: 'meta' },
      h('div', { class: 'lbl' }, m.shade.label, undertoneTag(m.shade)),
      h('div', { class: 'line' }, lineName(line)),
      hints.length ? h('div', { class: 'hint' }, `Compared with yours: ${hints.join(', ')}`) : null,
      alt ? h('div', { class: 'alt' }, `Next closest: ${alt.shade.label}`) : null),
    h('div', { class: 'pill ' + c.key }, h('b', {}, c.text), h('small', {}, `ΔE ${m.dE.toFixed(1)}`)));
}

function renderResults(fromLine, from) {
  const box = $('results');
  if (!from || !from.lab) {
    box.replaceChildren(h('p', { class: 'empty' }, 'Pick a shade that has colour data to see matches.'));
    return;
  }
  if (state.toLine) {
    const line = findLine(DB, state.toLine);
    if (line.id === fromLine.id) {
      box.replaceChildren(h('p', { class: 'empty' }, 'That is the foundation you already wear. Pick another one, or "Every foundation".'));
      return;
    }
    const ms = matchesIn(line, from, 3, state.prefUT);
    box.replaceChildren(h('ol', { class: 'res', id: 'resList' }, ms.map(m => resultItem(from, line, m))));
    return;
  }
  const rows = bestAcross(DB, fromLine.id, from, state.prefUT);
  box.replaceChildren(h('ol', { class: 'res', id: 'resList' }, rows.map(r => resultItem(from, r.line, r.matches[0], r.matches[1]))));
}

function renderMine() {
  const list = loadSaved();
  $('mineN').textContent = list.length ? String(list.length) : '';
  const ul = $('mine');
  if (!list.length) {
    ul.replaceChildren(h('li', { class: 'empty' }, 'Nothing saved yet. Press Save on a shade you wear.'));
    return;
  }
  ul.replaceChildren(...list.map(x => {
    const line = findLine(DB, x.line), s = findShade(line, x.shade);
    return h('li', {},
      h('span', { class: 'chip', bg: s.hex || 'transparent' }),
      h('button', { type: 'button', class: 'use', onclick: () => { setFrom(line.id, s.id); $('from-h').scrollIntoView({ behavior: 'smooth' }); } },
        h('b', {}, s.label), h('small', {}, lineName(line))),
      h('button', { type: 'button', class: 'rm', 'aria-label': `Remove ${s.label}`, onclick: () => toggleSaved(line.id, s.id) }, 'Remove'));
  }));
}

function render() {
  const line = findLine(DB, state.fromLine);
  const shade = findShade(line, state.fromShade);
  $('fromLine').value = line.id;
  if ($('fromShade').dataset.line !== line.id) { fillShadeSelect(line); $('fromShade').dataset.line = line.id; }
  $('fromShade').value = shade.id;
  $('toLine').value = state.toLine;
  $('prefUT').checked = state.prefUT;
  renderFrom(line, shade);
  renderResults(line, shade);
  renderMine();
  writeHash();
}

function setFrom(lineId, shadeId) {
  const line = findLine(DB, lineId);
  state.fromLine = line.id;
  state.fromShade = shadeId && findShade(line, shadeId) ? shadeId : firstUsable(line).id;
  if (state.toLine === state.fromLine) state.toLine = '';
  render();
}
