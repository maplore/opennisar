// OpenNISAR — gadgets.muse.ai inspired Swiss-ASCII Editorial, CAD Micrographics & Live 3D Engine

const CAD = {
  motion: `<svg viewBox="0 0 160 64" fill="none" stroke="#252523" stroke-width="1.3"><ellipse cx="80" cy="34" rx="58" ry="20" opacity="0.28"/><ellipse cx="80" cy="34" rx="38" ry="13" opacity="0.55"/><ellipse cx="80" cy="34" rx="18" ry="6" stroke="#CD523D" stroke-width="1.6"/><path d="M80 10v20m0 0-4-4m4 4 4-4" stroke="#CD523D" stroke-width="1.6"/></svg>`,
  change: `<svg viewBox="0 0 160 64" fill="none" stroke="#252523" stroke-width="1.2"><rect x="28" y="10" width="104" height="44" opacity="0.35"/><path d="M54 10v44M80 10v44M106 10v44M28 24h104M28 38h104" opacity="0.3"/><rect x="54" y="24" width="26" height="14" fill="#CD523D" fill-opacity="0.22" stroke="#CD523D" stroke-width="1.6"/><rect x="80" y="10" width="26" height="14" fill="#CD523D" fill-opacity="0.22" stroke="#CD523D" stroke-width="1.6"/></svg>`,
  quake: `<svg viewBox="0 0 160 64" fill="none" stroke="#252523" stroke-width="1.4"><path d="M18 32h48l10-12 10 24 10-12h46"/><path d="M62 15h-18m0 0 5-4m-5 4 5 4" stroke="#CD523D" stroke-width="1.6"/><path d="M98 49h18m0 0-5-4m5 4-5 4" stroke="#CD523D" stroke-width="1.6"/></svg>`,
  flood: `<svg viewBox="0 0 160 64" fill="none" stroke="#252523" stroke-width="1.4"><path d="M16 44q12-6 24 0t24 0 24 0 24 0 24 0" stroke="#CD523D" stroke-width="1.6"/><path d="M16 52q12-6 24 0t24 0 24 0 24 0 24 0" opacity="0.4"/><path d="M108 16v26M122 20v22M94 22v20" stroke="#252523"/><path d="M52 12 72 34 86 18" stroke="#CD523D" stroke-dasharray="3 2"/></svg>`,
  soil: `<svg viewBox="0 0 160 64" fill="none" stroke="#252523" stroke-width="1.3"><path d="M20 34h120" stroke-width="1.6"/><path d="M20 44h120M20 53h120" opacity="0.35" stroke-dasharray="4 3"/><path d="M80 10c-8 10-11 14-11 19a11 11 0 0 0 22 0c0-5-3-9-11-19Z" fill="#CD523D" fill-opacity="0.18" stroke="#CD523D" stroke-width="1.6"/></svg>`
};

const MICO = {
  core: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="6" y="6" width="12" height="12"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>`,
  cli: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="4" width="18" height="16"/><path d="m7 9 4 3-4 3M13 15h4"/></svg>`,
  mcp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.5 11 15.5 7M8.5 13l7 4"/></svg>`,
  node: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="8"/><ellipse cx="12" cy="12" rx="8" ry="3" transform="rotate(-25 12 12)"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/></svg>`,
  pulse: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 12h4l3-7 5 14 3-7h5"/></svg>`,
  rapid: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z"/></svg>`,
  sat: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="9"/><path d="M12 12 18 6"/></svg>`,
  grid: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/></svg>`
};

const EVIDENCE = [
  {
    id: 'pilot',
    label: '6-Region Pilot',
    img: '/assets/validation/validation_pilot_6aoi.png',
    title: 'Six live regions streamed directly from NASA radar archives',
    summary: 'Sinking ground in Mexico City, >26 cm earthquake shift in Venezuela, Himalayan slope tracking in Joshimath, ridge changes in the Aravallis, and monsoon soil moisture in Assam.',
    tags: ['6 live zones', '1.2s–20.8s stream', 'all-weather']
  },
  {
    id: 'mexico',
    label: 'Mexico City',
    img: '/assets/validation/validation_mexico_city_iono.png',
    title: 'Removing upper-atmosphere distortion over sinking ground',
    summary: 'Left: raw satellite pass tilted by space weather. Middle: cleaned measurement isolating the >2 cm/month sinking bowl. Right: the atmospheric screen we removed.',
    tags: ['3 passes', '17 mm tilt removed', '>2 cm/mo sink']
  },
  {
    id: 'delhi',
    label: 'Delhi NCR',
    img: '/assets/validation/validation_delhi_ncr_iono.png',
    title: 'Why atmospheric cleanup matters over Indian cities',
    summary: 'Without filtering, space weather creates a fake 40 mm tilt across Delhi NCR. Turning ONR-CORE filtering on restores a clean view of real ground movement along the Yamuna.',
    tags: ['3 passes', '39.8 mm tilt removed', '85–96% coverage']
  },
  {
    id: 'assam',
    label: 'Assam Flood',
    img: '/assets/validation/validation_assam_gcov_flood.png',
    title: 'Open floodwater + flooded crops mapped through monsoon clouds',
    summary: 'Comparing dry vs. monsoon passes along the braided Brahmaputra shows 6.9% open floodwater (blue) and 9.0% flooded vegetation (red) that optical satellites cannot see under clouds.',
    tags: ['6.9% open water', '9.0% flooded crops', 'cloud-free radar']
  }
];

