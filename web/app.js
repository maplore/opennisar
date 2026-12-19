// OpenNISAR — Ground-Up Editorial Cinema + Swiss Paper Observatory

const PLACES = [
  ['New Delhi, India', 28.6, 77.2], ['Mumbai, India', 19.1, 72.9], ['Bengaluru, India', 13.0, 77.6],
  ['Guwahati, Assam', 26.1, 91.7], ['Kathmandu, Himalayas', 27.7, 85.3], ['Singapore', 1.3, 103.8],
  ['Tokyo, Japan', 35.7, 139.7], ['Beijing, China', 39.9, 116.4], ['Sydney, Australia', -33.9, 151.2],
  ['Dubai, UAE', 25.2, 55.3], ['Cairo, Egypt', 30.0, 31.2], ['Nairobi, Kenya', -1.3, 36.8],
  ['Cape Town, South Africa', -33.9, 18.4], ['London, UK', 51.5, -0.1], ['Paris, France', 48.9, 2.3],
  ['Lisbon, Portugal', 38.7, -9.1], ['New York, USA', 40.7, -74.0], ['San Francisco, USA', 37.8, -122.4],
  ['Mexico City, Mexico', 19.4, -99.1], ['Caracas, Venezuela', 10.5, -66.9], ['São Paulo, Brazil', -23.5, -46.6],
  ['Jakarta, Indonesia', -6.2, 106.8]
];

function locatePlace(lat, lon) {
  if (lat > 68) return { place: 'Arctic Polar Pass', detail: 'Scanning sea ice & Greenland' };
  if (lat < -62) return { place: 'Antarctic Ice Sheet', detail: 'Measuring glacier flow' };
  let best = 'Indian Ocean', bestDist = Infinity;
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
  return { place: `Over ${ocean}`, detail: `Approaching ${best}` };
}

const EVIDENCE = [
  {
    id: 'pilot', label: '6-Region Pilot',
    img: '/assets/validation/validation_pilot_6aoi.png',
    title: 'Six live regions scanned from NASA radar archives',
    summary: 'Sinking ground in Mexico City, >26 cm earthquake rupture in Venezuela, Himalayan slope tracking, Aravalli ridge disturbance, and monsoon soil moisture in Assam.',
    meta: '6 REGIONS · 1.2s–20.8s STREAM'
  },
  {
    id: 'mexico', label: 'Mexico City',
    img: '/assets/validation/validation_mexico_city_iono.png',
    title: 'Isolating >2 cm/month urban sinking',
    summary: 'Removing 17 mm of upper-atmosphere space-weather tilt across three passes exposes the true central subsidence bowl.',
    meta: '3 PASSES · 17 MM NOISE REMOVED'
  },
  {
    id: 'delhi', label: 'Delhi NCR',
    img: '/assets/validation/validation_delhi_ncr_iono.png',
    title: 'Cleaning 40 mm of atmospheric noise over Delhi NCR',
    summary: 'Without atmospheric cleanup, solar interference mimics a fake 40 mm tilt across NCR. ONR-CORE restores a clear baseline along the Yamuna.',
    meta: '3 PASSES · 39.8 MM CLEANED'
  },
  {
    id: 'assam', label: 'Assam Flood',
    img: '/assets/validation/validation_assam_gcov_flood.png',
    title: 'Open floodwater + flooded crops through monsoon clouds',
    summary: 'Dry vs. monsoon radar over the braided Brahmaputra separates 6.9% open floodwater (blue) from 9.0% submerged vegetation (red).',
    meta: '6.9% WATER · 9.0% FLOODED VEG'
  }
];

const LAYERS = [
  { num: '01', name: 'Ground Motion', res: '80 m grid', desc: 'Measures millimeter-scale sinking, uplift, and aquifer creep.' },
  { num: '02', name: 'Surface Change', res: '20 m grid', desc: 'Flags new quarry faces, forest clearing, and ground disturbance.' },
  { num: '03', name: 'Quake & Landslide Shift', res: '80 m grid', desc: 'Captures large centimeter-to-meter fault jumps and slope slips.' },
  { num: '04', name: 'Flood & Water Extent', res: '10–20 m grid', desc: 'Separates smooth open floodwater from flooded crops through clouds.' },
  { num: '05', name: 'Soil Moisture', res: '200 m · Prov.', desc: 'Estimates topsoil wetness across farming plains and river basins.' }
];

const BENCH = [
  { name: 'Assam Soil Moisture', time: '1.24 s', pct: 3, slow: false },
  { name: 'Himalayan Slope Offsets', time: '1.46 s', pct: 4, slow: false },
  { name: 'Mexico City & Delhi Motion', time: '4.16 s', pct: 8, slow: false },
  { name: 'Venezuela Earthquake Rupture', time: '8.07 s', pct: 15, slow: false },
  { name: 'Aravalli 20 m Surface Change', time: '20.83 s', pct: 28, slow: false },
  { name: 'Traditional Full 2.34 GB Download', time: '~105 s', pct: 100, slow: true }
];

