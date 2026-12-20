// OpenNISAR — 60fps Interactive Canvas Engines

function setupHiDpiCanvas(canvas) {
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;
  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = Math.max(1, r.width);
    h = Math.max(1, r.height);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  return { ctx, getSize: () => ({ w, h }), cleanup: () => ro.disconnect() };
}

// ---------------------------------------------------------------------------
// 1. ONR-NODE LIVING ORBITAL SCREENSAVER (240 km swath + H3-7 hex + live tile)
// ---------------------------------------------------------------------------
export function mountScreensaver(state) {
  const liveCanvas = document.getElementById('ss-live-layer');
  const scanCanvas = document.getElementById('ss-tile-scan');
  if (!liveCanvas) return () => {};

  const main = setupHiDpiCanvas(liveCanvas);
  const tile = scanCanvas ? setupHiDpiCanvas(scanCanvas) : null;

  const drawHex = (ctx, cx, cy, r) => {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = (Math.PI / 3) * i - Math.PI / 6;
      const x = cx + r * Math.cos(a);
      const y = cy + r * Math.sin(a);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.closePath();
  };

  let raf = 0;
  const t0 = performance.now();

  const frame = (now) => {
    raf = requestAnimationFrame(frame);
    const t = (now - t0) * 0.001;
    const { w, h } = main.getSize();
    const ctx = main.ctx;
    ctx.clearRect(0, 0, w, h);

    // Live UTC clock update
    const clockEl = document.getElementById('ss-clock-txt');
    if (clockEl) {
      const utc = new Date().toISOString().slice(11, 19);
      const loc = state.liveLoc;
      const coord = loc ? `${loc.lat >= 0 ? loc.lat.toFixed(1) + '°N' : (-loc.lat).toFixed(1) + '°S'}, ${loc.lon >= 0 ? loc.lon.toFixed(1) + '°E' : (-loc.lon).toFixed(1) + '°W'}` : '27.7°N, 85.3°E';
      clockEl.textContent = `LIVE ORBITAL PASS · ${utc} UTC · 747 KM · ${coord}`;
    }

    // In Zero-UI mode, keep only a whisper-subtle sweeping orbital swath
    const isZero = state.ambientMode === 'zeroui';

    // Diagonal 240 km NISAR ground swath sweeping left -> right
    const sweep = ((t * 0.055) % 1.35) - 0.18;
    const bx = sweep * w;
    const bandW = Math.max(120, w * 0.22);

    ctx.save();
    const grad = ctx.createLinearGradient(bx - bandW, 0, bx + bandW, 0);
    grad.addColorStop(0, 'rgba(205, 82, 61, 0)');
    grad.addColorStop(0.42, isZero ? 'rgba(205, 82, 61, 0.05)' : 'rgba(205, 82, 61, 0.11)');
    grad.addColorStop(0.5, isZero ? 'rgba(255, 195, 175, 0.12)' : 'rgba(255, 190, 170, 0.24)');
    grad.addColorStop(0.58, isZero ? 'rgba(205, 82, 61, 0.05)' : 'rgba(205, 82, 61, 0.11)');
    grad.addColorStop(1, 'rgba(205, 82, 61, 0)');

    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(bx - bandW + h * 0.14, 0);
    ctx.lineTo(bx + bandW + h * 0.14, 0);
    ctx.lineTo(bx + bandW - h * 0.14, h);
    ctx.lineTo(bx - bandW - h * 0.14, h);
    ctx.closePath();
    ctx.fill();

    // Leading radar wave edge
    ctx.strokeStyle = isZero ? 'rgba(255, 210, 195, 0.18)' : 'rgba(255, 200, 180, 0.45)';
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.moveTo(bx + h * 0.14, 0);
    ctx.lineTo(bx - h * 0.14, h);
    ctx.stroke();

    // Illuminated H3-7 5 km hexagonal grid near the active radar swath
    if (!isZero) {
      const hexR = Math.max(20, Math.min(34, w * 0.025));
      const dx = hexR * 1.732;
      const dy = hexR * 1.5;
      let activeHex = null;
      let minDist = Infinity;

      const targetX = w * 0.52 + Math.sin(t * 0.25) * w * 0.12;
      const targetY = h * 0.46 + Math.cos(t * 0.18) * h * 0.08;

      for (let row = 1; row < Math.ceil(h / dy); row++) {
        const cy = row * dy;
        if (cy < h * 0.16 || cy > h * 0.84) continue;
        const offsetX = (row % 2) * (dx * 0.5);
        for (let col = 0; col < Math.ceil(w / dx) + 1; col++) {
          const cx = col * dx + offsetX;
          const beamXAtY = bx + (0.5 - cy / h) * h * 0.28;
          const distToBeam = Math.abs(cx - beamXAtY);
          if (distToBeam > bandW * 0.92) continue;

          const falloff = Math.max(0, 1 - distToBeam / (bandW * 0.92));
          drawHex(ctx, cx, cy, hexR * 0.9);
          ctx.strokeStyle = `rgba(255, 224, 212, ${falloff * 0.28})`;
          ctx.lineWidth = 0.9;
          ctx.stroke();

          if (falloff > 0.72) {
            ctx.fillStyle = `rgba(205, 82, 61, ${(falloff - 0.72) * 0.28})`;
            ctx.fill();
          }

          const dT = Math.hypot(cx - targetX, cy - targetY);
          if (dT < minDist) {
            minDist = dT;
            activeHex = { cx, cy };
          }
        }
      }

      // Highlight the currently computing 5 km H3 cell
      if (activeHex) {
        const pulse = 0.65 + 0.35 * Math.sin(t * 4.2);
        drawHex(ctx, activeHex.cx, activeHex.cy, hexR * 0.95);
        ctx.fillStyle = `rgba(205, 82, 61, ${0.22 * pulse})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(255, 255, 255, ${0.75 * pulse})`;
        ctx.lineWidth = 1.6;
        ctx.stroke();

        // Crisp subtle callout line from active hex
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.48)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(activeHex.cx + hexR, activeHex.cy - hexR * 0.3);
        ctx.lineTo(activeHex.cx + hexR + 36, activeHex.cy - hexR * 0.3 - 22);
        ctx.lineTo(activeHex.cx + hexR + 132, activeHex.cy - hexR * 0.3 - 22);
        ctx.stroke();

        ctx.font = '500 10px "Geist Mono", monospace';
        ctx.fillStyle = 'rgba(255, 255, 255, 0.9)';
        ctx.fillText('H3-7 ACTIVE CELL', activeHex.cx + hexR + 40, activeHex.cy - hexR * 0.3 - 27);
      }
    }
    ctx.restore();

    // Live NASA radar tile scanline unwrapping inset
    if (tile && !isZero) {
      const { w: tw, h: th } = tile.getSize();
      const tctx = tile.ctx;
      tctx.clearRect(0, 0, tw, th);

      const prog = (t * 0.16) % 1;
      const pctEl = document.getElementById('at-pct');
      if (pctEl) pctEl.textContent = `${String(Math.floor(prog * 100)).padStart(2, '0')}%`;

      const scanX = prog * tw;
      // Darken un-unwrapped portion slightly to show live solve progression
      tctx.fillStyle = 'rgba(5, 7, 12, 0.52)';
      tctx.fillRect(scanX, 0, tw - scanX, th);

      // Glowing phase-unwrap scanline
      const sg = tctx.createLinearGradient(scanX - 24, 0, scanX + 4, 0);
      sg.addColorStop(0, 'rgba(205, 82, 61, 0)');
      sg.addColorStop(1, 'rgba(205, 82, 61, 0.72)');
      tctx.fillStyle = sg;
      tctx.fillRect(scanX - 24, 0, 28, th);

      tctx.strokeStyle = '#ffffff';
      tctx.lineWidth = 1.4;
      tctx.beginPath();
      tctx.moveTo(scanX, 0);
      tctx.lineTo(scanX, th);
      tctx.stroke();
    }
  };

  raf = requestAnimationFrame(frame);
  return () => {
    cancelAnimationFrame(raf);
    main.cleanup();
    if (tile) tile.cleanup();
  };
}

