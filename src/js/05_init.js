// ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
// Wire up the page.

const DEFAULT_FROM = ['maybelline-fit-me-matte', '220-natural-beige'];

function init() {
  fillLineSelect($('fromLine'), false);
  fillLineSelect($('toLine'), true);
  $('lineCount').textContent = `the ${DB.lines.length - 1} other`;
  const src = DB.sources[0];
  $('srcText').replaceChildren(
    `Shade colours: ${src.title}, collected ${src.collected}, used under the ${src.license} licence. ${src.method} `,
    h('a', { href: src.url, rel: 'noopener noreferrer' }, 'The original data'), '.');

  state.fromLine = DEFAULT_FROM[0];
  state.fromShade = DEFAULT_FROM[1];
  readHash();
  if (!findShade(findLine(DB, state.fromLine), state.fromShade)) setFrom(DB.lines[0].id);

  $('fromLine').addEventListener('change', e => setFrom(e.target.value));
  $('fromShade').addEventListener('change', e => setFrom(state.fromLine, e.target.value));
  $('toLine').addEventListener('change', e => { state.toLine = e.target.value; render(); });
  $('prefUT').addEventListener('change', e => { state.prefUT = e.target.checked; render(); });
  window.addEventListener('hashchange', () => { readHash(); render(); });
  window.addEventListener('storage', e => { if (e.key === STORE_KEY) render(); });
  render();
}

init();
