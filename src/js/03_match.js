// ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
// Matching. Pure functions over the shade database; tests load this file with 01_color.js.

const UNDERTONE_PENALTY = 2; // ΔE2000 added when both undertones are known and differ

function findLine(db, lineId) {
  return db.lines.find(l => l.id === lineId) || null;
}

function findShade(line, shadeId) {
  return (line && line.shades.find(s => s.id === shadeId)) || null;
}

/** Score one candidate against the shade the user wears. Lower is better. */
function scoreShade(from, cand, preferUndertone) {
  const dE = deltaE2000(from.lab, cand.lab);
  const differs = !!(from.undertone && cand.undertone && from.undertone !== cand.undertone);
  return { shade: cand, dE, sameUndertone: !!(from.undertone && cand.undertone && !differs),
           score: dE + (preferUndertone && differs ? UNDERTONE_PENALTY : 0) };
}

/** The n closest shades to `from` in `line`, best first. Shades without usable colour are skipped. */
function matchesIn(line, from, n = 3, preferUndertone = false) {
  if (!from || !from.lab) return [];
  return line.shades
    .filter(s => s.lab && s !== from)
    .map(s => scoreShade(from, s, preferUndertone))
    .sort((x, y) => x.score - y.score || x.dE - y.dE)
    .slice(0, n);
}

/** Best match in every other line, closest lines first. */
function bestAcross(db, fromLineId, from, preferUndertone = false) {
  return db.lines
    .filter(l => l.id !== fromLineId)
    .map(l => ({ line: l, matches: matchesIn(l, from, 2, preferUndertone) }))
    .filter(r => r.matches.length)
    .sort((x, y) => x.matches[0].score - y.matches[0].score);
}
