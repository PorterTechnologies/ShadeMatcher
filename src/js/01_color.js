// ShadeMatcher · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
// Colour math. Pure functions; tests load this file on its own (tests/engine.test.mjs).

const RAD = Math.PI / 180;

/** CIEDE2000 colour difference between two CIELAB colours [L, a, b] (kL = kC = kH = 1). */
function deltaE2000(lab1, lab2) {
  const [L1, a1, b1] = lab1, [L2, a2, b2] = lab2;
  const C1 = Math.hypot(a1, b1), C2 = Math.hypot(a2, b2);
  const Cbar7 = ((C1 + C2) / 2) ** 7;
  const G = 0.5 * (1 - Math.sqrt(Cbar7 / (Cbar7 + 25 ** 7)));
  const a1p = (1 + G) * a1, a2p = (1 + G) * a2;
  const C1p = Math.hypot(a1p, b1), C2p = Math.hypot(a2p, b2);
  const hue = (b, a) => { if (a === 0 && b === 0) return 0; const h = Math.atan2(b, a) / RAD; return h < 0 ? h + 360 : h; };
  const h1p = hue(b1, a1p), h2p = hue(b2, a2p);

  const dLp = L2 - L1, dCp = C2p - C1p;
  let dhp = 0;
  if (C1p * C2p !== 0) {
    dhp = h2p - h1p;
    if (dhp > 180) dhp -= 360; else if (dhp < -180) dhp += 360;
  }
  const dHp = 2 * Math.sqrt(C1p * C2p) * Math.sin(dhp / 2 * RAD);

  const Lbp = (L1 + L2) / 2, Cbp = (C1p + C2p) / 2;
  let hbp = h1p + h2p;
  if (C1p * C2p !== 0) {
    if (Math.abs(h1p - h2p) <= 180) hbp /= 2;
    else hbp = (h1p + h2p < 360) ? (hbp + 360) / 2 : (hbp - 360) / 2;
  }
  const T = 1 - 0.17 * Math.cos((hbp - 30) * RAD) + 0.24 * Math.cos(2 * hbp * RAD)
          + 0.32 * Math.cos((3 * hbp + 6) * RAD) - 0.20 * Math.cos((4 * hbp - 63) * RAD);
  const dTheta = 30 * Math.exp(-(((hbp - 275) / 25) ** 2));
  const Cbp7 = Cbp ** 7;
  const RC = 2 * Math.sqrt(Cbp7 / (Cbp7 + 25 ** 7));
  const SL = 1 + (0.015 * (Lbp - 50) ** 2) / Math.sqrt(20 + (Lbp - 50) ** 2);
  const SC = 1 + 0.045 * Cbp, SH = 1 + 0.015 * Cbp * T;
  const RT = -Math.sin(2 * dTheta * RAD) * RC;
  return Math.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH));
}

/** Hue angle in degrees: for skin tones, higher reads more golden/yellow, lower more red/rosy. */
function hueAngle(lab) {
  const h = Math.atan2(lab[2], lab[1]) / RAD;
  return h < 0 ? h + 360 : h;
}

/** How much a colour difference matters, in words. Thresholds are ΔE2000. */
function closeness(dE) {
  if (dE < 2) return { key: 'very-close', text: 'Very close' };
  if (dE < 4) return { key: 'close', text: 'Close' };
  if (dE < 7) return { key: 'near', text: 'Nearby' };
  return { key: 'rough', text: 'Rough match' };
}

/** Plain-language difference of `to` compared with `from`, e.g. ["a bit darker", "more golden"]. */
function describeDiff(from, to) {
  const out = [];
  const dL = to[0] - from[0];
  if (Math.abs(dL) >= 1.5) out.push((Math.abs(dL) >= 5 ? 'noticeably ' : 'a bit ') + (dL > 0 ? 'lighter' : 'darker'));
  let dh = hueAngle(to) - hueAngle(from);
  if (dh > 180) dh -= 360; else if (dh < -180) dh += 360;
  if (Math.abs(dh) >= 3) out.push(dh > 0 ? 'more golden' : 'more rosy');
  const dC = Math.hypot(to[1], to[2]) - Math.hypot(from[1], from[2]);
  if (Math.abs(dC) >= 4) out.push(dC > 0 ? 'richer colour' : 'more muted');
  return out;
}