const state = {
  overview: { granules_count: 1692, aois_count: 6, runs_count: 9 },
  aois: [],
  liveLoc: { place: 'Calculating live orbit...', detail: '747 km above Earth', lat: 0, lon: 0, utc: '--:--:--' },
  activeEvidence: 'pilot',
  radarScene: 'forest',
  axonMode: 'deployed',
  axonPart: 0,
  ambientMode: 'glance', // 'zeroui' | 'glance' | 'radar'
  ambientMission: 'himalayas', // 'himalayas' | 'cities' | 'forests' | 'floods'
  mcpAoi: 'assam_flood_2026',
  mcpClient: 'claude', // 'claude' | 'chatgpt' | 'hermes' | 'raw'
  mcpCfgTab: 'chatgpt', // 'chatgpt' | 'claude' | 'hermes' | 'curl'
  mcpCard: null,
  verifyCard: null,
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

function updateTopbar() {
  const bar = document.getElementById('topbar');
  const hero = document.querySelector('.hero-cinema');
  if (!bar) return;
  const threshold = hero ? hero.offsetHeight - 72 : 0;
  bar.classList.toggle('over-dark', window.scrollY < threshold);
}

function setActiveNav(path) {
  const norm = path === '/pulse' ? '/node' : path;
  document.querySelectorAll('#main-nav a[data-route]').forEach(a => {
    a.classList.toggle('active', a.getAttribute('data-route') === norm);
  });
}

function renderAmbientStage() {
  const m = state.ambientMission;
  return `
    <div class="ambient-stage" id="ambient-stage">
      <div class="ambient-hud-bar" style="left:16px;right:16px;justify-content:space-between;flex-wrap:wrap;">
        <div class="btn-row" style="gap:6px;">
          <button class="pill sm ${m === 'himalayas' ? 'active-dark' : 'ghost-dark'}" data-amiss="himalayas">Himalayan Lakes</button>
          <button class="pill sm ${m === 'cities' ? 'active-dark' : 'ghost-dark'}" data-amiss="cities">Sinking Cities</button>
          <button class="pill sm ${m === 'forests' ? 'active-dark' : 'ghost-dark'}" data-amiss="forests">Rainforest Shield</button>
          <button class="pill sm ${m === 'floods' ? 'active-dark' : 'ghost-dark'}" data-amiss="floods">Monsoon Floods</button>
        </div>
        <div class="btn-row" style="gap:6px;">
          <button class="pill sm ${state.ambientMode === 'zeroui' ? 'active-dark' : 'ghost-dark'}" data-amb="zeroui">Zero-UI</button>
          <button class="pill sm ${state.ambientMode === 'glance' ? 'active-dark' : 'ghost-dark'}" data-amb="glance">Glance</button>
          <button class="pill sm ${state.ambientMode === 'radar' ? 'active-dark' : 'ghost-dark'}" data-amb="radar">5 km Radar</button>
          <button class="pill sm light" id="btn-fullscreen">Fullscreen ↗</button>
        </div>
      </div>
      <div class="ambient-canvas">
        <canvas id="screensaver-canvas"></canvas>
      </div>
    </div>
  `;
}

function renderHero({ plate, alt, kicker, title, lead, actions = '', dock = [] }) {
  return `
    <section class="hero-cinema">
      <div class="hero-bg">
        <img src="${plate}" alt="${alt}" />
        <div class="hero-scrim"></div>
      </div>
      <div class="hero-inner">
        <div class="kicker"><span class="pulse-dot"></span><span>${kicker}</span></div>
        <h1 class="display-xl" style="max-width:740px;margin-bottom:18px;">${title}</h1>
        <p class="lead" style="color:rgba(255,255,255,0.8);margin-bottom:${actions ? '28px' : '0'};">${lead}</p>
        ${actions ? `<div class="btn-row">${actions}</div>` : ''}
      </div>
      <div class="dock">
        <div class="dock-inner">
          ${dock.map(d => `
            <div class="dock-cell">
              <div class="dock-lbl">${d.dot ? '<span class="pulse-dot" style="width:6px;height:6px;box-shadow:none;"></span>' : ''}${d.lbl}</div>
              <div class="dock-val" ${d.id ? `id="${d.id}"` : ''}>${d.val}</div>
              <div class="dock-sub" ${d.subId ? `id="${d.subId}"` : ''}>${d.sub}</div>
            </div>
          `).join('')}
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 1: OVERVIEW (/)
// ---------------------------------------------------------------------------
function renderHome() {
  const ov = state.overview;
  const ev = EVIDENCE.find(e => e.id === state.activeEvidence) || EVIDENCE[0];

  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg',
      alt: 'NISAR orbiting Earth',
      kicker: 'OPEN PLANETARY RADAR OBSERVATORY',
      title: 'Watch the planet breathe, through every cloud.',
      lead: 'OpenNISAR turns idle screens into a shared planetary radar observatory — and gives everyone five clear Earth maps every 12 days.',
      actions: `<a href="/node" data-route="/node" class="pill light">Explore ONR-NODE →</a><a href="/core" data-route="/core" class="pill ghost-dark">ONR-CORE Engine</a>`,
      dock: [
        { dot: true, lbl: 'WHERE NISAR IS RIGHT NOW', val: 'Calculating live orbit...', sub: '747 km above Earth · 26,900 km/h', id: 'rt-place', subId: 'rt-place-sub' },
        { lbl: 'LIVE ARCHIVE', val: `${(ov.granules_count || 1692).toLocaleString()} passes`, sub: `${ov.runs_count || 9} verified radar scans`, id: 'rt-arch', subId: 'rt-arch-sub' },
        { lbl: 'ENGINE SPEED', val: '1.24 sec', sub: 'Streams only your region' },
        { lbl: 'REPEAT CYCLE', val: 'Every 12 days', sub: '240 km swath · Day & night' }
      ]
    })}

    <!-- SPREAD 01: ONR-CORE OPEN-SOURCE ENGINE (Swiss Paper) -->
    <section class="paper-sec">
      <div class="container">
        <div class="spread">
          <div class="spread-sticky">
            <div class="kicker"><b>01 /</b> OPEN-SOURCE ENGINE · ONR-CORE</div>
            <h2 class="display-lg" style="margin-bottom:18px;">Five Earth maps. Seconds on any CPU.</h2>
            <p class="lead" style="margin-bottom:24px;">
              100% open source under Apache-2.0. Instead of downloading 2.3 GB raw files onto a GPU cluster, ONR-CORE streams only the exact region you ask for — running in under 100 MB of memory.
            </p>
            <div class="btn-row">
              <a href="/core" data-route="/core" class="pill ink">Benchmarks &amp; Architecture →</a>
              <a href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" class="pill">GitHub ↗</a>
            </div>
          </div>

          <div class="ledger">
            ${LAYERS.map(l => `
              <div class="ledger-row">
                <span class="ledger-num">${l.num}</span>
                <div>
                  <div class="ledger-title">${l.name}</div>
                  <p class="muted">${l.desc}</p>
                </div>
                <span class="ledger-meta">${l.res}</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>

    <!-- CHAPTER 02: REAL NASA RADAR EVIDENCE (Dark Cinema Gallery) -->
    <section class="cinema">
      <div class="container">
        <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:24px;flex-wrap:wrap;margin-bottom:32px;">
          <div>
            <div class="kicker"><b>02 /</b> REAL SATELLITE SCANS</div>
            <h2 class="display-lg">What the radar sees today.</h2>
          </div>
          <div class="btn-row" id="ev-tabs">
            ${EVIDENCE.map(e => `<button class="pill sm ${e.id === ev.id ? 'active-dark' : 'ghost-dark'}" data-ev="${e.id}">${e.label}</button>`).join('')}
          </div>
        </div>

        <div class="gallery-stage">
          <div class="gallery-img"><img src="${ev.img}" alt="${ev.title}" /></div>
          <div class="gallery-cap">
            <div style="max-width:660px;">
              <h3 style="font-size:20px;font-weight:500;color:#fff;margin-bottom:4px;">${ev.title}</h3>
              <p class="muted">${ev.summary}</p>
            </div>
            <span class="mono" style="font-size:11.5px;color:#CD523D;">${ev.meta}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- SPREAD 03: ONR-NODE + 3D ISOMETRIC DUAL-BAND LAB (Swiss White) -->
    <section class="white-sec">
      <div class="container">
        <div class="spread" style="margin-bottom:72px;">
          <div class="spread-sticky">
            <div class="kicker"><b>03 /</b> PLANETARY NETWORK · ONR-NODE &amp; PULSE</div>
            <h2 class="display-lg" style="margin-bottom:18px;">Your idle screen, watching over Earth.</h2>
            <p class="lead" style="margin-bottom:24px;">
              Too much radar arrives from space for any single lab to read in time. When your computer sleeps, ONR-NODE quietly analyzes a 5 km patch of Earth — helping spot glacial lake floods, landslides, and forest loss before disaster strikes.
            </p>
            <a href="/node" data-route="/node" class="pill ink">See Missions &amp; Pulse Index →</a>
          </div>

          ${renderAmbientStage()}
        </div>

        <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:20px;flex-wrap:wrap;margin-bottom:24px;">
          <div>
            <div class="kicker"><b>INTERACTIVE /</b> DUAL-BAND SPATIAL LAB</div>
            <h3 class="display-md">How L-band &amp; S-band see through clouds.</h3>
          </div>
          <div class="btn-row" id="radar-scene-tabs">
            <button class="pill sm ${state.radarScene === 'forest' ? 'active' : ''}" data-rscene="forest">Forest</button>
            <button class="pill sm ${state.radarScene === 'flood' ? 'active' : ''}" data-rscene="flood">Flood</button>
            <button class="pill sm ${state.radarScene === 'city' ? 'active' : ''}" data-rscene="city">Sinking City</button>
            <button class="pill sm ${state.radarScene === 'quake' ? 'active' : ''}" data-rscene="quake">Quake Fault</button>
          </div>
        </div>

        <div class="lab-shell">
          <div class="lab-canvas"><canvas id="radar-spatial"></canvas></div>
          <div class="lab-foot">
            <div class="lf-cell"><div class="lf-lbl">PHENOMENON</div><div class="lf-val accent" id="sf-mode">BIOSPHERE · CANOPY</div></div>
            <div class="lf-cell"><div class="lf-lbl">L-BAND (24 CM)</div><div class="lf-val" id="sf-lband">-7.4 dB · Soil</div></div>
            <div class="lf-cell"><div class="lf-lbl">S-BAND (9 CM)</div><div class="lf-val" id="sf-sband">-11.8 dB · Canopy</div></div>
            <div class="lf-cell"><div class="lf-lbl">MEASURED SIGNAL</div><div class="lf-val accent" id="sf-sig">0% cloud loss</div></div>
          </div>
        </div>
      </div>
    </section>

    <!-- SPREAD 04: ECOSYSTEM DIRECTORY LEDGER (Swiss Paper) -->
    <section class="paper-sec">
      <div class="container container-tight">
        <div class="spread">
          <div>
            <div class="kicker"><b>04 /</b> EXPLORE OPENNISAR</div>
            <h2 class="display-md">One spacecraft. Four ways in.</h2>
          </div>
          <div class="ledger">
            <a href="/node" data-route="/node" class="ledger-row linkable">
              <span class="ledger-num">01</span>
              <div><div class="ledger-title">ONR-NODE &amp; Planetary Pulse</div><p class="muted">Join the idle-screen compute network, pick a mission, and help verify real planetary change.</p></div>
              <span class="ledger-meta" style="color:var(--accent);">Explore ↗</span>
            </a>
            <a href="/core" data-route="/core" class="ledger-row linkable">
              <span class="ledger-num">02</span>
              <div><div class="ledger-title">ONR-CORE Engine</div><p class="muted">Apache-2.0 Rust radar engine, live systems architecture, and real 2026 validation benchmarks.</p></div>
              <span class="ledger-meta" style="color:var(--accent);">Benchmarks ↗</span>
            </a>
            <a href="/mission" data-route="/mission" class="ledger-row linkable">
              <span class="ledger-num">03</span>
              <div><div class="ledger-title">The NISAR Spacecraft</div><p class="muted">70mm hardware gallery, 12-meter gold mesh reflector specs, and interactive 3D studio.</p></div>
              <span class="ledger-meta" style="color:var(--accent);">Inspect ↗</span>
            </a>
            <a href="/mcp" data-route="/mcp" class="ledger-row linkable">
              <span class="ledger-num">04</span>
              <div><div class="ledger-title">AI / MCP &amp; Agency Briefings</div><p class="muted">Query live radar data from Claude or ChatGPT, or deploy 6-hour disaster response feeds.</p></div>
              <span class="ledger-meta" style="color:var(--accent);">Try Live ↗</span>
            </a>
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 2: ONR-NODE + EMBEDDED PLANETARY PULSE INDEX (/node)
// ---------------------------------------------------------------------------
function renderNodePage() {
  const zones = state.aois.length ? state.aois : [
    { name: 'Mexico City Basin', region: 'Mexico', purpose: 'Tracking >2 cm/month urban sinking.' },
    { name: 'Delhi NCR', region: 'India', purpose: 'Groundwater subsidence & dual-band check.' },
    { name: 'Joshimath–Badrinath', region: 'Himalayas', purpose: 'Steep slope & landslide tracking.' },
    { name: 'Aravalli Belt', region: 'Haryana / Rajasthan', purpose: 'Surface disturbance & quarrying.' },
    { name: 'Northern Venezuela', region: 'South America', purpose: 'June 2026 >26 cm earthquake rupture.' },
    { name: 'Assam Brahmaputra', region: 'India', purpose: 'Monsoon flood water & soil moisture.' }
  ];

  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg',
      alt: 'NISAR orbital watch',
      kicker: 'ONR-NODE · PLANETARY SCREENSAVER & PULSE INDEX',
      title: 'Watch the planet breathe while your screen sleeps.',
      lead: 'Turn idle overnight hours into a quiet orbital screensaver that helps spot glacial floods, sinking cities, and deforestation — verified by 3 independent computers before any alert goes public.',
      actions: `<a href="#node-screensaver" class="pill light">Live Screensaver Preview ↓</a><a href="#pulse-index" class="pill ghost-dark">Jump to Pulse Index</a>`,
      dock: [
        { dot: true, lbl: 'HOW IT RUNS', val: 'Idle Screensaver', sub: 'Zero fan spin · Pauses on wake' },
        { lbl: 'PATCH SIZE', val: '5 km × 5 km', sub: 'Neighbourhood-scale hex tiles' },
        { lbl: 'ACCURACY', val: '2-of-3 Quorum', sub: 'Cross-checked by 3 computers' },
        { lbl: 'RECOGNITION', val: 'Co-Discovery Credit', sub: 'Permanent public citations' }
      ]
    })}

    <section class="cinema" id="node-screensaver" style="border-top:1px solid var(--obsidian-rule);">
      <div class="container container-tight">
        <div style="margin-bottom:28px;">
          <div class="kicker"><b>01 /</b> WHAT YOUR SCREEN LOOKS LIKE TONIGHT</div>
          <h2 class="display-md">Silent when you sleep. Gone the instant you move.</h2>
        </div>
        ${renderAmbientStage()}
      </div>
    </section>

    <section class="paper-sec">
      <div class="container">
        <div class="spread">
          <div class="spread-sticky">
            <div class="kicker"><b>02 /</b> CHOOSE YOUR MISSION</div>
            <h2 class="display-lg" style="margin-bottom:16px;">Adopt a biome or your home district.</h2>
            <p class="lead">Every 12-day pass your machine completes earns continuous Guardian recognition and permanent Co-Discovery Credits whenever journalists or scientists cite your tile.</p>
          </div>
          <div class="ledger">
            <div class="ledger-row">
              <span class="ledger-num">01</span>
              <div><div class="ledger-title">Himalayan Glacial Lake Watch</div><p class="muted">Spot fast-swelling high-altitude lakes and unstable valley slopes before outburst floods reach downstream villages.</p></div>
              <span class="ledger-meta">HIMALAYAS</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">02</span>
              <div><div class="ledger-title">Sinking Cities &amp; Ground Stability</div><p class="muted">Maintain a continuous public millimeter-scale map of ground sinking across Delhi NCR, Mexico City, and coastal deltas.</p></div>
              <span class="ledger-meta">MEGACITIES</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">03</span>
              <div><div class="ledger-title">Rainforest &amp; Mangrove Shield</div><p class="muted">See straight through year-round tropical cloud cover to catch illegal clearing across the Western Ghats and Sundarbans.</p></div>
              <span class="ledger-meta">BIOSPHERE</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">04</span>
              <div><div class="ledger-title">Monsoon Flood &amp; River Watch</div><p class="muted">Map both open floodwater and submerged farmland in real time across the Brahmaputra while storm clouds block optical satellites.</p></div>
              <span class="ledger-meta">FLOODPLAINS</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec">
      <div class="container">
        <div style="margin-bottom:28px;">
          <div class="kicker"><b>03 /</b> HOW THE NETWORK STAYS HONEST</div>
          <h2 class="display-lg" style="margin-bottom:10px;">Every 5 km patch is cross-checked by 3 independent nodes.</h2>
          <p class="lead">No single computer can fake a discovery. Only when 2 of 3 independent volunteers agree does a change move to a 5-second human check.</p>
        </div>
        <div class="lab-shell">
          <div class="lab-canvas" style="height:350px;"><canvas id="node-pool"></canvas></div>
          <div class="lab-foot">
            <div class="lf-cell"><div class="lf-lbl">PATCH SIZE</div><div class="lf-val">5 km × 5 km Hex</div></div>
            <div class="lf-cell"><div class="lf-lbl">CONSENSUS</div><div class="lf-val accent">2-of-3 Quorum Lock</div></div>
            <div class="lf-cell"><div class="lf-lbl">HUMAN CHECK</div><div class="lf-val">5-Second Swipe Card</div></div>
            <div class="lf-cell"><div class="lf-lbl">CREDIT</div><div class="lf-val">Co-Discovery Citation</div></div>
          </div>
        </div>
      </div>
    </section>

    <!-- EMBEDDED PLANETARY PULSE INDEX (Dark Cinema Chapter) -->
    <section class="cinema" id="pulse-index">
      <div class="container">
        <div style="margin-bottom:36px;">
          <div class="kicker"><b>04 /</b> THE PLANETARY PULSE INDEX</div>
          <h2 class="display-lg" style="margin-bottom:10px;">Four living vital signs for Earth.</h2>
          <p class="lead" style="color:rgba(255,255,255,0.68);">Every verified 5 km tile from the node network rolls into four open, public vital signs — and you can try a 5-second human verification right below.</p>
        </div>

        <div class="vital-grid">
          <div class="vital-cell">
            <div class="kicker" style="margin:0;">01 · BIOSPHERE</div>
            <h3 style="color:#fff;margin-top:8px;font-size:17px;">Forests &amp; Canopy</h3>
            <div class="vital-track"><div class="vital-fill ok" style="width:74%;"></div></div>
            <p class="muted">Logging fronts, mangroves, and canopy recovery through clouds.</p>
          </div>
          <div class="vital-cell">
            <div class="kicker" style="margin:0;">02 · WATER &amp; ICE</div>
            <h3 style="color:#fff;margin-top:8px;font-size:17px;">Glaciers &amp; Floods</h3>
            <div class="vital-track"><div class="vital-fill" style="width:62%;"></div></div>
            <p class="muted">Glacial lake expansion, monsoon inundation, and wetlands.</p>
          </div>
          <div class="vital-cell">
            <div class="kicker" style="margin:0;">03 · CRUST</div>
            <h3 style="color:#fff;margin-top:8px;font-size:17px;">Quakes &amp; Slopes</h3>
            <div class="vital-track"><div class="vital-fill" style="width:81%;"></div></div>
            <p class="muted">Slow landslides, volcanic swelling, and fault creep.</p>
          </div>
          <div class="vital-cell">
            <div class="kicker" style="margin:0;">04 · HUMANITY</div>
            <h3 style="color:#fff;margin-top:8px;font-size:17px;">Cities &amp; Ground</h3>
            <div class="vital-track"><div class="vital-fill ok" style="width:68%;"></div></div>
            <p class="muted">Sinking megacities, dam stability, and ground disturbance.</p>
          </div>
        </div>

        <div class="verify-split">
          <div class="verify-media">
            <img id="v-img" src="/assets/validation/validation_assam_gcov_flood.png" alt="Live Radar Verification Tile" />
          </div>
          <div class="verify-panel">
            <div>
              <div class="kicker" style="margin-bottom:8px;"><b id="v-kicker">LIVE POSTGIS QUEUE · LOADING TILE...</b></div>
              <h3 id="v-title" style="font-size:20px;color:#fff;font-weight:500;margin-bottom:10px;">Loading next queued 5 km verification card...</h3>
              <p id="v-desc" class="muted">Connecting to live PostGIS work_units queue (GET /api/v1/verify/next).</p>
              <div style="margin-top:20px;">
                <div class="dock-lbl">NETWORK CONSENSUS</div>
                <div class="q-bar">
                  <span class="q-seg ok"></span>
                  <span class="q-seg ok"></span>
                  <span class="q-seg" id="q-dot-3"></span>
                  <span class="mono muted" id="q-status" style="font-size:11px;margin-left:8px;">2 / 3 Nodes Agreed · Cast human check</span>
                </div>
              </div>
            </div>
            <div class="btn-row">
              <button class="pill light" id="btn-verify-real">Confirm Real Change →</button>
              <button class="pill ghost-dark" id="btn-verify-season">Seasonal / Normal</button>
            </div>
          </div>
        </div>

        <div style="margin-top:64px;">
          <div class="kicker"><b>ACTIVE PILOT ZONES /</b> LIVE ON THE NETWORK</div>
          <div class="ledger">
            ${zones.map((z, i) => `
              <div class="ledger-row">
                <span class="ledger-num">0${i + 1}</span>
                <div><div class="ledger-title">${z.name || z.id}</div><p class="muted">${z.purpose || z.description || ''}</p></div>
                <span class="ledger-meta">${z.region || 'Pilot'}</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 3: ONR-CORE ENGINE (/core)
// ---------------------------------------------------------------------------
function renderCorePage() {
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg',
      alt: 'NISAR dark studio hardware',
      kicker: 'ONR-CORE · APACHE-2.0 RUST PHYSICS ENGINE',
      title: 'Fast, open-source radar on ordinary hardware.',
      lead: '100% open source under Apache-2.0. Streams only your region from NASA & ISRO passes and turns raw space radar into five verified Earth maps in seconds.',
      actions: `<a href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" class="pill light">View Source on GitHub ↗</a><a href="#core-bench" class="pill ghost-dark">See Live Benchmarks ↓</a>`,
      dock: [
        { dot: true, lbl: 'FASTEST STREAM', val: '1.24 sec', sub: 'Assam soil moisture slice' },
        { lbl: 'MEMORY FOOTPRINT', val: '< 100 MB', sub: 'Single compiled Rust binary' },
        { lbl: 'DIRECT CLOUD SPEED', val: '22.5 MB/s', sub: 'Auto download-crop-delete fallback' },
        { lbl: 'VERIFICATION SUITE', val: '17 / 17', sub: 'Physics tests · 0 warnings' }
      ]
    })}

    <section class="paper-sec">
      <div class="container">
        <div style="margin-bottom:28px;">
          <div class="kicker"><b>01 /</b> LIVE SYSTEMS ARCHITECTURE</div>
          <h2 class="display-lg" style="margin-bottom:10px;">From 85 TB/day in orbit to a 1 MB local map.</h2>
          <p class="lead">Watch live data packets flow from NASA &amp; ISRO orbit archives through ONR-CORE's byte-range filter into five verified Earth maps.</p>
        </div>
        <div class="lab-shell">
          <div class="lab-canvas" style="height:370px;"><canvas id="core-pipeline"></canvas></div>
          <div class="lab-foot">
            <div class="lf-cell"><div class="lf-lbl">INGEST</div><div class="lf-val">NASA L + ISRO S</div></div>
            <div class="lf-cell"><div class="lf-lbl">STREAM FILTER</div><div class="lf-val accent">99.8% skipped</div></div>
            <div class="lf-cell"><div class="lf-lbl">PHYSICS</div><div class="lf-val">5 native-grid maps</div></div>
            <div class="lf-cell"><div class="lf-lbl">DELIVERY</div><div class="lf-val">Maps · AI/MCP · 6h Alerts</div></div>
          </div>
        </div>
      </div>
    </section>

    <section class="cinema">
      <div class="container">
        <div style="margin-bottom:36px;">
          <div class="kicker"><b>02 /</b> REAL 2026 VALIDATION CASE STUDIES</div>
          <h2 class="display-lg">Proven on live NASA granules.</h2>
        </div>
        <div class="plate-2col">
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_mexico_city_iono.png" alt="Mexico City Subsidence" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:6px;"><b>MEXICO CITY · GROUND MOTION</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Isolating >2 cm/month urban sinking</h3>
              <p class="muted">Stripped 17 mm of upper-atmosphere distortion across 3 passes to expose the exact central subsidence bowl in 4.16 seconds.</p>
            </div>
          </div>
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_delhi_ncr_iono.png" alt="Delhi NCR Ionosphere Filter" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:6px;"><b>DELHI NCR · ATMOSPHERE FILTER</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Removing 39.8 mm of false space-weather tilt</h3>
              <p class="muted">Proves why toggleable L-band ionosphere cleanup is essential over Indian cities — restoring a crisp baseline along the Yamuna.</p>
            </div>
          </div>
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_assam_gcov_flood.png" alt="Assam Flood Backscatter" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:6px;"><b>ASSAM · MONSOON FLOOD EXTENT</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">6.9% open floodwater + 9.0% flooded crops</h3>
              <p class="muted">Sees through monsoon cloud cover to separate smooth dark flood channels (blue) from bright double-bounce flooded crops (red).</p>
            </div>
          </div>
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_pilot_6aoi.png" alt="6-Region Pilot" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:6px;"><b>GLOBAL PILOT · ALL 5 LAYERS</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Earthquakes, Himalayan slopes &amp; quarry change</h3>
              <p class="muted">Captured >26 cm Venezuela earthquake rupture, 20 m Aravalli ridge disturbance, Himalayan slope offsets, and monsoon soil moisture.</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec" id="core-bench">
      <div class="container">
        <div class="spread">
          <div class="spread-sticky">
            <div class="kicker"><b>03 /</b> BENCHMARKS &amp; OPEN SOURCE</div>
            <h2 class="display-lg" style="margin-bottom:16px;">Open source under Apache-2.0. Fast by design.</h2>
            <p class="lead" style="margin-bottom:20px;">Inspect every physics equation, fork the Rust engine, or run the single binary on your own laptop or server — zero vendor lock-in, free forever.</p>
            <div class="code-panel" style="margin-bottom:20px;">$ opennisar run --aoi mexico_city --layer displacement
