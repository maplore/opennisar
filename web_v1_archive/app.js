// OpenNISAR — Modular Observatory Web Application
import { icon } from './icons.js';
import {
  mountScreensaver,
  mountRadarLab,
  mountAxonometricCad,
  mountCorePipeline,
  mountNodeNetwork
} from './canvases.js';

const PLACES = [
  ['New Delhi, India', 28.6, 77.2], ['Mumbai, India', 19.1, 72.9], ['Bengaluru, India', 13.0, 77.6],
  ['Guwahati, Assam', 26.1, 91.7], ['Kathmandu, Himalayas', 27.7, 85.3], ['Singapore', 1.3, 103.8],
  ['Tokyo, Japan', 35.7, 139.7], ['Beijing, China', 39.9, 116.4], ['Sydney, Australia', -33.9, 151.2],
  ['Dubai, UAE', 25.2, 55.3], ['Cairo, Egypt', 30.0, 31.2], ['Nairobi, Kenya', -1.3, 36.8],
  ['Cape Town, South Africa', -33.9, 18.4], ['London, UK', 51.5, -0.1], ['Paris, France', 48.9, 2.3],
  ['New York, USA', 40.7, -74.0], ['San Francisco, USA', 37.8, -122.4],
  ['Mexico City, Mexico', 19.4, -99.1], ['Caracas, Venezuela', 10.5, -66.9], ['Jakarta, Indonesia', -6.2, 106.8]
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

const EVIDENCE_MAPS = [
  {
    id: 'bhote_koshi', label: 'Bhote Koshi', aoiId: 'bhote_koshi_nepal',
    img: '/assets/maps/map_bhote_koshi_hindcast.png',
    title: 'Bhote Koshi / Langtang Himal — Pre-Failure Offsets (Hindcast 01)',
    summary: 'Streamed live over HTTPS Range in 6.82 s (2026-07-26 to 2026-08-19, 7 days pre-collapse): 1.09 m watershed median with 477 pixels >= 5 m.',
    meta: '80 M GOFF · HTTPS-RANGE 6.82 S · HINDCAST 01'
  },
  {
    id: 'mexico', label: 'Mexico City', aoiId: 'mexico_city',
    img: '/assets/maps/map_mexico_subsidence.png',
    title: 'Mexico City Basin — Active Urban Subsidence (>2 cm/mo)',
    summary: 'Full-frame 80 m L-band interferometry (Validated P05036) isolating the subsiding central aquifer basin with 100% valid coverage.',
    meta: '80 M NATIVE UTM · 100% VALID · BAND L'
  },
  {
    id: 'delhi', label: 'Delhi NCR', aoiId: 'delhi_ncr',
    img: '/assets/maps/map_delhi_yamuna_motion.png',
    title: 'Delhi NCR & Yamuna Floodplain — Urban Ground Motion',
    summary: '80 m L-band interferometric displacement tracking alluvial basin subsidence and dual-band ionosphere cross-check readiness.',
    meta: '80 M NATIVE UTM · BAND L'
  },
  {
    id: 'venezuela', label: 'Venezuela Quake', aoiId: 'venezuela_20260624',
    img: '/assets/maps/map_venezuela_rupture.png',
    title: 'Northern Venezuela — June 2026 >26 cm Fault Rupture',
    summary: 'Coseismic 12-day pair (2026-06-20 to 2026-07-02) capturing -112.6 mm to +150.2 mm line-of-sight rupture displacement.',
    meta: 'COSEISMIC PAIR · >26 CM DIPOLE'
  },
  {
    id: 'aravalli', label: 'Aravalli 20 m', aoiId: 'aravalli_hr_rj',
    img: '/assets/maps/map_aravalli_ridge_20m.png',
    title: 'Aravalli Belt — 20 m Wrapped Coherence Ridge Baseline',
    summary: 'Ultra-sharp 20 m L-band coherence resolving ridge structure and surface disturbance along the Haryana–Rajasthan border.',
    meta: '20 M NATIVE UTM · 90.1% VALID'
  },
  {
    id: 'joshimath', label: 'Joshimath', aoiId: 'joshimath_badrinath',
    img: '/assets/maps/map_joshimath_offsets.png',
    title: 'Joshimath–Badrinath — Himalayan Steep Slope Offsets',
    summary: '80 m L-band range/azimuth pixel offset tracking across steep Himalayan terrain where fine phase decorrelates.',
    meta: '80 M GOFF OFFSETS · HIMALAYAS'
  },
  {
    id: 'assam', label: 'Assam Moisture', aoiId: 'assam_flood_2026',
    img: '/assets/maps/map_assam_soil_moisture.png',
    title: 'Assam Brahmaputra — Monsoon Soil Moisture (PROVISIONAL)',
    summary: '200 m EASE-Grid 2.0 topsoil moisture filtered strictly by NASA quality flags over the Brahmaputra floodplain.',
    meta: '200 M EASE-GRID · PROVISIONAL'
  }
];

const LAYERS = [
  { num: '01', ico: 'activity', name: 'Ground Motion', res: '80 m UTM', desc: 'Millimeter-scale sinking, aquifer creep, and uplift via GUNW unwrapped phase.' },
  { num: '02', ico: 'layers', name: 'Surface Change', res: '20 m UTM', desc: 'Flags new quarry faces, forest clearing, and persistent surface disturbance.' },
  { num: '03', ico: 'mountain', name: 'Quake & Slope Shift', res: '80 m UTM', desc: 'Captures large centimeter-to-meter fault jumps and landslide offsets.' },
  { num: '04', ico: 'droplets', name: 'Flood & Water Extent', res: '10–20 m', desc: 'Separates smooth open floodwater from flooded crops straight through storm clouds.' },
  { num: '05', ico: 'radio', name: 'Soil Moisture', res: '200 m Prov.', desc: 'Topsoil wetness on EASE-Grid 2.0 across river basins (labeled PROVISIONAL).' }
];

const BENCHMARKS = [
  { name: 'Assam Soil Moisture (SME2)', time: '1.24 s', pct: 3, slow: false },
  { name: 'Himalayan Slope Offsets (GOFF)', time: '1.46 s', pct: 4, slow: false },
  { name: 'Mexico City & Delhi Motion (GUNW)', time: '4.16 s', pct: 8, slow: false },
  { name: 'Venezuela Earthquake Rupture (GUNW)', time: '8.07 s', pct: 15, slow: false },
  { name: 'Aravalli 20 m Surface Change (GUNW)', time: '20.83 s', pct: 26, slow: false },
  { name: 'Traditional Full 2.34 GB Download', time: '~105 s', pct: 100, slow: true }
];

const AMBIENT_MISSIONS = {
  himalayas: {
    label: 'Bhote Koshi (Hindcast 01)',
    ico: 'mountain',
    img: '/assets/maps/map_bhote_koshi_hindcast.png',
    granule: 'NASA NISAR L2 GOFF · 2026-07-26 to 2026-08-19 · Streamed 6.82 s',
    title: 'Bhote Koshi / Langtang Himal — Hindcast 01',
    sub: 'Nepal · Real 24-day pre-failure pixel offsets (Median 1.09 m · 477 px >= 5 m · 7d before collapse)',
    desc: 'Monitors 25,000+ Himalayan glaciers and unstable slopes for pre-failure motion, calibrated on Hindcast 01.'
  },
  cities: {
    label: 'Mexico City',
    ico: 'building',
    img: '/assets/maps/map_mexico_subsidence.png',
    granule: 'NASA NISAR L2 GUNW · 80 m Native UTM · Validated P05036',
    title: 'Mexico City Basin Subsidence',
    sub: 'Central Mexico · Real 12-day L-band interferometry isolating >2 cm/mo aquifer sinking',
    desc: 'Tracks aquifer depletion and urban sinking across coastal and basin megacities every 12 days.'
  },
  forests: {
    label: 'Aravalli 20 m',
    ico: 'trees',
    img: '/assets/maps/map_aravalli_ridge_20m.png',
    granule: 'NASA NISAR L2 GUNW · 20 m Native UTM · Validated P05036',
    title: 'Aravalli Ridge 20 m Coherence',
    sub: 'Haryana–Rajasthan, India · Real 20 m L-band coherence resolving ridge & quarry disturbance',
    desc: 'Uses 24 cm L-band penetration to flag illegal clearing, mining faces, and mangrove loss.'
  },
  floods: {
    label: 'Assam Moisture',
    ico: 'droplets',
    img: '/assets/maps/map_assam_soil_moisture.png',
    granule: 'NASA NISAR L2 SME2 · 200 m EASE-Grid 2.0 · PROVISIONAL',
    title: 'Assam Brahmaputra Floodplain',
    sub: 'Assam, India · Real cloud-free L-band monsoon topsoil moisture & river basin saturation',
    desc: 'Maps cloud-free flood inundation and topsoil saturation during heavy monsoon storms.'
  }
};

const MCP_TOOLS = [
  { id: 'get_evidence_card', label: 'get_evidence_card', desc: 'Verified radar evidence card + map URL + provenance' },
  { id: 'list_aois', label: 'list_aois', desc: 'All configured pilot regions with live granule counts' },
  { id: 'get_catalog_summary', label: 'get_catalog_summary', desc: 'Indexed NASA/ISRO passes by AOI, band & maturity' },
  { id: 'get_zonal_stats', label: 'get_zonal_stats', desc: 'Neighbourhood-scale (~5 km) zonal statistics' },
  { id: 'get_granule_provenance', label: 'get_granule_provenance', desc: 'Exact NASA/ISRO granule IDs, track & CRID' },
  { id: 'get_rapid_events', label: 'get_rapid_events', desc: 'Active USGS PAGER orange/red 6-hour disaster triggers' }
];

const MCP_AOIS = [
  { id: 'mexico_city', label: 'Mexico City' },
  { id: 'delhi_ncr', label: 'Delhi NCR' },
  { id: 'assam_flood_2026', label: 'Assam Flood' },
  { id: 'venezuela_20260624', label: 'Venezuela Quake' },
  { id: 'aravalli_hr_rj', label: 'Aravalli Ridge' },
  { id: 'joshimath_badrinath', label: 'Joshimath' }
];

const state = {
  overview: { granules_count: 1692, aois_count: 6, runs_count: 9 },
  pulse: { committed_work_units: 1, biosphere_canopy: 0, cryosphere_water: 0, geohazard_crust: 1, humanity_infrastructure: 0 },
  cycle: { cycle_id: '2026-C01', land_area_km2_read: 21.65, land_area_km2_total: 600000.0, share_land_read_pct: 0.0036, active_birdies: 8, ladder: { candidate: 3, confirmed: 1 } },
  liveLoc: { place: 'Calculating live orbit...', detail: '747 km above Earth', lat: 27.7, lon: 85.3, utc: '--:--:--' },
  activeEvidence: 'mexico',
  radarScene: 'forest',
  axonMode: 'deployed',
  axonPart: 0,
  ambientMode: 'glance',
  ambientMission: 'himalayas',
  mcpCfgTab: 'claude',
  mcpTool: 'get_evidence_card',
  mcpAoi: 'mexico_city',
  verifyCard: null,
  cleanups: []
};

function clearCleanups() {
  while (state.cleanups.length) {
    try { state.cleanups.pop()(); } catch (_) {}
  }
}

async function fetchLiveData() {
  try {
    const [ov, pu, cy] = await Promise.all([
      fetch('/api/v1/overview').then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/v1/pulse').then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/v1/cycles/current').then(r => r.ok ? r.json() : null).catch(() => null)
    ]);
    if (ov) state.overview = ov;
    if (pu) state.pulse = pu;
    if (cy) state.cycle = cy;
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
  const norm = path === '/pulse' ? '/node' : (path === '/api' ? '/mcp' : path);
  document.querySelectorAll('#main-nav a[data-route]').forEach(a => {
    a.classList.toggle('active', a.getAttribute('data-route') === norm);
  });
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

function renderScreensaverStage() {
  const m = state.ambientMission;
  const cfg = AMBIENT_MISSIONS[m] || AMBIENT_MISSIONS.himalayas;
  const hideHud = state.ambientMode === 'zeroui';
  return `
    <div class="ss-stage" id="ss-stage">
      <div class="ss-toolbar">
        <div class="seg-bar dark">
          ${Object.entries(AMBIENT_MISSIONS).map(([key, item]) => `
            <button class="seg-btn ${m === key ? 'active' : ''}" data-amiss="${key}">${icon(item.ico, 'ico ico-sm')}<span>${item.label}</span></button>
          `).join('')}
        </div>
        <div class="btn-row">
          <div class="seg-bar dark">
            <button class="seg-btn ${state.ambientMode === 'zeroui' ? 'active' : ''}" data-amb="zeroui">Zero-UI</button>
            <button class="seg-btn ${state.ambientMode === 'glance' ? 'active' : ''}" data-amb="glance">Live Compute</button>
          </div>
          <button class="pill sm light" id="btn-fullscreen">${icon('maximize', 'ico ico-sm')}<span>Fullscreen</span></button>
        </div>
      </div>

      <div class="ss-viewport">
        <img class="ss-plate" id="ss-plate" src="${cfg.img}" alt="${cfg.title}" style="object-fit:contain;padding:24px 24px 88px;background:#05070a;animation:none;" />
        <div class="ss-vignette" style="background:linear-gradient(180deg, rgba(4,6,10,0.45) 0%, rgba(4,6,10,0) 24%, rgba(4,6,10,0) 72%, rgba(4,6,10,0.92) 100%);"></div>

        <div class="ss-caption ${hideHud ? 'hidden' : ''}" id="ss-caption" style="max-width:calc(100% - 56px);display:flex;justify-content:space-between;align-items:flex-end;gap:24px;right:28px;">
          <div>
            <div class="ss-clock">${icon('satellite', 'ico ico-sm')}<span id="ss-clock-txt">REAL NASA NISAR PASS · ${cfg.granule}</span></div>
            <div class="ss-title" id="ss-title">${cfg.title}</div>
            <div class="ss-sub" id="ss-sub">${cfg.sub}</div>
          </div>
          <div class="mono" id="ss-live-orbit" style="font-size:11.5px;color:rgba(255,255,255,0.68);text-align:right;flex-shrink:0;">
            LIVE ORBIT · 747 KM
          </div>
        </div>
      </div>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 1: OVERVIEW (/)
// ---------------------------------------------------------------------------
function renderHome() {
  const ov = state.overview;
  const ev = EVIDENCE_MAPS.find(e => e.id === state.activeEvidence) || EVIDENCE_MAPS[0];
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg',
      alt: 'NISAR orbiting Earth',
      kicker: 'OPEN PLANETARY RADAR OBSERVATORY',
      title: 'Watch the planet breathe, through every cloud.',
      lead: 'OpenNISAR turns idle screens into a shared planetary radar observatory — and gives everyone five clear Earth maps every 12 days.',
      actions: `
        <a href="/node" data-route="/node" class="pill light">${icon('globe', 'ico ico-sm')}<span>Explore ONR-NODE</span></a>
        <a href="/core" data-route="/core" class="pill ghost-dark">${icon('cpu', 'ico ico-sm')}<span>ONR-CORE Engine</span></a>
      `,
      dock: [
        { dot: true, lbl: 'WHERE NISAR IS RIGHT NOW', val: state.liveLoc.place, sub: '747 km above Earth · 26,900 km/h', id: 'rt-place', subId: 'rt-place-sub' },
        { lbl: 'LIVE ARCHIVE', val: `${(ov.granules_count || 1692).toLocaleString()} passes`, sub: `${ov.runs_count || 9} verified radar scans`, id: 'rt-arch', subId: 'rt-arch-sub' },
        { lbl: 'ENGINE SPEED', val: '1.24 sec', sub: 'Streams only your region' },
        { lbl: 'REPEAT CYCLE', val: 'Every 12 days', sub: '240 km swath · Day & night' }
      ]
    })}

    <!-- 01: ONR-CORE 5-LAYER BENTO -->
    <section class="paper-sec">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>01 /</b> OPEN-SOURCE ENGINE · ONR-CORE</div>
            <h2 class="display-lg">Five Earth maps. Seconds on any CPU.</h2>
          </div>
          <div class="btn-row">
            <a href="/core" data-route="/core" class="pill ink"><span>Benchmarks &amp; Specs</span>${icon('arrowRight', 'ico ico-sm')}</a>
            <a href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" class="pill"><span>Apache-2.0 GitHub</span>${icon('arrowUpRight', 'ico ico-sm')}</a>
          </div>
        </div>
        <div class="grid-5">
          ${LAYERS.map(l => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="card-icon">${icon(l.ico)}</span>
                <span class="card-meta">${l.res}</span>
              </div>
              <div class="card-title">${l.name}</div>
              <p class="muted">${l.desc}</p>
            </div>
          `).join('')}
        </div>
      </div>
    </section>

    <!-- 02: LIVE NASA RADAR EVIDENCE GALLERY -->
    <section class="cinema">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>02 /</b> VERIFIED 2026 NASA SCANS</div>
            <h2 class="display-lg">What the radar sees today.</h2>
          </div>
          <div class="seg-bar dark" id="ev-tabs">
            ${EVIDENCE_MAPS.map(e => `<button class="seg-btn ${e.id === ev.id ? 'active' : ''}" data-ev="${e.id}">${e.label}</button>`).join('')}
          </div>
        </div>
        <div class="map-stage">
          <div class="map-stage-img"><img id="ev-img" src="${ev.img}" alt="${ev.title}" /></div>
          <div class="map-stage-cap">
            <div style="max-width:680px;">
              <h3 id="ev-title" style="font-size:20px;font-weight:500;color:#fff;margin-bottom:4px;">${ev.title}</h3>
              <p id="ev-summary" class="muted">${ev.summary}</p>
            </div>
            <span id="ev-meta" class="mono" style="font-size:11.5px;color:#f09582;">${ev.meta}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 03: ONR-NODE LIVING SCREENSAVER PREVIEW -->
    <section class="white-sec">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>03 /</b> PLANETARY NETWORK · ONR-NODE</div>
            <h2 class="display-lg">Your idle screen, watching over Earth.</h2>
            <p class="lead" style="margin-top:10px;">When your computer sleeps, ONR-NODE sweeps a live 240 km orbital swath and quietly verifies a 5 km patch of Earth — pausing the instant you move your mouse.</p>
          </div>
          <a href="/node" data-route="/node" class="pill ink"><span>Missions &amp; Pulse Index</span>${icon('arrowRight', 'ico ico-sm')}</a>
        </div>
        ${renderScreensaverStage()}
      </div>
    </section>

    <!-- 04: INTERACTIVE DUAL-BAND SPATIAL LAB -->
    <section class="paper-sec">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>04 /</b> DUAL-BAND PHYSICS LAB</div>
            <h2 class="display-lg">How L-band &amp; S-band see through clouds.</h2>
          </div>
          <div class="seg-bar" id="radar-scene-tabs">
            <button class="seg-btn ${state.radarScene === 'forest' ? 'active' : ''}" data-rscene="forest">${icon('trees', 'ico ico-sm')}<span>Forest</span></button>
            <button class="seg-btn ${state.radarScene === 'flood' ? 'active' : ''}" data-rscene="flood">${icon('droplets', 'ico ico-sm')}<span>Flood</span></button>
            <button class="seg-btn ${state.radarScene === 'city' ? 'active' : ''}" data-rscene="city">${icon('building', 'ico ico-sm')}<span>Sinking City</span></button>
            <button class="seg-btn ${state.radarScene === 'quake' ? 'active' : ''}" data-rscene="quake">${icon('activity', 'ico ico-sm')}<span>Quake Fault</span></button>
          </div>
        </div>
        <div class="lab-shell">
          <div class="lab-canvas"><canvas id="radar-spatial"></canvas></div>
          <div class="lab-foot">
            <div class="lf-cell"><div class="lf-lbl">PHENOMENON</div><div class="lf-val accent" id="sf-mode">BIOSPHERE · CANOPY</div></div>
            <div class="lf-cell"><div class="lf-lbl">L-BAND (24 CM)</div><div class="lf-val" id="sf-lband">-7.4 dB · Ground Soil</div></div>
            <div class="lf-cell"><div class="lf-lbl">S-BAND (9 CM)</div><div class="lf-val" id="sf-sband">-11.8 dB · Leaf Canopy</div></div>
            <div class="lf-cell"><div class="lf-lbl">MEASURED SIGNAL</div><div class="lf-val accent" id="sf-sig">0% cloud loss</div></div>
          </div>
        </div>
      </div>
    </section>

    <!-- 05: ECOSYSTEM ENTRY STRIP -->
    <section class="white-sec">
      <div class="container container-tight">
        <div class="sec-head-stack">
          <div class="kicker"><b>05 /</b> EXPLORE OPENNISAR</div>
          <h2 class="display-md">One spacecraft. Four ways in.</h2>
        </div>
        <div class="grid-4">
          <a href="/node" data-route="/node" class="card interactive">
            <span class="card-icon">${icon('globe')}</span>
            <div class="card-title">ONR-NODE &amp; Pulse</div>
            <p class="muted">Idle-screen orbital screensaver, Biome Guilds, and 2-of-3 quorum verification.</p>
          </a>
          <a href="/core" data-route="/core" class="card interactive">
            <span class="card-icon">${icon('cpu')}</span>
            <div class="card-title">ONR-CORE Engine</div>
            <p class="muted">Apache-2.0 Rust physics engine streaming 5 radar layers in seconds under 100 MB RAM.</p>
          </a>
          <a href="/mission" data-route="/mission" class="card interactive">
            <span class="card-icon">${icon('satellite')}</span>
            <div class="card-title">NISAR Spacecraft</div>
            <p class="muted">Real NASA/ISRO flight hardware gallery, specs, and interactive axonometric CAD studio.</p>
          </a>
          <a href="/mcp" data-route="/mcp" class="card interactive">
            <span class="card-icon">${icon('sparkles')}</span>
            <div class="card-title">AI / MCP &amp; Pro</div>
            <p class="muted">Connect Claude, ChatGPT, or Cursor directly to PostGIS, or deploy 6-hour disaster feeds.</p>
          </a>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 2: ONR-NODE & PLANETARY PULSE (/node)
// ---------------------------------------------------------------------------
function renderNodePage() {
  const p = state.pulse;
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg',
      alt: 'NISAR orbital watch',
      kicker: 'ONR-NODE · PLANETARY SCREENSAVER & PULSE INDEX',
      title: 'Watch the planet breathe while your screen sleeps.',
      lead: 'Turn idle overnight hours into a living orbital screensaver that helps spot glacial floods, sinking cities, and deforestation — verified by 3 independent computers before any alert goes public.',
      actions: `
        <a href="#node-screensaver" class="pill light">${icon('play', 'ico ico-sm')}<span>Live Screensaver</span></a>
        <a href="#pulse-index" class="pill ghost-dark">${icon('activity', 'ico ico-sm')}<span>Planetary Pulse Index</span></a>
      `,
      dock: [
        { dot: true, lbl: 'HOW IT RUNS', val: 'Idle Screensaver', sub: 'Zero fan spin · Pauses on wake' },
        { lbl: 'PATCH SIZE', val: '5 km × 5 km', sub: 'Neighbourhood-scale H3-7 tiles' },
        { lbl: 'ACCURACY', val: '2-of-3 Quorum', sub: 'Cross-checked by 3 computers' },
        { lbl: 'RECOGNITION', val: 'Co-Discovery Credit', sub: 'Permanent public citations' }
      ]
    })}

    <section class="cinema" id="node-screensaver" style="border-top:1px solid var(--obsidian-rule);">
      <div class="container container-tight">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>01 /</b> LIVE SCREENSAVER PREVIEW</div>
            <h2 class="display-md">Silent when you sleep. Gone the instant you move.</h2>
          </div>
          <span class="mono muted" style="font-size:12px;">Click Fullscreen to test 100vh orbital mode</span>
        </div>
        ${renderScreensaverStage()}
      </div>
    </section>

    <section class="paper-sec">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>02 /</b> BIOME GUILDS</div>
          <h2 class="display-lg">Adopt a biome or your home district.</h2>
          <p class="lead" style="margin-top:10px;">Dedicate your idle compute cycles to a specific region. Every 12-day pass earns Guardian coverage and permanent Co-Discovery Citations whenever researchers or journalists export your tile.</p>
        </div>
        <div class="grid-2">
          ${Object.entries(AMBIENT_MISSIONS).map(([key, item]) => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="card-icon">${icon(item.ico)}</span>
                <span class="card-meta">${item.granule.split('·')[0].trim()}</span>
              </div>
              <div class="card-title">${item.title}</div>
              <p class="muted">${item.desc}</p>
              <div style="margin-top:auto;padding-top:8px;">
                <button class="pill sm" data-amiss="${key}" onclick="document.getElementById('node-screensaver').scrollIntoView({behavior:'smooth'})">Preview in Screensaver →</button>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    </section>

    <section class="cinema" id="pulse-index">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>03 /</b> PLANETARY PULSE INDEX · CYCLE ${state.cycle.cycle_id || '2026-C01'}</div>
            <h2 class="display-lg">Four planetary vital signs, verified by citizens.</h2>
          </div>
          <span class="status-badge" style="background:rgba(75,209,147,0.14);color:var(--ok-bright);">● ${(state.cycle.land_area_km2_read || 21.65).toFixed(1)} KM² READ · ${state.cycle.active_birdies || 8} BLIND BIRDIES · ${p.committed_work_units || 1} CONFIRMED</span>
        </div>

        <div class="vital-grid">
          <div class="vital-cell">
            <div class="card-meta">01 · BIOSPHERE &amp; CANOPY</div>
            <div style="font-size:28px;font-weight:600;color:#fff;margin-top:8px;">${p.biosphere_canopy ?? 0} <span class="muted" style="font-size:13px;">cells</span></div>
            <div class="vital-track"><div class="vital-fill ok" style="width:24%;"></div></div>
            <p class="muted" style="font-size:13px;">Illegal logging, quarry faces &amp; mangrove loss via L-band canopy scattering.</p>
          </div>
          <div class="vital-cell">
            <div class="card-meta">02 · CRYOSPHERE &amp; WATER</div>
            <div style="font-size:28px;font-weight:600;color:#fff;margin-top:8px;">${p.cryosphere_water ?? 0} <span class="muted" style="font-size:13px;">cells</span></div>
            <div class="vital-track"><div class="vital-fill ok" style="width:32%;"></div></div>
            <p class="muted" style="font-size:13px;">Glacial lake expansion, monsoon flooding &amp; topsoil moisture.</p>
          </div>
          <div class="vital-cell">
            <div class="card-meta">03 · GEOHAZARD &amp; CRUST</div>
            <div style="font-size:28px;font-weight:600;color:#fff;margin-top:8px;">${p.geohazard_crust ?? 1} <span class="muted" style="font-size:13px;">cell</span></div>
            <div class="vital-track"><div class="vital-fill" style="width:68%;"></div></div>
            <p class="muted" style="font-size:13px;">Millimeter-scale landslides, fault creep &amp; coseismic earthquake rupture.</p>
          </div>
          <div class="vital-cell">
            <div class="card-meta">04 · HUMANITY &amp; INFRASTRUCTURE</div>
            <div style="font-size:28px;font-weight:600;color:#fff;margin-top:8px;">${p.humanity_infrastructure ?? 0} <span class="muted" style="font-size:13px;">cells</span></div>
            <div class="vital-track"><div class="vital-fill" style="width:45%;"></div></div>
            <p class="muted" style="font-size:13px;">Sinking megacities, dam deformation &amp; persistent urban scatterers.</p>
          </div>
        </div>

        <div class="verify-box">
          <div class="verify-media"><img id="v-img" src="/assets/maps/map_assam_soil_moisture.png" alt="Live verification tile" /></div>
          <div class="verify-panel">
            <div>
              <div class="kicker" style="margin-bottom:8px;"><b id="v-kicker">LIVE POSTGIS VERIFICATION QUEUE</b></div>
              <h3 id="v-title" style="font-size:21px;font-weight:500;color:#fff;margin-bottom:8px;">Loading next 5 km tile...</h3>
              <p id="v-desc" class="muted">When 2 of 3 independent citizen nodes agree on an anomaly, it enters this 5-second human check to filter seasonal plowing or water reflections.</p>
              <div style="margin-top:18px;">
                <div class="mono muted" style="font-size:11px;" id="q-status">Checking live PostGIS queue...</div>
                <div class="q-bar">
                  <span class="q-seg ok"></span>
                  <span class="q-seg ok"></span>
                  <span class="q-seg" id="q-dot-3"></span>
                </div>
              </div>
            </div>
            <div class="btn-row">
              <button class="pill light" id="btn-verify-real">${icon('check', 'ico ico-sm')}<span>Confirm Real Change</span></button>
              <button class="pill ghost-dark" id="btn-verify-season">Seasonal / False Positive</button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec">
      <div class="container container-tight">
        <div class="sec-head-stack">
          <div class="kicker"><b>04 /</b> CONSENSUS ARCHITECTURE</div>
          <h2 class="display-md">How 2-of-3 quorum prevents bad alerts.</h2>
        </div>
        <div class="lab-shell">
          <div class="lab-canvas" style="height:260px;"><canvas id="node-network"></canvas></div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 3: ONR-CORE (/core)
// ---------------------------------------------------------------------------
function renderCorePage() {
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg',
      alt: 'ONR-CORE engine',
      kicker: 'ONR-CORE · APACHE-2.0 OPEN-SOURCE RUST ENGINE',
      title: 'Five radar layers. Zero 2.3 GB downloads.',
      lead: 'Built in pure Rust with windowed HTTP range reads. Stream only your exact region from NASA ASF or ISRO Bhoonidhi on an ordinary CPU in under 100 MB of memory.',
      actions: `
        <a href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" class="pill light">${icon('terminal', 'ico ico-sm')}<span>View on GitHub</span></a>
        <a href="#core-bench" class="pill ghost-dark">${icon('zap', 'ico ico-sm')}<span>2026 Benchmarks</span></a>
      `,
      dock: [
        { dot: true, lbl: 'LICENSE', val: 'Apache-2.0', sub: '100% open-source Rust' },
        { lbl: 'MEMORY FOOTPRINT', val: '< 100 MB RSS', sub: 'Runs on any 8-core CPU box' },
        { lbl: 'FASTEST LAYER', val: '1.24 sec', sub: 'Assam SME2 soil moisture' },
        { lbl: 'TEST SUITE', val: '18 / 18 Pass', sub: '0 clippy warnings' }
      ]
    })}

    <section class="white-sec">
      <div class="container container-tight">
        <div class="sec-head-stack">
          <div class="kicker"><b>01 /</b> STREAMING ARCHITECTURE</div>
          <h2 class="display-md">Windowed subsetting from orbit to PostGIS.</h2>
        </div>
        <div class="lab-shell">
          <div class="lab-canvas" style="height:240px;"><canvas id="core-pipeline"></canvas></div>
        </div>
      </div>
    </section>

    <section class="paper-sec" id="core-bench">
      <div class="container">
        <div class="spread">
          <div>
            <div class="kicker"><b>02 /</b> MEASURED 2026 BENCHMARKS</div>
            <h2 class="display-lg" style="margin-bottom:14px;">Up to 84× faster than full-granule downloads.</h2>
            <p class="lead" style="margin-bottom:24px;">Measured on live 2026 NASA NISAR Level-2 HDF5 granules (148 MB to 2.34 GB) over standard HTTPS range requests.</p>
            <div class="term-shell">
              <div class="term-head">
                <span>QUICKSTART CLI</span>
                <button class="pill sm ghost-dark" id="btn-copy-cli" style="padding:5px 11px;">${icon('copy', 'ico ico-sm')}<span>Copy</span></button>
              </div>
              <pre class="term-body" id="core-cli-code">opennisar check-auth