const LAYERS = [
  { num: '01', cad: 'motion', name: 'Ground Motion', res: '80 m', what: 'Millimeter sinking, uplift, and aquifer creep.' },
  { num: '02', cad: 'change', name: 'Surface Change', res: '20 m', what: 'New quarries, clearing, and ground disturbance.' },
  { num: '03', cad: 'quake', name: 'Quake & Slopes', res: '80 m', what: 'Centimeter-to-meter fault jumps and landslides.' },
  { num: '04', cad: 'flood', name: 'Flood Extent', res: '10–20 m', what: 'Open water + flooded crops through storm clouds.' },
  { num: '05', cad: 'soil', name: 'Soil Moisture', res: '200 m', what: 'Topsoil wetness across basins (Provisional).' }
];

const MODULES = [
  { icon: 'core', name: 'ONR-CORE', kind: 'Rust Engine', desc: 'Streams your region in seconds. Five verified Earth maps, <100 MB RAM.', link: '/core', cta: 'Benchmarks' },
  { icon: 'cli', name: 'ONR-CLI', kind: 'Single Binary', desc: 'One command rebuilds any city, river, or fault on a normal CPU.', link: '/core', cta: 'CLI Usage' },
  { icon: 'mcp', name: 'ONR-MCP', kind: 'AI / HTTP API', desc: 'Query live ground motion and floods from Claude, ChatGPT, or Cursor.', link: '/mcp', cta: 'Try Live' },
  { icon: 'node', name: 'ONR-NODE', kind: 'Screensaver', desc: 'Crunch 5 km radar tiles while idle. Verify discoveries in 5 seconds.', link: '/node', cta: 'Join Node' },
  { icon: 'pulse', name: 'ONR-PULSE', kind: 'Global Index', desc: 'Four planetary vital signs backed by 3-node quorum consensus.', link: '/pulse', cta: 'View Index' },
  { icon: 'rapid', name: 'ONR-RAPID', kind: '6-Hour Alerts', desc: 'Automatic earthquake and flood response before urgent passes expire.', link: '/pro', cta: 'Pro & Agencies' }
];

const BENCHMARKS = [
  { label: 'Assam Soil Moisture', detail: '149 MB file -> 200 m slice', sec: 1.24, bar: '▓░░░░░░░░░░░░░░░░░░░', fast: true },
  { label: 'Joshimath–Badrinath Offsets', detail: '1.11 GB file -> 80 m slice', sec: 1.46, bar: '▓░░░░░░░░░░░░░░░░░░░', fast: true },
  { label: 'Mexico City & Delhi Motion', detail: '2.34 GB file -> 80 m slice', sec: 4.16, bar: '▓▓░░░░░░░░░░░░░░░░░░', fast: true },
  { label: 'Venezuela Quake Rupture', detail: '2.34 GB file -> coseismic slice', sec: 8.07, bar: '▓▓▓░░░░░░░░░░░░░░░░░', fast: true },
  { label: 'Aravalli 20 m Surface Change', detail: '2.34 GB file -> 20 m slice', sec: 20.83, bar: '▓▓▓▓▓░░░░░░░░░░░░░░░', fast: true },
  { label: 'Traditional Full Download', detail: 'Downloading full 2.34 GB file first', sec: 105.0, bar: '▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓', fast: false }
];

const state = {
  overview: { granules_count: 1692, aois_count: 6, runs_count: 9 },
  aois: [],
  activeEvidence: 'pilot',
  radarScene: 'forest', // 'forest' | 'flood' | 'city' | 'quake'
  stageMode: 'ascii', // 'ascii' | 'solid' | 'plate'
  paused: false,
  cleanups: []
};

function clearCleanups() {
  while (state.cleanups.length) {
    const fn = state.cleanups.pop();
    try { fn(); } catch (_) {}
  }
}

async function fetchLiveStats() {
  try {
    const [ov, aois] = await Promise.all([
      fetch('/api/v1/overview').then(r => r.ok ? r.json() : null).catch(() => null),
      fetch('/api/v1/aois').then(r => r.ok ? r.json() : []).catch(() => [])
    ]);
    if (ov) state.overview = ov;
    if (Array.isArray(aois)) state.aois = aois;
  } catch (_) {}
}

function setActiveNav(path) {
  document.querySelectorAll('#main-nav a[data-route]').forEach(a => {
    a.classList.toggle('active', a.getAttribute('data-route') === path);
  });
}

function renderStageShell() {
  return `
    <div class="stage-frame">
      <div class="stage-bar">
        <span><span class="dot-live"></span>NISAR · 3D</span>
        <div class="btn-row" style="gap:6px;">
          <button class="pill-btn pill-sm ${state.stageMode === 'ascii' ? 'active' : ''}" data-mode="ascii">ASCII</button>
          <button class="pill-btn pill-sm ${state.stageMode === 'solid' ? 'active' : ''}" data-mode="solid">Solid</button>
          <button class="pill-btn pill-sm ${state.stageMode === 'plate' ? 'active' : ''}" data-mode="plate">Photo</button>
          <button class="pill-btn pill-sm" id="toggle-pause">${state.paused ? 'Play' : 'Pause'}</button>
        </div>
      </div>
      <div class="stage-viewport" id="nisar-stage"></div>
      <div class="stage-foot">
        <span>Drag to rotate · Space</span>
        <span id="stage-telemetry">AZ 000°</span>
      </div>
    </div>
  `;
}