OK mexico_city · 97.9% valid · P10 = -15.4 mm · 4.16s</div>
            <div class="btn-row">
              <a href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" class="pill ink">Browse Source on GitHub ↗</a>
              <a href="/mcp" data-route="/mcp" class="pill">Try Live AI / MCP</a>
            </div>
          </div>
          <div class="bench-list">
            ${BENCH.map(b => `
              <div class="bench-row">
                <div class="bench-top">
                  <span style="font-weight:500;color:${b.slow ? 'var(--ink-dim)' : 'var(--ink)'};">${b.name}</span>
                  <span class="mono" style="color:${b.slow ? 'var(--ink-dim)' : 'var(--accent)'};font-weight:600;">${b.time}</span>
                </div>
                <div class="bench-bar"><div class="bench-fill ${b.slow ? 'slow' : ''}" style="width:${b.pct}%;"></div></div>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 4: SPACECRAFT ENRICHED MISSION WIKI (/mission)
// ---------------------------------------------------------------------------
function renderMissionPage() {
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg',
      alt: '12-meter gold-plated mesh reflector',
      kicker: 'THE SPACECRAFT · NASA JPL + ISRO MISSION WIKI',
      title: 'NISAR: The dual-band radar observatory.',
      lead: 'Launched July 30, 2025 aboard ISRO\'s GSLV-F16 from Sriharikota — the first satellite to carry both L-band (24 cm) and S-band (9 cm) radar on a 12-meter gold-plated mesh reflector.',
      actions: `<a href="#wiki-timeline" class="pill light">Mission History ↓</a><a href="#spacecraft-3d" class="pill ghost-dark">Interactive 3D Model</a>`,
      dock: [
        { dot: true, lbl: 'LAUNCHED', val: '30 Jul 2025', sub: 'GSLV-F16 · SDSC Sriharikota' },
        { lbl: 'LAUNCH MASS & POWER', val: '2,392 kg · 6.5 kW', sub: 'ISRO I-3K bus · 3–5 yr life' },
        { lbl: 'DUAL RADAR BANDS', val: '24 cm + 9 cm', sub: 'NASA L-band + ISRO S-band' },
        { lbl: 'DOWNLINK & VOLUME', val: '4.0 Gbps · 85 TB/d', sub: 'Ka-band · 240 km SweepSAR' }
      ]
    })}

    <!-- 01: REAL ARCHIVAL PHOTOGRAPHY FROM NASA JPL & ISRO -->
    <section class="cinema" style="border-top:1px solid var(--obsidian-rule);">
      <div class="container">
        <div style="margin-bottom:36px;">
          <div class="kicker"><b>01 /</b> REAL FLIGHT HARDWARE PHOTOGRAPHY · NASA / JPL-CALTECH / ISRO</div>
          <h2 class="display-lg" style="margin-bottom:10px;">From Pasadena cleanrooms to Sriharikota launch pad.</h2>
          <p class="lead" style="color:rgba(255,255,255,0.68);">Official archival photographs documenting assembly, integration, and payload fairing encapsulation of the real flight spacecraft.</p>
        </div>
        <div class="plate-2col">
          <div class="plate-dark">
            <img src="/assets/nasa_real/PIA24138.jpg" alt="NISAR hardware arrival at NASA JPL cleanroom" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>NASA PIA24138 · 24 MAR 2021 · JPL PASADENA</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">ISRO S-Band Radar Arrives at JPL</h3>
              <p class="muted">Engineers inside High Bay 1 at NASA's Jet Propulsion Laboratory unpack ISRO's S-band SAR electronics delivered from Space Applications Centre (Ahmedabad) for integration with NASA's L-band instrument.</p>
            </div>
          </div>
          <div class="plate-dark">
            <img src="/assets/nasa_real/PIA24539.jpg" alt="NISAR science payload testing at JPL" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>NASA PIA24539 · 13 OCT 2021 · JPL CLEANROOM</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Dual-Band Payload Integration &amp; Testing</h3>
              <p class="muted">Full thermal, vibration, and RF integration of the combined Radar Instrument Structure (RIS) housing both NASA's 24 cm L-band and ISRO's 9 cm S-band transmit/receive modules.</p>
            </div>
          </div>
          <div class="plate-dark">
            <img src="/assets/nasa_real/PIA25865.jpg" alt="NISAR radar payload joined with ISRO I-3K bus in Bengaluru" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>NASA PIA25865 · 13 JUL 2023 · URSC BENGALURU</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Payload Mated to ISRO's I-3K Spacecraft Bus</h3>
              <p class="muted">After airlift from California to India aboard a U.S. Air Force C-17, engineers at ISRO's U R Rao Satellite Centre in Bengaluru join the radar payload onto the I-3K bus.</p>
            </div>
          </div>
          <div class="plate-dark">
            <img src="/assets/nasa_real/PIA26611.jpg" alt="NISAR encapsulated inside GSLV-F16 fairing at Sriharikota" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>NASA PIA26611 · 22 JUL 2025 · SDSC SRIHARIKOTA</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Encapsulated in GSLV-F16 Payload Fairing</h3>
              <p class="muted">Eight days before liftoff, the fully assembled observatory — with its 12-meter reflector stowed in a compact launch cylinder — is sealed inside GSLV-F16's 4-meter ogive fairing.</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 02: MISSION HISTORY & LIFECYCLE TIMELINE -->
    <section class="paper-sec" id="wiki-timeline">
      <div class="container">
        <div class="spread">
          <div class="spread-sticky">
            <div class="kicker"><b>02 /</b> MISSION HISTORY &amp; LIFECYCLE</div>
            <h2 class="display-lg" style="margin-bottom:16px;">A decade of NASA–ISRO engineering.</h2>
            <p class="lead">Designed for a 3-year primary science baseline with onboard propellant and hardware margin supporting 5+ years of continuous global operations.</p>
          </div>
          <div class="ledger">
            <div class="ledger-row">
              <span class="ledger-num">2014</span>
              <div><div class="ledger-title">NASA–ISRO Partnership Signed</div><p class="muted">NASA and ISRO formally agree to co-develop the first dual-frequency synthetic aperture radar satellite — NASA contributing L-band SAR, 12 m reflector, 9 m boom, and Ka-band comm; ISRO contributing S-band SAR, I-3K bus, and GSLV launch.</p></div>
              <span class="ledger-meta">AGREEMENT</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">2023</span>
              <div><div class="ledger-title">C-17 Airlift to Bengaluru &amp; Spacecraft Mating</div><p class="muted">The completed L+S science payload flies from JPL Pasadena to Bengaluru, where URSC engineers integrate it onto the I-3K bus and run full environmental thermal-vacuum tests.</p></div>
              <span class="ledger-meta">INTEGRATION</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">2025</span>
              <div><div class="ledger-title">Launch on GSLV-F16 (30 July 2025, 12:10 UTC)</div><p class="muted">Lifts off from Satish Dhawan Space Centre, Sriharikota — GSLV's first polar Sun-synchronous flight — injecting NISAR cleanly into its 747 km dawn-dusk orbit, followed by successful unfolding of the 9 m boom and 12 m gold mesh drum.</p></div>
              <span class="ledger-meta">LIFTOFF</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">2026</span>
              <div><div class="ledger-title">Full Dual-Band Open Science Operations</div><p class="muted">Provisional L-band releases begin June 2026, ISRO systematic S-band begins July 2026 (Cycle 25), and fully Validated L0–L2 global products enter open public archives in October 2026.</p></div>
              <span class="ledger-meta">ACTIVE NOW</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">2028+</span>
              <div><div class="ledger-title">3-Year Primary Mission &amp; 5-Year Extended Horizon</div><p class="muted">Every 12 days, NISAR builds a multi-year interferometric record of Earth's crust, ice sheets, ecosystems, and aquifers — openly archived forever via NASA ASF DAAC and ISRO Bhoonidhi.</p></div>
              <span class="ledger-meta">DESIGN LIFE</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 03: COMPLETE TECHNICAL SPECIFICATIONS & PARTNER SPLIT -->
    <section class="white-sec">
      <div class="container">
        <div style="margin-bottom:32px;">
          <div class="kicker"><b>03 /</b> TECHNICAL ENCYCLOPEDIA</div>
          <h2 class="display-lg" style="margin-bottom:10px;">Complete spacecraft &amp; radar specifications.</h2>
          <p class="lead">Verified parameters from NASA JPL, ISRO SDSC/URSC, and eoPortal mission documentation.</p>
        </div>

        <table class="tier-matrix" style="margin-bottom:56px;">
          <thead>
            <tr>
              <th style="width:26%;">Subsystem / Parameter</th>
              <th style="width:37%;">Specification</th>
              <th style="width:37%;">Operational Meaning</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><strong>Launch Vehicle &amp; Site</strong></td><td>ISRO GSLV-F16 (420.5 t liftoff, 4 m fairing) · SDSC SHAR, Sriharikota</td><td>First GSLV flight to Sun-synchronous polar orbit (30 Jul 2025, 17:40 IST)</td></tr>
            <tr><td><strong>Spacecraft Mass &amp; Bus</strong></td><td>~2,392 kg wet launch mass · Modified ISRO I-3K bus</td><td>Three-axis stabilized, wrapped in gold Kapton MLI + louvered radiators</td></tr>
            <tr><td><strong>Electrical Power</strong></td><td>5.0 – 6.5 kW via dual deployable GaAs solar arrays</td><td>Continuous dawn-dusk sunlight enables 24/7 day &amp; night radar scanning</td></tr>
            <tr><td><strong>Orbit Geometry</strong></td><td>747 km altitude · 98.4° inclination · 99.8 min period</td><td>12-day exact repeat cycle (173 orbits/cycle) · 6:00 AM / 6:00 PM LTAN</td></tr>
            <tr><td><strong>NASA L-Band Radar</strong></td><td>1.257 GHz (24 cm wavelength) · 240 km SweepSAR swath</td><td>Penetrates dense forest canopy, clouds, smoke; tracks subsidence, biomass &amp; ice</td></tr>
            <tr><td><strong>ISRO S-Band Radar</strong></td><td>3.20 GHz (9 cm wavelength) · 240 km SweepSAR swath</td><td>2.5× higher phase sensitivity; ideal for crops, snow &amp; urban deformation over India</td></tr>
            <tr><td><strong>Deployable Reflector</strong></td><td>12 m diameter gold-plated molybdenum wire mesh on 9 m boom</td><td>Largest radar reflector NASA has ever flown; shared simultaneously by L &amp; S feeds</td></tr>
            <tr><td><strong>Ka-Band Downlink</strong></td><td>NASA: 4.0 Gbps · ISRO: 2.88 Gbps (onboard SSR ~9 Tbit)</td><td>Beams ~26 Tb/day raw data -> ~85 TB/day of open L0–L2 science products</td></tr>
            <tr><td><strong>Data Policy &amp; Latency</strong></td><td>100% Free &amp; Open · ASF DAAC (L-band) + ISRO Bhoonidhi (S-band)</td><td>Standard products in 36–72 h; Urgent Response disaster passes in ~6 hours</td></tr>
          </tbody>
        </table>

        <div class="lab-shell" id="spacecraft-3d">
          <div class="viewer-3d-top">
            <span>AXONOMETRIC CAD STUDIO · STOWED / DEPLOYED / EXPLODED</span>
            <div class="btn-row" style="gap:6px;">
              <button class="pill sm" data-axon="stowed">Stowed (Launch)</button>
              <button class="pill sm active" data-axon="deployed">Deployed (Orbit)</button>
              <button class="pill sm" data-axon="exploded">Exploded CAD</button>
            </div>
          </div>
          <div class="lab-canvas" style="height:460px;">
            <canvas id="nisar-axon"></canvas>
          </div>
          <div style="padding:20px 24px;border-top:1px solid var(--rule);background:var(--white);display:grid;grid-template-columns:1fr auto;gap:24px;align-items:center;">
            <div>
              <div class="kicker" style="margin-bottom:6px;"><b id="ax-num">01 /</b> <span id="ax-partner">NASA JPL · REFLECTOR SUBSYSTEM</span></div>
              <h3 id="ax-title" style="font-size:20px;font-weight:500;color:var(--ink);margin-bottom:6px;">12-Meter Gold-Plated AstroMesh Reflector</h3>
              <p id="ax-desc" class="muted" style="max-width:680px;">Spun from gold-plated molybdenum wire mesh. Folds into a compact cylinder inside GSLV-F16's 4 m fairing and unfurls like an umbrella in orbit to focus both L-band and S-band beams.</p>
            </div>
            <div class="btn-row" id="axon-parts" style="max-width:400px;justify-content:flex-end;">
              <button class="pill sm active" data-part="0">01 Reflector</button>
              <button class="pill sm" data-part="1">02 9m Boom</button>
              <button class="pill sm" data-part="2">03 L-Band</button>
              <button class="pill sm" data-part="3">04 S-Band</button>
              <button class="pill sm" data-part="4">05 I-3K Bus</button>
              <button class="pill sm" data-part="5">06 Solar Wings</button>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 5: AI / MCP (/mcp) & PAGE 6: PRO & AGENCIES (/pro)
// ---------------------------------------------------------------------------
function renderMcpPage() {
  const aois = [
    ['assam_flood_2026', 'Assam Flood'],
    ['mexico_city', 'Mexico City'],
    ['delhi_ncr', 'Delhi NCR'],
    ['venezuela_20260624', 'Venezuela Quake'],
    ['aravalli_hr_rj', 'Aravalli Ridge'],
    ['joshimath_badrinath', 'Joshimath']
  ];
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_02_hardware_macro_1797593779584.jpg',
      alt: 'NISAR hardware',
      kicker: 'ONR-MCP · COHERENT CROSS-CLIENT EVIDENCE SYSTEM',
      title: 'Ask Earth a question. Get a verified card.',
      lead: 'One canonical MCP endpoint (opennisar.evidence_card.v1) engineered to render cleanly across Claude, ChatGPT, Grok, Hermes, and Cursor — complete with real radar maps and NASA/ISRO provenance.',
      actions: `<a href="#mcp-studio" class="pill light">Interactive Client Preview ↓</a><a href="/.well-known/mcp.json" target="_blank" rel="noopener" class="pill ghost-dark">mcp.json ↗</a>`,
      dock: [
        { dot: true, lbl: 'PROTOCOL', val: 'Streamable HTTP', sub: 'JSON-RPC 2.0 · MCP 2024-11-05' },
        { lbl: 'ARTIFACT SPEC', val: 'evidence_card.v1', sub: 'JSON + Markdown + Radar PNG' },
        { lbl: 'PUBLIC TOOLS', val: '6 Live Tools', sub: 'PostGIS-backed · Neighbourhood scale' },
        { lbl: 'CLIENTS', val: 'Claude · GPT · Grok', sub: 'Hermes & Cursor ready' }
      ]
    })}

    <section class="paper-sec" id="mcp-studio">
      <div class="container">
        <div style="margin-bottom:32px;">
          <div class="kicker"><b>01 /</b> LIVE CROSS-CLIENT EVIDENCE CARD STUDIO</div>
          <h2 class="display-lg" style="margin-bottom:10px;">One live query. Every AI assistant renders it cleanly.</h2>
          <p class="lead">Select a region and an AI client below — this executes a real <code>POST /mcp</code> call (<code>get_evidence_card</code>) against our PostGIS database right now.</p>
        </div>

        <div class="mcp-client-shell">
          <div class="mcp-client-bar">
            <div class="btn-row" id="mcp-aoi-tabs">
              ${aois.map(([id, lbl]) => `<button class="pill sm ${state.mcpAoi === id ? 'active' : ''}" data-maoi="${id}">${lbl}</button>`).join('')}
            </div>
            <div class="btn-row" id="mcp-client-tabs">
              <button class="pill sm ${state.mcpClient === 'claude' ? 'ink' : ''}" data-mcli="claude">Claude</button>
              <button class="pill sm ${state.mcpClient === 'chatgpt' ? 'ink' : ''}" data-mcli="chatgpt">ChatGPT</button>
              <button class="pill sm ${state.mcpClient === 'hermes' ? 'ink' : ''}" data-mcli="hermes">Grok / Hermes</button>
              <button class="pill sm ${state.mcpClient === 'raw' ? 'ink' : ''}" data-mcli="raw">Raw JSON</button>
            </div>
          </div>
          <div class="mcp-card-preview" id="mcp-card-render">
            <div class="mono muted">Fetching live opennisar.evidence_card.v1 from POST /mcp...</div>
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec">
      <div class="container container-tight">
        <div class="spread">
          <div>
            <div class="kicker"><b>02 /</b> CONNECT YOUR AGENT (COUNTERFOIL MCP SPEC)</div>
            <h2 class="display-md" style="margin-bottom:14px;">Same URL for humans &amp; AI agents: <code>/mcp</code>.</h2>
            <p class="lead" style="margin-bottom:20px;"><code>GET /mcp</code> serves this page; <code>POST /mcp</code> serves live Streamable-HTTP JSON-RPC 2.0. Discovery cards live at <a href="/mcp/server-card" target="_blank">/mcp/server-card</a> and <a href="/.well-known/mcp.json" target="_blank">/.well-known/mcp.json</a>.</p>
            <div class="btn-row" id="mcp-cfg-tabs">
              <button class="pill sm ${state.mcpCfgTab === 'chatgpt' ? 'ink' : ''}" data-mcfg="chatgpt">ChatGPT / OpenAI</button>
              <button class="pill sm ${state.mcpCfgTab === 'claude' ? 'ink' : ''}" data-mcfg="claude">Claude Desktop</button>
              <button class="pill sm ${state.mcpCfgTab === 'hermes' ? 'ink' : ''}" data-mcfg="hermes">Grok / Hermes / Cursor</button>
              <button class="pill sm ${state.mcpCfgTab === 'curl' ? 'ink' : ''}" data-mcfg="curl">curl / JSON-RPC</button>
            </div>
          </div>
          <pre class="code-panel" id="mcp-cfg-code" style="min-height:220px;"></pre>
        </div>
      </div>
    </section>
  `;
}

function renderProPage() {
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg',
      alt: 'NISAR reflector',
      kicker: 'ONR-PRO & RAPID RESPONSE',
      title: 'Open public facts. Dedicated intelligence.',
      lead: 'The core engine stays free and open source forever. Funded plans power 6-hour disaster briefings, custom region monitoring, and sovereign agency deployments.',
      actions: `<a href="#pro-plans" class="pill light">Compare Plans ↓</a><a href="#pro-rapid" class="pill ghost-dark">6-Hour Event Mode</a>`,
      dock: [
        { dot: true, lbl: 'OPEN COMMUNITY', val: '$0 Forever', sub: 'Apache-2.0 CLI + Public MCP' },
        { lbl: 'NEWSROOMS', val: '$49–99 / mo', sub: '10 custom regions + 6h alerts' },
        { lbl: 'INFRASTRUCTURE', val: '$499+ / mo', sub: '100+ corridors + dual-band SLA' },
        { lbl: 'GOVERNMENT', val: 'On-Prem Binary', sub: 'Sovereign + Bhoonidhi S-band' }
      ]
    })}

    <section class="paper-sec" id="pro-plans">
      <div class="container">
        <div style="margin-bottom:36px;">
          <div class="kicker"><b>01 /</b> TRANSPARENT PLANS</div>
          <h2 class="display-lg" style="margin-bottom:10px;">Public facts stay free. Dedicated monitoring funds the network.</h2>
          <p class="lead">Every tier runs on the exact same audited Apache-2.0 physics engine — zero black boxes, full NASA &amp; ISRO provenance on every measurement.</p>
        </div>

        <div style="overflow-x:auto;">
          <table class="tier-matrix">
            <thead>
              <tr>
                <th style="width:24%;">Capability</th>
                <th>Community<span class="tier-price">$0</span></th>
                <th>Newsroom &amp; Research<span class="tier-price">$49–99/mo</span></th>
                <th>Infrastructure &amp; Risk<span class="tier-price">$499+/mo</span></th>
                <th>Government &amp; Agencies<span class="tier-price">Custom SLA</span></th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>ONR-CORE Engine &amp; CLI</strong></td>
                <td><span class="tier-yes">✓ Apache-2.0</span></td>
                <td><span class="tier-yes">✓ Included</span></td>
                <td><span class="tier-yes">✓ Included</span></td>
                <td><span class="tier-yes">✓ Air-gapped binary</span></td>
              </tr>
              <tr>
                <td><strong>Monitored Custom Regions</strong></td>
                <td>6 public pilots</td>
                <td>Up to 10 custom AOIs</td>
                <td>Up to 100 corridors</td>
                <td>Unlimited national / state</td>
              </tr>
              <tr>
                <td><strong>6-Hour Urgent Event Mode</strong></td>
                <td><span class="tier-no">—</span></td>
                <td><span class="tier-yes">✓ Event briefings</span></td>
                <td><span class="tier-yes">✓ Webhook &amp; email</span></td>
                <td><span class="tier-yes">✓ Dedicated PAGER trigger</span></td>
              </tr>
              <tr>
                <td><strong>Dual-Band L + S Cross-Check</strong></td>
                <td>Bring own keys</td>
                <td><span class="tier-yes">✓ Hosted L+S</span></td>
                <td><span class="tier-yes">✓ Automated SLA</span></td>
                <td><span class="tier-yes">✓ Direct Bhoonidhi feed</span></td>
              </tr>
              <tr>
                <td><strong>Deliverables &amp; Provenance</strong></td>
                <td>Public MCP (100/day)</td>
                <td>Dossiers, charts, CSV/Parquet</td>
                <td>Authenticated MCP + API</td>
                <td>On-prem PostGIS + audit log</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section class="cinema" id="pro-rapid">
      <div class="container">
        <div style="margin-bottom:36px;">
          <div class="kicker"><b>02 /</b> ONR-RAPID · 6-HOUR DISASTER MODE</div>
          <h2 class="display-lg" style="margin-bottom:10px;">Urgent earthquake &amp; flood maps before NASA deletes the 30-day archive.</h2>
          <p class="lead" style="color:rgba(255,255,255,0.68);">When a major earthquake or flood hits, NASA releases Urgent Response passes in ~6 hours and deletes them after 30 days. ONR-RAPID automatically archives the urgent pass, emits first-response displacement &amp; flood maps, and cleanly supersedes them once standard science products arrive.</p>
        </div>

        <div class="plate-2col">
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_pilot_6aoi.png" alt="Earthquake and slope response" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>EARTHQUAKE RESPONSE · VENEZUELA 2026</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">&gt;26 cm fault rupture mapped in 8.07 seconds</h3>
              <p class="muted">Combines interferometric phase with pixel offsets so rapid rupture zones stay measurable even where fine phase decorrelates.</p>
            </div>
          </div>
          <div class="plate-dark contain">
            <img src="/assets/validation/validation_assam_gcov_flood.png" alt="Assam monsoon flood extent" />
            <div class="plate-dark-cap">
              <div class="kicker" style="margin-bottom:4px;"><b>FLOOD RESPONSE · ASSAM BRAHMAPUTRA</b></div>
              <h3 style="color:#fff;font-size:19px;margin-bottom:6px;">Open water + submerged crops through storm clouds</h3>
              <p class="muted">Delivers cloud-free flood extent and backscatter change dossiers while optical satellites are blocked for days.</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec">
      <div class="container container-tight">
        <div class="spread">
          <div>
            <div class="kicker"><b>03 /</b> WHO DEPLOYS ONR-PRO</div>
            <h2 class="display-md" style="margin-bottom:16px;">Built for teams that cannot afford unverified maps.</h2>
            <p class="lead">Every number ships with exact NASA/ISRO granule IDs, band, track, maturity, and neighbourhood-scale uncertainty.</p>
          </div>
          <div class="ledger">
            <div class="ledger-row">
              <span class="ledger-num">01</span>
              <div><div class="ledger-title">Newsrooms &amp; Climate Desks</div><p class="muted">Publish reproducible, peer-verifiable maps of sinking cities, illegal quarrying, and monsoon floods in hours instead of weeks.</p></div>
              <span class="ledger-meta">DOSSIERS</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">02</span>
              <div><div class="ledger-title">Insurers, Rail, Dams &amp; Mining</div><p class="muted">Monitor 100+ corridors automatically for subsidence thresholds, slope movement, and persistence-confirmed surface disturbance.</p></div>
              <span class="ledger-meta">WEBHOOK SLA</span>
            </div>
            <div class="ledger-row">
              <span class="ledger-num">03</span>
              <div><div class="ledger-title">National &amp; State Disaster Agencies</div><p class="muted">Deploy a single air-gapped Rust binary inside agency infrastructure with direct Bhoonidhi S-band + ASF L-band ingestion.</p></div>
              <span class="ledger-meta">SOVEREIGN</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// LIVE 60FPS CANVASES & TELEMETRY
