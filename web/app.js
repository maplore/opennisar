// OpenNISAR Editorial Web Observatory + ONR-CORE Showcase

const ICONS = {
  satellite: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M13 7 9 3 5 7l4 4"/><path d="m17 11 4 4-4 4-4-4"/><path d="m8 12 4 4 6-6-4-4Z"/><path d="m16 8 3-3"/><path d="M9 21a6 6 0 0 0-6-6"/></svg>`,
  globe: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8"/><path d="M12 3a13 13 0 0 0 0 18M12 3a13 13 0 0 1 0 18"/></svg>`,
  radar: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 12 19 5"/><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/></svg>`,
  zap: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z"/></svg>`,
  grid: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 2 8.5 5v10L12 22l-8.5-5V7L12 2Z"/><path d="M12 22V12M12 12 3.5 7M12 12l8.5-5"/></svg>`,
  layers: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 9 4.5-9 4.5-9-4.5L12 3Z"/><path d="m3 12 9 4.5 9-4.5"/><path d="m3 16.5 9 4.5 9-4.5"/></svg>`,
  activity: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12h4l3-7 5 14 3-7h5"/></svg>`,
  mountain: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m3 19 6.5-11 4.5 7 3-4.5L21 19H3Z"/></svg>`,
  droplet: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.7 6.3 10.1a7 7 0 1 0 11.4 0L12 2.7Z"/></svg>`,
  forest: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-5 7h3l-4 6h12l-4-6h3l-5-7Z"/><path d="M12 16v5"/></svg>`,
  city: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 21h18"/><path d="M5 21V7l6-3v17"/><path d="M11 21V11l8-3v13"/><path d="M8 10h.01M8 14h.01M15 13h.01M15 17h.01"/></svg>`,
  cpu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>`,
  shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 4 6v6c0 5 3.4 8.4 8 9.8 4.6-1.4 8-4.8 8-9.8V6l-8-3Z"/><path d="m9 12 2 2 4-4"/></svg>`,
  spark: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8"/></svg>`,
  terminal: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 5 4-5 4"/><path d="M12 16h7"/><rect x="2" y="4" width="20" height="16" rx="3"/></svg>`,
  arrow: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>`,
  clock: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>`,
  alert: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 2.7 17a2 2 0 0 0 1.7 3h15.2a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>`,
  check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m5 13 4 4L19 7"/></svg>`
};

const EVIDENCE_SETS = [
  {
    id: 'pilot',
    label: '6-Region Global Pilot',
    icon: 'globe',
    img: '/assets/validation/validation_pilot_6aoi.png',
    title: 'Six live regions scanned directly from NASA orbit archives',
    summary: 'Sinking ground in Mexico City, fault rupture over 26 cm in Venezuela, Himalayan slope tracking in Joshimath, ridge changes in the Aravallis, and monsoon soil moisture in Assam.',
    chips: ['6 Live Regions', 'Streamed in 1.2s–20.8s', 'All-Weather Radar']
  },
  {
    id: 'mexico',
    label: 'Mexico City Subsidence',
    icon: 'city',
    img: '/assets/validation/validation_mexico_city_iono.png',
    title: 'Separating real sinking ground from upper-atmosphere distortion',
    summary: 'Left: raw satellite reading tilted by space-weather interference. Middle: cleaned measurement isolating the true sinking basin (>2 cm/month). Right: the atmosphere layer we removed.',
    chips: ['3 Consecutive Passes', '15–17 mm Distortion Removed', '>2 cm/mo Sinking Zone']
  },
  {
    id: 'delhi',
    label: 'Delhi NCR Atmosphere Filter',
    icon: 'activity',
    img: '/assets/validation/validation_delhi_ncr_iono.png',
    title: 'Why removing upper-atmosphere noise matters over Indian cities',
    summary: 'Without atmospheric cleanup, space weather creates a fake 40 mm tilt across Delhi NCR. Turning ONR-CORE filtering on restores a clean view of real ground movement along the Yamuna.',
    chips: ['3 Consecutive Passes', '39.8 mm False Tilt Removed', '85–96% Clear Coverage']
  },
  {
    id: 'assam',
    label: 'Assam Monsoon Flood',
    icon: 'droplet',
    img: '/assets/validation/validation_assam_gcov_flood.png',
    title: 'Mapping both open floodwater and flooded farmland through monsoon clouds',
    summary: 'Comparing dry vs. monsoon passes over the braided Brahmaputra reveals 6.9% open floodwater (blue) and 9.0% flooded crops & vegetation (red) that optical satellites miss under cloud cover.',
    chips: ['6.9% Open Water', '9.0% Flooded Vegetation', 'Sees Through Clouds']
  }
];

const HOTSPOTS = [
  {
    id: 'mesh',
    num: '1',
    x: 54, y: 24,
    name: '12-Meter Gold Mesh Reflector',
    summary: 'An ultra-light drum antenna spun from gold-plated wire mesh — the largest radar reflector NASA has ever flown. It folds into a compact cylinder for launch and unfolds in orbit like an umbrella.',
    stat: '12 m diameter · Gold-plated molybdenum mesh'
  },
  {
    id: 'feed',
    num: '2',
    x: 42, y: 58,
    name: 'Dual-Band L + S Radar Feed',
    summary: 'Built jointly by NASA JPL (24 cm L-band) and ISRO SAC (9 cm S-band). Two wavelengths let the same satellite look both deep beneath forest canopies and closely at crops and urban roofs.',
    stat: 'L-band (24 cm) + S-band (9 cm) · SweepSAR'
  },
  {
    id: 'bus',
    num: '3',
    x: 68, y: 66,
    name: 'ISRO I-3K Spacecraft Bus',
    summary: 'Engineered in Bengaluru to power, steer, and cool the dual radar payload for years in sun-synchronous orbit, wrapped in multi-layer gold thermal blankets.',
    stat: '747 km orbit · 12-day global repeat'
  },
  {
    id: 'solar',
    num: '4',
    x: 24, y: 78,
    name: 'Dual Solar Wings',
    summary: 'Two high-efficiency solar arrays generate continuous power so the radar can keep scanning day and night — even on the dark side of Earth.',
    stat: 'Continuous all-weather day/night operation'
  }
];