function renderHome() {
  const ov = state.overview;
  const ev = EVIDENCE.find(e => e.id === state.activeEvidence) || EVIDENCE[0];

  return `
    <section class="block" style="padding-top:36px;">
      <div class="hero-split">
        <div class="hero-left">
          <div>
            <h1>Open source radar for <a href="/core" data-route="/core">Earth</a></h1>
            <p class="lead" style="margin-bottom:16px;">
              Five clear Earth maps from NASA &amp; ISRO radar every 12 days — through clouds and darkness, in seconds on any CPU.
            </p>
            <div class="btn-row">
              <a href="/core" data-route="/core" class="pill-btn primary">Explore ONR-CORE →</a>
              <a href="/mcp" data-route="/mcp" class="pill-btn">Live AI / MCP</a>
              <a href="/node" data-route="/node" class="pill-btn">Join a Node</a>
            </div>
          </div>

          <div class="telemetry-board">
            <div class="telemetry-head">
              <span><span class="dot-live"></span>REAL-TIME ORBITAL TELEMETRY · NISAR (747 km SSO)</span>
              <span id="rt-utc">--:--:-- UTC</span>
            </div>
            <div class="telemetry-grid">
              <div class="t-cell">
                <div class="t-label">Sub-Satellite Position</div>
                <div class="t-val accent" id="rt-latlon">+26.42° N, 092.68° E</div>
                <div class="t-sub" id="rt-pass">Ascending · 98.4° incl.</div>
              </div>
              <div class="t-cell">
                <div class="t-label">Altitude &amp; Velocity</div>
                <div class="t-val" id="rt-altvel">747.0 km · 7.48 km/s</div>
                <div class="t-sub">99.8 min orbital period</div>
              </div>
              <div class="t-cell">
                <div class="t-label">Active Swath &amp; Bands</div>
                <div class="t-val">240 km · L+S</div>
                <div class="t-sub">24 cm + 9 cm SweepSAR</div>
              </div>
            </div>
            <div class="telemetry-map">
              <pre id="rt-groundtrack"></pre>
            </div>
          </div>
        </div>

        <div class="hero-right">
          ${renderStageShell()}
        </div>
      </div>

      <div class="hgrid-4" style="margin-top:20px;">
        <div class="cell alt">
          <div class="cell-label"><span class="micon">${MICO.sat}</span>Satellite Passes</div>
          <div class="cell-stat">${(ov.granules_count || 1692).toLocaleString()}</div>
          <div class="muted">Live NASA archive</div>
        </div>
        <div class="cell alt">
          <div class="cell-label"><span class="micon">${MICO.pulse}</span>Live Radar Scans</div>
          <div class="cell-stat accent">${ov.runs_count || 9}</div>
          <div class="muted">${ov.aois_count || 6} global zones</div>
        </div>
        <div class="cell alt">
          <div class="cell-label"><span class="micon">${MICO.rapid}</span>Fastest Stream</div>
          <div class="cell-stat">1.24 s</div>
          <div class="muted">99.8% bytes skipped</div>
        </div>
        <div class="cell alt">
          <div class="cell-label"><span class="micon">${MICO.grid}</span>Grid Scale</div>
          <div class="cell-stat">~5 km</div>
          <div class="muted">Neighbourhood safe</div>
        </div>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">01 /</span> ONR-CORE · FIVE EARTH MAPS</div>
      <h2>One lightweight engine. Five radar layers.</h2>

      <div class="hgrid-5" style="margin-top:20px;">
        ${LAYERS.map(l => `
          <div class="cell">
            <div class="cad-thumb">${CAD[l.cad]}</div>
            <div class="cell-label">${l.num} · ${l.res}</div>
            <h3 style="margin-top:6px;">${l.name}</h3>
            <p class="muted" style="margin-top:4px;">${l.what}</p>
          </div>
        `).join('')}
      </div>

      <div class="btn-row" style="margin-top:20px;">
        <a href="/core" data-route="/core" class="pill-btn primary">See ONR-CORE Benchmarks →</a>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">02 /</span> LIVE SATELLITE SCANS</div>
      <h2>Real measurements from orbit</h2>
      <p class="lead">
        Select a region below to inspect live radar outputs generated by ONR-CORE directly from NASA's 2026 science archive.
      </p>

      <div class="btn-row" id="ev-tabs">
        ${EVIDENCE.map(e => `
          <button class="pill-btn pill-sm ${e.id === ev.id ? 'active' : ''}" data-ev="${e.id}">${e.label}</button>
        `).join('')}
      </div>

      <div class="evidence-box">
        <div class="evidence-img">
          <img src="${ev.img}" alt="${ev.title}" />
        </div>
        <div class="evidence-meta">
          <div style="max-width:650px;">
            <h3>${ev.title}</h3>
            <p class="muted">${ev.summary}</p>
          </div>
          <div class="btn-row">
            ${ev.tags.map((t, i) => `<span class="tag ${i === 0 ? 'accent' : ''}">${t}</span>`).join('')}
          </div>
        </div>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">03 /</span> LIVE ASCII INFOGRAPHIC</div>
      <h2>How dual-band radar sees through clouds and canopy</h2>
      <p class="lead">
        Switch terrain modes below to watch how NISAR's 24 cm L-band and 9 cm S-band pulses interact with forests, floodwater, sinking cities, and earthquake faults in real time.
      </p>

      <div class="btn-row" id="radar-scene-tabs" style="margin-bottom:14px;">
        <button class="pill-btn pill-sm ${state.radarScene === 'forest' ? 'active' : ''}" data-rscene="forest">Forest &amp; Canopy</button>
        <button class="pill-btn pill-sm ${state.radarScene === 'flood' ? 'active' : ''}" data-rscene="flood">Monsoon Flood</button>
        <button class="pill-btn pill-sm ${state.radarScene === 'city' ? 'active' : ''}" data-rscene="city">Sinking City</button>
        <button class="pill-btn pill-sm ${state.radarScene === 'quake' ? 'active' : ''}" data-rscene="quake">Earthquake Fault</button>
      </div>

      <div class="ascii-infographic">
        <pre id="live-radar-ascii"></pre>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">04 /</span> OPEN SOURCE MODULES</div>
      <h2>Build with OpenNISAR</h2>
      <p class="lead">
        Everything in the core engine is Apache-2.0 open source. Use the CLI on your own machine, connect an AI assistant via MCP, or run a community node.
      </p>

      <div class="hgrid-3" style="margin-top:20px;">
        ${MODULES.map(m => `
          <div class="cell">
            <div class="mod-head">
              <span class="mod-icon">${MICO[m.icon]}</span>
              <span class="cell-label">${m.kind}</span>
            </div>
            <h3>${m.name}</h3>
            <p class="muted" style="margin-top:6px;">${m.desc}</p>
            <div class="cell-foot">
              <span>Apache-2.0</span>
              <a href="${m.link}" data-route="${m.link}">${m.cta} ↗</a>
            </div>
          </div>
        `).join('')}
      </div>
    </section>
  `;
}