// ---------------------------------------------------------------------------
function startCitizenTelemetry() {
  const placeEl = document.getElementById('rt-place');
  const subEl = document.getElementById('rt-place-sub');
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
    const utc = now.toISOString().slice(11, 19);
    state.liveLoc = { place: loc.place, detail: loc.detail, lat: latDeg, lon: lonDeg, utc };
    if (placeEl) placeEl.textContent = loc.place;
    if (subEl) subEl.textContent = `${loc.detail} · ${utc} UTC · 747 km high`;
  };
  tick();
  const id = setInterval(tick, 1000);
  state.cleanups.push(() => clearInterval(id));
}

function startHeroHud() {
  const canvas = document.getElementById('hero-hud');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0, mx = 0.68, my = 0.44, tmx = 0.68, tmy = 0.44;

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || window.innerWidth;
    h = r.height || window.innerHeight;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);
  const onMove = e => { tmx = e.clientX / (w || 1); tmy = e.clientY / (h || 1); };
  window.addEventListener('mousemove', onMove, { passive: true });

  const t0 = performance.now();
  let raf = 0;
  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    mx += (tmx - mx) * 0.04;
    my += (tmy - my) * 0.04;
    ctx.clearRect(0, 0, w, h);

    const cx = w * 0.72 + (mx - 0.5) * 24;
    const cy = h * 0.44 + (my - 0.5) * 16;
    const baseR = Math.min(w, h) * 0.24;

    // Expanding interferometric phase rings
    for (let i = 0; i < 4; i++) {
      const p = ((t * 0.2 + i * 0.25) % 1);
      const r = baseR * (0.45 + p * 1.55);
      const a = (1 - p) * 0.2;
      ctx.strokeStyle = i % 2 === 0 ? `rgba(205,82,61,${a * 1.15})` : `rgba(255,255,255,${a * 0.8})`;
      ctx.lineWidth = i % 2 === 0 ? 1.0 : 0.7;
      ctx.setLineDash(i % 2 === 0 ? [4, 8] : [2, 10]);
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.setLineDash([]);

    // Counter-rotating azimuth compass & swath ellipses
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(t * 0.07);
    ctx.strokeStyle = 'rgba(255,255,255,0.2)';
    ctx.lineWidth = 0.8;
    ctx.beginPath(); ctx.arc(0, 0, baseR * 1.06, 0, Math.PI * 2); ctx.stroke();
    for (let a = 0; a < 72; a++) {
      const ang = (a / 72) * Math.PI * 2;
      const major = a % 6 === 0;
      ctx.strokeStyle = major ? 'rgba(205,82,61,0.78)' : 'rgba(255,255,255,0.2)';
      ctx.lineWidth = major ? 1.2 : 0.7;
      ctx.beginPath();
      ctx.moveTo(Math.cos(ang) * baseR * (major ? 1.01 : 1.04), Math.sin(ang) * baseR * (major ? 1.01 : 1.04));
      ctx.lineTo(Math.cos(ang) * baseR * 1.09, Math.sin(ang) * baseR * 1.09);
      ctx.stroke();
    }
    ctx.rotate(-t * 0.17);
    ctx.strokeStyle = 'rgba(255,255,255,0.24)';
    ctx.beginPath(); ctx.ellipse(0, 0, baseR * 0.8, baseR * 0.32, 0.55, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = 'rgba(205,82,61,0.58)';
    ctx.beginPath(); ctx.ellipse(0, 0, baseR * 0.62, baseR * 0.22, -0.75 + Math.sin(t * 0.4) * 0.1, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();

    // Dual-band harmonic phase waves
    const waveX = Math.max(w * 0.54, cx - baseR);
    const waveW = Math.min(320, w - waveX - 32);
    const waveY = h * 0.74;
    if (waveW > 140) {
      ctx.strokeStyle = 'rgba(205,82,61,0.75)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      for (let i = 0; i <= waveW; i += 3) {
        const y = waveY + Math.sin(i * 0.045 - t * 3.0) * 10 * Math.sin((i / waveW) * Math.PI);
        if (i === 0) ctx.moveTo(waveX + i, y); else ctx.lineTo(waveX + i, y);
      }
      ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,0.48)';
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      for (let i = 0; i <= waveW; i += 2) {
        const y = waveY + Math.sin(i * 0.12 - t * 5.2) * 5.5 * Math.sin((i / waveW) * Math.PI);
        if (i === 0) ctx.moveTo(waveX + i, y); else ctx.lineTo(waveX + i, y);
      }
      ctx.stroke();
      ctx.font = '10px "Geist Mono", monospace';
      ctx.fillStyle = 'rgba(255,255,255,0.52)';
      ctx.fillText('L-BAND 24cm  /  S-BAND 9cm  PHASE LOCK', waveX, waveY + 22);
    }

    // Clean live orbital lock callout in open upper-right sky
    if (w > 900) {
      const tx = cx + baseR * 0.42;
      const ty = cy - baseR * 0.65;
      ctx.fillStyle = '#CD523D';
      ctx.beginPath(); ctx.arc(cx, cy, 3.2, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.42)';
      ctx.lineWidth = 0.9;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(tx, ty); ctx.lineTo(tx + 145, ty); ctx.stroke();
      ctx.font = '600 10px "Geist Mono", monospace';
      ctx.fillStyle = '#CD523D';
      ctx.fillText('◈ LIVE ORBITAL LOCK', tx + 6, ty - 22);
      ctx.font = '500 13px "Inter", sans-serif';
      ctx.fillStyle = '#FFFFFF';
      ctx.fillText(state.liveLoc.place.toUpperCase(), tx + 6, ty - 7);
      ctx.font = '10px "Geist Mono", monospace';
      ctx.fillStyle = 'rgba(255,255,255,0.62)';
      ctx.fillText(`${state.liveLoc.utc} UTC · 747 KM`, tx + 6, ty + 14);
    }
  };
  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); window.removeEventListener('mousemove', onMove); });
}