const FIVE_LAYERS = [
  {
    icon: 'activity',
    tone: '',
    name: 'Ground Motion',
    res: '80 m grid',
    what: 'Measures subtle sinking, rising, or earthquake shifts down to a few millimeters.',
    example: 'Tracks sinking aquifers in Mexico City and urban subsidence in Delhi NCR.'
  },
  {
    icon: 'layers',
    tone: 'cyan',
    name: 'Surface Change',
    res: '20 m grid',
    what: 'Detects where the ground surface has been physically disturbed between satellite passes.',
    example: 'Flags new quarry excavation faces along the Aravalli hills.'
  },
  {
    icon: 'mountain',
    tone: 'rose',
    name: 'Quake & Landslide Shift',
    res: '80 m grid',
    what: 'Measures large, sudden ground jumps (tens of centimeters to meters) where fine signals saturate.',
    example: 'Captured >26 cm fault shift in Venezuela and steep Himalayan slopes.'
  },
  {
    icon: 'droplet',
    tone: 'cyan',
    name: 'Flood & Water Extent',
    res: '10–20 m grid',
    what: 'Separates smooth open floodwater from flooded crops and forests, right through storm clouds.',
    example: 'Mapped 6.9% open water + 9.0% flooded vegetation across Assam.'
  },
  {
    icon: 'forest',
    tone: 'emerald',
    name: 'Soil Moisture',
    res: '200 m grid · Provisional',
    what: 'Estimates how wet the topsoil is across agricultural basins and drought-prone regions.',
    example: 'Monitors monsoon soil saturation across the Brahmaputra plains.'
  }
];

const state = {
  overview: { granules_count: 1692, aois_count: 6, runs_count: 9, events_count: 0 },
  aois: [],
  pulse: null,
  activeEvidence: 'pilot',
  activeHotspot: 'mesh',
  threeCleanup: null
};

async function fetchInitialData() {
  try {
    const [ov, aois, pulse] = await Promise.all([
      fetch('/api/v1/overview').then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/v1/aois').then(r => r.ok ? r.json() : []).catch(() => []),
      fetch('/api/v1/pulse').then(r => r.ok ? r.json() : null).catch(() => null)
    ]);
    if (ov) state.overview = ov;
    if (Array.isArray(aois)) state.aois = aois;
    if (pulse) state.pulse = pulse;
  } catch (_) {}
}

function setActiveNav(path) {
  document.querySelectorAll('#main-nav a').forEach(a => {
    const r = a.getAttribute('data-route');
    a.classList.toggle('active', r === path);
  });
}