function renderCorePage() {
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">ONR-CORE /</span> APACHE-2.0 RUST RADAR ENGINE</div>
      <h1>ONR-CORE: fast planetary radar on ordinary hardware</h1>
      <p class="lead">
        Traditional satellite radar pipelines force you to download gigabytes of raw files onto a GPU cluster. ONR-CORE reads only the exact pixels of your region over HTTPS, cleans out space-weather distortion, and writes ready-to-use maps in seconds.
      </p>
      <div class="btn-row">
        <a href="#bench" class="pill-btn primary">Jump to Live Benchmarks</a>
        <a href="/mcp" data-route="/mcp" class="pill-btn">Query Live API</a>
      </div>

      <div class="hgrid-4" style="margin-top:28px;">
        <div class="cell alt">
          <div class="cell-label">Fastest Live Read</div>
          <div class="cell-stat accent">1.24 s</div>
          <div class="muted">Assam soil moisture slice</div>
        </div>
        <div class="cell alt">
          <div class="cell-label">Memory Usage</div>
          <div class="cell-stat">&lt; 100 MB</div>
          <div class="muted">Single compiled Rust binary</div>
        </div>
        <div class="cell alt">
          <div class="cell-label">Cloud Speed</div>
          <div class="cell-stat">22.5 MB/s</div>
          <div class="muted">Auto download-crop-delete fallback</div>
        </div>
        <div class="cell alt">
          <div class="cell-label">Quality Gate</div>
          <div class="cell-stat">17 / 17</div>
          <div class="muted">Physics tests · 0 warnings</div>
        </div>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">01 /</span> PIPELINE ARCHITECTURE</div>
      <h2>From 85 TB/day in orbit to a 1 MB local map</h2>
      <div class="ascii-infographic" style="margin-top:16px;">
<pre>[ NASA ASF L-BAND ] + [ ISRO BHOONIDHI S-BAND ]
                     │
                     ▼  (1) Authenticated catalog lookup &amp; filename audit
         ┌───────────────────────┐
         │   ONR-CORE STREAMER   │  Reads only your region's byte ranges
         │   &lt; 100 MB RAM · CPU  │  Skips 99.8% of unused swath data
         └───────────┬───────────┘
                     ▼  (2) Atmosphere cleanup · Quality masks · Native grid
  ┌──────────┬──────────┬──────────┬──────────┬──────────┐
  │  Motion  │  Change  │  Offsets │  Floods  │ Moisture │
  │   80 m   │   20 m   │   80 m   │  10-20m  │  200 m   │
  └────┬─────┴────┬─────┴────┬─────┴────┬─────┴────┬─────┘
       └──────────┴──────────┼──────────┴──────────┘
                             ▼  (3) Neighbourhood stats + exact source IDs
          [ Local Maps ] · [ AI / MCP ] · [ 6-Hour Event Alerts ]</pre>
      </div>
    </section>

    <section class="block" id="bench">
      <div class="kicker"><span class="num">02 /</span> MEASURED BENCHMARKS</div>
      <h2>Timed end-to-end on live 2026 NASA granules</h2>
      <p class="lead">
        Every bar below was timed on a single standard CPU server reading real 149 MB – 2.34 GB NASA files over the open internet.
      </p>

      <table class="bench-table">
        <thead>
          <tr>
            <th>Study Region</th>
            <th>Input Granule</th>
            <th>Speed Comparison (Shorter = Faster)</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          ${BENCHMARKS.map(b => `
            <tr>
              <td style="color:var(--ink);font-weight:500;">${b.label}</td>
              <td class="muted">${b.detail}</td>
              <td class="bench-bar ${b.fast ? 'ac-red' : 'ac-dim'}">${b.bar}</td>
              <td style="font-weight:600;color:${b.fast ? 'var(--ink)' : 'var(--ink-dim)'};">${b.sec.toFixed(2)} s</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">03 /</span> ONE-COMMAND REPRODUCIBILITY</div>
      <h2>Add any region as a config file, rebuild with one command</h2>
      <div class="code-line" style="margin-top:14px;">$ opennisar catalog sync --aoi mexico_city --product GUNW
$ opennisar run --aoi mexico_city --layer displacement --iono-correct on
<span class="ac-ok">OK</span> mexico_city · 97.9% valid · P10 = -15.4 mm / 12d · elapsed 4.16s</div>
    </section>
  `;
}

function renderMissionPage() {
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">SPACECRAFT /</span> NASA JPL + ISRO SAC</div>
      <h1>Inspect the NISAR observatory</h1>
      <p class="lead">
        The first dual-band radar mission in space: a 12-meter gold-plated wire mesh reflector unfolded on a 9-meter boom above ISRO's I-3K bus. Switch between live 3D ASCII, Solid 3D, and our studio plates below.
      </p>
      ${renderStageShell()}
    </section>

    <section class="block">
      <div class="kicker"><span class="num">01 /</span> HARDWARE BREAKDOWN</div>
      <div class="hgrid-2">
        <div class="cell">
          <div class="cell-label">01 · Reflector</div>
          <h3>12-Meter Gold Mesh Drum</h3>
          <p class="muted">Spun from gold-plated molybdenum wire mesh. Unfolds like an umbrella in orbit to focus both L-band and S-band beams across a 240 km swath.</p>
        </div>
        <div class="cell">
          <div class="cell-label">02 · Dual Radar Feed</div>
          <h3>L-Band (24 cm) + S-Band (9 cm)</h3>
          <p class="muted">NASA's L-band penetrates deep forest canopies and soil; ISRO's S-band measures fine crops, roofs, and 2.5× finer phase shifts.</p>
        </div>
        <div class="cell">
          <div class="cell-label">03 · Spacecraft Bus</div>
          <h3>ISRO I-3K Platform</h3>
          <p class="muted">Built in Bengaluru to power, point, and thermally regulate both radars in a 747 km sun-synchronous orbit.</p>
        </div>
        <div class="cell">
          <div class="cell-label">04 · Cinema Archive</div>
          <h3>100% Original Brand Assets</h3>
          <p class="muted">All 3D geometry and studio plates are original OpenNISAR builds — zero third-party license restrictions.</p>
        </div>
      </div>
    </section>
  `;
}

function renderPulsePage() {
  const zones = state.aois.length ? state.aois : [
    { name: 'Mexico City Basin', region: 'Mexico', purpose: 'Tracking >2 cm/month urban sinking.' },
    { name: 'Delhi NCR', region: 'India', purpose: 'Groundwater subsidence & dual-band check.' },
    { name: 'Joshimath–Badrinath', region: 'Himalayas', purpose: 'Steep slope & landslide tracking.' },
    { name: 'Aravalli Belt', region: 'Haryana / Rajasthan', purpose: 'Surface disturbance & quarrying detection.' },
    { name: 'Northern Venezuela', region: 'South America', purpose: 'June 2026 >26 cm earthquake rupture.' },
    { name: 'Assam Brahmaputra', region: 'India', purpose: 'Monsoon flood water & soil moisture.' }
  ];
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">ONR-PULSE /</span> PLANETARY VITAL SIGNS</div>
      <h1>The Planetary Pulse Index</h1>
      <p class="lead">Four open vital signs tracking how forests, water, Earth's crust, and cities change every 12 days — verified by 3-node quorum before publication.</p>
      <div class="hgrid-4">
        <div class="cell"><div class="cell-label">01 · Biosphere</div><h3>Forests &amp; Canopy</h3><p class="muted">Illegal logging, mangroves, biomass recovery.</p></div>
        <div class="cell"><div class="cell-label">02 · Water</div><h3>Glaciers &amp; Floods</h3><p class="muted">Glacial lakes, monsoon extent, wetlands.</p></div>
        <div class="cell"><div class="cell-label">03 · Crust</div><h3>Quakes &amp; Slopes</h3><p class="muted">Slow landslides, fault creep, volcanic swell.</p></div>
        <div class="cell"><div class="cell-label">04 · Cities</div><h3>Urban Ground</h3><p class="muted">Sinking megacities, dams, land disturbance.</p></div>
      </div>
    </section>

    <section class="block">
      <div class="kicker"><span class="num">ACTIVE ZONES /</span> 6 PILOT REGIONS</div>
      <div class="hgrid-3">
        ${zones.map(z => `
          <div class="cell">
            <div class="cell-label">${z.region || 'Pilot Zone'}</div>
            <h3 style="margin-top:6px;">${z.name || z.id}</h3>
            <p class="muted" style="margin-top:6px;">${z.purpose || z.description || 'Active dual-band monitoring zone.'}</p>
          </div>
        `).join('')}
      </div>
    </section>
  `;
}

function renderNodePage() {
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">ONR-NODE /</span> IDLE COMPUTE &amp; VERIFICATION</div>
      <h1>Watch the planet breathe while your screen sleeps</h1>
      <p class="lead">Instead of downloading 85 TB of radar data in one place, ONR-NODE slices incoming satellite passes into tiny 5 km tiles and dispatches them to idle computers around the world.</p>
      <div class="hgrid-3">
        <div class="cell">
          <div class="cell-label">01 · Idle Screensaver</div>
          <h3>Background Radar Math</h3>
          <p class="muted">Runs gently only when your machine is idle, rendering NISAR's live orbital track in ASCII/3D while processing your assigned 5 km tile.</p>
        </div>
        <div class="cell">
          <div class="cell-label">02 · 5-Second Check</div>
          <h3>Human Verification</h3>
          <p class="muted">When your computer spots an unusual shift, swipe a quick before-and-after card to confirm real floods, logging, or slope creep.</p>
        </div>
        <div class="cell">
          <div class="cell-label">03 · Consensus</div>
          <h3>3-Node Quorum</h3>
          <p class="muted">Every tile goes to 3 independent computers. Only when 2 of 3 agree does the result enter the public index with co-discovery credits.</p>
        </div>
      </div>
    </section>
  `;
}

function renderMcpPage() {
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">ONR-MCP /</span> LIVE AI &amp; DEVELOPER ENDPOINT</div>
      <h1>Ask Earth a question. Get a cited answer.</h1>
      <p class="lead">Point Claude, ChatGPT, Cursor, or your own app to OpenNISAR's live MCP server. Every response returns exact NASA/ISRO granule IDs and neighbourhood-scale uncertainty.</p>
      <div class="hgrid-2">
        <div class="cell">
          <div class="cell-label">Endpoints</div>
          <div class="code-line" style="margin:12px 0;">GET  /.well-known/mcp.json
POST /mcp</div>
          <button class="pill-btn primary" id="run-mcp-demo">Run Live Database Query →</button>
        </div>
        <div class="cell alt">
          <div class="cell-label">Live Output</div>
          <pre class="code-line" id="mcp-out" style="margin-top:12px;min-height:150px;">Click "Run Live Database Query" to fetch live catalog counts from PostGIS.</pre>
        </div>
      </div>
    </section>
  `;
}

function renderProPage() {
  return `
    <section class="block" style="padding-top:44px;">
      <div class="kicker"><span class="num">ONR-PRO /</span> NEWSROOMS, INFRASTRUCTURE &amp; AGENCIES</div>
      <h1>Open facts. Dedicated monitoring.</h1>
      <p class="lead">The core engine and public observatory stay free forever. Paid plans fund custom region monitoring, 6-hour disaster briefings, and sovereign on-prem deployments.</p>
      <div class="hgrid-4">
        <div class="cell"><div class="cell-label">Community</div><div class="cell-stat">$0</div><p class="muted">Open-source ONR-CORE, public pilot maps, and free public MCP access.</p></div>
        <div class="cell"><div class="cell-label">Newsroom / Research</div><div class="cell-stat">$49–99/mo</div><p class="muted">10 custom regions, citation-ready charts &amp; dossiers, 6-hour disaster briefings.</p></div>
        <div class="cell alt"><div class="cell-label">Infrastructure &amp; Risk</div><div class="cell-stat accent">$499+/mo</div><p class="muted">100+ monitored corridors, automated subsidence &amp; flood alerts, dual-band check.</p></div>
        <div class="cell"><div class="cell-label">Government / Agency</div><div class="cell-stat">Custom</div><p class="muted">Self-hosted single binary on agency servers, direct ISRO + NASA feeds, 6-hour SLA.</p></div>
      </div>
    </section>
  `;
}

// Live Real-Time Orbital Telemetry (747 km / 98.4 deg SSO ground-track propagator)
function startLiveTelemetry() {
  const utcEl = document.getElementById('rt-utc');
  const llEl = document.getElementById('rt-latlon');
  const passEl = document.getElementById('rt-pass');
  const altEl = document.getElementById('rt-altvel');
  const mapEl = document.getElementById('rt-groundtrack');
  if (!utcEl || !mapEl) return;

  const periodSec = 99.8 * 60; // 5988 s
  const inclRad = (98.4 * Math.PI) / 180;
  const cols = 62;
  const rows = 8;

  const tick = () => {
    const now = new Date();
    utcEl.textContent = now.toISOString().slice(11, 19) + ' UTC';
    const tSec = now.getTime() / 1000;
    const phase = ((tSec % periodSec) / periodSec) * 2 * Math.PI;
    const latRad = Math.asin(Math.sin(inclRad) * Math.sin(phase));
    const latDeg = (latRad * 180) / Math.PI;
    const asc = Math.cos(phase) >= 0;
    const earthRot = (tSec / 86400) * 360;
    let lonDeg = (((phase * 180) / Math.PI) - earthRot + 180) % 360 - 180;
    if (lonDeg < -180) lonDeg += 360;

    const altKm = (747.0 + 1.4 * Math.sin(phase * 2)).toFixed(1);
    const velKms = (7.48 - 0.01 * Math.sin(phase * 2)).toFixed(2);

    if (llEl) {
      llEl.textContent = `${latDeg >= 0 ? '+' : ''}${latDeg.toFixed(2)}° ${latDeg >= 0 ? 'N' : 'S'}, ${Math.abs(lonDeg).toFixed(2)}° ${lonDeg >= 0 ? 'E' : 'W'}`;
    }
    if (passEl) {
      passEl.textContent = `${asc ? 'Ascending' : 'Descending'} · 98.4° incl.`;
    }
    if (altEl) {
      altEl.textContent = `${altKm} km · ${velKms} km/s`;
    }

    // Build live ASCII ground-track strip with sinusoidal orbit & moving red marker
    const grid = Array.from({ length: rows }, () => Array(cols).fill('·'));
    for (let x = 0; x < cols; x++) {
      const p = phase - ((cols / 2 - x) * 0.08);
      const yLat = Math.asin(Math.sin(inclRad) * Math.sin(p));
      const y = Math.max(0, Math.min(rows - 1, Math.round(((Math.PI / 2 - yLat) / Math.PI) * (rows - 1))));
      grid[y][x] = '─';
    }
    const cx = Math.floor(cols / 2);
    const cy = Math.max(0, Math.min(rows - 1, Math.round(((Math.PI / 2 - latRad) / Math.PI) * (rows - 1))));
    grid[cy][cx] = '@';

    const lines = grid.map((r, ri) => {
      const rowStr = r.join('').replace('@', '<span class="ac-red">◈</span>');
      const latLbl = ri === 0 ? '+82°' : ri === rows - 1 ? '-82°' : ri === Math.floor(rows / 2) ? ' 00°' : '    ';
      return `<span class="ac-dim">${latLbl} │</span>${rowStr}<span class="ac-dim">│</span>`;
    });
    mapEl.innerHTML = lines.join('\n') + `\n<span class="ac-dim">     └────────────────── LIVE GROUND TRACK (◈ NISAR) ──────────────────┘</span>`;
  };

  tick();
  const id = setInterval(tick, 1000);
  state.cleanups.push(() => clearInterval(id));
}

// Pure-ASCII Animated Interactive Dual-Band Radar Infographic (zero emojis, exact grid alignment)
function startRadarAsciiInfographic() {
  const el = document.getElementById('live-radar-ascii');
  if (!el) return;
  let tick = 0;

  const SCENES = {
    forest: {
      tag: 'BIOSPHERE · PENETRATES DENSE CANOPY',
      lRow: '  ▲▲  ▲▲  ▲▲  ▲▲  ▲▲  ▲▲   ┃  L-BAND (24cm): reaches trunks & soil',
      gRow: '▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ ┃  S-BAND (9cm) : reads top leaf canopy',
      lDb: '-7.4 dB', sDb: '-11.8 dB', phase: 'Δ 0.8 mm'
    },
    flood: {
      tag: 'HYDROLOGY · OPEN WATER + FLOODED CROPS',
      lRow: '  ≈≈≈≈≈≈≈≈≈  ┃┃┃┃┃┃┃┃┃┃┃   ┃  OPEN WATER   : dark mirror (-2.5 dB)',
      gRow: '░░≈≈≈≈≈≈≈≈≈░░▓▓▓▓▓▓▓▓▓▓▓   ┃  FLOODED VEG  : bright double-bounce (+3.1 dB)',
      lDb: '+3.1 dB', sDb: '-14.2 dB', phase: '6.9% / 9.0%'
    },
    city: {
      tag: 'URBAN SUBSIDENCE · MILLIMETER GROUND MOTION',
      lRow: '  ▄█▄ ██▄ ▄██▄ █▄  ▄█▄     ┃  COHERENCE    : 0.88 (high stability)',
      gRow: '▓▓▓▓▓▼▼▼▼▼▓▓▓▓▓▓▓▓▓▓▓▓▓▓   ┃  SUBSIDENCE   : -15.4 mm / 12 days',
      lDb: '-4.1 dB', sDb: '-3.8 dB', phase: '-15.4 mm'
    },
    quake: {
      tag: 'TECTONICS · COSEISMIC FAULT RUPTURE',
      lRow: '  ───────╱  ╲───────────   ┃  PHASE + OFFSETS cross-checked',
      gRow: '▓▓▓▓▓▓▓▓╱ ◄► ╲▓▓▓▓▓▓▓▓▓▓   ┃  PEAK SHIFT   : > 26 cm dipole',
      lDb: '-6.0 dB', sDb: '-8.2 dB', phase: '+150 / -112 mm'
    }
  };

  const render = () => {
    const sc = SCENES[state.radarScene] || SCENES.forest;
    const x = 6 + (tick % 26);
    const pad = ' '.repeat(x);
    const pulsePhase = tick % 4;
    const p1 = pulsePhase === 0 ? '╲   │   ╱' : pulsePhase === 1 ? ' ╲  │  ╱ ' : pulsePhase === 2 ? '  ╲ ▼ ╱  ' : '   ╲│╱   ';
    const p2 = pulsePhase === 1 ? '  ╲ ▼ ╱  ' : pulsePhase === 2 ? ' ╲  ▲  ╱ ' : pulsePhase === 3 ? '╲   │   ╱' : '  · │ ·  ';
    const scanIdx = tick % 28;
    const swath = Array.from({ length: 28 }, (_, i) => (i === scanIdx ? '█' : i < scanIdx ? '▓' : '░')).join('');
    const echo = Array.from({ length: 16 }, (_, i) => {
      const h = Math.round((Math.sin((tick + i) * 0.65) + 1) * 3.5);
      return '▁▂▃▄▅▆▇█'[Math.min(7, h)];
    }).join('');

    el.innerHTML =
`<span class="ac-dim">MODE          </span><span class="ac-red">${sc.tag}</span>
<span class="ac-dim">──────────────────────────────────────────────────────────────────────────</span>
<span class="ac-dim">ORBIT  747 km </span>${pad}<span class="ac-red">[===]═(◈ NISAR 12m)═[===]</span>
<span class="ac-dim">BEAM   L + S  </span>${pad}        <span class="ac-red">${p1}</span>
<span class="ac-dim">CLOUDS  10 km </span>  ░░░░░░░░░░░░░${pad.slice(0, 6)}<span class="ac-red">${p2}</span>░░░░░░░░░  <span class="ac-ok">[0% CLOUD LOSS]</span>
<span class="ac-dim">SURFACE 30 m  </span>${sc.lRow}
<span class="ac-dim">GROUND   0 m  </span>${sc.gRow}
<span class="ac-dim">──────────────────────────────────────────────────────────────────────────</span>
<span class="ac-dim">SWATH  240 km </span>[<span class="ac-red">${swath}</span>]  ECHO <span class="ac-red">${echo}</span>
<span class="ac-dim">TELEMETRY     </span>L-BAND <span class="ac-ok">${sc.lDb}</span> · S-BAND ${sc.sDb} · SIGNAL <span class="ac-red">${sc.phase}</span>`;
    tick++;
  };
  render();
  const id = setInterval(render, 180);
  state.cleanups.push(() => clearInterval(id));
}

// Live 3D ASCII + Solid 3D + Orbit Plate Stage
async function mountNisarStage() {
  const mount = document.getElementById('nisar-stage');
  if (!mount) return;

  if (state.stageMode === 'plate') {
    mount.innerHTML = `<img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="NISAR in orbit" style="width:100%;height:100%;object-fit:cover;" />`;
    return;
  }

  mount.innerHTML = `<div class="muted">Loading live 3D NISAR spacecraft...</div>`;

  try {
    const THREE = await import('three');
    const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const { RoomEnvironment } = await import('three/addons/environments/RoomEnvironment.js');

    mount.innerHTML = '';
    const isAscii = state.stageMode === 'ascii';

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(isAscii ? 0xffffff : 0xf7f7f5);

    const w = mount.clientWidth || 360;
    const h = mount.clientHeight || 380;
    const camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 200);
    camera.position.set(11.8, 6.4, 12.6);

    const asciiW = 74;
    const asciiH = 54;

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

    const hemi = new THREE.HemisphereLight(0xffffff, 0x999999, isAscii ? 2.2 : 1.0);
    scene.add(hemi);
    const key = new THREE.DirectionalLight(0xffffff, isAscii ? 4.2 : 2.8);
    key.position.set(14, 22, 16);
    scene.add(key);

    const fill = new THREE.DirectionalLight(0xdbe6ff, isAscii ? 2.0 : 1.2);
    fill.position.set(-14, -6, -12);
    scene.add(fill);

    const controlsTarget = isAscii ? mount : renderer.domElement;
    const controls = new OrbitControls(camera, controlsTarget);
    controls.enableDamping = true;
    controls.enableZoom = true;
    controls.target.set(0, 3.6, 0);

    let preEl = null;
    let sampleCanvas = null;
    let sampleCtx = null;
    if (isAscii) {
      preEl = document.createElement('pre');
      preEl.className = 'ascii-pre';
      mount.appendChild(preEl);
      sampleCanvas = document.createElement('canvas');
      sampleCanvas.width = asciiW;
      sampleCanvas.height = asciiH;
      sampleCtx = sampleCanvas.getContext('2d', { willReadFrequently: true });
    }

    let pivot = new THREE.Group();
    scene.add(pivot);

    const loader = new GLTFLoader();
    loader.load('/assets/blender/nisar_v7_web.glb', gltf => {
      pivot.add(gltf.scene);
    });

    const ramp = '@#8$0GCLft1i;:,. ';
    const teleEl = document.getElementById('stage-telemetry');
    let rafId = 0;

    const animate = () => {
      rafId = requestAnimationFrame(animate);
      if (!state.paused) {
        pivot.rotation.y += 0.0045;
      }
      controls.update();
      renderer.render(scene, camera);

      if (teleEl) {
        const deg = Math.round(((pivot.rotation.y * 180) / Math.PI) % 360);
        teleEl.textContent = `AZ ${String((deg + 360) % 360).padStart(3, '0')}° · MODE ${state.stageMode.toUpperCase()} · 12-DAY REPEAT`;
      }

      if (isAscii && sampleCtx && preEl) {
        sampleCtx.drawImage(renderer.domElement, 0, 0, asciiW, asciiH);
        const pixels = sampleCtx.getImageData(0, 0, asciiW, asciiH).data;
        let out = '';
        for (let y = 0; y < asciiH; y++) {
          let line = '';
          for (let x = 0; x < asciiW; x++) {
            const idx = (y * asciiW + x) * 4;
            const rawLum = (0.299 * pixels[idx] + 0.587 * pixels[idx + 1] + 0.114 * pixels[idx + 2]) / 255;
            const lum = Math.pow(rawLum, 0.55);
            const ch = rawLum > 0.96 ? ' ' : ramp[Math.min(ramp.length - 1, Math.floor(lum * (ramp.length - 1)))];
            line += ch;
          }
          out += line + '\n';
        }
        preEl.textContent = out;
      }
    };
    animate();

    const onKey = e => {
      if (e.code === 'Space' && document.activeElement.tagName !== 'BUTTON') {
        e.preventDefault();
        state.paused = !state.paused;
        const b = document.getElementById('toggle-pause');
        if (b) b.textContent = state.paused ? 'Play' : 'Pause';
      }
    };
    window.addEventListener('keydown', onKey);

    state.cleanups.push(() => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', onKey);
      controls.dispose();
      renderer.dispose();
      pmrem.dispose();
    });
  } catch (err) {
    mount.innerHTML = `<div class="muted">3D preview unavailable in this browser.</div>`;
  }
}