// ---------------------------------------------------------------------------
// 2. 3D ISOMETRIC DUAL-BAND SPATIAL LAB
// ---------------------------------------------------------------------------
export function mountRadarLab(state) {
  const canvas = document.getElementById('radar-spatial');
  if (!canvas) return () => {};
  const { ctx, getSize, cleanup } = setupHiDpiCanvas(canvas);

  const iso = (x, y, z, cx, cy, s) => [
    cx + (x - y) * 0.866 * s,
    cy + (x + y) * 0.5 * s - z * s
  ];

  const scenes = {
    forest: { mode: 'BIOSPHERE · CANOPY', lb: '-7.4 dB · Ground Soil', sb: '-11.8 dB · Leaf Canopy', sig: '0% cloud loss' },
    flood:  { mode: 'HYDROLOGY · MONSOON', lb: '-16.2 dB · Open Water', sb: '-4.1 dB · Flooded Crops', sig: 'Cloud-free map' },
    city:   { mode: 'URBAN · SUBSIDENCE', lb: '-22.4 mm/yr · Aquifer', sb: '-22.1 mm/yr · 2.5× phase', sig: 'Sub-cm precision' },
    quake:  { mode: 'TECTONICS · RUPTURE', lb: '+15.0 cm · Fault Slip', sb: 'Dual-band cross-check', sig: '8.07 s solve' }
  };

  let raf = 0;
  const t0 = performance.now();

  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const { w, h } = getSize();
    ctx.clearRect(0, 0, w, h);

    const sc = state.radarScene || 'forest';
    const meta = scenes[sc] || scenes.forest;
    const mEl = document.getElementById('sf-mode');
    const lEl = document.getElementById('sf-lband');
    const sEl = document.getElementById('sf-sband');
    const gEl = document.getElementById('sf-sig');
    if (mEl) mEl.textContent = meta.mode;
    if (lEl) lEl.textContent = meta.lb;
    if (sEl) sEl.textContent = meta.sb;
    if (gEl) gEl.textContent = meta.sig;

    const cx = w * 0.5, cy = h * 0.64, s = Math.min(w * 0.035, 30);

    // Terrain isometric slab
    const corners = [
      iso(-4.5, -4.5, 0, cx, cy, s),
      iso(4.5, -4.5, 0, cx, cy, s),
      iso(4.5, 4.5, 0, cx, cy, s),
      iso(-4.5, 4.5, 0, cx, cy, s)
    ];
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#141413';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    corners.forEach((p, i) => (i === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    // Subtle grid lines on terrain
    ctx.strokeStyle = 'rgba(20,20,19,0.08)';
    ctx.lineWidth = 0.8;
    for (let g = -3.5; g <= 3.5; g += 1.75) {
      const a = iso(g, -4.5, 0, cx, cy, s), b = iso(g, 4.5, 0, cx, cy, s);
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      const c = iso(-4.5, g, 0, cx, cy, s), d = iso(4.5, g, 0, cx, cy, s);
      ctx.beginPath(); ctx.moveTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.stroke();
    }

    // Scene-specific 3D geometry
    if (sc === 'forest') {
      for (let gx = -2.8; gx <= 2.8; gx += 1.4) {
        for (let gy = -2.2; gy <= 2.2; gy += 1.4) {
          const base = iso(gx, gy, 0, cx, cy, s);
          const top = iso(gx, gy, 1.8, cx, cy, s);
          ctx.strokeStyle = '#3b4a3d'; ctx.lineWidth = 1.2;
          ctx.beginPath(); ctx.moveTo(base[0], base[1]); ctx.lineTo(top[0], top[1]); ctx.stroke();
          ctx.fillStyle = 'rgba(38, 134, 85, 0.22)';
          ctx.strokeStyle = '#268655';
          ctx.beginPath(); ctx.ellipse(top[0], top[1], s * 0.55, s * 0.34, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        }
      }
    } else if (sc === 'flood') {
      const water = [
        iso(-3.2, -3.2, 0.08, cx, cy, s), iso(3.2, -3.2, 0.08, cx, cy, s),
        iso(3.2, 3.2, 0.08, cx, cy, s), iso(-3.2, 3.2, 0.08, cx, cy, s)
      ];
      ctx.fillStyle = 'rgba(42, 118, 178, 0.22)';
      ctx.strokeStyle = '#2a76b2';
      ctx.beginPath();
      water.forEach((p, i) => (i === 0 ? ctx.moveTo(p[0], p[1]) : ctx.lineTo(p[0], p[1])));
      ctx.closePath(); ctx.fill(); ctx.stroke();
    } else if (sc === 'city') {
      const sink = Math.sin(t * 1.4) * 0.25;
      const blocks = [[-2, -1.5, 2.2], [0, -1, 2.8 + sink], [2, -0.5, 1.9], [-1, 1.5, 2.4 + sink], [1.5, 1.8, 1.6]];
      blocks.forEach(([bx, by, bh]) => {
        const b = iso(bx, by, 0, cx, cy, s), tp = iso(bx, by, bh, cx, cy, s);
        ctx.strokeStyle = '#141413'; ctx.fillStyle = 'rgba(205, 82, 61, 0.14)';
        ctx.fillRect(tp[0] - s * 0.45, tp[1], s * 0.9, b[1] - tp[1]);
        ctx.strokeRect(tp[0] - s * 0.45, tp[1], s * 0.9, b[1] - tp[1]);
      });
    } else {
      const shift = Math.sin(t * 1.6) * 0.55;
      const p1 = iso(-4, 0, 0.05, cx, cy, s), p2 = iso(4, 0, 0.05, cx, cy, s);
      ctx.strokeStyle = '#cd523d'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
      const q1 = iso(-2 + shift, -1.8, 0.3, cx, cy, s), q2 = iso(2 + shift, -1.8, 0.3, cx, cy, s);
      ctx.strokeStyle = '#141413'; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(q1[0], q1[1]); ctx.lineTo(q2[0], q2[1]); ctx.stroke();
    }

    // Cloud layer above terrain (radar passes straight through)
    const cloudY = cy - s * 4.3;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
    ctx.strokeStyle = 'rgba(20, 20, 19, 0.18)';
    ctx.lineWidth = 1;
    [-65, -20, 28, 72].forEach((ox, idx) => {
      ctx.beginPath();
      ctx.ellipse(cx + ox + Math.sin(t * 0.4 + idx) * 6, cloudY + (idx % 2) * 6, 36, 15, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    });
    ctx.font = '500 10px "Geist Mono", monospace';
    ctx.fillStyle = '#76766e';
    ctx.fillText('STORM CLOUD COVER (0% RADAR LOSS)', cx - 102, cloudY - 22);

    // L-band (24 cm) & S-band (9 cm) dual-band animated waves from NISAR top-left
    const satX = cx - s * 5.2, satY = cy - s * 6.2;
    const hitL = iso(-0.4, 0.4, 0, cx, cy, s);
    const hitS = iso(1.2, -0.8, sc === 'forest' ? 1.8 : 0.1, cx, cy, s);

    const drawWave = (x1, y1, x2, y2, color, freq, label) => {
      const steps = 48;
      ctx.strokeStyle = color; ctx.lineWidth = 1.7;
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const u = i / steps;
        const bx = x1 + (x2 - x1) * u;
        const by = y1 + (y2 - y1) * u;
        const amp = Math.sin(u * Math.PI) * 7 * Math.sin(u * freq - t * 6);
        const nx = -(y2 - y1) / Math.hypot(x2 - x1, y2 - y1);
        const ny = (x2 - x1) / Math.hypot(x2 - x1, y2 - y1);
        if (i === 0) ctx.moveTo(bx + nx * amp, by + ny * amp);
        else ctx.lineTo(bx + nx * amp, by + ny * amp);
      }
      ctx.stroke();
      ctx.fillStyle = color;
      ctx.beginPath(); ctx.arc(x2, y2, 4, 0, Math.PI * 2); ctx.fill();
      ctx.font = '600 10px "Geist Mono", monospace';
      ctx.fillText(label, x2 + 8, y2 + 4);
    };

    drawWave(satX, satY, hitL[0], hitL[1], '#cd523d', 22, 'L-BAND 24 CM');
    drawWave(satX + 20, satY + 6, hitS[0], hitS[1], '#141413', 42, 'S-BAND 9 CM');

    // Satellite node marker
    ctx.fillStyle = '#141413';
    ctx.fillRect(satX - 10, satY - 6, 20, 12);
    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillText('NISAR · 747 KM', satX - 10, satY - 12);
  };

  raf = requestAnimationFrame(draw);
  return () => { cancelAnimationFrame(raf); cleanup(); };
}