opennisar catalog --aoi mexico_city --product GUNW
opennisar run --aoi mexico_city --layer displacement --band L</pre>
            </div>
          </div>

          <div class="bench-list">
            ${BENCHMARKS.map(b => `
              <div class="bench-row">
                <div class="bench-top">
                  <span style="font-weight:500;color:var(--ink);">${b.name}</span>
                  <span class="mono" style="font-weight:600;color:${b.slow ? 'var(--ink-dim)' : 'var(--accent)'};">${b.time}</span>
                </div>
                <div class="bench-bar"><div class="bench-fill ${b.slow ? 'slow' : ''}" style="width:${b.pct}%;"></div></div>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    </section>

    <section class="white-sec">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>03 /</b> SIX VALIDATED PILOT REGIONS</div>
          <h2 class="display-lg">Full-frame cartographic radar outputs.</h2>
        </div>
        <div class="grid-3">
          ${EVIDENCE_MAPS.map(m => `
            <div class="map-card">
              <img src="${m.img}" alt="${m.title}" />
              <div class="map-card-body">
                <div class="card-meta" style="color:var(--accent);margin-bottom:6px;">${m.meta}</div>
                <div class="card-title" style="font-size:15.5px;margin-bottom:6px;">${m.title}</div>
                <p class="muted" style="font-size:13px;">${m.summary}</p>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 4: SPACECRAFT (/mission)
// ---------------------------------------------------------------------------
function renderMissionPage() {
  const realPhotos = [
    { img: '/assets/nasa_real/PIA26611.jpg', id: 'NASA / ISRO · PIA26611', title: 'GSLV-F16 Liftoff from Sriharikota (30 Jul 2025)', desc: 'NISAR launches aboard ISRO\'s GSLV-F16 into its 747 km Sun-synchronous polar orbit.' },
    { img: '/assets/nasa_real/PIA25865.jpg', id: 'NASA JPL · PIA25865', title: '12-Meter Gold-Plated Mesh Reflector Integration', desc: 'The largest radar antenna reflector NASA has ever flown, built to unfurl on a 9 m boom.' },
    { img: '/assets/nasa_real/PIA24539.jpg', id: 'ISRO SAC · PIA24539', title: 'ISRO S-Band Radar Electronics Arrival at JPL', desc: 'India\'s 3.20 GHz S-band radar payload delivered for integration with NASA\'s L-band instrument.' },
    { img: '/assets/nasa_real/PIA24138.jpg', id: 'NASA JPL · PIA24138', title: 'Integrated Radar Instrument Structure (RIS)', desc: 'Cleanroom assembly of the dual-band payload that scans a 240 km swath every 12 days.' }
  ];

  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg',
      alt: 'NISAR 12m gold reflector',
      kicker: 'THE NISAR SPACECRAFT · NASA JPL & ISRO',
      title: 'Two frequencies. One 12-meter golden umbrella.',
      lead: 'Launched 30 July 2025 aboard ISRO\'s GSLV-F16, NISAR is the first satellite in history to carry dual L-band and S-band SweepSAR radars — mapping all of Earth\'s land and ice every 12 days.',
      actions: `
        <a href="#spacecraft-cad" class="pill light">${icon('layers', 'ico ico-sm')}<span>Exploded CAD Studio</span></a>
        <a href="#spacecraft-specs" class="pill ghost-dark">${icon('database', 'ico ico-sm')}<span>Engineering Specs</span></a>
      `,
      dock: [
        { dot: true, lbl: 'LAUNCH DATE', val: '30 Jul 2025', sub: 'GSLV-F16 · SDSC SHAR, India' },
        { lbl: 'REFLECTOR', val: '12.0 m Mesh', sub: 'Gold-plated molybdenum wire' },
        { lbl: 'ORBIT', val: '747 km Polar', sub: '98.4° · 6 AM / 6 PM Sun-sync' },
        { lbl: 'DAILY OUTPUT', val: '~85 TB / day', sub: '100% open NASA & ISRO data' }
      ]
    })}

    <section class="paper-sec" id="spacecraft-cad">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>01 /</b> INTERACTIVE AXONOMETRIC CAD STUDIO</div>
            <h2 class="display-lg">Inspect every flight subsystem.</h2>
          </div>
          <div class="seg-bar">
            <button class="seg-btn ${state.axonMode === 'stowed' ? 'active' : ''}" data-axon="stowed">Stowed (Launch)</button>
            <button class="seg-btn ${state.axonMode === 'deployed' ? 'active' : ''}" data-axon="deployed">Deployed (Orbit)</button>
            <button class="seg-btn ${state.axonMode === 'exploded' ? 'active' : ''}" data-axon="exploded">Exploded CAD</button>
          </div>
        </div>

        <div class="lab-shell">
          <div class="lab-canvas" style="height:450px;"><canvas id="nisar-axon"></canvas></div>
          <div style="padding:22px 24px;border-top:1px solid var(--rule);background:var(--white);display:grid;grid-template-columns:minmax(0,1fr) auto;gap:24px;align-items:center;">
            <div>
              <div class="kicker" style="margin-bottom:6px;"><b id="ax-num">01 /</b> <span id="ax-partner">NASA JPL · REFLECTOR SUBSYSTEM</span></div>
              <h3 id="ax-title" style="font-size:20px;font-weight:500;color:var(--ink);margin-bottom:6px;">12-Meter Gold-Plated AstroMesh Reflector</h3>
              <p id="ax-desc" class="muted" style="max-width:680px;"></p>
            </div>
            <div class="btn-row" id="axon-parts" style="max-width:420px;justify-content:flex-end;">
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

    <section class="cinema">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>02 /</b> FLIGHT HARDWARE ARCHIVE</div>
          <h2 class="display-lg">Real NASA JPL &amp; ISRO photography.</h2>
        </div>
        <div class="grid-2">
          ${realPhotos.map(p => `
            <div class="plate-card">
              <img src="${p.img}" alt="${p.title}" />
              <div class="plate-card-body">
                <div class="card-meta" style="color:#f09582;margin-bottom:6px;">${p.id}</div>
                <div class="card-title" style="color:#fff;margin-bottom:6px;">${p.title}</div>
                <p class="muted" style="font-size:13.5px;">${p.desc}</p>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    </section>

    <section class="white-sec" id="spacecraft-specs">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>03 /</b> COMPLETE MISSION SPECIFICATIONS</div>
          <h2 class="display-lg">Verified engineering parameters.</h2>
        </div>
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr><th style="width:26%;">Subsystem</th><th style="width:37%;">Specification</th><th style="width:37%;">Operational Meaning</th></tr>
            </thead>
            <tbody>
              <tr><td><strong>Launch Vehicle &amp; Site</strong></td><td>ISRO GSLV-F16 (420.5 t, 4 m fairing) · SDSC SHAR</td><td>First GSLV flight to Sun-synchronous polar orbit (30 Jul 2025)</td></tr>
              <tr><td><strong>Spacecraft Mass &amp; Bus</strong></td><td>~2,392 kg wet mass · Modified ISRO I-3K bus</td><td>Three-axis stabilized, wrapped in gold Kapton MLI</td></tr>
              <tr><td><strong>Electrical Power</strong></td><td>5.0 – 6.5 kW via dual deployable GaAs arrays</td><td>Continuous dawn–dusk sunlight enables 24/7 scanning</td></tr>
              <tr><td><strong>Orbit Geometry</strong></td><td>747 km · 98.4° inclination · 99.8 min period</td><td>12-day exact repeat cycle (173 orbits/cycle) · 6 AM / 6 PM LTAN</td></tr>
              <tr><td><strong>NASA L-Band Radar</strong></td><td>1.257 GHz (24 cm) · 240 km SweepSAR swath</td><td>Penetrates canopy &amp; clouds for subsidence, biomass &amp; ice</td></tr>
              <tr><td><strong>ISRO S-Band Radar</strong></td><td>3.20 GHz (9 cm) · 240 km SweepSAR swath</td><td>2.5× higher phase sensitivity for crops, snow &amp; India urban areas</td></tr>
              <tr><td><strong>Ka-Band Downlink</strong></td><td>NASA: 4.0 Gbps · ISRO: 2.88 Gbps (9 Tbit SSR)</td><td>~26 Tb/day raw -> ~85 TB/day open L0–L2 science products</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 5: AI / MCP CONNECTOR HUB (/mcp)
// ---------------------------------------------------------------------------
function renderMcpPage() {
  const isLocal = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  const publicUrl = 'https://opennisar.org/mcp';
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_02_hardware_macro_1797593779584.jpg',
      alt: 'NISAR hardware macro',
      kicker: 'ONR-MCP · HOSTED REMOTE MCP CONNECTOR',
      title: 'Connect OpenNISAR to your AI assistant.',
      lead: 'One remote Streamable-HTTP endpoint backed live by PostGIS. Connect Claude, ChatGPT, Cursor, or Hermes in seconds — zero local Docker, zero API keys for public regions.',
      actions: `
        <a href="#mcp-connect" class="pill light">${icon('sparkles', 'ico ico-sm')}<span>Connect a Client</span></a>
        <a href="#mcp-playground" class="pill ghost-dark">${icon('terminal', 'ico ico-sm')}<span>Live Tool Explorer</span></a>
      `,
      dock: [
        { dot: true, lbl: 'REMOTE ENDPOINT', val: '/mcp', sub: 'Streamable HTTP · JSON-RPC 2.0' },
        { lbl: 'AUTHENTICATION', val: 'Open Read-Only', sub: 'Optional Bearer key for ONR-PRO' },
        { lbl: 'DISCOVERY', val: '/mcp/server-card', sub: '+ /.well-known/mcp.json' },
        { lbl: 'LIVE TOOLS', val: '6 Verified Tools', sub: 'Neighbourhood-scale (~5 km) only' }
      ]
    })}

    <!-- 01: CONNECTOR HUB (Full-width zero-clip terminal) -->
    <section class="paper-sec" id="mcp-connect">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>01 /</b> ONE-CLICK REMOTE CONNECTOR</div>
          <h2 class="display-lg">Add OpenNISAR to Claude, ChatGPT, Cursor, or Hermes.</h2>
          <p class="lead" style="margin-top:10px;">Use the hosted remote URL below or copy the ready-to-paste client configuration.</p>
        </div>

        <div class="endpoint-bar" style="margin-bottom:24px;">
          <div class="endpoint-url">
            <span class="status-badge">● READ-ONLY</span>
            <span>${publicUrl}</span>
            ${isLocal ? `<span class="muted" style="font-size:11.5px;">(local preview: ${window.location.origin}/mcp)</span>` : ''}
          </div>
          <div class="btn-row">
            <button class="pill sm ink" id="btn-copy-mcp">${icon('copy', 'ico ico-sm')}<span>Copy URL</span></button>
            <a href="/mcp/server-card" target="_blank" class="pill sm"><span>server-card</span>${icon('arrowUpRight', 'ico ico-sm')}</a>
            <a href="/.well-known/mcp.json" target="_blank" class="pill sm"><span>mcp.json</span>${icon('arrowUpRight', 'ico ico-sm')}</a>
          </div>
        </div>

        <div style="margin-bottom:16px;">
          <div class="seg-bar" id="mcp-cfg-tabs">
            <button class="seg-btn ${state.mcpCfgTab === 'claude' ? 'active' : ''}" data-mcfg="claude">Claude (Web / Desktop / Code)</button>
            <button class="seg-btn ${state.mcpCfgTab === 'chatgpt' ? 'active' : ''}" data-mcfg="chatgpt">ChatGPT / OpenAI Plugin</button>
            <button class="seg-btn ${state.mcpCfgTab === 'cursor' ? 'active' : ''}" data-mcfg="cursor">Cursor / Windsurf / VS Code</button>
            <button class="seg-btn ${state.mcpCfgTab === 'hermes' ? 'active' : ''}" data-mcfg="hermes">Grok / Hermes / HTTP</button>
          </div>
        </div>

        <div class="term-shell">
          <div class="term-head">
            <span id="mcp-cfg-label">CLAUDE (WEB / DESKTOP / CLAUDE CODE)</span>
            <button class="pill sm ghost-dark" id="btn-copy-cfg" style="padding:5px 12px;">${icon('copy', 'ico ico-sm')}<span>Copy Snippet</span></button>
          </div>
          <pre class="term-body" id="mcp-cfg-code"></pre>
        </div>
      </div>
    </section>

    <!-- 02: LIVE POSTGIS TOOL EXPLORER (Zero native <select>) -->
    <section class="white-sec" id="mcp-playground">
      <div class="container">
        <div class="sec-head">
          <div>
            <div class="kicker"><b>02 /</b> LIVE POSTGIS TOOL EXPLORER</div>
            <h2 class="display-lg">Run real JSON-RPC calls against live data.</h2>
          </div>
          <button class="pill ink" id="btn-run-tool">${icon('play', 'ico ico-sm')}<span>Execute POST /mcp</span></button>
        </div>

        <div style="display:flex;flex-direction:column;gap:14px;margin-bottom:24px;">
          <div>
            <div class="card-meta" style="margin-bottom:8px;">1. SELECT MCP TOOL</div>
            <div class="seg-bar" id="mcp-tool-tabs">
              ${MCP_TOOLS.map(t => `<button class="seg-btn ${state.mcpTool === t.id ? 'active' : ''}" data-mtool="${t.id}">${t.label}</button>`).join('')}
            </div>
          </div>
          <div>
            <div class="card-meta" style="margin-bottom:8px;">2. SELECT REGION (AOI)</div>
            <div class="seg-bar" id="mcp-aoi-tabs">
              ${MCP_AOIS.map(a => `<button class="seg-btn ${state.mcpAoi === a.id ? 'active' : ''}" data-maoi="${a.id}">${a.label}</button>`).join('')}
            </div>
          </div>
        </div>

        <div class="grid-2" style="align-items:start;">
          <div class="term-shell">
            <div class="term-head">
              <span id="mcp-req-label">POST /mcp · tools/call</span>
              <span id="mcp-latency" style="color:var(--ok-bright);">Ready</span>
            </div>
            <pre class="term-body" id="mcp-tool-out" style="max-height:460px;">Running live PostGIS query...</pre>
          </div>

          <div class="card" id="mcp-visual-card" style="padding:0;overflow:hidden;">
            <img id="mcp-card-img" src="/assets/maps/map_mexico_subsidence.png" alt="Live evidence map" style="width:100%;aspect-ratio:16/10;object-fit:contain;padding:8px;background:#05070a;" />
            <div style="padding:20px 22px;">
              <div class="card-meta" id="mcp-card-meta" style="color:var(--accent);margin-bottom:6px;">LIVE EVIDENCE CARD · PROVENANCE</div>
              <div class="card-title" id="mcp-card-title" style="margin-bottom:6px;">Mexico City Basin</div>
              <p class="muted" id="mcp-card-summary" style="font-size:13.5px;">Every MCP tool response returns neighbourhood-scale (~5 km) metrics with exact NASA/ISRO granule IDs, band, and CRID.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// PAGE 6: PRO & DISASTER AGENCIES (/pro)
// ---------------------------------------------------------------------------
function renderProPage() {
  return `
    ${renderHero({
      plate: '/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg',
      alt: 'NISAR reflector',
      kicker: 'ONR-PRO & RAPID RESPONSE',
      title: 'Open public facts. Dedicated intelligence.',
      lead: 'The core engine stays free and open source forever. Funded plans power 6-hour disaster briefings, custom region monitoring, and sovereign agency deployments.',
      actions: `
        <a href="#pro-plans" class="pill light">${icon('shield', 'ico ico-sm')}<span>Compare Plans</span></a>
        <a href="#pro-rapid" class="pill ghost-dark">${icon('clock', 'ico ico-sm')}<span>6-Hour Event Mode</span></a>
      `,
      dock: [
        { dot: true, lbl: 'OPEN COMMUNITY', val: '$0 Forever', sub: 'Apache-2.0 CLI + Public MCP' },
        { lbl: 'NEWSROOMS', val: '$49–99 / mo', sub: '10 custom regions + 6h alerts' },
        { lbl: 'INFRASTRUCTURE', val: '$499+ / mo', sub: '100+ corridors + dual-band SLA' },
        { lbl: 'GOVERNMENT', val: 'On-Prem Binary', sub: 'Sovereign + Bhoonidhi S-band' }
      ]
    })}

    <section class="paper-sec" id="pro-plans">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>01 /</b> TRANSPARENT PLANS</div>
          <h2 class="display-lg">Public facts stay free. Dedicated monitoring funds the network.</h2>
        </div>
        <div class="data-table-wrap">
          <table class="data-table">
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
              <tr><td><strong>ONR-CORE Engine &amp; CLI</strong></td><td><span class="tier-yes">✓ Apache-2.0</span></td><td><span class="tier-yes">✓ Included</span></td><td><span class="tier-yes">✓ Included</span></td><td><span class="tier-yes">✓ Air-gapped binary</span></td></tr>
              <tr><td><strong>Monitored Custom Regions</strong></td><td>6 public pilots</td><td>Up to 10 custom AOIs</td><td>Up to 100 corridors</td><td>Unlimited national / state</td></tr>
              <tr><td><strong>6-Hour Urgent Event Mode</strong></td><td><span class="tier-no">—</span></td><td><span class="tier-yes">✓ Event briefings</span></td><td><span class="tier-yes">✓ Webhook &amp; email</span></td><td><span class="tier-yes">✓ Dedicated PAGER trigger</span></td></tr>
              <tr><td><strong>Dual-Band L + S Cross-Check</strong></td><td>Bring own keys</td><td><span class="tier-yes">✓ Hosted L+S</span></td><td><span class="tier-yes">✓ Automated SLA</span></td><td><span class="tier-yes">✓ Direct Bhoonidhi feed</span></td></tr>
              <tr><td><strong>Deliverables &amp; Provenance</strong></td><td>Public MCP (100/day)</td><td>Dossiers, charts, Parquet</td><td>Authenticated MCP + API</td><td>On-prem PostGIS + audit log</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section class="cinema" id="pro-rapid">
      <div class="container">
        <div class="sec-head-stack">
          <div class="kicker"><b>02 /</b> ONR-RAPID · 6-HOUR DISASTER MODE</div>
          <h2 class="display-lg">Urgent earthquake &amp; flood maps before NASA deletes the 30-day archive.</h2>
          <p class="lead" style="margin-top:10px;">When USGS PAGER fires an orange or red alert, ONR-RAPID archives the 6-hour Urgent Response pass, emits first-response maps, and cleanly supersedes them once standard science products arrive.</p>
        </div>
        <div class="grid-2">
          <div class="plate-card">
            <img src="/assets/maps/map_venezuela_rupture.png" alt="Venezuela coseismic rupture" />
            <div class="plate-card-body">
              <div class="card-meta" style="color:#f09582;margin-bottom:6px;">EARTHQUAKE RESPONSE · VENEZUELA 2026</div>
              <div class="card-title" style="color:#fff;margin-bottom:6px;">&gt;26 cm fault rupture mapped in 8.07 seconds</div>
              <p class="muted" style="font-size:13.5px;">Combines interferometric phase with pixel offsets so rapid rupture zones stay measurable even where fine phase decorrelates.</p>
            </div>
          </div>
          <div class="plate-card">
            <img src="/assets/maps/map_assam_soil_moisture.png" alt="Assam monsoon flood and moisture" />
            <div class="plate-card-body">
              <div class="card-meta" style="color:#f09582;margin-bottom:6px;">FLOOD RESPONSE · ASSAM BRAHMAPUTRA</div>
              <div class="card-title" style="color:#fff;margin-bottom:6px;">Open water &amp; saturated soil through storm clouds</div>
              <p class="muted" style="font-size:13.5px;">Delivers cloud-free flood extent and moisture dossiers while optical satellites are blocked for days.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// INTERACTIVE CONTROLLER LOGIC
// ---------------------------------------------------------------------------
function startTelemetry() {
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
    const orbEl = document.getElementById('ss-live-orbit');
    if (orbEl) {
      const latS = latDeg >= 0 ? `${latDeg.toFixed(1)}°N` : `${(-latDeg).toFixed(1)}°S`;
      const lonS = lonDeg >= 0 ? `${lonDeg.toFixed(1)}°E` : `${(-lonDeg).toFixed(1)}°W`;
      orbEl.textContent = `${loc.place.toUpperCase()} · ${latS}, ${lonS} · ${utc} UTC`;
    }
  };
  tick();
  const id = setInterval(tick, 1000);
  state.cleanups.push(() => clearInterval(id));
}

function renderMcpConfig() {
  const el = document.getElementById('mcp-cfg-code');
  const lbl = document.getElementById('mcp-cfg-label');
  if (!el) return;
  const url = 'https://opennisar.org/mcp';
  const labels = {
    claude: 'CLAUDE (WEB / DESKTOP / CLAUDE CODE)',
    chatgpt: 'CHATGPT / OPENAI PLUGIN (.mcp.json)',
    cursor: 'CURSOR / WINDSURF / VS CODE (.cursor/mcp.json)',
    hermes: 'GROK / HERMES / DIRECT STREAMABLE-HTTP'
  };
  if (lbl) lbl.textContent = labels[state.mcpCfgTab] || labels.claude;
  const cfgs = {
    claude: `# Claude Code CLI
claude mcp add --transport http opennisar ${url}

# Claude Desktop / Claude.ai
# Settings → Connectors → Add Custom Connector
# Remote MCP URL: ${url}`,
    chatgpt: `{
  "mcpServers": {
    "opennisar": {
      "type": "streamable-http",
      "url": "${url}",
      "extensions": {
        "com.openai": { "auth": { "type": "none" } }
      }
    }
  }
}`,
    cursor: `{
  "mcpServers": {
    "opennisar": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "${url}"]
    }
  }
}`,
    hermes: `curl -sS -X POST ${url} \\
  -H "Content-Type: application/json" \\
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "get_evidence_card",
      "arguments": { "aoi_id": "mexico_city" }
    }
  }'`
  };
  el.textContent = cfgs[state.mcpCfgTab] || cfgs.claude;
}

async function runLiveMcpTool() {
  const out = document.getElementById('mcp-tool-out');
  const lat = document.getElementById('mcp-latency');
  const reqLbl = document.getElementById('mcp-req-label');
  if (!out) return;
  const tool = state.mcpTool || 'get_evidence_card';
  const aoi = state.mcpAoi || 'mexico_city';
  const args = (tool === 'list_aois' || tool === 'get_rapid_events') ? {} : { aoi_id: aoi };
  if (reqLbl) reqLbl.textContent = `POST /mcp · ${tool}(${JSON.stringify(args)})`;

  const t0 = performance.now();
  try {
    const res = await fetch('/mcp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: tool, arguments: args } })
    });
    const ms = Math.round(performance.now() - t0);
    const rpc = await res.json();
    if (lat) lat.textContent = `${res.status} OK · ${ms} ms`;
    const inner = rpc?.result?.content?.[0]?.text;
    const parsed = inner ? JSON.parse(inner) : rpc;
    out.textContent = JSON.stringify(parsed, null, 2);

    // Sync visual map card cleanly
    const ev = EVIDENCE_MAPS.find(e => e.aoiId === aoi) || EVIDENCE_MAPS[0];
    const imgEl = document.getElementById('mcp-card-img');
    const titleEl = document.getElementById('mcp-card-title');
    const sumEl = document.getElementById('mcp-card-summary');
    const metaEl = document.getElementById('mcp-card-meta');
    if (imgEl) imgEl.src = parsed.map_url || ev.img;
    if (titleEl) titleEl.textContent = parsed.title || ev.title;
    if (sumEl) sumEl.textContent = parsed.summary || ev.summary;
    if (metaEl) metaEl.textContent = parsed.provenance ? `BAND ${parsed.provenance.band || 'L'} · ${parsed.provenance.crid || 'NASA L2'} · ${parsed.provenance.maturity || 'VERIFIED'}` : ev.meta;
  } catch (e) {
    if (lat) lat.textContent = 'Error';
    out.textContent = 'MCP request failed: ' + e.message;
  }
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
    const ev = EVIDENCE_MAPS.find(e => e.aoiId === card.aoi_id) || EVIDENCE_MAPS[0];
    kEl.textContent = `LIVE POSTGIS TILE · ${card.work_unit_id.toUpperCase()} · H3 ${card.h3_index}`;
    tEl.textContent = cj.summary || `${card.aoi_id} — ${card.layer} anomaly flagged by 2 nodes`;
    dEl.textContent = `Agreed by ${(cj.agreeing_nodes || []).join(' & ')} · Band ${card.band} · Granule ${(card.granule_ids || [])[0] || 'NASA L2'}.`;
    if (imgEl) imgEl.src = ev.img;
    if (d3) d3.className = 'q-seg';
    if (stEl) stEl.textContent = '2 / 3 Nodes Agreed · Cast human check';
  } catch (_) {}
}