function renderHome() {
  const ov = state.overview;
  const ev = EVIDENCE_SETS.find(e => e.id === state.activeEvidence) || EVIDENCE_SETS[0];
  const hs = HOTSPOTS.find(h => h.id === state.activeHotspot) || HOTSPOTS[0];

  return `
    <section class="hero">
      <div class="hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="NISAR spacecraft orbiting Earth" />
        <div class="hero-scrim"></div>
      </div>

      <div class="hero-content">
        <div class="eyebrow">${ICONS.satellite}<span>OPEN PLANETARY RADAR OBSERVATORY</span></div>
        <h1 class="hero-title">The planet, measured to the millimeter.</h1>
        <p class="hero-sub">OpenNISAR turns raw NASA and ISRO dual-band satellite radar into five clear, verifiable Earth maps every 12 days — through clouds, smoke, and total darkness.</p>
        <div class="hero-actions">
          <a href="/core" data-route="/core" class="btn btn-primary">${ICONS.zap}<span>Explore ONR-CORE Engine</span>${ICONS.arrow}</a>
          <a href="/mission" data-route="/mission" class="btn btn-ghost">${ICONS.globe}<span>Inspect Spacecraft in 3D</span></a>
        </div>
      </div>

      <div class="dock">
        <div class="dock-inner">
          <div class="dock-cell">
            <span class="dock-icon">${ICONS.satellite}</span>
            <div>
              <div class="dock-label">Satellite Passes</div>
              <div class="dock-val">${(ov.granules_count || 1692).toLocaleString()}</div>
              <div class="dock-sub">Live NASA radar archive</div>
            </div>
          </div>
          <div class="dock-cell">
            <span class="dock-icon">${ICONS.globe}</span>
            <div>
              <div class="dock-label">Global Study Zones</div>
              <div class="dock-val">${ov.aois_count || 6}</div>
              <div class="dock-sub">Cities, quakes &amp; rivers</div>
            </div>
          </div>
          <div class="dock-cell">
            <span class="dock-icon">${ICONS.radar}</span>
            <div>
              <div class="dock-label">Live Radar Scans</div>
              <div class="dock-val gold">${ov.runs_count || 9}</div>
              <div class="dock-sub">Verified &amp; reproducible</div>
            </div>
          </div>
          <div class="dock-cell">
            <span class="dock-icon">${ICONS.zap}</span>
            <div>
              <div class="dock-label">Fastest Stream Read</div>
              <div class="dock-val emerald">1.2s</div>
              <div class="dock-sub">No 2 GB file downloads</div>
            </div>
          </div>
          <div class="dock-cell">
            <span class="dock-icon">${ICONS.grid}</span>
            <div>
              <div class="dock-label">Neighbourhood Grid</div>
              <div class="dock-val">~5 km</div>
              <div class="dock-sub">Regional scale · Privacy-safe</div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.radar}<span>LIVE SATELLITE EVIDENCE</span></div>
          <h2 class="section-title">See what the radar sees.</h2>
          <p class="section-lead">Real satellite measurements from six active regions — updated every 12 days, day or night, through any cloud cover.</p>
        </div>
        <a href="/core" data-route="/core" class="btn btn-ghost"><span>How ONR-CORE reads this</span>${ICONS.arrow}</a>
      </div>

      <div class="pill-tabs" id="evidence-tabs">
        ${EVIDENCE_SETS.map(e => `
          <button class="pill-tab ${e.id === ev.id ? 'active' : ''}" data-ev="${e.id}">
            ${ICONS[e.icon]}<span>${e.label}</span>
          </button>
        `).join('')}
      </div>

      <div class="evidence-frame">
        <div class="evidence-img-wrap">
          <img src="${ev.img}" alt="${ev.title}" id="ev-img" />
        </div>
        <div class="evidence-caption">
          <div>
            <h3>${ev.title}</h3>
            <p>${ev.summary}</p>
          </div>
          <div class="chip-row">
            ${ev.chips.map((c, idx) => `<span class="chip ${idx === 0 ? 'gold' : ''}">${c}</span>`).join('')}
          </div>
        </div>
      </div>
    </section>

    <hr class="divider" />

    <section class="section">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.cpu}<span>THE HERO ENGINE · ONR-CORE</span></div>
          <h2 class="section-title">Five Earth maps. One lightweight engine.</h2>
          <p class="section-lead">Instead of downloading giant gigabyte radar files, ONR-CORE streams only the exact region you care about — turning raw space data into clear maps in seconds on a normal computer.</p>
        </div>
        <a href="/core" data-route="/core" class="btn btn-primary">${ICONS.zap}<span>See Benchmarks &amp; Architecture</span>${ICONS.arrow}</a>
      </div>

      <div class="grid-5">
        ${FIVE_LAYERS.map(l => `
          <div class="card">
            <span class="card-icon ${l.tone}">${ICONS[l.icon]}</span>
            <h3>${l.name}</h3>
            <p>${l.what}</p>
            <div class="card-meta"><span>${l.res}</span><span>L+S Ready</span></div>
          </div>
        `).join('')}
      </div>
    </section>

    <hr class="divider" />

    <section class="section">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.spark}<span>INSIDE THE HARDWARE</span></div>
          <h2 class="section-title">Built to see through clouds and darkness.</h2>
          <p class="section-lead">Tap any numbered marker on the spacecraft to explore how the joint NASA–ISRO observatory works.</p>
        </div>
        <a href="/mission" data-route="/mission" class="btn btn-ghost"><span>Open Interactive 3D Lab</span>${ICONS.arrow}</a>
      </div>

      <div class="hotspot-stage">
        <img src="/assets/brand_plates/nisar_cinema_02_hardware_macro_1797593779584.jpg" alt="NISAR hardware closeup" />
        ${HOTSPOTS.map(h => `
          <button class="pin ${h.id === hs.id ? 'active' : ''}" style="left:${h.x}%;top:${h.y}%;" data-hs="${h.id}" aria-label="${h.name}">${h.num}</button>
        `).join('')}
      </div>

      <div class="hotspot-detail">
        <div>
          <div class="eyebrow" style="margin-bottom:6px;">${ICONS.satellite}<span>COMPONENT 0${hs.num}</span></div>
          <h3 style="font-size:20px;font-weight:500;margin-bottom:6px;">${hs.name}</h3>
          <p style="color:var(--text-muted);max-width:740px;font-size:14px;">${hs.summary}</p>
        </div>
        <span class="chip gold">${hs.stat}</span>
      </div>
    </section>

    <hr class="divider" />

    <section class="section">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.globe}<span>BUILT FOR EVERYONE</span></div>
          <h2 class="section-title">Four ways to plug into Earth's pulse.</h2>
        </div>
      </div>

      <div class="grid-4">
        <a href="/core" data-route="/core" class="card">
          <span class="card-icon">${ICONS.cpu}</span>
          <h3>ONR-CORE</h3>
          <p>Free, open-source radar engine for developers, researchers, and climate teams. Runs on a regular CPU in seconds.</p>
          <div class="card-meta"><span>Apache-2.0 Open Source</span><span>Explore →</span></div>
        </a>
        <a href="/node" data-route="/node" class="card">
          <span class="card-icon emerald">${ICONS.spark}</span>
          <h3>ONR-NODE</h3>
          <p>Turn your idle computer into a planetary radar screensaver. Help verify real changes and adopt your favourite biome.</p>
          <div class="card-meta"><span>Community Network</span><span>Explore →</span></div>
        </a>
        <a href="/mcp" data-route="/mcp" class="card">
          <span class="card-icon cyan">${ICONS.terminal}</span>
          <h3>ONR-MCP</h3>
          <p>Let AI assistants like Claude or ChatGPT ask live questions about sinking cities, floods, and ground change with source links.</p>
          <div class="card-meta"><span>Free Public Endpoint</span><span>Try Live →</span></div>
        </a>
        <a href="/pro" data-route="/pro" class="card">
          <span class="card-icon rose">${ICONS.shield}</span>
          <h3>ONR-PRO &amp; RAPID</h3>
          <p>6-hour earthquake and flood briefings, custom region monitoring, and sovereign deployment for newsrooms and agencies.</p>
          <div class="card-meta"><span>Newsrooms &amp; Agencies</span><span>Explore →</span></div>
        </a>
      </div>
    </section>
  `;
}

