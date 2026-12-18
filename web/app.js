// OpenNISAR — Cohesive IMAX Hero + Swiss Editorial & Live 3D ASCII Observatory

const ICONS = {
  motion: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="8" opacity="0.35"/><circle cx="12" cy="12" r="4"/><path d="M12 4v4"/></svg>`,
  change: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="4" y="4" width="16" height="16"/><path d="M12 4v16M4 12h16"/><rect x="12" y="12" width="8" height="8" fill="#CD523D" fill-opacity="0.25" stroke="#CD523D"/></svg>`,
  quake: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 12h4l3-6 4 12 3-6h6"/></svg>`,
  flood: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M12 3 6.5 10.5a6.5 6.5 0 1 0 11 0L12 3Z"/></svg>`,
  soil: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 16h18M3 20h18M12 4v9m0 0-3-3m3 3 3-3"/></svg>`,
  core: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="6" y="6" width="12" height="12"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>`,
  node: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="8"/><ellipse cx="12" cy="12" rx="8" ry="3" transform="rotate(-24 12 12)"/></svg>`,
  mcp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.5 11 15.5 7M8.5 13l7 4"/></svg>`,
  pro: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M12 3 4 6v6c0 4.8 3.2 8.2 8 9.5 4.8-1.3 8-4.7 8-9.5V6l-8-3Z"/></svg>`
};

// Global gazetteer so citizens immediately see WHERE NISAR is in plain English
const PLACES = [
  ['New Delhi, India', 28.6, 77.2], ['Mumbai, India', 19.1, 72.9], ['Bengaluru, India', 13.0, 77.6],
  ['Guwahati, Assam', 26.1, 91.7], ['Kathmandu, Himalayas', 27.7, 85.3], ['Singapore', 1.3, 103.8],
  ['Tokyo, Japan', 35.7, 139.7], ['Beijing, China', 39.9, 116.4], ['Sydney, Australia', -33.9, 151.2],
  ['Perth, Australia', -31.9, 115.9], ['Dubai, UAE', 25.2, 55.3], ['Cairo, Egypt', 30.0, 31.2],
  ['Nairobi, Kenya', -1.3, 36.8], ['Cape Town, South Africa', -33.9, 18.4], ['Lagos, Nigeria', 6.5, 3.4],
  ['London, UK', 51.5, -0.1], ['Paris, France', 48.9, 2.3], ['Lisbon, Portugal', 38.7, -9.1],
  ['Reykjavik, Iceland', 64.1, -21.9], ['Moscow, Russia', 55.8, 37.6], ['New York, USA', 40.7, -74.0],
  ['San Francisco, USA', 37.8, -122.4], ['Anchorage, Alaska', 61.2, -149.9], ['Mexico City, Mexico', 19.4, -99.1],
  ['Caracas, Venezuela', 10.5, -66.9], ['Lima, Peru', -12.0, -77.0], ['São Paulo, Brazil', -23.5, -46.6],
  ['Buenos Aires, Argentina', -34.6, -58.4], ['Honolulu, Pacific', 21.3, -157.8], ['Jakarta, Indonesia', -6.2, 106.8]
];

function locatePlace(lat, lon) {
  if (lat > 68) return { place: 'Arctic Polar Pass', detail: 'Scanning sea ice & Greenland' };
  if (lat < -62) return { place: 'Antarctic Ice Sheet', detail: 'Measuring glacier flow' };
  let best = null;
  let bestDist = Infinity;
  for (const [name, plat, plon] of PLACES) {
    const dLat = (lat - plat) * Math.PI / 180;
    const dLon = (lon - plon) * Math.PI / 180;
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat * Math.PI / 180) * Math.cos(plat * Math.PI / 180) * Math.sin(dLon / 2) ** 2;
    const km = 12742 * Math.asin(Math.sqrt(a));
    if (km < bestDist) { bestDist = km; best = name; }
  }
  if (bestDist < 1200) {
    return { place: `Near ${best}`, detail: `${Math.round(bestDist)} km away · ${lat >= 0 ? lat.toFixed(1) + '°N' : (-lat).toFixed(1) + '°S'}` };
  }
  const ocean = lon > 30 && lon < 115 && lat < 25 ? 'Indian Ocean' : (lon > -70 && lon < 15 ? 'Atlantic Ocean' : 'Pacific Ocean');
  return { place: `Over ${ocean}`, detail: `Heading toward ${best}` };
}

const EVIDENCE = [
  {
    id: 'pilot',
    label: '6-Region Pilot',
    img: '/assets/validation/validation_pilot_6aoi.png',
    title: 'Six live regions scanned directly from NASA radar archives',
    summary: 'Sinking ground in Mexico City, >26 cm earthquake shift in Venezuela, Himalayan slope tracking, Aravalli ridge disturbance, and monsoon soil moisture in Assam.',
    chips: ['6 live regions', '1.2s–20.8s stream', 'All-weather radar']
  },
  {
    id: 'mexico',
    label: 'Mexico City',
    img: '/assets/validation/validation_mexico_city_iono.png',
    title: 'Separating real sinking ground from upper-atmosphere distortion',
    summary: 'Removing 15–17 mm of space-weather tilt reveals the true central subsidence bowl sinking faster than 2 cm per month.',
    chips: ['3 consecutive passes', '17 mm tilt removed', '>2 cm/mo sinking']
  },
  {
    id: 'delhi',
    label: 'Delhi NCR',
    img: '/assets/validation/validation_delhi_ncr_iono.png',
    title: 'Cleaning 40 mm of atmospheric noise over Delhi NCR',
    summary: 'Without atmospheric cleanup, space weather mimics a false 40 mm tilt across NCR. ONR-CORE filtering restores a clear view along the Yamuna.',
    chips: ['3 consecutive passes', '39.8 mm noise removed', '85–96% coverage']
  },
  {
    id: 'assam',
    label: 'Assam Flood',
    img: '/assets/validation/validation_assam_gcov_flood.png',
    title: 'Mapping open floodwater and flooded crops through monsoon clouds',
    summary: 'Brahmaputra dry vs. monsoon comparison reveals 6.9% open water (blue) and 9.0% flooded vegetation (red) invisible to optical cameras.',
    chips: ['6.9% open water', '9.0% flooded crops', 'Cloud-free']
  }
];

const LAYERS = [
  { ico: 'motion', name: 'Ground Motion', res: '80 m', desc: 'Tracks millimeter sinking, uplift, and aquifer creep.' },
  { ico: 'change', name: 'Surface Change', res: '20 m', desc: 'Flags new quarries, clearing, and physical ground disturbance.' },
  { ico: 'quake', name: 'Quake & Landslide Shift', res: '80 m', desc: 'Measures large centimeter-to-meter fault jumps and slope slips.' },
  { ico: 'flood', name: 'Flood & Water Extent', res: '10–20 m', desc: 'Separates open floodwater from flooded crops through clouds.' },
  { ico: 'soil', name: 'Soil Moisture', res: '200 m · Prov.', desc: 'Estimates topsoil wetness across farming plains and basins.' }
];

const BENCH = [
  { name: 'Assam Soil Moisture', time: '1.24 s', pct: 3, slow: false },
  { name: 'Himalayan Slope Offsets', time: '1.46 s', pct: 4, slow: false },
  { name: 'Mexico City & Delhi Motion', time: '4.16 s', pct: 8, slow: false },
  { name: 'Venezuela Quake Rupture', time: '8.07 s', pct: 15, slow: false },
  { name: 'Traditional Full 2.3 GB Download', time: '~105 s', pct: 100, slow: true }
];

const state = {
  overview: { granules_count: 1692, aois_count: 6, runs_count: 9 },
  aois: [],
  liveLoc: { place: 'Calculating live orbit...', detail: '747 km above Earth', lat: 0, lon: 0, utc: '--:--:--' },
  activeEvidence: 'pilot',
  radarScene: 'forest',
  stageMode: 'ascii',
  paused: false,
  cleanups: []
};

function clearCleanups() {
  while (state.cleanups.length) {
    try { state.cleanups.pop()(); } catch (_) {}
  }
}

async function fetchStats() {
  try {
    const [ov, aois] = await Promise.all([
      fetch('/api/v1/overview').then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/v1/aois').then(r => r.ok ? r.json() : []).catch(() => [])
    ]);
    if (ov) state.overview = ov;
    if (Array.isArray(aois)) state.aois = aois;
  } catch (_) {}
}

function updateTopbarStyle(path) {
  const bar = document.getElementById('topbar');
  if (!bar) return;
  const onHero = path === '/' && window.scrollY < window.innerHeight * 0.72;
  bar.classList.toggle('over-hero', onHero);
}

function setActiveNav(path) {
  document.querySelectorAll('#main-nav a[data-route]').forEach(a => {
    a.classList.toggle('active', a.getAttribute('data-route') === path);
  });
}