function wire(path) {
  // Screensaver mission & mode controls
  document.querySelectorAll('[data-amiss]').forEach(b => {
    b.addEventListener('click', () => {
      state.ambientMission = b.getAttribute('data-amiss');
      document.querySelectorAll('.ss-toolbar [data-amiss]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-amiss') === state.ambientMission);
      });
      const cfg = AMBIENT_MISSIONS[state.ambientMission];
      if (!cfg) return;
      const plate = document.getElementById('ss-plate');
      const title = document.getElementById('ss-title');
      const sub = document.getElementById('ss-sub');
      const clk = document.getElementById('ss-clock-txt');
      if (plate) { plate.src = cfg.img; plate.alt = cfg.title; }
      if (title) title.textContent = cfg.title;
      if (sub) sub.textContent = cfg.sub;
      if (clk) clk.textContent = `REAL NASA NISAR PASS · ${cfg.granule}`;
    });
  });

  document.querySelectorAll('[data-amb]').forEach(b => {
    b.addEventListener('click', () => {
      state.ambientMode = b.getAttribute('data-amb');
      document.querySelectorAll('[data-amb]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-amb') === state.ambientMode);
      });
      const cap = document.getElementById('ss-caption');
      const tile = document.getElementById('ss-tile');
      if (cap) cap.classList.toggle('hidden', state.ambientMode === 'zeroui');
      if (tile) tile.classList.toggle('hidden', state.ambientMode === 'zeroui');
    });
  });

  const fsBtn = document.getElementById('btn-fullscreen');
  if (fsBtn) {
    fsBtn.addEventListener('click', () => {
      const stage = document.getElementById('ss-stage');
      if (!stage) return;
      if (!document.fullscreenElement) stage.requestFullscreen?.();
      else document.exitFullscreen?.();
    });
  }

  // Evidence tabs on Home — update in-place with zero full-page re-render flicker
  document.querySelectorAll('#ev-tabs [data-ev]').forEach(b => {
    b.addEventListener('click', () => {
      state.activeEvidence = b.getAttribute('data-ev');
      document.querySelectorAll('#ev-tabs [data-ev]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-ev') === state.activeEvidence);
      });
      const ev = EVIDENCE_MAPS.find(e => e.id === state.activeEvidence) || EVIDENCE_MAPS[0];
      const img = document.getElementById('ev-img');
      const title = document.getElementById('ev-title');
      const sum = document.getElementById('ev-summary');
      const meta = document.getElementById('ev-meta');
      if (img) { img.src = ev.img; img.alt = ev.title; }
      if (title) title.textContent = ev.title;
      if (sum) sum.textContent = ev.summary;
      if (meta) meta.textContent = ev.meta;
    });
  });

  // Radar lab tabs
  document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(b => {
    b.addEventListener('click', () => {
      state.radarScene = b.getAttribute('data-rscene');
      document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-rscene') === state.radarScene);
      });
    });
  });

  // Axonometric CAD tabs
  document.querySelectorAll('[data-axon]').forEach(b => {
    b.addEventListener('click', () => {
      state.axonMode = b.getAttribute('data-axon');
      document.querySelectorAll('[data-axon]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-axon') === state.axonMode);
      });
    });
  });
  document.querySelectorAll('#axon-parts [data-part]').forEach(b => {
    b.addEventListener('click', () => {
      state.axonPart = Number(b.getAttribute('data-part'));
      document.querySelectorAll('#axon-parts [data-part]').forEach(x => {
        x.classList.toggle('active', Number(x.getAttribute('data-part')) === state.axonPart);
      });
    });
  });

  // MCP Connector & Tool Explorer controls
  document.querySelectorAll('#mcp-cfg-tabs [data-mcfg]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpCfgTab = b.getAttribute('data-mcfg');
      document.querySelectorAll('#mcp-cfg-tabs [data-mcfg]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-mcfg') === state.mcpCfgTab);
      });
      renderMcpConfig();
    });
  });

  document.querySelectorAll('#mcp-tool-tabs [data-mtool]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpTool = b.getAttribute('data-mtool');
      document.querySelectorAll('#mcp-tool-tabs [data-mtool]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-mtool') === state.mcpTool);
      });
      runLiveMcpTool();
    });
  });

  document.querySelectorAll('#mcp-aoi-tabs [data-maoi]').forEach(b => {
    b.addEventListener('click', () => {
      state.mcpAoi = b.getAttribute('data-maoi');
      document.querySelectorAll('#mcp-aoi-tabs [data-maoi]').forEach(x => {
        x.classList.toggle('active', x.getAttribute('data-maoi') === state.mcpAoi);
      });
      runLiveMcpTool();
    });
  });

  const runBtn = document.getElementById('btn-run-tool');
  if (runBtn) runBtn.addEventListener('click', runLiveMcpTool);

  const wireCopy = (btnId, getText) => {
    const btn = document.getElementById(btnId);
    if (!btn) return;
    btn.addEventListener('click', () => {
      navigator.clipboard?.writeText(getText());
      const orig = btn.innerHTML;
      btn.innerHTML = `${icon('check', 'ico ico-sm')}<span>Copied</span>`;
      setTimeout(() => { btn.innerHTML = orig; }, 1500);
    });
  };
  wireCopy('btn-copy-mcp', () => 'https://opennisar.org/mcp');
  wireCopy('btn-copy-cfg', () => document.getElementById('mcp-cfg-code')?.textContent || '');
  wireCopy('btn-copy-cli', () => document.getElementById('core-cli-code')?.textContent || '');

  // Live PostGIS Human Verify Vote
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
            body: JSON.stringify({ work_unit_id: state.verifyCard.work_unit_id, confirmed, note: confirmed ? 'Confirmed via web' : 'Marked seasonal via web' })
          });
        } catch (_) {}
      }
      if (d3) d3.className = 'q-seg ' + (confirmed ? 'ok' : 'accent');
      if (st) st.textContent = confirmed ? '3 / 3 Consensus · Committed to PostGIS (+1 Credit)' : 'Held for review · Excluded from alerts';
      setTimeout(loadLiveVerifyCard, 1600);
    };
    vReal.addEventListener('click', () => castVote(true));
    vSeason.addEventListener('click', () => castVote(false));
  }

  // Mount route-specific live canvases
  if (path === '/') {
    startTelemetry();
    state.cleanups.push(mountScreensaver(state));
    state.cleanups.push(mountRadarLab(state));
  } else if (path === '/node' || path === '/pulse') {
    startTelemetry();
    state.cleanups.push(mountScreensaver(state));
    state.cleanups.push(mountNodeNetwork());
    loadLiveVerifyCard();
  } else if (path === '/core') {
    state.cleanups.push(mountCorePipeline());
  } else if (path === '/mission') {
    state.cleanups.push(mountAxonometricCad(state));
  } else if (path === '/mcp' || path === '/api') {
    renderMcpConfig();
    runLiveMcpTool();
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
  else if (path === '/mcp' || path === '/api') app.innerHTML = renderMcpPage();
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
  await fetchLiveData();
  const archEl = document.getElementById('rt-arch');
  const archSub = document.getElementById('rt-arch-sub');
  if (archEl && state.overview.granules_count) archEl.textContent = `${state.overview.granules_count.toLocaleString()} passes`;
  if (archSub && state.overview.runs_count) archSub.textContent = `${state.overview.runs_count} verified radar scans`;
})();