function renderCorePage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg" alt="NISAR dark studio hardware" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.cpu}<span>THE OPEN RADAR ENGINE · APACHE-2.0</span></div>
        <h1 class="hero-title" style="max-width:780px;">ONR-CORE</h1>
        <p class="hero-sub">The fast, open-source engine at the heart of OpenNISAR. It turns massive NASA and ISRO radar archives into five clear, verified Earth maps in seconds — without a supercomputer.</p>
        <div class="hero-actions">
          <a href="#benchmarks" class="btn btn-primary">${ICONS.zap}<span>View Real Benchmarks</span></a>
          <a href="/mcp" data-route="/mcp" class="btn btn-ghost">${ICONS.terminal}<span>Query Live via AI / API</span></a>
        </div>
      </div>
    </section>

    <section class="section section-tight">
      <div class="grid-4">
        <div class="card">
          <span class="card-icon">${ICONS.zap}</span>
          <div class="dock-val gold" style="font-size:32px;margin-bottom:6px;">1.24s</div>
          <h3>Fastest Live Read</h3>
          <p>Streams only the exact region you ask for, skipping 99.8% of unused satellite data.</p>
        </div>
        <div class="card">
          <span class="card-icon emerald">${ICONS.cpu}</span>
          <div class="dock-val emerald" style="font-size:32px;margin-bottom:6px;">&lt;100 MB</div>
          <h3>Tiny Memory Footprint</h3>
          <p>Written in compiled Rust. Runs smoothly on a modest laptop or single CPU server.</p>
        </div>
        <div class="card">
          <span class="card-icon cyan">${ICONS.clock}</span>
          <div class="dock-val" style="font-size:32px;margin-bottom:6px;">22.5 MB/s</div>
          <h3>Direct Cloud Speed</h3>
          <p>When a full satellite frame is needed, ONR-CORE downloads, crops, and cleans up automatically.</p>
        </div>
        <div class="card">
          <span class="card-icon">${ICONS.shield}</span>
          <div class="dock-val" style="font-size:32px;margin-bottom:6px;">17 / 17</div>
          <h3>Physics Checks Passing</h3>
          <p>Automated tests verify sign direction, gap handling, quality flags, and zero compiler warnings.</p>
        </div>
      </div>
    </section>

    <section class="section section-tight">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.layers}<span>HOW IT WORKS</span></div>
          <h2 class="section-title">From 85 TB in space to a clear answer in seconds.</h2>
          <p class="section-lead">Every satellite file is 1 to 2.4 gigabytes. ONR-CORE reads only the slice covering your city, river, or fault line — keeping full scientific accuracy at a fraction of the cost.</p>
        </div>
      </div>

      <div class="diagram-box">
        <svg viewBox="0 0 1120 210" fill="none" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="gGold" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#e4b566" stop-opacity="0.9"/>
              <stop offset="100%" stop-color="#67d4e8" stop-opacity="0.9"/>
            </linearGradient>
          </defs>
          <!-- Connectors -->
          <path d="M245 105 H295" stroke="url(#gGold)" stroke-width="2" stroke-dasharray="5 5"/>
          <path d="M535 105 H585" stroke="url(#gGold)" stroke-width="2" stroke-dasharray="5 5"/>
          <path d="M825 105 H875" stroke="url(#gGold)" stroke-width="2" stroke-dasharray="5 5"/>

          <!-- Box 1 -->
          <rect x="10" y="32" width="235" height="146" rx="16" fill="#10141c" stroke="rgba(255,255,255,0.12)"/>
          <text x="32" y="66" fill="#e4b566" font-family="JetBrains Mono" font-size="11">01 · ORBIT ARCHIVES</text>
          <text x="32" y="96" fill="#f3f5f8" font-family="Inter" font-size="17" font-weight="600">NASA &amp; ISRO Feeds</text>
          <text x="32" y="122" fill="#9aa4b2" font-family="Inter" font-size="13">L-band (24 cm) + S-band (9 cm)</text>
          <text x="32" y="142" fill="#9aa4b2" font-family="Inter" font-size="13">12-day global repeat cycle</text>

          <!-- Box 2 -->
          <rect x="295" y="32" width="240" height="146" rx="16" fill="#131822" stroke="rgba(228,181,102,0.45)"/>
          <text x="317" y="66" fill="#e4b566" font-family="JetBrains Mono" font-size="11">02 · SMART STREAMING</text>
          <text x="317" y="96" fill="#f3f5f8" font-family="Inter" font-size="17" font-weight="600">ONR-CORE Reader</text>
          <text x="317" y="122" fill="#9aa4b2" font-family="Inter" font-size="13">Reads only your region's bytes</text>
          <text x="317" y="142" fill="#52d198" font-family="JetBrains Mono" font-size="12">1.2s – 8.1s · No full download</text>

          <!-- Box 3 -->
          <rect x="585" y="32" width="240" height="146" rx="16" fill="#10141c" stroke="rgba(255,255,255,0.12)"/>
          <text x="607" y="66" fill="#67d4e8" font-family="JetBrains Mono" font-size="11">03 · PHYSICS &amp; CLEANUP</text>
          <text x="607" y="96" fill="#f3f5f8" font-family="Inter" font-size="17" font-weight="600">5 Clear Earth Maps</text>
          <text x="607" y="122" fill="#9aa4b2" font-family="Inter" font-size="13">Removes atmosphere distortion,</text>
          <text x="607" y="142" fill="#9aa4b2" font-family="Inter" font-size="13">masks bad pixels, keeps native grid</text>

          <!-- Box 4 -->
          <rect x="875" y="32" width="235" height="146" rx="16" fill="#10141c" stroke="rgba(255,255,255,0.12)"/>
          <text x="897" y="66" fill="#52d198" font-family="JetBrains Mono" font-size="11">04 · READY TO USE</text>
          <text x="897" y="96" fill="#f3f5f8" font-family="Inter" font-size="17" font-weight="600">Verified Outputs</text>
          <text x="897" y="122" fill="#9aa4b2" font-family="Inter" font-size="13">Maps, neighbourhood stats,</text>
          <text x="897" y="142" fill="#9aa4b2" font-family="Inter" font-size="13">AI assistant answers &amp; alerts</text>
        </svg>
      </div>
    </section>

    <section class="section section-tight" id="benchmarks">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.zap}<span>MEASURED BENCHMARKS</span></div>
          <h2 class="section-title">Real speed on live NASA satellite data.</h2>
          <p class="section-lead">Timed end-to-end on our single CPU server against live 150 MB – 2.34 GB NASA granules. Shorter bars are faster.</p>
        </div>
      </div>

      <div class="bench-panel">
        <div class="bench-row">
          <div>
            <div class="bench-name">Assam Soil Moisture</div>
            <div class="bench-sub">149 MB file → streamed 200 m slice</div>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width: 3%;"></div></div>
          <div class="bench-val">1.24 s</div>
        </div>
        <div class="bench-row">
          <div>
            <div class="bench-name">Joshimath–Badrinath Offsets</div>
            <div class="bench-sub">1.11 GB file → streamed 80 m Himalayan slice</div>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width: 4%;"></div></div>
          <div class="bench-val">1.46 s</div>
        </div>
        <div class="bench-row">
          <div>
            <div class="bench-name">Mexico City &amp; Delhi Ground Motion</div>
            <div class="bench-sub">2.34 GB file → streamed 80 m city slice</div>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width: 8%;"></div></div>
          <div class="bench-val">4.16 s</div>
        </div>
        <div class="bench-row">
          <div>
            <div class="bench-name">Venezuela Earthquake Rupture</div>
            <div class="bench-sub">2.34 GB file → streamed full coseismic corridor</div>
          </div>
          <div class="bar-track"><div class="bar-fill cyan" style="width: 14%;"></div></div>
          <div class="bench-val" style="color:var(--cyan);">8.07 s</div>
        </div>
        <div class="bench-row">
          <div>
            <div class="bench-name">Aravalli High-Res Change Map</div>
            <div class="bench-sub">2.34 GB file → streamed 20 m fine-detail slice</div>
          </div>
          <div class="bar-track"><div class="bar-fill cyan" style="width: 28%;"></div></div>
          <div class="bench-val" style="color:var(--cyan);">20.83 s</div>
        </div>
        <div class="bench-row">
          <div>
            <div class="bench-name" style="color:var(--text-muted);">Traditional Full-File Download</div>
            <div class="bench-sub">Downloading entire 2.34 GB granule before cropping</div>
          </div>
          <div class="bar-track"><div class="bar-fill dim" style="width: 100%;"></div></div>
          <div class="bench-val dim">~105 s</div>
        </div>
      </div>
    </section>

    <section class="section section-tight">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.layers}<span>FIVE SCIENTIFIC MAPS</span></div>
          <h2 class="section-title">What ONR-CORE produces for any region.</h2>
        </div>
      </div>

      <div class="grid-3">
        ${FIVE_LAYERS.map(l => `
          <div class="card">
            <span class="card-icon ${l.tone}">${ICONS[l.icon]}</span>
            <h3>${l.name}</h3>
            <p style="margin-bottom:10px;">${l.what}</p>
            <p style="font-size:13px;color:var(--text-dim);">${l.example}</p>
            <div class="card-meta"><span>${l.res}</span><span>Provenance Verified</span></div>
          </div>
        `).join('')}
        <div class="card" style="border-color:rgba(228,181,102,0.35);background:rgba(228,181,102,0.05);">
          <span class="card-icon">${ICONS.terminal}</span>
          <h3>One Command to Rebuild Any Region</h3>
          <p style="margin-bottom:14px;">Add any new region as a simple config file and run one command. Every output carries its exact NASA/ISRO source ID and accuracy bounds.</p>
          <div class="code-box" style="padding:12px 14px;font-size:12px;">
            <span class="c-gold">opennisar</span> run --aoi mexico_city --layer displacement
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderMissionPage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg" alt="NISAR 12 meter reflector" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.satellite}<span>THE NASA–ISRO OBSERVATORY</span></div>
        <h1 class="hero-title">Two radar bands. Every 12 days.</h1>
        <p class="hero-sub">NISAR is the first satellite to carry both L-band and S-band synthetic aperture radar on a single 12-meter reflector — scanning nearly all of Earth's land and ice twice every 12 days.</p>
      </div>
    </section>

    <section class="section section-tight">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.radar}<span>WHY TWO WAVELENGTHS MATTER</span></div>
          <h2 class="section-title">Deep canopy vision meets fine surface detail.</h2>
        </div>
      </div>

      <div class="diagram-box">
        <svg viewBox="0 0 1080 230" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="10" y="16" width="510" height="198" rx="16" fill="#10141c" stroke="rgba(228,181,102,0.38)"/>
          <text x="36" y="54" fill="#e4b566" font-family="JetBrains Mono" font-size="12">NASA JPL · L-BAND (24 CM WAVELENGTH)</text>
          <text x="36" y="84" fill="#f3f5f8" font-family="Inter" font-size="20" font-weight="600">Sees right through dense forest canopy</text>
          <path d="M36 128 Q66 102 96 128 T156 128 T216 128 T276 128 T336 128" stroke="#e4b566" stroke-width="2.5" fill="none"/>
          <text x="36" y="170" fill="#9aa4b2" font-family="Inter" font-size="14">Best for ground subsidence, earthquakes, forest biomass, flooded trees, and glaciers.</text>
          <text x="36" y="194" fill="#52d198" font-family="JetBrains Mono" font-size="12">LIVE NOW · 1,692 passes indexed</text>

          <rect x="560" y="16" width="510" height="198" rx="16" fill="#10141c" stroke="rgba(103,212,232,0.38)"/>
          <text x="586" y="54" fill="#67d4e8" font-family="JetBrains Mono" font-size="12">ISRO SAC · S-BAND (9 CM WAVELENGTH)</text>
          <text x="586" y="84" fill="#f3f5f8" font-family="Inter" font-size="20" font-weight="600">Reads fine crops, roofs &amp; snow</text>
          <path d="M586 128 Q598 110 610 128 T634 128 T658 128 T682 128 T706 128 T730 128 T754 128 T778 128" stroke="#67d4e8" stroke-width="2.2" fill="none"/>
          <text x="586" y="170" fill="#9aa4b2" font-family="Inter" font-size="14">2.5× more sensitive to small ground shifts over cities and ideal for agriculture over India.</text>
          <text x="586" y="194" fill="#e4b566" font-family="JetBrains Mono" font-size="12">PHASE 8 · Bhoonidhi API integration ready</text>
        </svg>
      </div>
    </section>

    <section class="section section-tight">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.globe}<span>INTERACTIVE 3D STUDIO</span></div>
          <h2 class="section-title">Inspect the deployed spacecraft.</h2>
          <p class="section-lead">Drag to orbit, scroll to zoom, or jump straight to any subsystem.</p>
        </div>
      </div>

      <div class="viewer-shell">
        <div class="viewer-bar">
          <span id="viewer-label">Full Deployed Spacecraft · 12 m Reflector + 9 m Boom + I-3K Bus</span>
          <span style="color:var(--gold);">Interactive WebGL</span>
        </div>
        <div class="viewer-canvas" id="three-mount"></div>
        <div class="viewer-controls">
          <button class="pill-tab active" data-cam="full">Full Spacecraft</button>
          <button class="pill-tab" data-cam="bus">01 · ISRO I-3K Bus</button>
          <button class="pill-tab" data-cam="feed">02 · L+S Radar Feed</button>
          <button class="pill-tab" data-cam="dish">03 · 12 m Mesh Reflector</button>
          <button class="pill-tab" data-cam="solar">04 · Solar Wings</button>
        </div>
      </div>
    </section>
  `;
}

function renderPulsePage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="Planetary Pulse" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.activity}<span>ONR-PULSE · LIVE HEALTH SCORES</span></div>
        <h1 class="hero-title">The Planetary Pulse Index.</h1>
        <p class="hero-sub">Four clear vital signs tracking how Earth's forests, water, crust, and cities are changing — verified by 3-node consensus before anything enters the public record.</p>
      </div>
    </section>

    <section class="section section-tight">
      <div class="grid-4">
        <div class="card">
          <span class="card-icon emerald">${ICONS.forest}</span>
          <h3>Forests &amp; Canopy</h3>
          <p>Detects illegal logging, mangrove loss, and forest recovery through cloud cover.</p>
          <div class="card-meta"><span>Biodiversity Corridors</span><span>Active</span></div>
        </div>
        <div class="card">
          <span class="card-icon cyan">${ICONS.droplet}</span>
          <h3>Water &amp; Ice</h3>
          <p>Tracks glacial lake expansion, monsoon flooding, and wetland loss.</p>
          <div class="card-meta"><span>Flood &amp; Glacier Watch</span><span>Active</span></div>
        </div>
        <div class="card">
          <span class="card-icon rose">${ICONS.mountain}</span>
          <h3>Crust &amp; Quakes</h3>
          <p>Maps slow landslides, fault creep, and earthquake shifts before failure strikes.</p>
          <div class="card-meta"><span>Geohazard Early Warning</span><span>Active</span></div>
        </div>
        <div class="card">
          <span class="card-icon">${ICONS.city}</span>
          <h3>Cities &amp; Ground</h3>
          <p>Spots sinking coastal megacities, aquifer depletion, and ground disturbance.</p>
          <div class="card-meta"><span>Urban Resilience</span><span>Active</span></div>
        </div>
      </div>
    </section>

    <section class="section section-tight">
      <div class="section-head">
        <div>
          <div class="eyebrow">${ICONS.globe}<span>ACTIVE STUDY ZONES</span></div>
          <h2 class="section-title">Six regions currently tracked live.</h2>
        </div>
      </div>
      <div class="grid-3">
        ${(state.aois.length ? state.aois : [
          { name: 'Mexico City Basin', region: 'Mexico', purpose: 'Tracking >2 cm/month urban sinking.' },
          { name: 'Delhi NCR', region: 'India', purpose: 'Monitoring groundwater subsidence & dual-band calibration.' },
          { name: 'Joshimath–Badrinath', region: 'Himalayas', purpose: 'Steep terrain landslide & slope stress test.' },
          { name: 'Aravalli Belt', region: 'Haryana / Rajasthan', purpose: 'Spotting surface disturbance & quarrying.' },
          { name: 'Northern Venezuela', region: 'South America', purpose: 'Mapping >26 cm June 2026 earthquake rupture.' },
          { name: 'Assam Brahmaputra', region: 'India', purpose: 'Monsoon flood water & soil moisture tracking.' }
        ]).map(a => `
          <div class="card">
            <span class="card-icon">${ICONS.radar}</span>
            <h3>${a.name || a.id}</h3>
            <p>${a.purpose || a.description || 'Active dual-band radar monitoring zone.'}</p>
            <div class="card-meta"><span>${a.region || 'Pilot Zone'}</span><span>~5 km grid</span></div>
          </div>
        `).join('')}
      </div>
    </section>
  `;
}