function renderHome() {
  const ov = state.overview;
  const ev = EVIDENCE.find(e => e.id === state.activeEvidence) || EVIDENCE[0];

  return `
    <section class="imax-hero">
      <div class="imax-bg">
        <img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="NISAR spacecraft orbiting Earth" />
        <div class="imax-scrim"></div>
      </div>
      <canvas id="hero-hud" class="hero-hud" aria-hidden="true"></canvas>

      <div class="imax-body">
        <div class="imax-kicker"><span class="pulse-dot"></span><span>LIVE NASA–ISRO DUAL-BAND RADAR OBSERVATORY</span></div>
        <h1 class="imax-title" style="color:#fff;">Watch the planet move, through any cloud.</h1>
        <p class="imax-sub">OpenNISAR turns raw satellite radar into five clear Earth maps every 12 days — free, open-source, and fast enough to run on your laptop.</p>
        <div class="btn-row">
          <a href="/core" data-route="/core" class="pill hero-primary">Explore ONR-CORE Engine →</a>
          <a href="#evidence" class="pill hero-ghost">See Live Radar Scans</a>
        </div>
      </div>

      <div class="citizen-bar">
        <div class="citizen-bar-inner">
          <div class="cb-cell">
            <div class="cb-label"><span class="pulse-dot" style="width:6px;height:6px;box-shadow:none;"></span>WHERE NISAR IS RIGHT NOW</div>
            <div class="cb-val" id="rt-place">Calculating live orbit...</div>
            <div class="cb-sub" id="rt-place-sub">747 km above Earth · 26,900 km/h</div>
          </div>
          <div class="cb-cell">
            <div class="cb-label">ARCHIVE LIVE</div>
            <div class="cb-val">${(ov.granules_count || 1692).toLocaleString()} passes</div>
            <div class="cb-sub">${ov.runs_count || 9} verified radar scans</div>
          </div>
          <div class="cb-cell">
            <div class="cb-label">ENGINE SPEED</div>
            <div class="cb-val">1.24 sec</div>
            <div class="cb-sub">Reads only your region</div>
          </div>
          <div class="cb-cell">
            <div class="cb-label">REPEAT CYCLE</div>
            <div class="cb-val">Every 12 days</div>
            <div class="cb-sub">240 km wide · Day &amp; night</div>
          </div>
        </div>
      </div>
    </section>

    <div class="wrap">
      <section class="sec" id="evidence">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>01 /</b> LIVE SATELLITE SCANS</div>
            <h2>Real measurements from orbit.</h2>
            <p class="lead">Streamed directly from NASA's 2026 radar archive across six active regions.</p>
          </div>
          <div class="btn-row" id="ev-tabs">
            ${EVIDENCE.map(e => `<button class="pill sm ${e.id === ev.id ? 'active' : ''}" data-ev="${e.id}">${e.label}</button>`).join('')}
          </div>
        </div>

        <div class="ev-frame">
          <div class="ev-img"><img src="${ev.img}" alt="${ev.title}" /></div>
          <div class="ev-foot">
            <div style="max-width:660px;">
              <h3>${ev.title}</h3>
              <p class="muted">${ev.summary}</p>
            </div>
            <div class="btn-row">
              ${ev.chips.map((c, i) => `<span class="chip ${i === 0 ? 'accent' : ''}">${c}</span>`).join('')}
            </div>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>02 /</b> THE HERO ENGINE · ONR-CORE</div>
            <h2>Five Earth maps. Seconds on any CPU.</h2>
            <p class="lead">Skips 99.8% of unused gigabytes so you get clean maps in under 100 MB of memory.</p>
          </div>
          <a href="/core" data-route="/core" class="pill solid">Full ONR-CORE Benchmarks →</a>
        </div>

        <div class="split-core">
          <div class="layer-list">
            ${LAYERS.map(l => `
              <div class="layer-row">
                <span class="layer-ico">${ICONS[l.ico]}</span>
                <div>
                  <h3>${l.name}</h3>
                  <p class="muted">${l.desc}</p>
                </div>
                <span class="layer-res">${l.res}</span>
              </div>
            `).join('')}
          </div>

          <div class="bench-card">
            <div class="kicker" style="margin-bottom:18px;"><b>MEASURED SPEED /</b> STREAM VS DOWNLOAD</div>
            ${BENCH.map(b => `
              <div class="bench-item">
                <div class="bench-top">
                  <span style="color:${b.slow ? 'var(--ink-dim)' : 'var(--ink)'};font-weight:${b.slow ? 400 : 500};">${b.name}</span>
                  <span class="mono" style="color:${b.slow ? 'var(--ink-dim)' : 'var(--accent)'};font-weight:600;">${b.time}</span>
                </div>
                <div class="bench-track"><div class="bench-fill ${b.slow ? 'slow' : ''}" style="width:${b.pct}%;"></div></div>
              </div>
            `).join('')}
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>03 /</b> DUAL-BAND SPATIAL LAB</div>
            <h2>How L-band &amp; S-band see through clouds.</h2>
            <p class="lead">Switch terrain below — move your cursor to tilt the 3D isometric radar volume in real time.</p>
          </div>
          <div class="btn-row" id="radar-scene-tabs">
            <button class="pill sm ${state.radarScene === 'forest' ? 'active' : ''}" data-rscene="forest">Forest</button>
            <button class="pill sm ${state.radarScene === 'flood' ? 'active' : ''}" data-rscene="flood">Flood</button>
            <button class="pill sm ${state.radarScene === 'city' ? 'active' : ''}" data-rscene="city">Sinking City</button>
            <button class="pill sm ${state.radarScene === 'quake' ? 'active' : ''}" data-rscene="quake">Quake Fault</button>
          </div>
        </div>

        <div class="spatial-lab">
          <div class="spatial-canvas-wrap">
            <canvas id="radar-spatial"></canvas>
          </div>
          <div class="spatial-foot">
            <div class="sf-cell">
              <div class="sf-lbl">ACTIVE PHENOMENON</div>
              <div class="sf-val accent" id="sf-mode">BIOSPHERE · CANOPY PENETRATION</div>
            </div>
            <div class="sf-cell">
              <div class="sf-lbl">L-BAND (24 CM)</div>
              <div class="sf-val" id="sf-lband">-7.4 dB · Reaches soil</div>
            </div>
            <div class="sf-cell">
              <div class="sf-lbl">S-BAND (9 CM)</div>
              <div class="sf-val" id="sf-sband">-11.8 dB · Top canopy</div>
            </div>
            <div class="sf-cell">
              <div class="sf-lbl">MEASURED SIGNAL</div>
              <div class="sf-val accent" id="sf-sig">0% cloud loss · 240 km swath</div>
            </div>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>04 /</b> THE OPEN NETWORK</div>
            <h2>85 TB of radar every day. Powered by idle screens.</h2>
            <p class="lead">Join a global network of volunteers turning idle computers into a planetary early-warning system — backed by 3-node consensus.</p>
          </div>
          <a href="/node" data-route="/node" class="pill solid">How the Network Pool Works →</a>
        </div>

        <div class="grid-4">
          <a href="/node" data-route="/node" class="cell">
            <span class="cell-ico">${ICONS.node}</span>
            <h3>ONR-NODE</h3>
            <p class="muted">Watch the planet breathe while your screen sleeps. Adopt a biome and earn discovery credits.</p>
            <div class="mono" style="margin-top:14px;font-size:12px;color:var(--accent);">Join the network ↗</div>
          </a>
          <a href="/pulse" data-route="/pulse" class="cell">
            <span class="cell-ico">${ICONS.quake}</span>
            <h3>ONR-PULSE</h3>
            <p class="muted">Four live planetary vital signs — Forests, Water &amp; Ice, Crust, and Cities — verified by people.</p>
            <div class="mono" style="margin-top:14px;font-size:12px;color:var(--accent);">Explore Pulse Index ↗</div>
          </a>
          <a href="/core" data-route="/core" class="cell">
            <span class="cell-ico">${ICONS.core}</span>
            <h3>ONR-CORE</h3>
            <p class="muted">The fast, open-source radar engine powering every node and map.</p>
            <div class="mono" style="margin-top:14px;font-size:12px;color:var(--accent);">Benchmarks ↗</div>
          </a>
          <a href="/pro" data-route="/pro" class="cell">
            <span class="cell-ico">${ICONS.pro}</span>
            <h3>ONR-PRO &amp; MCP</h3>
            <p class="muted">6-hour disaster briefings, AI assistant queries, and sovereign agency deployments.</p>
            <div class="mono" style="margin-top:14px;font-size:12px;color:var(--accent);">Plans &amp; API ↗</div>
          </a>
        </div>
      </section>
    </div>
  `;
}