// ---------------------------------------------------------------------------
// 3. AXONOMETRIC NISAR SPACECRAFT CAD STUDIO
// ---------------------------------------------------------------------------
const AXON_PARTS = [
  { num: '01 /', partner: 'NASA JPL · REFLECTOR SUBSYSTEM', title: '12-Meter Gold-Plated AstroMesh Reflector', desc: 'Spun from gold-plated molybdenum wire mesh. Folds into a compact cylinder inside GSLV-F16\'s 4 m fairing and unfurls like an umbrella in orbit to focus both L-band and S-band beams.' },
  { num: '02 /', partner: 'NASA JPL · DEPLOYABLE STRUCTURE', title: '9-Meter Articulated Carbon-Composite Boom', desc: 'Stiff graphite-epoxy truss holding the 12 m drum reflector at the exact focal distance from the dual-band radar feeds with sub-millimeter thermal stability.' },
  { num: '03 /', partner: 'NASA JPL · PRIMARY PAYLOAD', title: 'L-Band (1.257 GHz / 24 cm) SweepSAR Radar', desc: 'Penetrates dense forest canopies, smoke, and clouds to measure centimeter-to-millimeter Earth motion, biomass, and ice-sheet velocity across a 240 km swath.' },
  { num: '04 /', partner: 'ISRO SAC · DUAL-BAND PAYLOAD', title: 'S-Band (3.20 GHz / 9 cm) SweepSAR Radar', desc: '2.5× higher phase sensitivity than L-band; maps crops, seasonal snow, soil moisture, and urban deformation over India and high-priority zones.' },
  { num: '05 /', partner: 'ISRO URSC · SPACECRAFT PLATFORM', title: 'Modified ISRO I-3K Spacecraft Bus', desc: 'Three-axis stabilized ~2,392 kg flight bus wrapped in gold Kapton MLI with 9 Tbit onboard solid-state recorder and dual Ka-band downlinks.' },
  { num: '06 /', partner: 'ISRO · POWER SUBSYSTEM', title: 'Dual Deployable GaAs Solar Arrays (5.0–6.5 kW)', desc: 'Tracks continuous dawn–dusk sunlight along the 6:00 AM / 6:00 PM Sun-synchronous orbit so both radars scan day and night without battery fade.' }
];