// Museum-Grade Calm-Tech Ambient Screensaver (Apple Aerial + NASA Eyes Dawn-Dusk Terminator)
function startScreensaverPreview() {
  const canvas = document.getElementById('screensaver-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  // Deterministic quiet starfield & night-side city micro-lights
  const stars = Array.from({ length: 75 }, (_, i) => ({
    x: ((i * 197 + 41) % 1000) / 1000,
    y: ((i * 353 + 17) % 620) / 1000,
    a: 0.12 + ((i * 29) % 100) / 340,
    r: i % 5 === 0 ? 1.2 : 0.7
  }));
  const cities = Array.from({ length: 34 }, (_, i) => ({
    ang: -0.78 + (i / 34) * 1.56,
    depth: 0.04 + ((i * 47) % 100) / 520,
    b: 0.25 + ((i * 73) % 100) / 220
  }));

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 720; h = r.height || 480;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const t0 = performance.now();
  let raf = 0;
  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const mode = state.ambientMode;

    // 1. Deep nocturnal cosmic sky (low-luminance room-friendly obsidian)
    const sky = ctx.createLinearGradient(0, 0, 0, h);
    sky.addColorStop(0, '#030509');
    sky.addColorStop(0.65, '#070b14');
    sky.addColorStop(1, '#0c1018');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, w, h);

    // Subtle stars
    for (const s of stars) {
      ctx.fillStyle = `rgba(235, 240, 255, ${s.a * (0.75 + 0.25 * Math.sin(t * 0.5 + s.x * 10))})`;
      ctx.beginPath(); ctx.arc(s.x * w, s.y * h, s.r, 0, Math.PI * 2); ctx.fill();
    }

    // 2. Curved Earth Limb with Dawn-Dusk Rayleigh Terminator Glow (NISAR 6am/6pm SSO)
    const earthR = Math.max(w * 1.18, h * 1.75);
    const ex = w * 0.52;
    const ey = h * 0.64 + earthR;

    // Atmospheric twilight halo (soft indigo -> warm dusk amber)
    const atmo = ctx.createRadialGradient(ex, ey, earthR * 0.985, ex, ey, earthR * 1.065);
    atmo.addColorStop(0, 'rgba(205, 118, 72, 0.34)');
    atmo.addColorStop(0.28, 'rgba(96, 134, 210, 0.24)');
    atmo.addColorStop(0.65, 'rgba(34, 54, 102, 0.08)');
    atmo.addColorStop(1, 'rgba(3, 5, 9, 0)');
    ctx.fillStyle = atmo;
    ctx.beginPath(); ctx.arc(ex, ey, earthR * 1.065, Math.PI * 1.15, Math.PI * 1.85); ctx.fill();

    // Shaded Earth surface body
    const bodyGrad = ctx.createLinearGradient(0, h * 0.52, w, h);
    bodyGrad.addColorStop(0, '#0b101b');
    bodyGrad.addColorStop(0.55, '#080c14');
    bodyGrad.addColorStop(1, '#05070c');
    ctx.fillStyle = bodyGrad;
    ctx.beginPath(); ctx.arc(ex, ey, earthR, 0, Math.PI * 2); ctx.fill();

    // Crisp luminous horizon rim
    const rimGrad = ctx.createLinearGradient(w * 0.1, h * 0.6, w * 0.9, h * 0.6);
    rimGrad.addColorStop(0, 'rgba(120, 165, 240, 0.15)');
    rimGrad.addColorStop(0.45, 'rgba(235, 168, 115, 0.62)');
    rimGrad.addColorStop(0.75, 'rgba(130, 175, 245, 0.45)');
    rimGrad.addColorStop(1, 'rgba(120, 165, 240, 0.08)');
    ctx.strokeStyle = rimGrad;
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.arc(ex, ey, earthR, Math.PI * 1.2, Math.PI * 1.8); ctx.stroke();

    // Warm night-side city lights drifting gently with Earth's rotation
    for (const c of cities) {
      const a = -Math.PI / 2 + c.ang + Math.sin(t * 0.04) * 0.06;
      const rr = earthR * (1 - c.depth);
      const cx = ex + Math.cos(a) * rr;
      const cy = ey + Math.sin(a) * rr;
      if (cy > h * 0.56 && cy < h - 20) {
        ctx.fillStyle = `rgba(245, 198, 130, ${c.b * 0.55})`;
        ctx.beginPath(); ctx.arc(cx, cy, 1.3, 0, Math.PI * 2); ctx.fill();
      }
    }

    // 3. Meditative NISAR Orbital Arc & Soft 240 km Swath Ribbon
    const satAng = -Math.PI / 2 - 0.24 + Math.sin(t * 0.14) * 0.26;
    const orbitR = earthR + Math.min(h * 0.19, 88);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.14)';
    ctx.lineWidth = 0.85;
    ctx.beginPath(); ctx.arc(ex, ey, orbitR, Math.PI * 1.28, Math.PI * 1.72); ctx.stroke();

    const sx = ex + Math.cos(satAng) * orbitR;
    const sy = ey + Math.sin(satAng) * orbitR;
    const gx = ex + Math.cos(satAng) * (earthR * 0.985);
    const gy = ey + Math.sin(satAng) * (earthR * 0.985);

    // Soft translucent radar swath curtain
    const beam = ctx.createLinearGradient(sx, sy, gx, gy);
    beam.addColorStop(0, 'rgba(205, 82, 61, 0.22)');
    beam.addColorStop(1, 'rgba(205, 82, 61, 0.01)');
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(gx - 42, gy + 10);
    ctx.lineTo(gx + 42, gy + 10);
    ctx.closePath();
    ctx.fill();

    // Subtle satellite point
    ctx.fillStyle = '#E89B7C';
    ctx.beginPath(); ctx.arc(sx, sy, 2.8, 0, Math.PI * 2); ctx.fill();

    // 4. Organic Flowing Interferometric Topographic Contours (Calm Radar Focus mode or subtle ambient mist)
    const contourAlpha = mode === 'radar' ? 0.36 : 0.12;
    for (let k = 0; k < 7; k++) {
      ctx.strokeStyle = k === 3
        ? `rgba(205, 82, 61, ${contourAlpha * 1.45})`
        : `rgba(220, 230, 245, ${contourAlpha * (0.4 + (k / 10))})`;
      ctx.lineWidth = k === 3 ? 1.15 : 0.7;
      ctx.beginPath();
      const baseY = h * 0.74 + (k - 3) * 14;
      for (let x = 0; x <= w; x += 12) {
        const y = baseY
          + Math.sin(x * 0.008 + t * 0.35 + k * 0.55) * 11
          + Math.cos(x * 0.017 - t * 0.22 + k) * 5;
        if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }

    // 5. Apple-Aerial Whisper Corner Typography (mission-aware, hidden in Zero-UI, OLED ±3px drift)
    const MISSIONS = {
      himalayas: { title: 'Himalayan Glacial Lakes', sub: 'Nepal–Uttarakhand · 747 km · Watching lake walls & slopes', band: 'L-BAND 24 CM · COHERENCE & OFFSETS' },
      cities: { title: 'Sinking Megacities', sub: 'Mexico City & Delhi NCR · 747 km · Measuring mm/yr subsidence', band: 'L+S DUAL-BAND · INTERFEROMETRIC MOTION' },
      forests: { title: 'Rainforest & Mangrove Shield', sub: 'Western Ghats & Sundarbans · 747 km · Seeing through clouds', band: 'L-BAND 24 CM · CANOPY PENETRATION' },
      floods: { title: 'Monsoon Flood & River Watch', sub: 'Assam Brahmaputra · 747 km · Open water + flooded crops', band: 'L-BAND 24 CM · BACKSCATTER LOG-RATIO' }
    };
    const ms = MISSIONS[state.ambientMission] || MISSIONS.himalayas;
    if (mode !== 'zeroui') {
      const driftX = Math.sin(t * 0.08) * 3;
      const driftY = Math.cos(t * 0.06) * 2;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.78)';
      ctx.font = '500 16px "Inter", sans-serif';
      ctx.fillText(ms.title, 28 + driftX, h - 44 + driftY);
      ctx.fillStyle = 'rgba(255, 255, 255, 0.44)';
      ctx.font = '11px "Geist Mono", monospace';
      ctx.fillText(ms.sub, 28 + driftX, h - 24 + driftY);

      if (mode === 'radar') {
        ctx.textAlign = 'right';
        ctx.fillStyle = 'rgba(205, 82, 61, 0.78)';
        ctx.fillText(ms.band, w - 28 - driftX, h - 24 + driftY);
        ctx.textAlign = 'left';
      }
    }
  };
  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); });
}