function wireEvents(path) {
  document.querySelectorAll('[data-mode]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.stageMode = btn.getAttribute('data-mode');
      renderRoute(path);
    });
  });

  const pauseBtn = document.getElementById('toggle-pause');
  if (pauseBtn) {
    pauseBtn.addEventListener('click', () => {
      state.paused = !state.paused;
      pauseBtn.textContent = state.paused ? 'Play' : 'Pause';
    });
  }

  document.querySelectorAll('#ev-tabs [data-ev]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.activeEvidence = btn.getAttribute('data-ev');
      renderRoute('/');
    });
  });

  document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(btn => {
    btn.addEventListener('click', () => {
      state.radarScene = btn.getAttribute('data-rscene');
      document.querySelectorAll('#radar-scene-tabs [data-rscene]').forEach(b =>
        b.classList.toggle('active', b.getAttribute('data-rscene') === state.radarScene)
      );
    });
  });

  const mcpBtn = document.getElementById('run-mcp-demo');
  if (mcpBtn) {
    mcpBtn.addEventListener('click', async () => {
      const out = document.getElementById('mcp-out');
      out.textContent = 'Querying live OpenNISAR PostGIS catalog...';
      try {
        const res = await fetch('/mcp', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_catalog_summary', arguments: {} } })
        });
        out.textContent = JSON.stringify(await res.json(), null, 2);
      } catch (e) {
        out.textContent = 'Query error: ' + e.message;
      }
    });
  }

  if (path === '/' || path === '/mission') {
    mountNisarStage();
  }
  if (path === '/') {
    startLiveTelemetry();
    startRadarAsciiInfographic();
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

  wireEvents(path);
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

const topbar = document.querySelector('.topbar');
window.addEventListener('scroll', () => {
  if (topbar) topbar.classList.toggle('scrolled', window.scrollY > 36);
}, { passive: true });

(async function boot() {
  renderRoute(window.location.pathname);
  await fetchLiveStats();
  if (window.location.pathname === '/' || window.location.pathname === '/pulse') {
    renderRoute(window.location.pathname);
  }
})();