function renderNodePage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="ONR-NODE Screensaver" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.spark}<span>ONR-NODE · PLANETARY SCREENSAVER</span></div>
        <h1 class="hero-title">Watch the planet breathe while your screen sleeps.</h1>
        <p class="hero-sub">When your computer goes idle, ONR-NODE crunches tiny 5 km satellite radar tiles in the background and alerts you to help verify real discoveries in 5 seconds.</p>
        <div class="hero-actions">
          <a href="/core" data-route="/core" class="btn btn-primary">${ICONS.cpu}<span>Powered by ONR-CORE</span></a>
        </div>
      </div>
    </section>

    <section class="section section-tight">
      <div class="grid-3">
        <div class="card">
          <span class="card-icon">${ICONS.clock}</span>
          <h3>Idle Screensaver Compute</h3>
          <p>Runs gently only while your machine is idle, showing NISAR's live orbital path sweeping across a 3D Earth while zooming into the exact 5 km tile you are processing.</p>
        </div>
        <div class="card">
          <span class="card-icon emerald">${ICONS.check}</span>
          <h3>5-Second Visual Check</h3>
          <p>When your computer flags an unusual change, swipe through a quick before-and-after card to confirm real deforestation, flooding, or landslides — filtering out seasonal crops.</p>
        </div>
        <div class="card">
          <span class="card-icon cyan">${ICONS.shield}</span>
          <h3>3-Node Consensus &amp; Credits</h3>
          <p>Every tile is verified by 3 independent nodes before entering the public dataset. Contributors earn Biome Guardian badges and permanent co-discovery citations.</p>
        </div>
      </div>
    </section>
  `;
}

function renderMcpPage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg" alt="ONR-MCP API" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.terminal}<span>ONR-MCP · AI &amp; DEVELOPER API</span></div>
        <h1 class="hero-title">Ask Earth a question. Get a cited answer.</h1>
        <p class="hero-sub">Connect Claude, ChatGPT, Cursor, or your own apps directly to OpenNISAR's live satellite database. Every answer includes exact NASA/ISRO source IDs and accuracy limits.</p>
      </div>
    </section>

    <section class="section section-tight">
      <div class="grid-2">
        <div class="card">
          <span class="card-icon cyan">${ICONS.terminal}</span>
          <h3>Live Endpoint</h3>
          <p style="margin-bottom:14px;">Point any MCP-compatible AI assistant to our discovery URL:</p>
          <div class="code-box" style="margin-bottom:18px;">
            <span class="c-gold">GET</span> /.well-known/mcp.json<br/>
            <span class="c-gold">POST</span> /mcp
          </div>
          <button class="btn btn-primary" id="run-mcp-demo">${ICONS.zap}<span>Run Live Query Right Now</span></button>
        </div>

        <div class="card">
          <span class="card-icon">${ICONS.radar}</span>
          <h3>Live Response</h3>
          <pre class="code-box" id="mcp-out" style="min-height:175px;white-space:pre-wrap;">Click "Run Live Query Right Now" to fetch live regions and satellite counts from our database.</pre>
        </div>
      </div>
    </section>
  `;
}