function startSpatialRadarLab() {
  const canvas = document.getElementById('radar-spatial');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0, mx = 0, my = 0, tmx = 0, tmy = 0;

  const META = {
    forest: { mode: 'BIOSPHERE · CANOPY PENETRATION', l: '-7.4 dB · Reaches soil', s: '-11.8 dB · Top canopy', sig: '0% cloud loss' },
    flood: { mode: 'HYDROLOGY · WATER + FLOODED CROPS', l: '+3.1 dB · Double-bounce', s: '-14.2 dB · Dark water', sig: '6.9% / 9.0% extent' },
    city: { mode: 'URBAN SUBSIDENCE · MILLIMETER BOWL', l: '-4.1 dB · 0.88 coherence', s: '-3.8 dB · 2.5× phase', sig: '-15.4 mm / 12d' },
    quake: { mode: 'TECTONICS · COSEISMIC FAULT RUPTURE', l: '-6.0 dB · Phase + offset', s: '-8.2 dB · Fine trace', sig: '> 26 cm dipole' }
  };

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 960; h = r.height || 410;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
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

  const cols = 16, rows = 12, t0 = performance.now();
  let raf = 0;
  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    mx += (tmx - mx) * 0.06; my += (tmy - my) * 0.06;

    const m = META[state.radarScene] || META.forest;
    const e1 = document.getElementById('sf-mode'), e2 = document.getElementById('sf-lband'), e3 = document.getElementById('sf-sband'), e4 = document.getElementById('sf-sig');
    if (e1) e1.textContent = m.mode; if (e2) e2.textContent = m.l; if (e3) e3.textContent = m.s; if (e4) e4.textContent = m.sig;

    ctx.clearRect(0, 0, w, h);
    const ox = w * 0.5, oy = h * 0.64, scale = Math.min(w * 0.032, 31);
    const yaw = 0.72 + mx * 0.14, pitch = 0.46 + my * 0.08;
    const cosY = Math.cos(yaw), sinY = Math.sin(yaw);
    const proj = (gx, gy, gz) => [ox + (gx * cosY - gy * sinY) * scale, oy + (gx * sinY + gy * cosY) * scale * pitch - gz * scale * 0.92];

    const scene = state.radarScene;
    const scanU = ((t * 0.36) % 1) * (cols - 1) - (cols - 1) / 2;
    const heightAt = (ix, iy) => {
      const gx = ix - (cols - 1) / 2, gy = iy - (rows - 1) / 2;
      if (scene === 'forest') return 0.4 * Math.sin(gx * 0.45) * Math.cos(gy * 0.45);
      if (scene === 'flood') {
        const rv = Math.exp(-Math.pow((gy - Math.sin(gx * 0.4) * 1.4) * 0.65, 2));
        return -0.75 * rv + 0.12 * Math.sin(t * 2.4 + gx) * rv;
      }
      if (scene === 'city') return -1.25 * Math.exp(-(gx * gx * 0.08 + gy * gy * 0.12)) * (0.85 + 0.15 * Math.sin(t * 1.8));
      return ((gx * 0.7 + gy * 0.9) > 0 ? 1 : -1) * (0.65 + 0.18 * Math.sin(t * 2.1));
    };

    const pts = [];
    for (let iy = 0; iy < rows; iy++) {
      pts[iy] = [];
      for (let ix = 0; ix < cols; ix++) {
        const gx = ix - (cols - 1) / 2, gy = iy - (rows - 1) / 2, gz = heightAt(ix, iy);
        pts[iy][ix] = { p: proj(gx, gy, gz), gx, gy, gz };
      }
    }

    for (let iy = 0; iy < rows; iy++) {
      for (let ix = 0; ix < cols; ix++) {
        const c = pts[iy][ix], hit = Math.abs(c.gx - scanU) < 1.35;
        ctx.strokeStyle = hit ? 'rgba(205,82,61,0.78)' : 'rgba(23,23,21,0.22)';
        ctx.lineWidth = hit ? 1.3 : 0.85;
        if (ix + 1 < cols) { ctx.beginPath(); ctx.moveTo(c.p[0], c.p[1]); ctx.lineTo(pts[iy][ix + 1].p[0], pts[iy][ix + 1].p[1]); ctx.stroke(); }
        if (iy + 1 < rows) { ctx.beginPath(); ctx.moveTo(c.p[0], c.p[1]); ctx.lineTo(pts[iy + 1][ix].p[0], pts[iy + 1][ix].p[1]); ctx.stroke(); }
      }
    }

    if (scene === 'forest') {
      for (let iy = 1; iy < rows - 1; iy += 2) for (let ix = 1; ix < cols - 1; ix += 2) {
        const c = pts[iy][ix], top = proj(c.gx, c.gy, c.gz + 1.15), hit = Math.abs(c.gx - scanU) < 1.6;
        ctx.strokeStyle = hit ? '#CD523D' : 'rgba(23,23,21,0.48)'; ctx.lineWidth = 1.1;
        ctx.beginPath(); ctx.moveTo(c.p[0], c.p[1]); ctx.lineTo(top[0], top[1]); ctx.stroke();
        ctx.beginPath(); ctx.arc(top[0], top[1], 4, 0, Math.PI * 2);
        ctx.fillStyle = hit ? 'rgba(205,82,61,0.22)' : 'rgba(23,23,21,0.08)'; ctx.fill(); ctx.stroke();
      }
    } else if (scene === 'city') {
      const ctr = proj(0, 0, -1.1);
      for (let r = 1; r <= 3; r++) {
        const rr = ((t * 18 + r * 26) % 78);
        ctx.strokeStyle = `rgba(205,82,61,${(1 - rr / 78) * 0.75})`; ctx.lineWidth = 1.3;
        ctx.beginPath(); ctx.ellipse(ctr[0], ctr[1], rr * 1.4, rr * 0.65, 0, 0, Math.PI * 2); ctx.stroke();
      }
    } else if (scene === 'quake') {
      const f1 = proj(-5.5, 4.3, 0.2), f2 = proj(5.5, -4.3, 0.2);
      ctx.strokeStyle = '#CD523D'; ctx.lineWidth = 2.1; ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.moveTo(f1[0], f1[1]); ctx.lineTo(f2[0], f2[1]); ctx.stroke(); ctx.setLineDash([]);
    }

    const sat = proj(scanU, -1.2, 6.1), swL = proj(scanU - 1.3, -5, 0), swR = proj(scanU + 1.3, 5, 0);
    const cg = ctx.createLinearGradient(sat[0], sat[1], (swL[0] + swR[0]) / 2, (swL[1] + swR[1]) / 2);
    cg.addColorStop(0, 'rgba(205,82,61,0.26)'); cg.addColorStop(1, 'rgba(205,82,61,0.02)');
    ctx.fillStyle = cg; ctx.beginPath(); ctx.moveTo(sat[0], sat[1]); ctx.lineTo(swL[0], swL[1]); ctx.lineTo(swR[0], swR[1]); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = 'rgba(205,82,61,0.8)'; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(sat[0], sat[1]); ctx.lineTo(swL[0], swL[1]); ctx.moveTo(sat[0], sat[1]); ctx.lineTo(swR[0], swR[1]); ctx.stroke();
    ctx.strokeStyle = '#171715'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(sat[0] - 26, sat[1]); ctx.lineTo(sat[0] + 26, sat[1]); ctx.stroke();
    ctx.strokeStyle = '#CD523D'; ctx.fillStyle = '#FFFFFF'; ctx.beginPath(); ctx.ellipse(sat[0], sat[1] - 10, 12, 5, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.font = '600 10px "Geist Mono", monospace'; ctx.fillStyle = '#CD523D'; ctx.fillText('◈ NISAR · 747 KM', sat[0] + 32, sat[1] - 2);
    ctx.fillStyle = 'rgba(23,23,21,0.48)'; ctx.fillText('MOVE CURSOR TO TILT 3D RADAR VOLUME', 18, 24);
  };
  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); canvas.removeEventListener('mousemove', onMove); });
}

function startCorePipelineDiagram() {
  const canvas = document.getElementById('core-pipeline');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 1040; h = r.height || 370;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const cubic = (p0, p1, p2, p3, u) => {
    const m = 1 - u;
    return [m*m*m*p0[0] + 3*m*m*u*p1[0] + 3*m*u*u*p2[0] + u*u*u*p3[0], m*m*m*p0[1] + 3*m*m*u*p1[1] + 3*m*u*u*p2[1] + u*u*u*p3[1]];
  };
  const drawNode = (x, y, bw, bh, tag, title, sub, dark = false) => {
    ctx.fillStyle = dark ? '#171715' : '#FFFFFF';
    ctx.strokeStyle = dark ? '#CD523D' : '#CFCBC2';
    ctx.lineWidth = dark ? 1.6 : 1.1;
    ctx.fillRect(x, y, bw, bh); ctx.strokeRect(x, y, bw, bh);
    ctx.fillStyle = dark ? '#CD523D' : '#171715'; ctx.fillRect(x, y, 4, 4);
    ctx.font = '600 9.5px "Geist Mono", monospace'; ctx.fillStyle = dark ? '#CD523D' : '#7C7C74'; ctx.fillText(tag, x + 12, y + 18);
    ctx.font = '600 13px "Inter", sans-serif'; ctx.fillStyle = dark ? '#FFFFFF' : '#171715'; ctx.fillText(title, x + 12, y + 36);
    if (sub) { ctx.font = '10px "Geist Mono", monospace'; ctx.fillStyle = dark ? 'rgba(255,255,255,0.65)' : '#7C7C74'; ctx.fillText(sub, x + 12, y + 53); }
  };

  const t0 = performance.now();
  let raf = 0;
  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    ctx.clearRect(0, 0, w, h);

    const c1 = w * 0.03, bw1 = Math.min(185, w * 0.18);
    const c2 = w * 0.28, bw2 = Math.min(205, w * 0.20);
    const c3 = w * 0.56, bw3 = Math.min(175, w * 0.17);
    const c4 = w * 0.80, bw4 = Math.min(175, w * 0.17);
    const core = { x: c2, y: h * 0.34, bw: bw2, bh: 112 };
    const sources = [
      { x: c1, y: h * 0.22, tag: 'ORBIT · L-BAND', title: 'NASA ASF', sub: '24 cm · 2.3 GB/pass' },
      { x: c1, y: h * 0.58, tag: 'ORBIT · S-BAND', title: 'ISRO Bhoonidhi', sub: '9 cm · Dual-pol' }
    ];
    const layers = [
      { tag: '01 · 80M', title: 'Ground Motion' }, { tag: '02 · 20M', title: 'Surface Change' },
      { tag: '03 · 80M', title: 'Quake & Slopes' }, { tag: '04 · 10M', title: 'Flood Extent' }, { tag: '05 · 200M', title: 'Soil Moisture' }
    ];
    const outs = [
      { y: h * 0.17, tag: 'FILES', title: 'Native Maps', sub: '1.1 MB COG/Zarr' },
      { y: h * 0.43, tag: 'AGENT API', title: 'ONR-MCP', sub: 'Cited AI answers' },
      { y: h * 0.69, tag: 'URGENT', title: '6-Hour Alerts', sub: 'Quakes & floods' }
    ];

    const flow = (x0, y0, x1, y1, color, spd, off) => {
      const mx = (x0 + x1) * 0.5;
      ctx.strokeStyle = 'rgba(23,23,21,0.16)'; ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.bezierCurveTo(mx, y0, mx, y1, x1, y1); ctx.stroke();
      for (let k = 0; k < 2; k++) {
        const pt = cubic([x0, y0], [mx, y0], [mx, y1], [x1, y1], (t * spd + off + k * 0.5) % 1);
        ctx.fillStyle = color; ctx.beginPath(); ctx.arc(pt[0], pt[1], 3.2, 0, Math.PI * 2); ctx.fill();
      }
    };

    sources.forEach((s, i) => flow(s.x + bw1, s.y + 33, core.x, core.y + 36 + i * 38, i === 0 ? '#CD523D' : '#171715', 0.42, i * 0.25));
    const lh = 44, lg = 14, startY = (h - (layers.length * lh + (layers.length - 1) * lg)) * 0.5;
    layers.forEach((l, i) => {
      const ly = startY + i * (lh + lg);
      flow(core.x + core.bw, core.y + core.bh * 0.5, c3, ly + lh * 0.5, '#CD523D', 0.48, i * 0.16);
      flow(c3 + bw3, ly + lh * 0.5, c4, outs[i < 2 ? 0 : i < 4 ? 1 : 2].y + 32, '#171715', 0.38, i * 0.19);
    });

    sources.forEach(s => drawNode(s.x, s.y, bw1, 66, s.tag, s.title, s.sub));
    drawNode(core.x, core.y, core.bw, core.bh, 'ONR-CORE · RUST CPU', 'Byte-Range Streamer', '99.8% skipped · <100 MB', true);
    const bwBar = core.bw - 24;
    ctx.fillStyle = 'rgba(255,255,255,0.14)'; ctx.fillRect(core.x + 12, core.y + 74, bwBar, 5);
    ctx.fillStyle = '#CD523D'; ctx.fillRect(core.x + 12, core.y + 74, (t * 48) % bwBar, 5);
    ctx.font = '10px "Geist Mono", monospace'; ctx.fillStyle = 'rgba(255,255,255,0.68)'; ctx.fillText('STREAMING · 1.24s–8.07s', core.x + 12, core.y + 96);
    layers.forEach((l, i) => drawNode(c3, startY + i * (lh + lg), bw3, lh, l.tag, l.title, ''));
    outs.forEach(o => drawNode(c4, o.y, bw4, 66, o.tag, o.title, o.sub));
  };
  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); });
}