export function mountAxonometricCad(state) {
  const canvas = document.getElementById('nisar-axon');
  if (!canvas) return () => {};
  const { ctx, getSize, cleanup } = setupHiDpiCanvas(canvas);

  const iso = (x, y, z, cx, cy, sc) => [
    cx + (x - y) * 0.866 * sc,
    cy + (x + y) * 0.45 * sc - z * sc
  ];

  const drawBox = (x, y, z, dx, dy, dz, cx, cy, sc, stroke, fill) => {
    const p = [
      iso(x, y, z, cx, cy, sc), iso(x + dx, y, z, cx, cy, sc),
      iso(x + dx, y + dy, z, cx, cy, sc), iso(x, y + dy, z, cx, cy, sc),
      iso(x, y, z + dz, cx, cy, sc), iso(x + dx, y, z + dz, cx, cy, sc),
      iso(x + dx, y + dy, z + dz, cx, cy, sc), iso(x, y + dy, z + dz, cx, cy, sc)
    ];
    const face = (idxs) => {
      ctx.beginPath();
      idxs.forEach((k, i) => (i === 0 ? ctx.moveTo(p[k][0], p[k][1]) : ctx.lineTo(p[k][0], p[k][1])));
      ctx.closePath();
      ctx.fillStyle = fill; ctx.fill();
      ctx.strokeStyle = stroke; ctx.lineWidth = 1.2; ctx.stroke();
    };
    face([4, 5, 6, 7]);
    face([1, 2, 6, 5]);
    face([2, 3, 7, 6]);
  };

  const pin = (x, y, label, active) => {
    ctx.beginPath(); ctx.arc(x, y, 12, 0, Math.PI * 2);
    ctx.fillStyle = active ? '#cd523d' : '#ffffff';
    ctx.fill();
    ctx.strokeStyle = active ? '#cd523d' : '#141413';
    ctx.lineWidth = 1.3; ctx.stroke();
    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = active ? '#ffffff' : '#141413';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(label, x, y + 0.5);
    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
  };

  let deployT = 1, explodeT = 0;
  let raf = 0;
  const t0 = performance.now();

  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const { w, h } = getSize();
    const tgtDeploy = state.axonMode === 'stowed' ? 0 : 1;
    const tgtExplode = state.axonMode === 'exploded' ? 1 : 0;
    deployT += (tgtDeploy - deployT) * 0.08;
    explodeT += (tgtExplode - explodeT) * 0.08;

    const info = AXON_PARTS[state.axonPart] || AXON_PARTS[0];
    const nEl = document.getElementById('ax-num');
    const pEl = document.getElementById('ax-partner');
    const tEl = document.getElementById('ax-title');
    const dEl = document.getElementById('ax-desc');
    if (nEl) nEl.textContent = info.num;
    if (pEl) pEl.textContent = info.partner;
    if (tEl) tEl.textContent = info.title;
    if (dEl) dEl.textContent = info.desc;

    ctx.clearRect(0, 0, w, h);
    const cx = w * 0.5, cy = h * 0.68, sc = Math.min(w * 0.025, 24);
    const sel = state.axonPart;

    if (explodeT > 0.04) {
      ctx.strokeStyle = `rgba(205, 82, 61, ${explodeT * 0.45})`;
      ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      const a0 = iso(0, 0, -2, cx, cy, sc), a1 = iso(0, 0, 12.5, cx, cy, sc);
      ctx.beginPath(); ctx.moveTo(a0[0], a0[1]); ctx.lineTo(a1[0], a1[1]); ctx.stroke();
      ctx.setLineDash([]);
    }

    const wingSpan = 1.4 + deployT * 5.8;
    const wingOff = explodeT * 2.4;
    drawBox(-2.2 - wingSpan - wingOff, -0.7, 0.3, wingSpan, 1.4, 0.12, cx, cy, sc, sel === 5 ? '#cd523d' : '#252523', sel === 5 ? 'rgba(205,82,61,0.16)' : 'rgba(255,255,255,0.9)');
    drawBox(2.2 + wingOff, -0.7, 0.3, wingSpan, 1.4, 0.12, cx, cy, sc, sel === 5 ? '#cd523d' : '#252523', sel === 5 ? 'rgba(205,82,61,0.16)' : 'rgba(255,255,255,0.9)');

    const busZ = -explodeT * 1.4;
    drawBox(-1.6, -1.6, busZ - 0.6, 3.2, 3.2, 2.4, cx, cy, sc, sel === 4 ? '#cd523d' : '#141413', sel === 4 ? 'rgba(205,82,61,0.18)' : 'rgba(255,255,255,0.96)');

    const lOff = explodeT * 2.2;
    drawBox(1.7 + lOff, -1.3, 0.2 + explodeT * 0.8, 2.6, 2.6, 1.5, cx, cy, sc, sel === 2 ? '#cd523d' : '#141413', sel === 2 ? 'rgba(205,82,61,0.22)' : 'rgba(247,246,242,0.96)');
    drawBox(1.9 + lOff * 1.35, -1.0, 1.9 + explodeT * 1.5, 1.8, 1.8, 0.7, cx, cy, sc, sel === 3 ? '#cd523d' : '#141413', sel === 3 ? 'rgba(205,82,61,0.22)' : 'rgba(247,246,242,0.96)');

    const boomTopZ = 2.6 + deployT * 5.6 + explodeT * 1.4;
    const boomTopX = -0.4 - deployT * 1.4;
    const bBase = iso(0, 0, 1.8 + explodeT * 0.4, cx, cy, sc);
    const bMid = iso(boomTopX * 0.5, 0, (1.8 + boomTopZ) * 0.5, cx, cy, sc);
    const bTop = iso(boomTopX, 0, boomTopZ, cx, cy, sc);
    ctx.strokeStyle = sel === 1 ? '#cd523d' : '#141413';
    ctx.lineWidth = sel === 1 ? 3.2 : 2.2;
    ctx.beginPath(); ctx.moveTo(bBase[0], bBase[1]); ctx.lineTo(bMid[0], bMid[1]); ctx.lineTo(bTop[0], bTop[1]); ctx.stroke();

    const dishR = (0.9 + deployT * 4.4) * sc;
    const dishH = (2.6 - deployT * 1.2) * sc;
    const dishCenter = iso(boomTopX + deployT * 1.6, 0, boomTopZ + 1.2 + explodeT * 2.2, cx, cy, sc);
    ctx.strokeStyle = sel === 0 ? '#cd523d' : '#141413';
    ctx.lineWidth = sel === 0 ? 1.8 : 1.25;
    ctx.fillStyle = sel === 0 ? 'rgba(205,82,61,0.14)' : 'rgba(255,255,255,0.78)';
    ctx.beginPath(); ctx.ellipse(dishCenter[0], dishCenter[1], dishR, dishR * 0.42, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(dishCenter[0], dishCenter[1] - dishH, dishR, dishR * 0.42, 0, 0, Math.PI * 2); ctx.stroke();
    for (let k = 0; k < 12; k++) {
      const a = (k / 12) * Math.PI * 2 + t * 0.12 * deployT;
      const rx = dishCenter[0] + Math.cos(a) * dishR;
      const ry = dishCenter[1] + Math.sin(a) * dishR * 0.42;
      ctx.strokeStyle = sel === 0 ? 'rgba(205,82,61,0.55)' : 'rgba(20,20,19,0.26)';
      ctx.lineWidth = 0.85;
      ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx, ry - dishH); ctx.stroke();
    }

    pin(dishCenter[0] + dishR + 18, dishCenter[1] - dishH * 0.5, '01', sel === 0);
    pin(bMid[0] - 24, bMid[1], '02', sel === 1);
    const pL = iso(3.4 + lOff, 0.2, 1.0 + explodeT * 0.8, cx, cy, sc);
    const pS = iso(3.2 + lOff * 1.35, 0.1, 2.8 + explodeT * 1.5, cx, cy, sc);
    const pBus = iso(-0.8, 1.8, busZ + 0.2, cx, cy, sc);
    const pWing = iso(-2.2 - wingSpan * 0.6 - wingOff, 0, 1.0, cx, cy, sc);
    pin(pL[0] + 18, pL[1], '03', sel === 2);
    pin(pS[0] + 18, pS[1] - 10, '04', sel === 3);
    pin(pBus[0] - 16, pBus[1] + 12, '05', sel === 4);
    pin(pWing[0], pWing[1] - 16, '06', sel === 5);

    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = '#76766e';
    ctx.fillText(`STATE: ${state.axonMode.toUpperCase()}  ·  SELECT SUBSYSTEM BELOW`, 20, 26);
  };

  raf = requestAnimationFrame(draw);
  return () => { cancelAnimationFrame(raf); cleanup(); };
}