function renderProPage() {
  return `
    <section class="page-hero">
      <div class="page-hero-bg">
        <img src="/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg" alt="ONR-PRO" />
        <div class="page-hero-scrim"></div>
      </div>
      <div class="page-hero-inner">
        <div class="eyebrow">${ICONS.shield}<span>ONR-PRO &amp; RAPID RESPONSE</span></div>
        <h1 class="hero-title">Public facts. Dedicated intelligence.</h1>
        <p class="hero-sub">The core engine and public observatory stay free forever. Funded tiers power 6-hour earthquake &amp; flood briefings, custom region monitoring, and sovereign agency deployments.</p>
      </div>
    </section>

    <section class="section section-tight">
      <div class="grid-4">
        <div class="card">
          <span class="card-icon emerald">${ICONS.globe}</span>
          <h3>Open Community</h3>
          <div class="dock-val" style="margin:10px 0;">$0</div>
          <p>Open-source ONR-CORE engine, public pilot maps, and free AI/MCP access for citizens and students.</p>
        </div>
        <div class="card">
          <span class="card-icon cyan">${ICONS.radar}</span>
          <h3>Journalist &amp; Researcher</h3>
          <div class="dock-val" style="margin:10px 0;">$49–99/mo</div>
          <p>Up to 10 custom regions, publication-ready charts &amp; source dossiers, plus 6-hour disaster briefings.</p>
        </div>
        <div class="card" style="border-color:rgba(228,181,102,0.45);">
          <span class="card-icon">${ICONS.alert}</span>
          <h3>Infrastructure &amp; Risk</h3>
          <div class="dock-val gold" style="margin:10px 0;">$499+/mo</div>
          <p>100+ monitored corridors, automated subsidence and flood alerts, dual-band verification, and API SLA.</p>
        </div>
        <div class="card">
          <span class="card-icon rose">${ICONS.shield}</span>
          <h3>Government &amp; Agencies</h3>
          <div class="dock-val" style="margin:10px 0;">Custom</div>
          <p>Self-hosted single binary on agency infrastructure, direct ISRO Bhoonidhi + NASA feeds, and 6-hour event mode.</p>
        </div>
      </div>
    </section>
  `;
}