function renderCorePage() {
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>ONR-CORE /</b> APACHE-2.0 RUST ENGINE</div>
        <h1>Fast planetary radar on ordinary hardware.</h1>
        <p class="lead">Streams only your region from gigabyte NASA &amp; ISRO passes, cleans atmospheric distortion, and outputs five clear maps in seconds.</p>

        <div class="grid-4" style="margin-top:32px;">
          <div class="cell alt"><div class="kicker" style="margin:0;">FASTEST STREAM</div><div class="stat-big accent">1.24 s</div><p class="muted">Assam soil moisture</p></div>
          <div class="cell alt"><div class="kicker" style="margin:0;">MEMORY</div><div class="stat-big">&lt;100 MB</div><p class="muted">Single Rust binary</p></div>
          <div class="cell alt"><div class="kicker" style="margin:0;">CLOUD SPEED</div><div class="stat-big">22.5 MB/s</div><p class="muted">Auto fallback mode</p></div>
          <div class="cell alt"><div class="kicker" style="margin:0;">QUALITY</div><div class="stat-big">17 / 17</div><p class="muted">Physics tests · 0 warnings</p></div>
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>01 /</b> LIVE SYSTEMS ARCHITECTURE</div>
        <h2 style="margin-bottom:8px;">From 85 TB/day in orbit to a 1 MB local map.</h2>
        <p class="lead" style="margin-bottom:24px;">Watch live data packets flow from NASA &amp; ISRO orbit archives through ONR-CORE's byte-range filter into five verified Earth maps.</p>
        <div class="spatial-lab">
          <div class="spatial-canvas-wrap" style="height:370px;">
            <canvas id="core-pipeline"></canvas>
          </div>
          <div class="spatial-foot">
            <div class="sf-cell"><div class="sf-lbl">STAGE 01 · INGEST</div><div class="sf-val">NASA L-Band + ISRO S-Band</div></div>
            <div class="sf-cell"><div class="sf-lbl">STAGE 02 · STREAM FILTER</div><div class="sf-val accent">99.8% bytes skipped</div></div>
            <div class="sf-cell"><div class="sf-lbl">STAGE 03 · PHYSICS</div><div class="sf-val">5 native-grid maps</div></div>
            <div class="sf-cell"><div class="sf-lbl">STAGE 04 · DELIVERY</div><div class="sf-val">Maps · AI/MCP · 6h Alerts</div></div>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>02 /</b> MEASURED BENCHMARKS</div>
        <h2 style="margin-bottom:20px;">Timed on live 2026 NASA granules.</h2>
        <div class="bench-card">
          ${BENCH.map(b => `
            <div class="bench-item">
              <div class="bench-top">
                <span style="font-weight:500;color:${b.slow ? 'var(--ink-dim)' : 'var(--ink)'};">${b.name}</span>
                <span class="mono" style="color:${b.slow ? 'var(--ink-dim)' : 'var(--accent)'};font-weight:600;">${b.time}</span>
              </div>
              <div class="bench-track"><div class="bench-fill ${b.slow ? 'slow' : ''}" style="width:${b.pct}%;"></div></div>
            </div>
          `).join('')}
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>03 /</b> ONE-COMMAND REBUILD</div>
        <h2 style="margin-bottom:16px;">Add any region as a config file.</h2>
        <div class="code-box">$ opennisar run --aoi mexico_city --layer displacement --iono-correct on
<span class="ac-ok">OK</span> mexico_city · 97.9% valid · P10 = -15.4 mm / 12d · elapsed 4.16s</div>
      </section>
    </div>
  `;
}

function renderMissionPage() {
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>SPACECRAFT /</b> NASA JPL + ISRO SAC</div>
        <h1>Inspect the NISAR observatory.</h1>
        <p class="lead">A 12-meter gold-plated wire mesh reflector unfolded on a 9-meter boom above ISRO's I-3K bus.</p>
        <div class="stage-box" style="margin-top:28px;">
          <div class="stage-top">
            <span>NISAR 12m ASTROMESH · DRAG TO ORBIT</span>
            <div class="btn-row" style="gap:6px;">
              <button class="pill sm ${state.stageMode === 'ascii' ? 'active' : ''}" data-mode="ascii">ASCII</button>
              <button class="pill sm ${state.stageMode === 'solid' ? 'active' : ''}" data-mode="solid">Solid</button>
              <button class="pill sm" id="toggle-pause">${state.paused ? 'Play' : 'Pause'}</button>
            </div>
          </div>
          <div class="stage-view" id="nisar-stage" style="min-height:460px;"></div>
        </div>
      </section>
    </div>
  `;
}

function renderPulsePage() {
  const zones = state.aois.length ? state.aois : [
    { name: 'Mexico City Basin', region: 'Mexico', purpose: 'Tracking >2 cm/month urban sinking.' },
    { name: 'Delhi NCR', region: 'India', purpose: 'Groundwater subsidence & dual-band check.' },
    { name: 'Joshimath–Badrinath', region: 'Himalayas', purpose: 'Steep slope & landslide tracking.' },
    { name: 'Aravalli Belt', region: 'Haryana / Rajasthan', purpose: 'Surface disturbance & quarrying.' },
    { name: 'Northern Venezuela', region: 'South America', purpose: 'June 2026 >26 cm earthquake rupture.' },
    { name: 'Assam Brahmaputra', region: 'India', purpose: 'Monsoon flood water & soil moisture.' }
  ];
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>ONR-PULSE /</b> THE PLANETARY PULSE INDEX</div>
        <h1>Four living vital signs for Earth.</h1>
        <p class="lead">Every verified 5 km tile from the OpenNISAR network feeds into four open, measurable sub-indices — turning raw radar into early warnings for forests, glaciers, faults, and cities.</p>

        <div class="grid-4" style="margin-top:32px;">
          <div class="cell">
            <div class="kicker" style="margin:0;">01 · BIOSPHERE</div>
            <h3 style="margin-top:8px;">Forests &amp; Canopy</h3>
            <div class="vital-meter"><div class="vital-fill ok" style="width:74%;"></div></div>
            <p class="muted">Detects illegal logging, mangrove loss, and biomass recovery straight through tropical cloud cover.</p>
          </div>
          <div class="cell">
            <div class="kicker" style="margin:0;">02 · WATER &amp; ICE</div>
            <h3 style="margin-top:8px;">Glaciers &amp; Floods</h3>
            <div class="vital-meter"><div class="vital-fill" style="width:62%;"></div></div>
            <p class="muted">Tracks glacial lake expansion (GLOF early warning), monsoon inundation, and shrinking wetlands.</p>
          </div>
          <div class="cell">
            <div class="kicker" style="margin:0;">03 · CRUST</div>
            <h3 style="margin-top:8px;">Quakes &amp; Slopes</h3>
            <div class="vital-meter"><div class="vital-fill" style="width:81%;"></div></div>
            <p class="muted">Maps slow-moving landslides, volcanic inflation, and fault creep before catastrophic failure.</p>
          </div>
          <div class="cell">
            <div class="kicker" style="margin:0;">04 · HUMANITY</div>
            <h3 style="margin-top:8px;">Cities &amp; Ground</h3>
            <div class="vital-meter"><div class="vital-fill ok" style="width:68%;"></div></div>
            <p class="muted">Spots sinking coastal megacities, dam deformation, and unauthorized excavation.</p>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>TRY IT NOW /</b> 5-SECOND VERIFICATION</div>
            <h2>How people filter out false alarms.</h2>
            <p class="lead">When idle nodes flag a sudden change, volunteers take 5 seconds to confirm whether it is real change or harmless seasonal farming.</p>
          </div>
        </div>

        <div class="verify-card">
          <div class="verify-visual">
            <img src="/assets/validation/validation_assam_gcov_flood.png" alt="Assam Brahmaputra flood signature" />
          </div>
          <div class="verify-body">
            <div>
              <div class="kicker" style="margin-bottom:6px;"><b>MYSTERY TILE #H3-7 · ASSAM FLOODPLAIN</b></div>
              <h3>Sudden 9.0% vegetation brightening + 6.9% water darkening</h3>
              <p class="muted" style="margin-top:8px;">Two independent idle nodes flagged a strong double-bounce flood signature along the braided Brahmaputra channel between June and September.</p>
              <div style="margin-top:16px;">
                <div class="sf-lbl">3-NODE QUORUM CONSENSUS</div>
                <div class="quorum-dots" id="q-dots">
                  <span class="q-dot on"></span>
                  <span class="q-dot on"></span>
                  <span class="q-dot" id="q-dot-3"></span>
                  <span class="mono muted" id="q-status" style="font-size:11.5px;margin-left:6px;">2 / 3 Nodes Agreed · Awaiting human check</span>
                </div>
              </div>
            </div>
            <div class="btn-row">
              <button class="pill solid" id="btn-verify-real">Confirm Real Flood →</button>
              <button class="pill" id="btn-verify-season">Seasonal / Normal</button>
            </div>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>ACTIVE STUDY ZONES /</b> 6 PILOT REGIONS</div>
        <h2 style="margin-bottom:20px;">Where the Pulse Index is running today.</h2>
        <div class="grid-3">
          ${zones.map(z => `<div class="cell"><div class="kicker" style="margin-bottom:6px;">${z.region || 'Pilot'}</div><h3>${z.name || z.id}</h3><p class="muted">${z.purpose || z.description || ''}</p></div>`).join('')}
        </div>
      </section>
    </div>
  `;
}

function renderNodePage() {
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>ONR-NODE /</b> PLANETARY COMPUTE POOL &amp; SCREENSAVER</div>
        <h1>Watch the planet breathe while your screen sleeps.</h1>
        <p class="lead">NISAR beams down 85 terabytes of radar every day — too much for any single lab to watch alone. ONR-NODE turns idle laptops and lab computers into a distributed planetary supercomputer.</p>
        <div class="btn-row" style="margin-top:24px;">
          <a href="#pool-viz" class="pill solid">See the Live Network Pool →</a>
          <a href="/pulse" data-route="/pulse" class="pill">Try a 5-Second Verification</a>
        </div>
      </section>

      <section class="sec" id="pool-viz">
        <div class="kicker"><b>01 /</b> HOW THE NETWORK POOL WORKS</div>
        <h2 style="margin-bottom:8px;">One satellite swath. Sliced into 5 km hexagons. Verified by 3 nodes.</h2>
        <p class="lead" style="margin-bottom:24px;">Instead of downloading gigabytes, your computer receives tiny 5 km Work Units while idle. Every result is cross-checked by 3 independent machines before entering the public dataset.</p>

        <div class="spatial-lab">
          <div class="spatial-canvas-wrap" style="height:360px;">
            <canvas id="node-pool"></canvas>
          </div>
          <div class="spatial-foot">
            <div class="sf-cell"><div class="sf-lbl">WORK UNIT</div><div class="sf-val">5 km × 5 km H3 Hex</div></div>
            <div class="sf-cell"><div class="sf-lbl">WHEN IT RUNS</div><div class="sf-val">Idle Screensaver Only</div></div>
            <div class="sf-cell"><div class="sf-lbl">ANTI-CHEAT</div><div class="sf-val accent">2-of-3 Quorum Lock</div></div>
            <div class="sf-cell"><div class="sf-lbl">REWARD</div><div class="sf-val">Co-Discovery Citations</div></div>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>02 /</b> ADOPT A BIOME</div>
        <h2 style="margin-bottom:20px;">Join a Biome Guild and guard the places you care about.</h2>
        <div class="grid-4">
          <div class="cell">
            <div class="kicker" style="margin-bottom:6px;">INDIA · BIODIVERSITY</div>
            <h3>Western Ghats Guardians</h3>
            <p class="muted">Track canopy loss, quarry expansion, and monsoon landslides across the escarpment.</p>
          </div>
          <div class="cell">
            <div class="kicker" style="margin-bottom:6px;">HIMALAYAS · WATER</div>
            <h3>Himalayan Glacier Watch</h3>
            <p class="muted">Monitor glacial lake swelling and steep valley slope creep before floods strike.</p>
          </div>
          <div class="cell">
            <div class="kicker" style="margin-bottom:6px;">COASTS · CLIMATE</div>
            <h3>Mangrove &amp; Delta Defense</h3>
            <p class="muted">Protect the Sundarbans and coastal deltas from erosion, cyclones, and clearing.</p>
          </div>
          <div class="cell alt">
            <div class="kicker" style="margin-bottom:6px;">CAMPUSES · GLOBAL</div>
            <h3>University Lab Leagues</h3>
            <p class="muted">Run overnight on college lab machines to climb national coverage leaderboards.</p>
          </div>
        </div>
      </section>

      <section class="sec">
        <div class="kicker"><b>03 /</b> WHY PEOPLE JOIN</div>
        <div class="grid-3" style="margin-top:20px;">
          <div class="cell">
            <h3>Living Orbital Screensaver</h3>
            <p class="muted">When your screen sleeps, follow NISAR's live orbital path sweeping over Earth and zooming into the exact 5 km tile your machine is processing.</p>
          </div>
          <div class="cell">
            <h3>First-Finder Bounties</h3>
            <p class="muted">Earn major recognition when your node is the first to spot a confirmed landslide precursor, deforestation front, or wetland shift.</p>
          </div>
          <div class="cell">
            <h3>Permanent Citations</h3>
            <p class="muted">Whenever journalists, conservation NGOs, or researchers cite a tile you processed, your profile receives a permanent Co-Discovery Citation.</p>
          </div>
        </div>
      </section>
    </div>
  `;
}