// ---------------------------------------------------------------------------
// 4. ONR-CORE STREAMING ARCHITECTURE PIPELINE DIAGRAM
// ---------------------------------------------------------------------------
export function mountCorePipeline() {
  const canvas = document.getElementById('core-pipeline');
  if (!canvas) return () => {};
  const { ctx, getSize, cleanup } = setupHiDpiCanvas(canvas);

  const stages = [
    { k: '01 INGEST', t: 'NASA ASF / ISRO', s: 'HTTP Range + CMR' },
    { k: '02 SUBSET', t: 'Windowed HDF5', s: 'Region-only slice' },
    { k: '03 PHYSICS', t: 'ONR-CORE (Rust)', s: '<100 MB RSS · 5 layers' },
    { k: '04 STORE', t: 'PostGIS + COG', s: 'Native UTM / EASE-2' },
    { k: '05 SERVE', t: 'CLI · MCP · Pulse', s: 'Full CRID provenance' }
  ];

  let raf = 0;
  const t0 = performance.now();

  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const { w, h } = getSize();
    ctx.clearRect(0, 0, w, h);

    const padX = 28;
    const gap = 18;
    const boxW = (w - padX * 2 - gap * (stages.length - 1)) / stages.length;
    const boxH = 112;
    const y = (h - boxH) * 0.5;

    // Connecting line + traveling data packets
    ctx.strokeStyle = 'rgba(20, 20, 19, 0.2)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(padX + boxW * 0.5, y + boxH * 0.5);
    ctx.lineTo(w - padX - boxW * 0.5, y + boxH * 0.5);
    ctx.stroke();

    for (let p = 0; p < 3; p++) {
      const u = ((t * 0.28 + p * 0.33) % 1);
      const px = padX + boxW * 0.5 + u * (w - padX * 2 - boxW);
      ctx.fillStyle = '#cd523d';
      ctx.beginPath(); ctx.arc(px, y + boxH * 0.5, 4.5, 0, Math.PI * 2); ctx.fill();
    }

    stages.forEach((st, i) => {
      const x = padX + i * (boxW + gap);
      const active = Math.floor(t * 0.9) % stages.length === i;
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = active ? '#cd523d' : '#c8c7be';
      ctx.lineWidth = active ? 1.8 : 1.1;
      ctx.beginPath();
      ctx.roundRect(x, y, boxW, boxH, 8);
      ctx.fill(); ctx.stroke();

      ctx.font = '600 10px "Geist Mono", monospace';
      ctx.fillStyle = active ? '#cd523d' : '#76766e';
      ctx.fillText(st.k, x + 14, y + 28);

      ctx.font = '600 14px "Inter", sans-serif';
      ctx.fillStyle = '#141413';
      ctx.fillText(st.t, x + 14, y + 58);

      ctx.font = '400 11px "Geist Mono", monospace';
      ctx.fillStyle = '#76766e';
      ctx.fillText(st.s, x + 14, y + 84);
    });
  };

  raf = requestAnimationFrame(draw);
  return () => { cancelAnimationFrame(raf); cleanup(); };
}