async function mount3DViewer() {
  const mount = document.getElementById('three-mount');
  if (!mount) return;
  mount.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-muted);font-family:var(--mono);font-size:12px;">Loading 3D spacecraft model...</div>`;

  try {
    const THREE = await import('three');
    const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const { RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js');

    mount.innerHTML = '';
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x06080d);

    const camera = new THREE.PerspectiveCamera(42, mount.clientWidth / mount.clientHeight, 0.1, 200);
    camera.position.set(16, 9, 18);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(mount.clientWidth, mount.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.25;
    mount.appendChild(renderer.domElement);

    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    const sun = new THREE.DirectionalLight(0xfff5e4, 2.8);
    sun.position.set(18, 22, 16);
    scene.add(sun);

    const earthBounce = new THREE.DirectionalLight(0x5ea6ff, 1.1);
    earthBounce.position.set(-14, -12, -10);
    scene.add(earthBounce);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, 3.2, 0);

    const loader = new GLTFLoader();
    loader.load('/assets/blender/nisar_v7_web.glb', gltf => {
      const model = gltf.scene;
      scene.add(model);
    });

    const PRESETS = {
      full: { pos: [16, 9, 18], target: [0, 3.5, 0], label: 'Full Deployed Spacecraft · 12 m Reflector + 9 m Boom + I-3K Bus' },
      bus: { pos: [5.5, 1.8, 6.2], target: [0, 0.4, 0], label: 'ISRO I-3K Bus · Thermal MLI & Louvered Radiators' },
      feed: { pos: [4.2, 2.2, 5.2], target: [2.2, 0.4, 0], label: 'Horizontal RIS & Dual-Band L+S Radar Feed' },
      dish: { pos: [11, 12.5, 11], target: [0, 8.8, 0], label: '12-Meter Gold-Plated AstroMesh Drum Reflector' },
      solar: { pos: [12, 3.5, 12], target: [-2.5, 0.5, 2], label: 'Dual GaAs Solar Wings · All-Weather Power' }
    };

    document.querySelectorAll('[data-cam]').forEach(btn => {
      btn.addEventListener('click', () => {
        const key = btn.getAttribute('data-cam');
        const p = PRESETS[key];
        if (!p) return;
        document.querySelectorAll('[data-cam]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        camera.position.set(...p.pos);
        controls.target.set(...p.target);
        const lbl = document.getElementById('viewer-label');
        if (lbl) lbl.textContent = p.label;
      });
    });

    let rafId = 0;
    const animate = () => {
      rafId = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      if (!mount.clientWidth) return;
      camera.aspect = mount.clientWidth / mount.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(mount.clientWidth, mount.clientHeight);
    };
    window.addEventListener('resize', onResize);

    state.threeCleanup = () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('resize', onResize);
      renderer.dispose();
      pmrem.dispose();
    };
  } catch (err) {
    mount.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-muted);">3D preview unavailable in this browser.</div>`;
  }
}