function startNodePoolDiagram() {
  const canvas = document.getElementById('node-pool');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 1040; h = r.height || 350;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  const hex = (cx, cy, r, fill, stroke) => {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = (Math.PI / 3) * i - Math.PI / 6;
      const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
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

    const x1 = w * 0.14, x2 = w * 0.49, x3 = w * 0.84, cy = h * 0.5;
    const nodes = [
      { x: x2, y: h * 0.22, name: 'NODE A · BENGALURU', st: 'IDLE GPU · AGREED' },
      { x: x2, y: h * 0.50, name: 'NODE B · BERLIN', st: 'IDLE CPU · AGREED' },
      { x: x2, y: h * 0.78, name: 'NODE C · TOKYO', st: 'IDLE LAPTOP · CHECKING' }
    ];

    nodes.forEach((n, i) => {
      ctx.strokeStyle = 'rgba(23,23,21,0.18)'; ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.moveTo(x1 + 36, cy); ctx.lineTo(n.x - 86, n.y); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(n.x + 86, n.y); ctx.lineTo(x3 - 68, cy); ctx.stroke();
      const u1 = (t * 0.45 + i * 0.22) % 1;
      ctx.fillStyle = '#CD523D'; ctx.beginPath(); ctx.arc(x1 + 36 + (n.x - 86 - x1 - 36) * u1, cy + (n.y - cy) * u1, 3.2, 0, Math.PI * 2); ctx.fill();
      const u2 = (t * 0.45 + 0.5 + i * 0.18) % 1;
      ctx.fillStyle = '#268655'; ctx.beginPath(); ctx.arc(n.x + 86 + (x3 - 68 - n.x - 86) * u2, n.y + (cy - n.y) * u2, 3.2, 0, Math.PI * 2); ctx.fill();
    });

    hex(x1, cy, 42 + Math.sin(t * 3) * 3, 'rgba(205,82,61,0.08)', 'rgba(205,82,61,0.45)');
    hex(x1, cy, 34, '#FFFFFF', '#CD523D');
    ctx.textAlign = 'center'; ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = '#CD523D'; ctx.fillText('5 KM HEX', x1, cy - 3);
    ctx.fillStyle = '#171715'; ctx.fillText('TILE', x1, cy + 11);

    nodes.forEach((n, i) => {
      ctx.fillStyle = '#FFFFFF'; ctx.strokeStyle = i < 2 ? '#268655' : '#CFCBC2'; ctx.lineWidth = i < 2 ? 1.4 : 1.1;
      ctx.fillRect(n.x - 86, n.y - 26, 172, 52); ctx.strokeRect(n.x - 86, n.y - 26, 172, 52);
      ctx.textAlign = 'left'; ctx.font = '600 10.5px "Geist Mono", monospace'; ctx.fillStyle = '#171715'; ctx.fillText(n.name, n.x - 74, n.y - 4);
      ctx.font = '10px "Geist Mono", monospace'; ctx.fillStyle = i < 2 ? '#268655' : '#7C7C74'; ctx.fillText(n.st, n.x - 74, n.y + 13);
    });

    ctx.fillStyle = '#171715'; ctx.strokeStyle = '#CD523D'; ctx.lineWidth = 1.6;
    ctx.fillRect(x3 - 68, cy - 46, 136, 92); ctx.strokeRect(x3 - 68, cy - 46, 136, 92);
    ctx.textAlign = 'center'; ctx.font = '600 10px "Geist Mono", monospace'; ctx.fillStyle = '#CD523D'; ctx.fillText('2-OF-3 QUORUM', x3, cy - 16);
    ctx.font = '600 13px "Inter", sans-serif'; ctx.fillStyle = '#FFFFFF'; ctx.fillText('Pulse Index', x3, cy + 5);
    ctx.font = '10px "Geist Mono", monospace'; ctx.fillStyle = '#4BD193'; ctx.fillText('PUBLIC RECORD', x3, cy + 25);
    ctx.textAlign = 'left';
  };
  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); });
}

// 60fps Interactive Axonometric CAD Studio (Stowed / Deployed / Exploded)
function startAxonometricSpacecraft() {
  const canvas = document.getElementById('nisar-axon');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let w = 0, h = 0;

  const PARTS = [
    { num: '01 /', partner: 'NASA JPL · REFLECTOR SUBSYSTEM', title: '12-Meter Gold-Plated AstroMesh Reflector', desc: 'Spun from gold-plated molybdenum wire mesh. Folds into a compact cylinder inside GSLV-F16\'s 4 m fairing and unfurls like an umbrella in orbit to focus both L-band and S-band beams.' },
    { num: '02 /', partner: 'NASA JPL · DEPLOYABLE STRUCTURE', title: '9-Meter Articulated Carbon-Composite Boom', desc: 'Stows folded tightly along the payload fairing wall during launch, then locks out to 9 meters in orbit to position the 12 m reflector at the exact focal point of both radar feeds.' },
    { num: '03 /', partner: 'NASA JPL · 1.257 GHZ RADAR', title: 'L-Band SAR Feed & Electronics (24 cm)', desc: '24 cm wavelength radar array capable of penetrating dense tropical forest canopies, smoke, and clouds to measure millimeter ground motion, ice flow, and forest biomass.' },
    { num: '04 /', partner: 'ISRO SAC AHMEDABAD · 3.20 GHZ RADAR', title: 'S-Band SAR Feed & Electronics (9 cm)', desc: '9 cm wavelength radar engineered by ISRO Space Applications Centre — delivers 2.5× higher phase sensitivity for crops, snow cover, soil moisture, and urban deformation over India.' },
    { num: '05 /', partner: 'ISRO URSC BENGALURU · SPACECRAFT BUS', title: 'Modified ISRO I-3K Spacecraft Bus (~2,392 kg)', desc: 'Provides precision three-axis attitude control, propulsion for 3–5+ years of orbit maintenance, thermal MLI insulation, louvered radiators, and 4.0 / 2.88 Gbps Ka-band downlinks.' },
    { num: '06 /', partner: 'ISRO · CONTINUOUS POWER SYSTEM', title: 'Dual Deployable GaAs Solar Arrays (6.5 kW)', desc: 'Two high-efficiency solar wings unfurl in dawn-dusk Sun-synchronous orbit to supply continuous 5.0–6.5 kW power for uninterrupted 24/7 day-and-night radar scanning.' }
  ];

  const syncCard = () => {
    const p = PARTS[state.axonPart] || PARTS[0];
    const n = document.getElementById('ax-num'), pr = document.getElementById('ax-partner'), ti = document.getElementById('ax-title'), de = document.getElementById('ax-desc');
    if (n) n.textContent = p.num;
    if (pr) pr.textContent = p.partner;
    if (ti) ti.textContent = p.title;
    if (de) de.textContent = p.desc;
  };
  syncCard();

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    w = r.width || 1040; h = r.height || 460;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener('resize', resize);

  // Smooth spring animation state (stowed=0, deployed=1, explode=0..1)
  let deployT = 1, explodeT = 0;
  let raf = 0;
  const t0 = performance.now();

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
    const face = (idxs, f) => {
      ctx.beginPath();
      idxs.forEach((k, i) => i === 0 ? ctx.moveTo(p[k][0], p[k][1]) : ctx.lineTo(p[k][0], p[k][1]));
      ctx.closePath();
      if (f) { ctx.fillStyle = f; ctx.fill(); }
      ctx.strokeStyle = stroke; ctx.lineWidth = 1.25; ctx.stroke();
    };
    face([4, 5, 6, 7], fill); // top
    face([1, 2, 6, 5], fill); // right
    face([2, 3, 7, 6], fill); // front
  };

  const pin = (px, py, num, active) => {
    ctx.beginPath(); ctx.arc(px, py, 10, 0, Math.PI * 2);
    ctx.fillStyle = active ? '#CD523D' : '#171715'; ctx.fill();
    ctx.font = '600 9.5px "Geist Mono", monospace';
    ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center';
    ctx.fillText(num, px, py + 3.2); ctx.textAlign = 'left';
  };

  const draw = now => {
    raf = requestAnimationFrame(draw);
    const t = (now - t0) * 0.001;
    const tgtDeploy = state.axonMode === 'stowed' ? 0 : 1;
    const tgtExplode = state.axonMode === 'exploded' ? 1 : 0;
    deployT += (tgtDeploy - deployT) * 0.07;
    explodeT += (tgtExplode - explodeT) * 0.07;
    syncCard();

    ctx.clearRect(0, 0, w, h);
    const cx = w * 0.5, cy = h * 0.68, sc = Math.min(w * 0.025, 24);
    const sel = state.axonPart;

    // Subtle exploded axis guidelines when exploded
    if (explodeT > 0.05) {
      ctx.strokeStyle = `rgba(205, 82, 61, ${explodeT * 0.45})`;
      ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      const a0 = iso(0, 0, -2, cx, cy, sc), a1 = iso(0, 0, 12.5, cx, cy, sc);
      ctx.beginPath(); ctx.moveTo(a0[0], a0[1]); ctx.lineTo(a1[0], a1[1]); ctx.stroke();
      ctx.setLineDash([]);
    }

    // 06: Dual GaAs Solar Wings (fold tight when stowed, spread out when deployed/exploded)
    const wingSpan = 1.4 + deployT * 5.8;
    const wingOff = explodeT * 2.4;
    const col5 = sel === 5 ? '#CD523D' : '#252523';
    const fill5 = sel === 5 ? 'rgba(205,82,61,0.16)' : 'rgba(255,255,255,0.88)';
    drawBox(-2.2 - wingSpan - wingOff, -0.7, 0.3, wingSpan, 1.4, 0.12, cx, cy, sc, col5, fill5);
    drawBox(2.2 + wingOff, -0.7, 0.3, wingSpan, 1.4, 0.12, cx, cy, sc, col5, fill5);

    // 05: ISRO I-3K Spacecraft Bus (center core)
    const busZ = -explodeT * 1.4;
    const col4 = sel === 4 ? '#CD523D' : '#171715';
    const fill4 = sel === 4 ? 'rgba(205,82,61,0.18)' : 'rgba(255,255,255,0.95)';
    drawBox(-1.6, -1.6, busZ - 0.6, 3.2, 3.2, 2.4, cx, cy, sc, col4, fill4);

    // 03 & 04: Horizontal RIS + NASA L-Band (24cm) + ISRO S-Band (9cm) Feeds
    const lOff = explodeT * 2.2;
    const col2 = sel === 2 ? '#CD523D' : '#171715';
    const fill2 = sel === 2 ? 'rgba(205,82,61,0.22)' : 'rgba(246,245,240,0.95)';
    drawBox(1.7 + lOff, -1.3, 0.2 + explodeT * 0.8, 2.6, 2.6, 1.5, cx, cy, sc, col2, fill2);

    const col3 = sel === 3 ? '#CD523D' : '#171715';
    const fill3 = sel === 3 ? 'rgba(205,82,61,0.22)' : 'rgba(246,245,240,0.95)';
    drawBox(1.9 + lOff * 1.35, -1.0, 1.9 + explodeT * 1.5, 1.8, 1.8, 0.7, cx, cy, sc, col3, fill3);

    // 02: 9-Meter Articulated Boom
    const boomTopZ = 2.6 + deployT * 5.6 + explodeT * 1.4;
    const boomTopX = -0.4 - deployT * 1.4;
    const bBase = iso(0, 0, 1.8 + explodeT * 0.4, cx, cy, sc);
    const bMid = iso(boomTopX * 0.5, 0, (1.8 + boomTopZ) * 0.5, cx, cy, sc);
    const bTop = iso(boomTopX, 0, boomTopZ, cx, cy, sc);
    ctx.strokeStyle = sel === 1 ? '#CD523D' : '#171715';
    ctx.lineWidth = sel === 1 ? 3.2 : 2.2;
    ctx.beginPath(); ctx.moveTo(bBase[0], bBase[1]); ctx.lineTo(bMid[0], bMid[1]); ctx.lineTo(bTop[0], bTop[1]); ctx.stroke();

    // 01: 12-Meter Gold-Plated AstroMesh Drum Reflector (stows into slim cylinder -> unfurls to 12m drum!)
    const dishR = (0.9 + deployT * 4.4) * sc;
    const dishH = (2.6 - deployT * 1.2) * sc;
    const dishCenter = iso(boomTopX + deployT * 1.6, 0, boomTopZ + 1.2 + explodeT * 2.2, cx, cy, sc);
    const col0 = sel === 0 ? '#CD523D' : '#171715';

    // Drum bottom + top ellipses + radial ribs
    ctx.strokeStyle = col0; ctx.lineWidth = sel === 0 ? 1.8 : 1.25;
    ctx.fillStyle = sel === 0 ? 'rgba(205,82,61,0.14)' : 'rgba(255,255,255,0.75)';
    ctx.beginPath(); ctx.ellipse(dishCenter[0], dishCenter[1], dishR, dishR * 0.42, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(dishCenter[0], dishCenter[1] - dishH, dishR, dishR * 0.42, 0, 0, Math.PI * 2); ctx.stroke();
    for (let k = 0; k < 12; k++) {
      const a = (k / 12) * Math.PI * 2 + t * 0.12 * deployT;
      const rx = dishCenter[0] + Math.cos(a) * dishR;
      const ry = dishCenter[1] + Math.sin(a) * dishR * 0.42;
      ctx.strokeStyle = sel === 0 ? 'rgba(205,82,61,0.55)' : 'rgba(23,23,21,0.28)';
      ctx.lineWidth = 0.85;
      ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx, ry - dishH); ctx.stroke();
    }

    // Callout pins for all 6 subsystems
    const pDish = [dishCenter[0] + dishR + 16, dishCenter[1] - dishH * 0.5];
    const pBoom = [bMid[0] - 24, bMid[1]];
    const pL = iso(3.4 + lOff, 0.2, 1.0 + explodeT * 0.8, cx, cy, sc);
    const pS = iso(3.2 + lOff * 1.35, 0.1, 2.8 + explodeT * 1.5, cx, cy, sc);
    const pBus = iso(-0.8, 1.8, busZ + 0.2, cx, cy, sc);
    const pWing = iso(-2.2 - wingSpan * 0.6 - wingOff, 0, 1.0, cx, cy, sc);

    pin(pDish[0], pDish[1], '01', sel === 0);
    pin(pBoom[0], pBoom[1], '02', sel === 1);
    pin(pL[0] + 18, pL[1], '03', sel === 2);
    pin(pS[0] + 18, pS[1] - 10, '04', sel === 3);
    pin(pBus[0] - 16, pBus[1] + 12, '05', sel === 4);
    pin(pWing[0], pWing[1] - 16, '06', sel === 5);

    ctx.font = '600 10px "Geist Mono", monospace';
    ctx.fillStyle = '#7C7C74';
    ctx.fillText(`STATE: ${state.axonMode.toUpperCase()}  ·  CLICK ANY SUBSYSTEM BELOW TO INSPECT`, 20, 26);
  };

  raf = requestAnimationFrame(draw);
  state.cleanups.push(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); });
}