// ---------------------------------------------------------------------------
// 5. ONR-NODE 2-OF-3 QUORUM CONSENSUS DIAGRAM
// ---------------------------------------------------------------------------
export function mountNodeNetwork() {
  const canvas = document.getElementById('node-network');
  if (!canvas) return () => {};
  const { ctx, getSize, cleanup } = setupHiDpiCanvas(canvas);

  let raf = 0;
  const t0 = performance.now();

  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const { w, h } = getSize();
    ctx.clearRect(0, 0, w, h);

    const col1 = w * 0.14;
    const col2 = w * 0.44;
    const col3 = w * 0.72;
    const col4 = w * 0.9;
    const cy = h * 0.5;
    const nodesY = [h * 0.24, h * 0.5, h * 0.76];

    const drawNode = (x, y, label, sub, accent = false) => {
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = accent ? '#cd523d' : '#c8c7be';
      ctx.lineWidth = accent ? 1.8 : 1.2;
      ctx.beginPath(); ctx.roundRect(x - 68, y - 26, 136, 52, 8); ctx.fill(); ctx.stroke();
      ctx.font = '600 12px "Inter", sans-serif';
      ctx.fillStyle = '#141413';
      ctx.textAlign = 'center';
      ctx.fillText(label, x, y - 3);
      ctx.font = '500 10px "Geist Mono", monospace';
      ctx.fillStyle = accent ? '#cd523d' : '#76766e';
      ctx.fillText(sub, x, y + 14);
      ctx.textAlign = 'left';
    };

    // Wires
    ctx.strokeStyle = 'rgba(20, 20, 19, 0.2)';
    ctx.lineWidth = 1.3;
    nodesY.forEach((ny) => {
      ctx.beginPath(); ctx.moveTo(col1 + 68, cy); ctx.lineTo(col2 - 68, ny); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(col2 + 68, ny); ctx.lineTo(col3 - 68, cy); ctx.stroke();
    });
    ctx.beginPath(); ctx.moveTo(col3 + 68, cy); ctx.lineTo(col4 - 68, cy); ctx.stroke();

    // Animated verification pulses
    const u = (t * 0.4) % 1;
    nodesY.forEach((ny, idx) => {
      const px1 = col1 + 68 + (col2 - col1 - 136) * u;
      const py1 = cy + (ny - cy) * u;
      ctx.fillStyle = '#cd523d';
      ctx.beginPath(); ctx.arc(px1, py1, 3.5, 0, Math.PI * 2); ctx.fill();

      const px2 = col2 + 68 + (col3 - col2 - 136) * ((u + 0.5) % 1);
      const py2 = ny + (cy - ny) * ((u + 0.5) % 1);
      ctx.fillStyle = idx < 2 ? '#268655' : '#a7a69f';
      ctx.beginPath(); ctx.arc(px2, py2, 3.5, 0, Math.PI * 2); ctx.fill();
    });

    drawNode(col1, cy, '5 km H3 Tile', 'COORDINATOR', true);
    drawNode(col2, nodesY[0], 'Node · Bengaluru', 'IDLE CPU · AGREED');
    drawNode(col2, nodesY[1], 'Node · Berlin', 'IDLE CPU · AGREED');
    drawNode(col2, nodesY[2], 'Node · Kyoto', '3RD CHECK');
    drawNode(col3, cy, '2-of-3 Quorum', 'HUMAN VERIFY', true);
    drawNode(col4, cy, 'Pulse Index', 'POSTGIS COMMIT');
  };

  raf = requestAnimationFrame(draw);
  return () => { cancelAnimationFrame(raf); cleanup(); };
}