function wireInteractions(path) {
  document.querySelectorAll('#evidence-tabs [data-ev]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.activeEvidence = btn.getAttribute('data-ev');
      renderRoute('/');
    });
  });

  document.querySelectorAll('.hotspot-stage [data-hs]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.activeHotspot = btn.getAttribute('data-hs');
      renderRoute('/');
    });
  });

  const mcpBtn = document.getElementById('run-mcp-demo');
  if (mcpBtn) {
    mcpBtn.addEventListener('click', async () => {
      const out = document.getElementById('mcp-out');
      out.textContent = 'Querying live OpenNISAR endpoint...';
      try {
        const res = await fetch('/mcp', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_catalog_summary', arguments: {} } })
        });
        const data = await res.json();
        out.textContent = JSON.stringify(data, null, 2);
      } catch (e) {
        out.textContent = 'Request failed: ' + e.message;
      }
    });
  }

  if (path === '/mission') {
    mount3DViewer();
  }
}

function renderRoute(rawPath) {
  if (state.threeCleanup) {
    state.threeCleanup();
    state.threeCleanup = null;
  }
  const path = rawPath === '' ? '/' : rawPath;
  setActiveNav(path);
  const app = document.getElementById('app');

  if (path === '/core') app.innerHTML = renderCorePage();
  else if (path === '/mission') app.innerHTML = renderMissionPage();
  else if (path === '/pulse') app.innerHTML = renderPulsePage();
  else if (path === '/node') app.innerHTML = renderNodePage();
  else if (path === '/mcp') app.innerHTML = renderMcpPage();
  else if (path === '/pro') app.innerHTML = renderProPage();
  else app.innerHTML = renderHome();

  wireInteractions(path);
}

document.addEventListener('click', e => {
  const link = e.target.closest('a[data-route]');
  if (!link) return;
  e.preventDefault();
  const next = link.getAttribute('data-route');
  if (window.location.pathname !== next) {
    window.history.pushState({}, '', next);
  }
  renderRoute(next);
  window.scrollTo({ top: 0, behavior: 'smooth' });
});

window.addEventListener('popstate', () => renderRoute(window.location.pathname));

(async function boot() {
  renderRoute(window.location.pathname);
  await fetchInitialData();
  if (window.location.pathname === '/' || window.location.pathname === '/pulse') {
    renderRoute(window.location.pathname);
  }
})();