function renderMcpPage() {
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>ONR-MCP /</b> AI &amp; DEVELOPER API</div>
        <h1>Ask Earth a question. Get a cited answer.</h1>
        <p class="lead">Connect Claude, ChatGPT, or Cursor directly to OpenNISAR's live satellite catalog.</p>
        <div class="grid-2" style="margin-top:28px;">
          <div class="cell">
            <div class="code-box" style="margin-bottom:16px;">GET  /.well-known/mcp.json
POST /mcp</div>
            <button class="pill solid" id="run-mcp-demo">Run Live Query →</button>
          </div>
          <div class="cell alt">
            <pre class="code-box" id="mcp-out" style="min-height:140px;background:#fff;">Click "Run Live Query" to fetch live catalog counts.</pre>
          </div>
        </div>
      </section>
    </div>
  `;
}

function renderProPage() {
  return `
    <div class="wrap">
      <section class="sec sec-subpage">
        <div class="kicker"><b>ONR-PRO /</b> NEWSROOMS, RISK &amp; AGENCIES</div>
        <h1>Open facts. Dedicated intelligence.</h1>
        <p class="lead">The core engine stays free forever. Funded tiers power 6-hour disaster briefings and sovereign deployments.</p>
        <div class="grid-4" style="margin-top:28px;">
          <div class="cell"><div class="kicker">COMMUNITY</div><div class="stat-big">$0</div><p class="muted">Open-source CLI &amp; public MCP.</p></div>
          <div class="cell"><div class="kicker">NEWSROOM</div><div class="stat-big">$49–99/mo</div><p class="muted">10 custom regions &amp; 6h briefings.</p></div>
          <div class="cell alt"><div class="kicker">INFRASTRUCTURE</div><div class="stat-big accent">$499+/mo</div><p class="muted">100+ corridors &amp; dual-band alerts.</p></div>
          <div class="cell"><div class="kicker">GOVERNMENT</div><div class="stat-big">Custom</div><p class="muted">On-prem binary &amp; Bhoonidhi feed.</p></div>
        </div>
      </section>
    </div>
  `;
}

function startCitizenTelemetry() {
  const placeEl = document.getElementById('rt-place');
  const subEl = document.getElementById('rt-place-sub');
  if (!placeEl) return;

  const periodSec = 99.8 * 60;
  const inclRad = (98.4 * Math.PI) / 180;

  const tick = () => {
    const now = new Date();
    const tSec = now.getTime() / 1000;
    const phase = ((tSec % periodSec) / periodSec) * 2 * Math.PI;
    const latDeg = (Math.asin(Math.sin(inclRad) * Math.sin(phase)) * 180) / Math.PI;
    const earthRot = (tSec / 86400) * 360;
    let lonDeg = (((phase * 180) / Math.PI) - earthRot + 180) % 360 - 180;
    if (lonDeg < -180) lonDeg += 360;

    const loc = locatePlace(latDeg, lonDeg);
    const utcStr = now.toISOString().slice(11, 19);
    state.liveLoc = { place: loc.place, detail: loc.detail, lat: latDeg, lon: lonDeg, utc: utcStr };
    placeEl.textContent = loc.place;
    if (subEl) {
      subEl.textContent = `${loc.detail} · ${utcStr} UTC · 747 km high`;
    }
  };
  tick();
  const id = setInterval(tick, 1000);
  state.cleanups.push(() => clearInterval(id));
}

// 60fps Trippy Geometric Orbital HUD & Radar Interferometry Micrographics Overlay
function startHeroHud() {
  const canvas = document.getElementById('hero-hud');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let w = 0, h = 0, dpr = Math.min(window.devicePixelRatio || 1, 2);
  let mx = 0.68, my = 0.44, tmx = 0.68, tmy = 0.44;

  const resize = () => {
    const rect = canvas.getBoundingClientRect();
    w = rect.width || window.innerWidth;
    h = rect.height || window.innerHeight;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const onMove = e => {
    tmx = e.clientX / (w || 1);
    tmy = e.clientY / (h || 1);
  };
  window.addEventListener('mousemove', onMove, { passive: true });

  let raf = 0;
  const t0 = performance.now();

  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    mx += (tmx - mx) * 0.04;
    my += (tmy - my) * 0.04;

    ctx.clearRect(0, 0, w, h);

    // Subtle parallax anchor centered over the orbital spacecraft on the right
    const cx = w * 0.72 + (mx - 0.5) * 26;
    const cy = h * 0.43 + (my - 0.5) * 18;
    const baseR = Math.min(w, h) * 0.24;

    // 1. Subtle micro-crosshair matrix in background
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.065)';
    ctx.lineWidth = 0.7;
    const step = 96;
    for (let gx = step; gx < w; gx += step) {
      for (let gy = step; gy < h - 110; gy += step) {
        const dist = Math.hypot(gx - cx, gy - cy);
        const pulse = Math.sin(dist * 0.018 - t * 2.2) * 0.5 + 0.5;
        if (pulse > 0.65) {
          ctx.beginPath();
          ctx.moveTo(gx - 3.5, gy); ctx.lineTo(gx + 3.5, gy);
          ctx.moveTo(gx, gy - 3.5); ctx.lineTo(gx, gy + 3.5);
          ctx.stroke();
        }
      }
    }

    // 2. Hypnotic expanding radar interferometry phase rings
    for (let i = 0; i < 4; i++) {
      const p = ((t * 0.22 + i * 0.25) % 1);
      const r = baseR * (0.45 + p * 1.65);
      const alpha = (1 - p) * 0.22;
      ctx.strokeStyle = i % 2 === 0
        ? `rgba(205, 82, 61, ${alpha * 1.15})`
        : `rgba(255, 255, 255, ${alpha * 0.85})`;
      ctx.lineWidth = i % 2 === 0 ? 1.1 : 0.7;
      ctx.setLineDash(i % 2 === 0 ? [4, 8] : [2, 10]);
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.setLineDash([]);

    // 3. Counter-rotating orbital azimuth rings & precision degree ticks
    ctx.save();
    ctx.translate(cx, cy);

    // Outer dashed orbital ring
    ctx.rotate(t * 0.08);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.22)';
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    ctx.arc(0, 0, baseR * 1.08, 0, Math.PI * 2);
    ctx.stroke();

    for (let a = 0; a < 72; a++) {
      const ang = (a / 72) * Math.PI * 2;
      const major = a % 6 === 0;
      const r1 = baseR * (major ? 1.03 : 1.06);
      const r2 = baseR * 1.11;
      ctx.strokeStyle = major ? 'rgba(205, 82, 61, 0.75)' : 'rgba(255, 255, 255, 0.22)';
      ctx.lineWidth = major ? 1.2 : 0.7;
      ctx.beginPath();
      ctx.moveTo(Math.cos(ang) * r1, Math.sin(ang) * r1);
      ctx.lineTo(Math.cos(ang) * r2, Math.sin(ang) * r2);
      ctx.stroke();
    }

    // Counter-rotating inner elliptical swath plane (trippy 3D gyro feel)
    ctx.rotate(-t * 0.19);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.26)';
    ctx.lineWidth = 0.9;
    ctx.beginPath();
    ctx.ellipse(0, 0, baseR * 0.82, baseR * 0.34, Math.PI * 0.18, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = 'rgba(205, 82, 61, 0.55)';
    ctx.beginPath();
    ctx.ellipse(0, 0, baseR * 0.64, baseR * 0.24, -Math.PI * 0.24 + Math.sin(t * 0.4) * 0.12, 0, Math.PI * 2);
    ctx.stroke();

    // Sweeping radar beam sector
    const sweep = (t * 0.55) % (Math.PI * 2);
    const grad = ctx.createRadialGradient(0, 0, 8, 0, 0, baseR * 1.06);
    grad.addColorStop(0, 'rgba(205, 82, 61, 0.22)');
    grad.addColorStop(1, 'rgba(205, 82, 61, 0.0)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, baseR * 1.06, sweep, sweep + 0.42);
    ctx.closePath();
    ctx.fill();

    ctx.restore();

    // 4. Sweeping harmonic L-band & S-band phase waveform ribbons across upper-right
    const waveX = Math.max(w * 0.52, cx - baseR * 1.2);
    const waveW = Math.min(340, w - waveX - 32);
    const waveY = h * 0.73;
    if (waveW > 140) {
      // L-band (24 cm — long slow wave)
      ctx.strokeStyle = 'rgba(205, 82, 61, 0.72)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      for (let i = 0; i <= waveW; i += 3) {
        const y = waveY + Math.sin(i * 0.045 - t * 3.1) * 11 * Math.sin((i / waveW) * Math.PI);
        if (i === 0) ctx.moveTo(waveX + i, y); else ctx.lineTo(waveX + i, y);
      }
      ctx.stroke();

      // S-band (9 cm — tight fast wave)
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.48)';
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      for (let i = 0; i <= waveW; i += 2) {
        const y = waveY + Math.sin(i * 0.12 - t * 5.4) * 6 * Math.sin((i / waveW) * Math.PI);
        if (i === 0) ctx.moveTo(waveX + i, y); else ctx.lineTo(waveX + i, y);
      }
      ctx.stroke();

      ctx.font = '10px "Geist Mono", monospace';
      ctx.fillStyle = 'rgba(255, 255, 255, 0.52)';
      ctx.fillText('L-BAND 24cm  /  S-BAND 9cm  PHASE LOCK', waveX, waveY + 24);
    }

    // 5. Crisp architectural elbow leader-line calling out live satellite place-name over the hero
    if (w > 860) {
      const lx = cx - baseR * 0.78;
      const ly = cy - baseR * 0.72;
      const ex = lx - 48;
      const ey = ly - 28;

      ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)';
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      ctx.moveTo(cx - baseR * 0.32, cy - baseR * 0.28);
      ctx.lineTo(lx, ly);
      ctx.lineTo(ex - 165, ey);
      ctx.stroke();

      // Glowing vermilion target node
      ctx.fillStyle = '#CD523D';
      ctx.beginPath();
      ctx.arc(cx - baseR * 0.32, cy - baseR * 0.28, 3.2, 0, Math.PI * 2);
      ctx.fill();

      ctx.font = '600 10.5px "Geist Mono", monospace';
      ctx.fillStyle = '#CD523D';
      ctx.fillText('◈ LIVE ORBITAL LOCK', ex - 165, ey - 18);

      ctx.font = '500 13px "Inter", sans-serif';
      ctx.fillStyle = '#FFFFFF';
      ctx.fillText(state.liveLoc.place.toUpperCase(), ex - 165, ey - 3);

      ctx.font = '10px "Geist Mono", monospace';
      ctx.fillStyle = 'rgba(255, 255, 255, 0.68)';
      const coord = `${state.liveLoc.lat >= 0 ? '+' : ''}${state.liveLoc.lat.toFixed(2)}°  ${state.liveLoc.lon >= 0 ? '+' : ''}${state.liveLoc.lon.toFixed(2)}° · ${state.liveLoc.utc} UTC`;
      ctx.fillText(coord, ex - 165, ey + 14);
    }
  };

  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize', resize);
    window.removeEventListener('mousemove', onMove);
  });
}

// 60fps Full-Width Interactive 3D Isometric Spatial Radar Lab
function startSpatialRadarLab() {
  const canvas = document.getElementById('radar-spatial');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0, mx = 0, my = 0, tmx = 0, tmy = 0;

  const META = {
    forest: { mode: 'BIOSPHERE · CANOPY PENETRATION', l: '-7.4 dB · Reaches trunks & soil', s: '-11.8 dB · Reads leaf canopy', sig: '0% cloud loss · Biomass' },
    flood: { mode: 'HYDROLOGY · OPEN WATER + FLOODED CROPS', l: '+3.1 dB · Double-bounce veg', s: '-14.2 dB · Smooth water dark', sig: '6.9% water · 9.0% flooded veg' },
    city: { mode: 'URBAN SUBSIDENCE · MILLIMETER BOWL', l: '-4.1 dB · 0.88 coherence', s: '-3.8 dB · 2.5× phase gain', sig: '-15.4 mm / 12 days' },
    quake: { mode: 'TECTONICS · COSEISMIC FAULT RUPTURE', l: '-6.0 dB · Phase + offsets', s: '-8.2 dB · Fine fault trace', sig: '+150 / -112 mm (>26 cm)' }
  };

  const syncMeta = () => {
    const m = META[state.radarScene] || META.forest;
    const e1 = document.getElementById('sf-mode');
    const e2 = document.getElementById('sf-lband');
    const e3 = document.getElementById('sf-sband');
    const e4 = document.getElementById('sf-sig');
    if (e1) e1.textContent = m.mode;
    if (e2) e2.textContent = m.l;
    if (e3) e3.textContent = m.s;
    if (e4) e4.textContent = m.sig;
  };
  syncMeta();

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 960;
    h = r.height || 420;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const onMove = e => {
    const r = canvas.getBoundingClientRect();
    tmx = ((e.clientX - r.left) / (r.width || 1) - 0.5) * 2;
    tmy = ((e.clientY - r.top) / (r.height || 1) - 0.5) * 2;
  };
  canvas.addEventListener('mousemove', onMove, { passive: true });

  const cols = 16, rows = 12;
  const t0 = performance.now();
  let raf = 0;

  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    mx += (tmx - mx) * 0.06;
    my += (tmy - my) * 0.06;
    syncMeta();

    ctx.clearRect(0, 0, w, h);

    // Isometric 3D projection with subtle mouse tilt
    const ox = w * 0.5;
    const oy = h * 0.64;
    const scale = Math.min(w * 0.032, 31);
    const yaw = 0.72 + mx * 0.14;
    const pitch = 0.46 + my * 0.08;
    const cosY = Math.cos(yaw), sinY = Math.sin(yaw);

    const proj = (gx, gy, gz) => {
      const rx = gx * cosY - gy * sinY;
      const ry = gx * sinY + gy * cosY;
      return [ox + rx * scale, oy + ry * scale * pitch - gz * scale * 0.92];
    };

    const scene = state.radarScene;
    const scanU = ((t * 0.36) % 1) * (cols - 1) - (cols - 1) / 2;

    // Height function per terrain mode
    const heightAt = (ix, iy) => {
      const gx = ix - (cols - 1) / 2;
      const gy = iy - (rows - 1) / 2;
      if (scene === 'forest') return 0.4 * Math.sin(gx * 0.45) * Math.cos(gy * 0.45);
      if (scene === 'flood') {
        const river = Math.exp(-Math.pow((gy - Math.sin(gx * 0.4) * 1.4) * 0.65, 2));
        return -0.75 * river + 0.12 * Math.sin(t * 2.4 + gx) * river;
      }
      if (scene === 'city') {
        const d2 = gx * gx * 0.08 + gy * gy * 0.12;
        return -1.25 * Math.exp(-d2) * (0.85 + 0.15 * Math.sin(t * 1.8));
      }
      // quake: sharp diagonal fault step
      const side = (gx * 0.7 + gy * 0.9) > 0 ? 1 : -1;
      return side * (0.65 + 0.18 * Math.sin(t * 2.1));
    };

    // 1. Draw isometric 3D terrain mesh
    const pts = [];
    for (let iy = 0; iy < rows; iy++) {
      pts[iy] = [];
      for (let ix = 0; ix < cols; ix++) {
        const gx = ix - (cols - 1) / 2;
        const gy = iy - (rows - 1) / 2;
        const gz = heightAt(ix, iy);
        pts[iy][ix] = { p: proj(gx, gy, gz), gx, gy, gz };
      }
    }

    for (let iy = 0; iy < rows; iy++) {
      for (let ix = 0; ix < cols; ix++) {
        const cur = pts[iy][ix];
        const inSwath = Math.abs(cur.gx - scanU) < 1.35;
        if (ix + 1 < cols) {
          const nxt = pts[iy][ix + 1];
          ctx.strokeStyle = inSwath ? 'rgba(205, 82, 61, 0.78)' : 'rgba(37, 37, 35, 0.24)';
          ctx.lineWidth = inSwath ? 1.35 : 0.85;
          ctx.beginPath();
          ctx.moveTo(cur.p[0], cur.p[1]);
          ctx.lineTo(nxt.p[0], nxt.p[1]);
          ctx.stroke();
        }
        if (iy + 1 < rows) {
          const dwn = pts[iy + 1][ix];
          ctx.strokeStyle = inSwath ? 'rgba(205, 82, 61, 0.78)' : 'rgba(37, 37, 35, 0.24)';
          ctx.lineWidth = inSwath ? 1.35 : 0.85;
          ctx.beginPath();
          ctx.moveTo(cur.p[0], cur.p[1]);
          ctx.lineTo(dwn.p[0], dwn.p[1]);
          ctx.stroke();
        }
      }
    }

    // 2. Mode-specific 3D dimensional features on the terrain
    if (scene === 'forest') {
      for (let iy = 1; iy < rows - 1; iy += 2) {
        for (let ix = 1; ix < cols - 1; ix += 2) {
          const c = pts[iy][ix];
          const top = proj(c.gx, c.gy, c.gz + 1.15);
          const inSwath = Math.abs(c.gx - scanU) < 1.6;
          ctx.strokeStyle = inSwath ? '#CD523D' : 'rgba(37,37,35,0.52)';
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.moveTo(c.p[0], c.p[1]);
          ctx.lineTo(top[0], top[1]);
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(top[0], top[1], 4.2, 0, Math.PI * 2);
          ctx.fillStyle = inSwath ? 'rgba(205,82,61,0.22)' : 'rgba(37,37,35,0.08)';
          ctx.fill();
          ctx.stroke();
        }
      }
    } else if (scene === 'city') {
      // Extruded isometric city blocks + concentric subsidence rings
      for (let iy = 3; iy < rows - 3; iy += 2) {
        for (let ix = 4; ix < cols - 4; ix += 2) {
          const c = pts[iy][ix];
          const bh = 0.75 + ((ix * 7 + iy * 3) % 4) * 0.28;
          const b0 = c.p;
          const b1 = proj(c.gx, c.gy, c.gz + bh);
          ctx.strokeStyle = 'rgba(37,37,35,0.58)';
          ctx.lineWidth = 1.2;
          ctx.strokeRect(b1[0] - 6, b1[1], 12, b0[1] - b1[1]);
        }
      }
      const center = proj(0, 0, -1.1);
      for (let r = 1; r <= 3; r++) {
        const rr = ((t * 18 + r * 26) % 78);
        ctx.strokeStyle = `rgba(205,82,61,${(1 - rr / 78) * 0.75})`;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.ellipse(center[0], center[1], rr * 1.4, rr * 0.65, 0, 0, Math.PI * 2);
        ctx.stroke();
      }
    } else if (scene === 'flood') {
      // Double-bounce vertical stems glowing vermilion on banks
      for (let ix = 1; ix < cols - 1; ix += 2) {
        const c = pts[Math.floor(rows / 2) + 2][ix];
        const top = proj(c.gx, c.gy, c.gz + 0.9);
        ctx.strokeStyle = '#CD523D';
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.moveTo(c.p[0], c.p[1]);
        ctx.lineTo(top[0], top[1]);
        ctx.stroke();
      }
    } else if (scene === 'quake') {
      // Glowing diagonal fault rupture line + opposing slip arrows
      const f1 = proj(-5.5, 4.3, 0.2);
      const f2 = proj(5.5, -4.3, 0.2);
      ctx.strokeStyle = '#CD523D';
      ctx.lineWidth = 2.2;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(f1[0], f1[1]);
      ctx.lineTo(f2[0], f2[1]);
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // 3. Semi-transparent 3D cloud deck layer at z = 3.2 (radar passes right through!)
    const c1 = proj(-6.5, -4.5, 3.3);
    const c2 = proj(6.5, -4.5, 3.3);
    const c3 = proj(6.5, 4.5, 3.3);
    const c4 = proj(-6.5, 4.5, 3.3);
    ctx.fillStyle = 'rgba(255, 255, 255, 0.34)';
    ctx.strokeStyle = 'rgba(37, 37, 35, 0.14)';
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    ctx.moveTo(c1[0], c1[1]); ctx.lineTo(c2[0], c2[1]); ctx.lineTo(c3[0], c3[1]); ctx.lineTo(c4[0], c4[1]);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.setLineDash([]);

    // 4. Overhead NISAR Satellite + Sweeping 3D Radar Swath Cone
    const sat = proj(scanU, -1.2, 6.2);
    const swL = proj(scanU - 1.3, -5.0, 0);
    const swR = proj(scanU + 1.3, 5.0, 0);

    const coneGrad = ctx.createLinearGradient(sat[0], sat[1], (swL[0] + swR[0]) / 2, (swL[1] + swR[1]) / 2);
    coneGrad.addColorStop(0, 'rgba(205, 82, 61, 0.26)');
    coneGrad.addColorStop(1, 'rgba(205, 82, 61, 0.03)');
    ctx.fillStyle = coneGrad;
    ctx.beginPath();
    ctx.moveTo(sat[0], sat[1]);
    ctx.lineTo(swL[0], swL[1]);
    ctx.lineTo(swR[0], swR[1]);
    ctx.closePath();
    ctx.fill();

    // Animated descending L-band & S-band beam rays
    ctx.strokeStyle = 'rgba(205, 82, 61, 0.82)';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(sat[0], sat[1]); ctx.lineTo(swL[0], swL[1]);
    ctx.moveTo(sat[0], sat[1]); ctx.lineTo(swR[0], swR[1]);
    ctx.stroke();

    // Crisp geometric NISAR satellite icon (solar wings + 12m drum reflector)
    ctx.strokeStyle = '#1E1E1C';
    ctx.fillStyle = '#FFFFFF';
    ctx.lineWidth = 1.5;
    // Solar wings
    ctx.beginPath();
    ctx.moveTo(sat[0] - 28, sat[1]); ctx.lineTo(sat[0] + 28, sat[1]);
    ctx.stroke();
    // 12m drum reflector ellipse
    ctx.strokeStyle = '#CD523D';
    ctx.beginPath();
    ctx.ellipse(sat[0], sat[1] - 11, 13, 5.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // Boom + bus
    ctx.fillStyle = '#1E1E1C';
    ctx.fillRect(sat[0] - 4, sat[1] - 4, 8, 8);

    // 5. Crisp floating HUD labels
    ctx.font = '600 10.5px "Geist Mono", monospace';
    ctx.fillStyle = '#CD523D';
    ctx.fillText('◈ NISAR · 747 KM ORBIT', sat[0] + 34, sat[1] - 4);
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = 'rgba(37, 37, 35, 0.55)';
    ctx.fillText('CLOUD LAYER (10 KM · 0% ATTENUATION)', c4[0] + 8, c4[1] - 6);
    ctx.fillText('DRAG / MOVE CURSOR TO TILT 3D VOLUME', 18, 24);
  };

  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize', resize);
    canvas.removeEventListener('mousemove', onMove);
  });
}

// 60fps Live Animated Systems Architecture Infographic for /core
function startCorePipelineDiagram() {
  const canvas = document.getElementById('core-pipeline');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 1040;
    h = r.height || 370;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const cubic = (p0, p1, p2, p3, u) => {
    const m = 1 - u;
    return [
      m*m*m*p0[0] + 3*m*m*u*p1[0] + 3*m*u*u*p2[0] + u*u*u*p3[0],
      m*m*m*p0[1] + 3*m*m*u*p1[1] + 3*m*u*u*p2[1] + u*u*u*p3[1]
    ];
  };

  const drawNode = (x, y, bw, bh, tag, title, sub, accent = false) => {
    ctx.fillStyle = accent ? '#1E1E1C' : '#FFFFFF';
    ctx.strokeStyle = accent ? '#CD523D' : '#CFCBC2';
    ctx.lineWidth = accent ? 1.6 : 1.1;
    ctx.fillRect(x, y, bw, bh);
    ctx.strokeRect(x, y, bw, bh);

    // Subtle corner ticks
    ctx.fillStyle = accent ? '#CD523D' : '#1E1E1C';
    ctx.fillRect(x, y, 4, 4);

    ctx.font = '600 9.5px "Geist Mono", monospace';
    ctx.fillStyle = accent ? '#CD523D' : '#7F7F78';
    ctx.fillText(tag, x + 12, y + 18);

    ctx.font = '600 13px "Inter", sans-serif';
    ctx.fillStyle = accent ? '#FFFFFF' : '#1E1E1C';
    ctx.fillText(title, x + 12, y + 37);

    if (sub) {
      ctx.font = '10.5px "Geist Mono", monospace';
      ctx.fillStyle = accent ? 'rgba(255,255,255,0.68)' : '#7F7F78';
      ctx.fillText(sub, x + 12, y + 54);
    }
  };

  const t0 = performance.now();
  let raf = 0;

  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    ctx.clearRect(0, 0, w, h);

    // Responsive 4-column layout coordinates
    const c1 = w * 0.03, bw1 = Math.min(185, w * 0.18);
    const c2 = w * 0.28, bw2 = Math.min(205, w * 0.20);
    const c3 = w * 0.56, bw3 = Math.min(175, w * 0.17);
    const c4 = w * 0.80, bw4 = Math.min(175, w * 0.17);

    const sources = [
      { x: c1, y: h * 0.22, tag: 'ORBIT · L-BAND', title: 'NASA ASF', sub: '24 cm · 2.3 GB/pass' },
      { x: c1, y: h * 0.58, tag: 'ORBIT · S-BAND', title: 'ISRO Bhoonidhi', sub: '9 cm · Dual-pol' }
    ];
    const core = { x: c2, y: h * 0.34, bw: bw2, bh: 112 };
    const layers = [
      { tag: '01 · 80M', title: 'Ground Motion' },
      { tag: '02 · 20M', title: 'Surface Change' },
      { tag: '03 · 80M', title: 'Quake & Slopes' },
      { tag: '04 · 10M', title: 'Flood Extent' },
      { tag: '05 · 200M', title: 'Soil Moisture' }
    ];
    const outs = [
      { y: h * 0.17, tag: 'FILES', title: 'Native Maps', sub: '1.1 MB COG/Zarr' },
      { y: h * 0.43, tag: 'AGENT API', title: 'ONR-MCP', sub: 'Cited AI answers' },
      { y: h * 0.69, tag: 'URGENT', title: '6-Hour Alerts', sub: 'Quakes & floods' }
    ];

    // Draw flowing Bézier bus lines + animated glowing data packets
    const drawFlow = (x0, y0, x1, y1, color, speed, offset) => {
      const mx = (x0 + x1) * 0.5;
      ctx.strokeStyle = 'rgba(30, 30, 28, 0.18)';
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(x0, y0);
      ctx.bezierCurveTo(mx, y0, mx, y1, x1, y1);
      ctx.stroke();

      for (let k = 0; k < 2; k++) {
        const u = (t * speed + offset + k * 0.5) % 1;
        const pt = cubic([x0, y0], [mx, y0], [mx, y1], [x1, y1], u);
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(pt[0], pt[1], 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    // Flows: Stage 1 -> Stage 2
    sources.forEach((s, i) => {
      drawFlow(s.x + bw1, s.y + 33, core.x, core.y + 36 + i * 38, i === 0 ? '#CD523D' : '#1E1E1C', 0.42, i * 0.25);
    });

    // Flows: Stage 2 -> Stage 3 -> Stage 4
    const layerH = 44, layerGap = 14;
    const totalLH = layers.length * layerH + (layers.length - 1) * layerGap;
    const startLY = (h - totalLH) * 0.5;

    layers.forEach((l, i) => {
      const ly = startLY + i * (layerH + layerGap);
      drawFlow(core.x + core.bw, core.y + core.bh * 0.5, c3, ly + layerH * 0.5, '#CD523D', 0.48, i * 0.16);
      const targetOut = outs[i < 2 ? 0 : i < 4 ? 1 : 2];
      drawFlow(c3 + bw3, ly + layerH * 0.5, c4, targetOut.y + 32, '#1E1E1C', 0.38, i * 0.19);
    });

    // Draw Stage 1 nodes
    sources.forEach(s => drawNode(s.x, s.y, bw1, 66, s.tag, s.title, s.sub, false));

    // Draw Hero Stage 2 ONR-CORE node + animated pulse aura
    const pulse = 0.5 + 0.5 * Math.sin(t * 3.2);
    ctx.strokeStyle = `rgba(205, 82, 61, ${0.18 + pulse * 0.28})`;
    ctx.lineWidth = 1.2;
    ctx.strokeRect(core.x - 5, core.y - 5, core.bw + 10, core.bh + 10);
    drawNode(core.x, core.y, core.bw, core.bh, 'ONR-CORE · RUST CPU', 'Byte-Range Streamer', '99.8% skipped · <100 MB', true);

    // Live mini progress bar inside ONR-CORE box
    const barW = core.bw - 24;
    const fillW = ((t * 46) % barW);
    ctx.fillStyle = 'rgba(255,255,255,0.14)';
    ctx.fillRect(core.x + 12, core.y + 72, barW, 5);
    ctx.fillStyle = '#CD523D';
    ctx.fillRect(core.x + 12, core.y + 72, fillW, 5);
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = 'rgba(255,255,255,0.72)';
    ctx.fillText('STREAMING · 1.24s–8.07s', core.x + 12, core.y + 96);

    // Draw Stage 3 Layer pills
    layers.forEach((l, i) => {
      const ly = startLY + i * (layerH + layerGap);
      drawNode(c3, ly, bw3, layerH, l.tag, l.title, '', false);
    });

    // Draw Stage 4 Output nodes
    outs.forEach(o => drawNode(c4, o.y, bw4, 66, o.tag, o.title, o.sub, false));
  };

  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize', resize);
  });
}

// 60fps Live Distributed Network Pool & 3-Node Quorum Infographic for /node
function startNodePoolDiagram() {
  const canvas = document.getElementById('node-pool');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 1040;
    h = r.height || 360;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const drawHex = (cx, cy, r, fill, stroke) => {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = (Math.PI / 3) * i - Math.PI / 6;
      const x = cx + Math.cos(a) * r;
      const y = cy + Math.sin(a) * r;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.4; ctx.stroke(); }
  };

  const t0 = performance.now();
  let raf = 0;

  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    ctx.clearRect(0, 0, w, h);

    const x1 = w * 0.13, x2 = w * 0.48, x3 = w * 0.83;
    const cy = h * 0.5;

    // 3 Volunteer Nodes in middle column
    const nodes = [
      { x: x2, y: h * 0.22, name: 'NODE A · BENGALURU', status: 'IDLE GPU · VERIFIED' },
      { x: x2, y: h * 0.50, name: 'NODE B · BERLIN', status: 'IDLE CPU · VERIFIED' },
      { x: x2, y: h * 0.78, name: 'NODE C · TOKYO', status: 'IDLE LAPTOP · VERIFIED' }
    ];

    // Animated dispatch lines from H3 Tile -> 3 Nodes -> Quorum Pulse Index
    nodes.forEach((n, i) => {
      ctx.strokeStyle = 'rgba(30, 30, 28, 0.2)';
      ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.moveTo(x1 + 36, cy); ctx.lineTo(n.x - 84, n.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(n.x + 84, n.y); ctx.lineTo(x3 - 68, cy); ctx.stroke();

      const u1 = (t * 0.45 + i * 0.22) % 1;
      const px1 = (x1 + 36) + (n.x - 84 - (x1 + 36)) * u1;
      const py1 = cy + (n.y - cy) * u1;
      ctx.fillStyle = '#CD523D';
      ctx.beginPath(); ctx.arc(px1, py1, 3.3, 0, Math.PI * 2); ctx.fill();

      const u2 = (t * 0.45 + 0.5 + i * 0.18) % 1;
      const px2 = (n.x + 84) + (x3 - 68 - (n.x + 84)) * u2;
      const py2 = n.y + (cy - n.y) * u2;
      ctx.fillStyle = '#1F7A4C';
      ctx.beginPath(); ctx.arc(px2, py2, 3.3, 0, Math.PI * 2); ctx.fill();
    });

    // Left: H3 5 km Work Unit Hexagon
    const pulse = 0.5 + 0.5 * Math.sin(t * 3);
    drawHex(x1, cy, 42 + pulse * 4, 'rgba(205,82,61,0.08)', 'rgba(205,82,61,0.45)');
    drawHex(x1, cy, 34, '#FFFFFF', '#CD523D');
    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = '#CD523D';
    ctx.textAlign = 'center';
    ctx.fillText('5 KM HEX', x1, cy - 3);
    ctx.fillStyle = '#1E1E1C';
    ctx.fillText('WORK UNIT', x1, cy + 11);

    // Middle: 3 Independent Citizen Nodes
    nodes.forEach((n, i) => {
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = i < 2 ? '#1F7A4C' : '#CFCBC2';
      ctx.lineWidth = i < 2 ? 1.5 : 1.1;
      ctx.fillRect(n.x - 84, n.y - 26, 168, 52);
      ctx.strokeRect(n.x - 84, n.y - 26, 168, 52);
      ctx.textAlign = 'left';
      ctx.font = '600 10.5px "Geist Mono", monospace';
      ctx.fillStyle = '#1E1E1C';
      ctx.fillText(n.name, n.x - 72, n.y - 5);
      ctx.font = '10px "Geist Mono", monospace';
      ctx.fillStyle = i < 2 ? '#1F7A4C' : '#7F7F78';
      ctx.fillText(n.status, n.x - 72, n.y + 13);
    });

    // Right: Quorum Lock & Public Pulse Index
    ctx.fillStyle = '#1E1E1C';
    ctx.strokeStyle = '#CD523D';
    ctx.lineWidth = 1.6;
    ctx.fillRect(x3 - 68, cy - 48, 136, 96);
    ctx.strokeRect(x3 - 68, cy - 48, 136, 96);
    ctx.textAlign = 'center';
    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = '#CD523D';
    ctx.fillText('2-OF-3 QUORUM', x3, cy - 18);
    ctx.font = '600 13px "Inter", sans-serif';
    ctx.fillStyle = '#FFFFFF';
    ctx.fillText('Pulse Index', x3, cy + 4);
    ctx.font = '10px "Geist Mono", monospace';
    ctx.fillStyle = '#52D198';
    ctx.fillText('VERIFIED PUBLIC', x3, cy + 26);
    ctx.textAlign = 'left';
  };

  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize', resize);
  });
}

async function mountNisarStage() {
  const mount = document.getElementById('nisar-stage');
  if (!mount) return;
  mount.innerHTML = `<div class="muted mono" style="font-size:12px;">Loading 3D spacecraft...</div>`;

  try {
    const THREE = await import('three');
    const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const { RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js');

    mount.innerHTML = '';
    const isAscii = state.stageMode === 'ascii';

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(isAscii ? 0xffffff : 0xf2f0ec);

    const w = mount.clientWidth || 380;
    const h = mount.clientHeight || 320;
    const camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 200);
    camera.position.set(11.6, 6.2, 12.2);

    const asciiW = 68;
    const asciiH = 48;

    const renderer = new THREE.WebGLRenderer({ antialias: !isAscii, preserveDrawingBuffer: isAscii });
    renderer.setSize(isAscii ? asciiW : w, isAscii ? asciiH : h);
    if (!isAscii) {
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.25;
      mount.appendChild(renderer.domElement);
    }

    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    scene.add(new THREE.HemisphereLight(0xffffff, 0x999999, isAscii ? 2.4 : 1.0));
    const key = new THREE.DirectionalLight(0xffffff, isAscii ? 4.2 : 2.8);
    key.position.set(14, 22, 16);
    scene.add(key);

    const controls = new OrbitControls(camera, isAscii ? mount : renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, 3.6, 0);

    let preEl = null, sampleCtx = null;
    if (isAscii) {
      preEl = document.createElement('pre');
      preEl.className = 'ascii-3d';
      mount.appendChild(preEl);
      const sc = document.createElement('canvas');
      sc.width = asciiW; sc.height = asciiH;
      sampleCtx = sc.getContext('2d', { willReadFrequently: true });
    }

    const pivot = new THREE.Group();
    scene.add(pivot);
    new GLTFLoader().load('/assets/blender/nisar_v7_web.glb', g => pivot.add(g.scene));

    const ramp = '@#8$0GCLft1i;:,. ';
    let rafId = 0;
    const animate = () => {
      rafId = requestAnimationFrame(animate);
      if (!state.paused) pivot.rotation.y += 0.005;
      controls.update();
      renderer.render(scene, camera);

      if (isAscii && sampleCtx && preEl) {
        sampleCtx.drawImage(renderer.domElement, 0, 0, asciiW, asciiH);
        const px = sampleCtx.getImageData(0, 0, asciiW, asciiH).data;
        let out = '';
        for (let y = 0; y < asciiH; y++) {
          let row = '';
          for (let x = 0; x < asciiW; x++) {
            const i = (y * asciiW + x) * 4;
            const raw = (0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]) / 255;
            const lum = Math.pow(raw, 0.55);
            row += raw > 0.96 ? ' ' : ramp[Math.min(ramp.length - 1, Math.floor(lum * (ramp.length - 1)))];
          }
          out += row + '\n';
        }
        preEl.textContent = out;
      }
    };
    animate();

    state.cleanups.push(() => {
      cancelAnimationFrame(rafId);
      controls.dispose();
      renderer.dispose();
      pmrem.dispose();
    });
  } catch (_) {
    mount.innerHTML = `<div class="muted">3D preview unavailable.</div>`;
  }
}

function wire(path) {
  document.querySelectorAll('#ev-tabs [data-ev]').forEach(b => {
    b.addEventListener('click', () => { state.activeEvidence = b.getAttribute('data-ev'); renderRoute('/'); });
  });
  document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(b => {
    b.addEventListener('click', () => {
      state.radarScene = b.getAttribute('data-rscene');
      document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(x => x.classList.toggle('active', x.getAttribute('data-rscene') === state.radarScene));
    });
  });
  document.querySelectorAll('[data-mode]').forEach(b => {
    b.addEventListener('click', () => { state.stageMode = b.getAttribute('data-mode'); renderRoute(path); });
  });
  const pauseBtn = document.getElementById('toggle-pause');
  if (pauseBtn) {
    pauseBtn.addEventListener('click', () => { state.paused = !state.paused; pauseBtn.textContent = state.paused ? 'Play' : 'Pause'; });
  }
  const mcpBtn = document.getElementById('run-mcp-demo');
  if (mcpBtn) {
    mcpBtn.addEventListener('click', async () => {
      const out = document.getElementById('mcp-out');
      out.textContent = 'Querying live OpenNISAR catalog...';
      try {
        const res = await fetch('/mcp', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_catalog_summary', arguments: {} } })
        });
        out.textContent = JSON.stringify(await res.json(), null, 2);
      } catch (e) { out.textContent = 'Error: ' + e.message; }
    });
  }

  const vReal = document.getElementById('btn-verify-real');
  const vSeason = document.getElementById('btn-verify-season');
  if (vReal && vSeason) {
    const done = (msg, ok) => {
      const d3 = document.getElementById('q-dot-3');
      const st = document.getElementById('q-status');
      if (d3) d3.className = 'q-dot ' + (ok ? 'on' : 'accent');
      if (st) st.textContent = msg;
    };
    vReal.addEventListener('click', () => done('3 / 3 Consensus Reached · Published to Pulse Index (+1 Co-Discovery Credit)', true));
    vSeason.addEventListener('click', () => done('Flagged for review · Held back from public alerts', false));
  }

  if (path === '/') {
    startCitizenTelemetry();
    startHeroHud();
    startSpatialRadarLab();
  } else if (path === '/core') {
    startCorePipelineDiagram();
  } else if (path === '/node') {
    startNodePoolDiagram();
  } else if (path === '/mission') {
    mountNisarStage();
  }
}

function renderRoute(rawPath) {
  clearCleanups();
  const path = rawPath || '/';
  setActiveNav(path);
  const app = document.getElementById('app');

  if (path === '/core') app.innerHTML = renderCorePage();
  else if (path === '/mission') app.innerHTML = renderMissionPage();
  else if (path === '/pulse') app.innerHTML = renderPulsePage();
  else if (path === '/node') app.innerHTML = renderNodePage();
  else if (path === '/mcp') app.innerHTML = renderMcpPage();
  else if (path === '/pro') app.innerHTML = renderProPage();
  else app.innerHTML = renderHome();

  updateTopbarStyle(path);
  wire(path);
}

document.addEventListener('click', e => {
  const link = e.target.closest('a[data-route]');
  if (!link) return;
  e.preventDefault();
  const next = link.getAttribute('data-route');
  if (window.location.pathname !== next) window.history.pushState({}, '', next);
  renderRoute(next);
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

window.addEventListener('popstate', () => renderRoute(window.location.pathname));
window.addEventListener('scroll', () => updateTopbarStyle(window.location.pathname), { passive: true });

(async function boot() {
  renderRoute(window.location.pathname);
  await fetchStats();
  if (window.location.pathname === '/' || window.location.pathname === '/pulse') {
    renderRoute(window.location.pathname);
  }
})();