async function loadMcpEvidenceCard() {
  const el = document.getElementById('mcp-card-render');
  if (!el) return;
  el.innerHTML = `<div class="mono muted">Calling live POST /mcp -> get_evidence_card("${state.mcpAoi}")...</div>`;
  try {
    const res = await fetch('/mcp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_evidence_card', arguments: { aoi_id: state.mcpAoi } } })
    });
    const rpc = await res.json();
    const rawText = rpc?.result?.content?.[0]?.text || '{}';
    const card = JSON.parse(rawText);
    state.mcpCard = card;
    renderMcpCardPreview();
  } catch (e) {
    el.innerHTML = `<div class="mono muted">MCP call failed: ${e.message}</div>`;
  }
}

function renderMcpCardPreview() {
  const el = document.getElementById('mcp-card-render');
  const c = state.mcpCard;
  if (!el || !c) return;
  const p = c.provenance || {};

  if (state.mcpClient === 'raw') {
    el.innerHTML = `<pre class="code-panel" style="margin:0;">${JSON.stringify(c, null, 2)}</pre>`;
    return;
  }
  if (state.mcpClient === 'hermes') {
    el.innerHTML = `
      <div class="hermes-card">
        <div style="color:#CD523D;margin-bottom:8px;">◈ GROK / HERMES AGENT · TOOL RESULT [opennisar.evidence_card.v1]</div>
        <div style="color:#fff;font-size:15px;margin-bottom:8px;">${c.headline}</div>
        <div style="color:#a0a6b3;margin-bottom:12px;">${c.summary}</div>
        <div style="color:#4BD193;margin-bottom:10px;">METRIC: ${c.primary_metric?.label} = ${c.primary_metric?.value}</div>
        <img class="mcp-card-img" src="${c.map_image_url}" alt="${c.headline}" />
        <div style="color:#8b92a2;font-size:11px;">BAND ${p.band} · CRID ${p.crid} · ${p.maturity} · ${p.indexed_granules} PASSES · ${p.scale_policy}</div>
      </div>
    `;
    return;
  }
  const cls = state.mcpClient === 'claude' ? 'claude-card' : 'chatgpt-card';
  const badge = state.mcpClient === 'claude' ? 'CLAUDE ARTIFACT · OPENNISAR MCP' : 'CHATGPT CITATION CARD · OPENNISAR MCP';
  el.innerHTML = `
    <div class="${cls}">
      <div class="kicker" style="margin-bottom:6px;"><b>${badge}</b></div>
      <h3 style="font-size:21px;font-weight:500;color:var(--ink);margin-bottom:6px;">${c.headline}</h3>
      <p class="muted" style="margin-bottom:14px;">${c.summary}</p>
      <div class="mono" style="font-size:13px;color:var(--accent);font-weight:600;">${c.primary_metric?.label}: ${c.primary_metric?.value}</div>
      <img class="mcp-card-img" src="${c.map_image_url}" alt="${c.headline}" />
      <div class="mcp-prov-bar">
        <span>BAND ${p.band}</span>
        <span>CRID ${p.crid}</span>
        <span>${p.maturity}</span>
        <span>${p.indexed_granules} NASA PASSES</span>
        <span>${p.scale_policy}</span>
      </div>
    </div>
  `;
}

function renderMcpConfigCode() {
  const el = document.getElementById('mcp-cfg-code');
  if (!el) return;
  const base = window.location.origin;
  const cfgs = {
    chatgpt: `{
  "mcpServers": {
    "opennisar": {
      "type": "streamable-http",
      "url": "${base}/mcp",
      "extensions": {
        "com.openai": {
          "auth": { "type": "none" }
        }
      }
    }
  }
}`,
    claude: `{
  "mcpServers": {
    "opennisar": {
      "type": "streamable-http",
      "url": "${base}/mcp"
    }
  }
}`,
    hermes: `# Grok / Hermes / Cursor MCP Connector
endpoint: ${base}/mcp
server_card: ${base}/mcp/server-card
discovery: ${base}/.well-known/mcp.json
auth: none (optional Bearer token for ONR-PRO)`,
    curl: `curl -sS -X POST ${base}/mcp \\
  -H "Content-Type: application/json" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_evidence_card","arguments":{"aoi_id":"${state.mcpAoi}"}}}'`
  };
  el.textContent = cfgs[state.mcpCfgTab] || cfgs.chatgpt;
}

async function loadLiveVerifyCard() {
  const kEl = document.getElementById('v-kicker');
  const tEl = document.getElementById('v-title');
  const dEl = document.getElementById('v-desc');
  const imgEl = document.getElementById('v-img');
  const stEl = document.getElementById('q-status');
  const d3 = document.getElementById('q-dot-3');
  if (!kEl) return;
  try {
    const res = await fetch('/api/v1/verify/next').then(r => r.json());
    const card = res.card;
    state.verifyCard = card;
    if (!card) {
      kEl.textContent = 'LIVE POSTGIS QUEUE · ALL CAUGHT UP';
      tEl.textContent = 'Every queued 5 km radar tile has been verified.';
      dEl.textContent = 'New Work Units arrive automatically as ONR-NODE volunteers complete 2-of-3 quorum checks.';
      if (stEl) stEl.textContent = 'Queue empty · Standby';
      return;
    }
    const cj = card.committed_json || {};
    const imgMap = {
      assam_flood_2026: '/assets/validation/validation_assam_gcov_flood.png',
      aravalli_hr_rj: '/assets/validation/validation_aravalli_quarry_persistence.png',
      mexico_city: '/assets/validation/validation_mexico_city_iono.png',
      delhi_ncr: '/assets/validation/validation_delhi_ncr_iono.png'
    };
    kEl.textContent = `LIVE POSTGIS TILE · ${card.work_unit_id.toUpperCase()} · H3 ${card.h3_index}`;
    tEl.textContent = cj.summary || `${card.aoi_id} — ${card.layer} anomaly flagged by 2 nodes`;
    dEl.textContent = `Agreed by ${(cj.agreeing_nodes || []).join(' & ')} · Band ${card.band} · Granule ${(card.granule_ids || [])[0] || 'NASA L2'}.`;
    if (imgEl && imgMap[card.aoi_id]) imgEl.src = imgMap[card.aoi_id];
    if (d3) d3.className = 'q-seg';
    if (stEl) stEl.textContent = '2 / 3 Nodes Agreed · Cast human check';
  } catch (_) {}
}

function wire(path) {
  document.querySelectorAll('[data-amiss]').forEach(b => {
    b.addEventListener('click', () => {
      state.ambientMission = b.getAttribute('data-amiss');
      document.querySelectorAll('[data-amiss]').forEach(x => {
        const on = x.getAttribute('data-amiss') === state.ambientMission;
        x.className = 'pill sm ' + (on ? 'active-dark' : 'ghost-dark');
      });
    });
  });
  document.querySelectorAll('#mcp-cfg-tabs [data-mcfg]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpCfgTab = b.getAttribute('data-mcfg');
      document.querySelectorAll('#mcp-cfg-tabs [data-mcfg]').forEach(x => x.className = 'pill sm ' + (x.getAttribute('data-mcfg') === state.mcpCfgTab ? 'ink' : ''));
      renderMcpConfigCode();
    });
  });
  document.querySelectorAll('[data-amb]').forEach(b => {
    b.addEventListener('click', () => {
      state.ambientMode = b.getAttribute('data-amb');
      document.querySelectorAll('[data-amb]').forEach(x => {
        const on = x.getAttribute('data-amb') === state.ambientMode;
        x.className = 'pill sm ' + (on ? 'active-dark' : 'ghost-dark');
      });
    });
  });
  const fsBtn = document.getElementById('btn-fullscreen');
  if (fsBtn) {
    fsBtn.addEventListener('click', () => {
      const stage = document.getElementById('ambient-stage');
      if (!stage) return;
      if (!document.fullscreenElement) stage.requestFullscreen?.();
      else document.exitFullscreen?.();
    });
  }
  document.querySelectorAll('#mcp-aoi-tabs [data-maoi]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpAoi = b.getAttribute('data-maoi');
      document.querySelectorAll('#mcp-aoi-tabs [data-maoi]').forEach(x => x.classList.toggle('active', x.getAttribute('data-maoi') === state.mcpAoi));
      loadMcpEvidenceCard();
    });
  });
  document.querySelectorAll('#mcp-client-tabs [data-mcli]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpClient = b.getAttribute('data-mcli');
      document.querySelectorAll('#mcp-client-tabs [data-mcli]').forEach(x => x.className = 'pill sm ' + (x.getAttribute('data-mcli') === state.mcpClient ? 'ink' : ''));
      renderMcpCardPreview();
    });
  });
  document.querySelectorAll('#ev-tabs [data-ev]').forEach(b => {
    b.addEventListener('click', () => { state.activeEvidence = b.getAttribute('data-ev'); renderRoute('/'); });
  });
  document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(b => {
    b.addEventListener('click', () => {
      state.radarScene = b.getAttribute('data-rscene');
      document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(x => x.classList.toggle('active', x.getAttribute('data-rscene') === state.radarScene));
    });
  });
  const vReal = document.getElementById('btn-verify-real');
  const vSeason = document.getElementById('btn-verify-season');
  if (vReal && vSeason) {
    const castVote = async (confirmed) => {
      const d3 = document.getElementById('q-dot-3'), st = document.getElementById('q-status');
      if (state.verifyCard?.work_unit_id) {
        try {
          await fetch('/api/v1/verify/vote', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ work_unit_id: state.verifyCard.work_unit_id, confirmed, note: confirmed ? 'Human check confirmed via web' : 'Marked seasonal via web' })
          });
        } catch (_) {}
      }
      if (d3) d3.className = 'q-seg ' + (confirmed ? 'ok' : 'accent');
      if (st) st.textContent = confirmed ? '3 / 3 Consensus · Committed to PostGIS (+1 Credit)' : 'Held for review · Excluded from alerts';
      setTimeout(loadLiveVerifyCard, 1800);
    };
    vReal.addEventListener('click', () => castVote(true));
    vSeason.addEventListener('click', () => castVote(false));
  }
  const mcpBtn = document.getElementById('run-mcp-demo');
  if (mcpBtn) {
    mcpBtn.addEventListener('click', async () => {
      const out = document.getElementById('mcp-out');
      out.textContent = 'Querying live OpenNISAR catalog...';
      try {
        const res = await fetch('/mcp', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_catalog_summary', arguments: {} } })
        });
        out.textContent = JSON.stringify(await res.json(), null, 2);
      } catch (e) { out.textContent = 'Error: ' + e.message; }
    });
  }

  document.querySelectorAll('[data-axon]').forEach(b => {
    b.addEventListener('click', () => {
      state.axonMode = b.getAttribute('data-axon');
      document.querySelectorAll('[data-axon]').forEach(x => x.classList.toggle('active', x.getAttribute('data-axon') === state.axonMode));
    });
  });
  document.querySelectorAll('#axon-parts [data-part]').forEach(b => {
    b.addEventListener('click', () => {
      state.axonPart = Number(b.getAttribute('data-part'));
      document.querySelectorAll('#axon-parts [data-part]').forEach(x => x.classList.toggle('active', Number(x.getAttribute('data-part')) === state.axonPart));
    });
  });

  if (path === '/') {
    startCitizenTelemetry();
    startScreensaverPreview();
    startSpatialRadarLab();
  } else if (path === '/node' || path === '/pulse') {
    startScreensaverPreview();
    startNodePoolDiagram();
    loadLiveVerifyCard();
  } else if (path === '/core') {
    startCorePipelineDiagram();
  } else if (path === '/mission') {
    startAxonometricSpacecraft();
  } else if (path === '/api' || path === '/mcp') {
    loadMcpEvidenceCard();
    renderMcpConfigCode();
  }
}

function renderRoute(rawPath) {
  clearCleanups();
  const path = rawPath || '/';
  setActiveNav(path);
  const app = document.getElementById('app');

  if (path === '/core') app.innerHTML = renderCorePage();
  else if (path === '/mission') app.innerHTML = renderMissionPage();
  else if (path === '/node' || path === '/pulse') app.innerHTML = renderNodePage();
  else if (path === '/api' || path === '/mcp') app.innerHTML = renderMcpPage();
  else if (path === '/pro') app.innerHTML = renderProPage();
  else app.innerHTML = renderHome();

  updateTopbar();
  wire(path);
}

document.addEventListener('click', e => {
  const link = e.target.closest('a[data-route]');
  if (!link) return;
  e.preventDefault();
  const next = link.getAttribute('data-route');
  if (window.location.pathname !== next) window.history.pushState({}, '', next);
  window.scrollTo(0, 0);
  renderRoute(next);
});

window.addEventListener('popstate', () => {
  window.scrollTo(0, 0);
  renderRoute(window.location.pathname);
});
window.addEventListener('scroll', updateTopbar, { passive: true });

(async function boot() {
  renderRoute(window.location.pathname);
  await fetchStats();
  const archEl = document.getElementById('rt-arch');
  const archSub = document.getElementById('rt-arch-sub');
  if (archEl && state.overview.granules_count) archEl.textContent = `${state.overview.granules_count.toLocaleString()} passes`;
  if (archSub && state.overview.runs_count) archSub.textContent = `${state.overview.runs_count} verified radar scans`;
})();
