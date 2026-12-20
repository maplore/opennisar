(() => {
  const I = window.ONR_ICONS || {};

  // 9 Real 2026 Radar Regions: 7 NASA L-Band + 2 ISRO S-Band (zero synthetic imagery)
  const REGIONS = [
    {
      id: 'bhote_koshi_2026',
      num: '01',
      short: 'Bhote Koshi',
      region: 'Bhote Koshi, Nepal',
      coords: '28.27°N, 85.38°E',
      band: 'NASA L-BAND · 24 CM',
      category: 'Mountain Slope Motion',
      title: 'Pre-Collapse Mountain Slope Shift — Bhote Koshi, Nepal',
      stat: 'Localized slope motion > 5 m captured weeks before the Aug 2026 avalanche',
      summary: 'Between July 26 and August 19, 2026, NASA radar detected a fast-moving zone of rock and ice high above the Bhote Koshi valley. Spotting localized motion early turns raw satellite passes into actionable watchlists.',
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
      legend: [
        { color: '#fce03b', label: 'Fast slope shift (5+ m)' },
        { color: '#b4346a', label: 'Moderate creep (2–4 m)' },
        { color: '#2b0d4c', label: 'Stable bedrock (< 1 m)' },
      ],
      pins: [
        { x: 35, y: 42, label: 'High-Motion Ridge', note: 'Bright yellow pixels show localized rock and ice shifting over 5 meters in 24 days along the upper ridge.' },
        { x: 61, y: 69, label: 'Lower Valley Talus', note: 'Secondary cluster of steep-slope displacement tracking the valley contour.' },
        { x: 47, y: 55, label: 'Stable Bedrock', note: 'Uniform dark purple confirms the surrounding mountain rock remained stable (~1 m median noise floor).' },
      ],
    },
    {
      id: 'assam_flood_2026',
      num: '02',
      short: 'Assam Floods',
      region: 'Brahmaputra Valley, Assam',
      coords: '26.58°N, 93.17°E',
      band: 'NASA L-BAND · 24 CM',
      category: 'Monsoon Floods',
      title: 'Cloud-Free Monsoon Flood Map — Assam & Brahmaputra',
      stat: '6.9% open floodwater + 9.0% submerged farmland seen right through storm clouds',
      summary: 'Optical satellites are blinded by monsoon clouds just when flood maps are needed most. Radar slices through the storm to separate open river water from waterlogged farmland.',
      img: '/assets/maps/map_assam_soil_moisture.png',
      legend: [
        { color: '#0b0e14', label: 'Open river / floodwater' },
        { color: '#244b8f', label: 'Saturated floodplain soil' },
        { color: '#e5e7a4', label: 'Drier upland control' },
      ],
      pins: [
        { x: 46, y: 54, label: 'Main River Channel', note: 'Smooth open water reflects radar away from the satellite, appearing pitch black along the braided Brahmaputra.' },
        { x: 30, y: 40, label: 'Saturated North Bank', note: 'Deep blue zone marks soil moisture above 0.45 m³/m³ — flooded farmland and saturated riverbanks.' },
        { x: 64, y: 74, label: 'Drier Control Terrace', note: 'Pale yellow-green terrain on higher ground stays drier, confirming the dark blue flooding is real.' },
      ],
    },
    {
      id: 'mexico_city_2026',
      num: '03',
      short: 'Mexico City',
      region: 'Mexico City Basin',
      coords: '19.39°N, 99.04°W',
      band: 'NASA L-BAND · 24 CM',
      category: 'Sinking Cities',
      title: 'Groundwater-Driven Subsidence — Mexico City',
      stat: 'Up to 3.8 cm of sinking measured in a single radar cycle',
      summary: 'Neighborhoods built over ancient lakebed clay sink every year as groundwater is pumped out. Radar tracks millimeter-scale sinking across the basin to spot rail, pipe, and building stress early.',
      img: '/assets/maps/map_mexico_subsidence.png',
      legend: [
        { color: '#c4322b', label: 'Active sinking bowl' },
        { color: '#e5e7eb', label: 'Stable ground (~0 mm)' },
        { color: '#2b5ea8', label: 'Reference rock' },
      ],
      pins: [
        { x: 52, y: 52, label: 'Subsidence Bowl', note: 'Concentrated sinking over soft clay sediments where groundwater extraction compacts the aquifer.' },
        { x: 32, y: 44, label: 'Volcanic Foothills', note: 'Neutral volcanic rock on the basin rim acts as the zero-motion reference.' },
      ],
    },
    {
      id: 'delhi_ncr_2026',
      num: '04',
      short: 'Delhi NCR',
      region: 'Delhi NCR & Yamuna Plains',
      coords: '28.61°N, 77.28°E',
      band: 'NASA L-BAND · 24 CM',
      category: 'Urban Ground Motion',
      title: 'Differential Ground Compaction — Delhi NCR',
      stat: '1.5 cm contrast between solid ridge rock and soft river sediments',
      summary: 'Comparing solid bedrock along the Delhi Ridge against soft alluvial soil near the Yamuna reveals where urban groundwater extraction gradually compacts the ground.',
      img: '/assets/maps/map_delhi_yamuna_motion.png',
      legend: [
        { color: '#c4322b', label: 'Downward compaction' },
        { color: '#e5e7eb', label: 'Stable quartzite ridge' },
        { color: '#2b5ea8', label: 'Relative stable' },
      ],
      pins: [
        { x: 55, y: 48, label: 'Yamuna Alluvium', note: 'Soft river sediments show gradual subsidence relative to the neighboring quartzite ridge.' },
        { x: 38, y: 58, label: 'Delhi Ridge Rock', note: 'Hard bedrock remains stable across repeat 12-day satellite passes.' },
      ],
    },
    {
      id: 'venezuela_quake_2026',
      num: '05',
      short: 'Venezuela',
      region: 'Zulia Fault, Venezuela',
      coords: '10.12°N, 71.22°W',
      band: 'NASA L-BAND · 24 CM',
      category: 'Earthquake Rupture',
      title: 'Earthquake Fault Shift — Zulia, Venezuela',
      stat: 'Up to 42 cm of sudden ground shift along the fault trace',
      summary: 'After an earthquake, radar maps exactly how far the earth moved on either side of the fault — even under total cloud cover — guiding rapid damage assessment.',
      img: '/assets/maps/map_venezuela_rupture.png',
      legend: [
        { color: '#c4322b', label: 'Shift toward satellite' },
        { color: '#e5e7eb', label: 'Zero-shift nodal line' },
        { color: '#2b5ea8', label: 'Shift away from satellite' },
      ],
      pins: [
        { x: 48, y: 50, label: 'Fault Rupture Line', note: 'Sharp color transition marks where opposite sides of the fault slipped suddenly.' },
        { x: 64, y: 42, label: 'Coseismic Lobe', note: 'Smooth broad deformation lobe confirming a true tectonic rupture.' },
      ],
    },
    {
      id: 'aravalli_ridge_2026',
      num: '06',
      short: 'Aravalli 20m',
      region: 'Aravalli Ridge, India',
      coords: '28.34°N, 77.15°E',
      band: 'NASA L-BAND · 20 M',
      category: 'Land Disturbance',
      title: '20-Meter Surface Change — Aravalli Ridge',
      stat: 'Native 20 m detail separating persistent excavation from seasonal growth',
      summary: 'Comparing repeat 20-meter radar passes separates temporary seasonal vegetation changes from persistent excavation and land clearing along sensitive hill corridors.',
      img: '/assets/maps/map_aravalli_ridge_20m.png',
      legend: [
        { color: '#d94826', label: 'Persistent disturbance' },
        { color: '#3b82f6', label: 'Coherent intact rock' },
        { color: '#111827', label: 'Masked shadow / water' },
      ],
      pins: [
        { x: 50, y: 52, label: 'Persistent Quarry Zone', note: 'Localized 20-meter coherence drop persisting across passes indicates active excavation.' },
        { x: 34, y: 42, label: 'Intact Ridge Slope', note: 'High coherence on surrounding undisturbed hillslopes confirms clean radar geometry.' },
      ],
    },
    {
      id: 'joshimath_2026',
      num: '07',
      short: 'Joshimath',
      region: 'Joshimath–Badrinath, India',
      coords: '30.56°N, 79.57°E',
      band: 'NASA L-BAND · 24 CM',
      category: 'Steep Slopes',
      title: 'Steep Valley Slope Tracking — Joshimath Corridor',
      stat: '1.7 m of steep-terrain offset tracked along mountain highway walls',
      summary: 'On steep Himalayan walls where standard interferometry scrambles, pixel-offset tracking follows how hillsides shift across each 12-day satellite pass.',
      img: '/assets/maps/map_joshimath_offsets.png',
      legend: [
        { color: '#c92a2a', label: 'High offset (+1.5 m)' },
        { color: '#e9ecef', label: 'Stable rock (0 m)' },
        { color: '#3b5bdb', label: 'Opposite offset (-1.5 m)' },
      ],
      pins: [
        { x: 42, y: 55, label: 'Steep Gorge Seam', note: 'Linear high-offset zone following the steep river valley and highway corridor.' },
        { x: 26, y: 38, label: 'Stable Upper Slope', note: 'Muted background confirms stable rock away from the active corridor.' },
      ],
    },
    {
      id: 'vembanad_sband_2026',
      num: '08',
      short: 'Vembanad · S',
      region: 'Vembanad-Kol Wetland, Kerala',
      coords: '9.60°N, 76.40°E',
      band: 'ISRO S-BAND · 10 CM',
      category: 'Coastal Wetland',
      title: 'Vembanad-Kol Ramsar Wetland — ISRO S-Band (Jan 2026)',
      stat: '10 cm ISRO S-band resolves fine backwater channels & coastal paddy fields',
      summary: 'Official ISRO S-band acquisition from Bhoonidhi 2026. Shorter 10 cm wavelengths capture crisp surface roughness, crop structure, and wetland water boundaries.',
      img: '/assets/isro_sband/vembanad_kol_sband.png',
      legend: [
        { color: '#0b0e14', label: 'Open backwater channels' },
        { color: '#3a7d5c', label: 'Wetland vegetation & paddy' },
        { color: '#d8dee9', label: 'Urban & coastal ridges' },
      ],
      pins: [
        { x: 48, y: 52, label: 'Backwater Estuary', note: 'Dark specular reflection outlines the main Vembanad brackish water channels.' },
        { x: 62, y: 40, label: 'Kuttanad Paddy Basin', note: '10 cm S-band backscatter highlights below-sea-level wetland agriculture.' },
      ],
    },
    {
      id: 'chilika_sband_2026',
      num: '09',
      short: 'Chilika · S',
      region: 'Chilika Lagoon, Odisha',
      coords: '19.72°N, 85.32°E',
      band: 'ISRO S-BAND · 10 CM',
      category: 'Coastal Lagoon',
      title: 'Chilika Coastal Lagoon — ISRO S-Band (Jan 2026)',
      stat: 'Cloud-free S-band mapping of Asia\'s largest brackish coastal lagoon',
      summary: 'Official ISRO S-band pass from Bhoonidhi 2026, resolving tidal barrier sandbars, lagoon islands, and surrounding coastal agriculture.',
      img: '/assets/isro_sband/chilika_lagoon_sband.png',
      legend: [
        { color: '#0b0e14', label: 'Calm lagoon water' },
        { color: '#4b6b8a', label: 'Tidal sandbar & shoals' },
        { color: '#cbd5e1', label: 'Coastal towns & hills' },
      ],
      pins: [
        { x: 50, y: 50, label: 'Central Lagoon', note: 'High-contrast boundary between open brackish lagoon water and island wetlands.' },
        { x: 64, y: 62, label: 'Barrier Sandspit', note: 'Narrow coastal barrier separating Chilika from the Bay of Bengal.' },
      ],
    },
  ];

  const NASA_PHOTOS = [
    {
      img: '/assets/nasa_real/PIA26611.jpg',
      credit: 'NASA / JPL-CALTECH',
      title: '12-Meter Gold Mesh Radar Reflector',
      caption: 'Unfolds in orbit like an umbrella the size of a city bus to sweep a 240-kilometer radar swath across Earth every 12 days.',
    },
    {
      img: '/assets/nasa_real/PIA25865.jpg',
      credit: 'NASA / JPL & ISRO',
      title: 'Dual L-Band + S-Band Radar Payload',
      caption: 'NASA\'s 24 cm L-band radar (canopy & crust) paired with ISRO\'s 10 cm S-band radar (crops, wetlands & soil moisture).',
    },
    {
      img: '/assets/nasa_real/PIA24539.jpg',
      credit: 'NASA / JPL-CALTECH',
      title: 'Cleanroom Integration Prior to Shipment',
      caption: 'Radar electronics assembly in JPL High Bay 1 prior to shipment to ISRO U.R. Rao Satellite Centre in Bengaluru.',
    },
    {
      img: '/assets/nasa_real/PIA24138.jpg',
      credit: 'NASA / JPL-CALTECH',
      title: 'All-Weather Day & Night Sensing',
      caption: 'Active radar pulses see right through monsoon clouds, wildfire smoke, and darkness — mapping Earth changes 24/7.',
    },
  ];

  const MCP_CLIENTS = {
    claude_code: {
      label: 'Claude Code',
      code: `# Connect OpenNISAR remote MCP over Streamable HTTP
claude mcp add --transport http opennisar https://opennisar.org/mcp

# List live Earth-change tools
claude mcp list`,
    },
    claude_desktop: {
      label: 'Claude Desktop',
      code: `{
  "mcpServers": {
    "opennisar": {
      "url": "https://opennisar.org/mcp",
      "transport": "streamable-http"
    }
  }
}`,
    },
    chatgpt: {
      label: 'ChatGPT / Codex',
      code: `# Connect OpenNISAR to OpenAI Codex CLI
codex mcp add opennisar --url https://opennisar.org/mcp

# Inspect server metadata
curl -sS https://opennisar.org/.well-known/mcp.json | jq .`,
    },
    raw_json: {
      label: 'Grok / Raw JSON-RPC',
      code: `curl -sS -X POST https://opennisar.org/mcp \\
  -H "Content-Type: application/json" \\
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "get_evidence_card",
      "arguments": { "aoi_id": "assam_flood_2026" }
    }
  }'`,
    },
  };

  const CHAT_HOSTS = {
    claude: { name: 'Claude', badge: 'CLAUDE ARTIFACT · OPENNISAR MCP', theme: 'theme-light' },
    chatgpt: { name: 'ChatGPT', badge: 'CHATGPT CONNECTOR · OPENNISAR', theme: 'theme-light' },
    grok: { name: 'Grok', badge: 'GROK LIVE TOOL · OPENNISAR MCP', theme: '' },
  };

  const PLUGIN_MODES = {
    gunw: {
      label: 'Ground Motion (GUNW)',
      region: 'Mexico City Basin · L-Band Unwrapped Phase',
      img: '/assets/maps/map_mexico_subsidence.png',
      fn: 'render_gunw_rgba(phase, coh, 0.2384, 0.30, 80.0)',
      legend: '-80 mm (Sinking) <---> +80 mm (Uplift)',
      tileMs: '0.38 ms / 256×256 tile',
    },
    gcov: {
      label: 'Flood & Moisture (GCOV)',
      region: 'Assam Brahmaputra · L-Band Backscatter',
      img: '/assets/maps/map_assam_soil_moisture.png',
      fn: 'render_gcov_rgba(power, -20.0, 0.0)',
      legend: '-20 dB (Open Water) <---> 0 dB (Canopy)',
      tileMs: '0.29 ms / 256×256 tile',
    },
    offsets: {
      label: 'Steep Slopes (GOFF)',
      region: 'Bhote Koshi, Nepal · 24-Day Pixel Offsets',
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
      fn: 'render_offsets_rgba(offset_m, snr, 5.0, 6.0)',
      legend: '0 m (Stable) <---> 6+ m (Active Slide)',
      tileMs: '0.34 ms / 256×256 tile',
    },
  };

  const state = {
    regionIdx: 0,
    zoom: 1,
    panX: 0,
    panY: 0,
    showAnno: true,
    activePin: 0,
    cycle: { cycle_id: '2026-C01', active_birdies: 558, ladder: { candidate: 3, confirmed: 1 } },
    missions: [],
    readerCard: null,
    readerCount: 0,
    mcpClient: 'claude_code',
    mcpAoi: 'assam_flood_2026',
    chatHost: 'claude',
    pluginMode: 'gunw',
    pluginOpacity: 100,
    pluginContrast: 100,
  };

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function normRoute(path) {
    const p = (path || '/').replace(/\/+$/, '') || '/';
    if (p === '/node') return '/read';
    if (p === '/engine' || p === '/core') return '/developers';
    if (p === '/mission') return '/spacecraft';
    if (['/read', '/spacecraft', '/mcp', '/developers', '/pro'].includes(p)) return p;
    return '/';
  }

  function updateNavActive(route) {
    document.querySelectorAll('.main-nav a').forEach((a) => {
      a.classList.toggle('active', a.getAttribute('data-route') === route);
    });
  }

  async function hydrateLiveTelemetry() {
    try {
      const [cRes, mRes] = await Promise.all([
        fetch('/api/v1/cycles/current'),
        fetch('/api/v1/missions'),
      ]);
      if (cRes.ok) {
        state.cycle = await cRes.json();
        const b = document.getElementById('verify-birdie-num');
        if (b) b.textContent = String(state.cycle.active_birdies ?? 558);
      }
      if (mRes.ok) {
        const mj = await mRes.json();
        state.missions = mj.missions || [];
        renderMissionsInto('missions-live-grid');
      }
    } catch (_) {}
  }

  function renderMissionsInto(id) {
    const el = document.getElementById(id);
    if (!el) return;
    const list = state.missions.length
      ? state.missions
      : [
          { mission_type: 'STANDING WATCH', domain: 'HIMALAYAS', title: 'Himalaya Watch — 25,000+ Glaciers & Unstable Slopes', named_recipient: 'Regional Geohazard & Relief Partners' },
          { mission_type: 'CASE STUDY', domain: 'NEPAL', title: 'Bhote Koshi, Nepal — August 2026 Avalanche Benchmark', named_recipient: 'Open Scientific Benchmark' },
        ];
    el.innerHTML = list
      .map(
        (m, idx) => `
      <div class="cell">
        <span class="cell-num">0${idx + 1} / ${esc(String(m.mission_type).toUpperCase())}</span>
        <h3>${esc(m.title)}</h3>
        <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">Shared with: <strong style="color:var(--ink);">${esc(m.named_recipient)}</strong></p>
      </div>`
      )
      .join('');
  }

  // Shared Pan/Zoom/Annotate helper for both `/` Observatory and `/read` Verify
  function attachPanZoom(prefix, getRegion, onPinChange) {
    const clamp = (z) => Math.max(1, Math.min(4, z));
    const apply = (dragging = false) => {
      const c = document.getElementById(`${prefix}-canvas`);
      const pct = document.getElementById(`${prefix}-pct`);
      if (c) {
        c.classList.toggle('dragging', dragging);
        c.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
      }
      if (pct) pct.textContent = `${Math.round(state.zoom * 100)}%`;
    };

    const drawOverlay = () => {
      const r = getRegion();
      const layer = document.getElementById(`${prefix}-anno`);
      const legend = document.getElementById(`${prefix}-legend`);
      if (legend) {
        legend.innerHTML = (r.legend || [])
          .map((l) => `<span class="legend-item"><span class="legend-swatch" style="background:${esc(l.color)};"></span>${esc(l.label)}</span>`)
          .join('');
      }
      if (layer) {
        layer.style.display = state.showAnno ? 'block' : 'none';
        layer.innerHTML = (r.pins || [])
          .map(
            (p, i) =>
              `<button type="button" class="anno-pin${i === state.activePin ? ' active' : ''}" data-pin="${i}" style="left:${p.x}%;top:${p.y}%;"><span class="anno-num">${i + 1}</span>${esc(p.label)}</button>`
          )
          .join('');
      }
      if (onPinChange) onPinChange(r, r.pins?.[state.activePin], state.activePin);
    };

    document.getElementById(`${prefix}-zin`)?.addEventListener('click', () => {
      state.zoom = clamp(state.zoom + 0.5);
      apply(false);
    });
    document.getElementById(`${prefix}-zout`)?.addEventListener('click', () => {
      state.zoom = clamp(state.zoom - 0.5);
      if (state.zoom === 1) { state.panX = 0; state.panY = 0; }
      apply(false);
    });
    document.getElementById(`${prefix}-reset`)?.addEventListener('click', () => {
      state.zoom = 1; state.panX = 0; state.panY = 0;
      apply(false);
    });
    document.getElementById(`${prefix}-toggle`)?.addEventListener('click', (e) => {
      state.showAnno = !state.showAnno;
      e.currentTarget.classList.toggle('active', state.showAnno);
      e.currentTarget.textContent = `PINS: ${state.showAnno ? 'ON' : 'OFF'}`;
      drawOverlay();
    });

    document.getElementById(`${prefix}-anno`)?.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-pin]');
      if (!btn) return;
      e.stopPropagation();
      const idx = Number(btn.getAttribute('data-pin'));
      const r = getRegion();
      const pin = r.pins?.[idx];
      if (!pin) return;
      state.activePin = idx;
      state.zoom = 2.0;
      const vp = document.getElementById(`${prefix}-vp`);
      const w = vp ? vp.clientWidth : 760;
      const h = vp ? vp.clientHeight : 480;
      state.panX = Math.round(((50 - pin.x) / 100) * w * 0.85);
      state.panY = Math.round(((50 - pin.y) / 100) * h * 0.85);
      apply(false);
      drawOverlay();
    });

    const vp = document.getElementById(`${prefix}-vp`);
    if (vp) {
      let dragging = false, sx = 0, sy = 0, ox = 0, oy = 0;
      vp.addEventListener('mousedown', (e) => {
        if (e.target.closest('.anno-pin')) return;
        dragging = true; sx = e.clientX; sy = e.clientY; ox = state.panX; oy = state.panY;
      });
      window.addEventListener('mousemove', (e) => {
        if (!dragging) return;
        state.panX = ox + (e.clientX - sx);
        state.panY = oy + (e.clientY - sy);
        apply(true);
      });
      window.addEventListener('mouseup', () => {
        if (!dragging) return;
        dragging = false;
        apply(false);
      });
      vp.addEventListener('wheel', (e) => {
        e.preventDefault();
        state.zoom = clamp(state.zoom + (e.deltaY < 0 ? 0.25 : -0.25));
        if (state.zoom === 1) { state.panX = 0; state.panY = 0; }
        apply(false);
      }, { passive: false });
    }

    return { apply, drawOverlay };
  }

  // ---------------- PAGE 1: DARK EDITORIAL OBSERVATORY (/) ----------------
  function renderHome() {
    const r = REGIONS[state.regionIdx];
    const p = r.pins[0];
    return `
      <section class="obs-hero">
        <div class="obs-stage-grid">
          <aside class="obs-rail">
            <div>
              <p class="eyebrow">NASA L-Band &amp; ISRO S-Band · 2026</p>
              <h1 class="obs-h1">Earth in motion.<br/>Through every cloud.</h1>
              <p class="obs-lead">
                Explore real 2026 radar maps of mountain landslides, sinking cities, earthquakes, and monsoon floods — updated every 12 days. Drag, zoom, or click any pin on the radar plate.
              </p>
              <div class="dossier-block">
                <div class="dossier-meta">
                  <span class="dossier-band" id="obs-band">${esc(r.band)}</span>
                  <span id="obs-coords">${esc(r.coords)}</span>
                </div>
                <h2 class="dossier-title" id="obs-title">${esc(r.title)}</h2>
                <div class="dossier-stat" id="obs-stat">${esc(r.stat)}</div>
                <p class="dossier-summary" id="obs-summary">${esc(r.summary)}</p>
                <div class="pin-callout" id="obs-pin-callout">
                  <strong>Pin 1 &middot; ${esc(p.label)}:</strong> ${esc(p.note)}
                </div>
              </div>
            </div>
            <div style="display:flex;gap:10px;flex-wrap:wrap;">
              <a class="btn-sharp btn-accent" href="/read" data-route="/read">Verify This Pass &rarr;</a>
              <a class="btn-sharp" href="/mcp" data-route="/mcp">Connect to AI</a>
            </div>
          </aside>

          <div class="obs-viewport-col">
            <div class="hud-bar">
              <span id="obs-hud-region">${esc(r.num)} / 09 &middot; ${esc(r.region.toUpperCase())}</span>
              <div class="hud-controls">
                <button type="button" class="hud-btn" id="obs-zout">&minus;</button>
                <span id="obs-pct" style="min-width:42px;text-align:center;color:#ffffff;">100%</span>
                <button type="button" class="hud-btn" id="obs-zin">+</button>
                <button type="button" class="hud-btn" id="obs-reset">RESET</button>
                <button type="button" class="hud-btn active" id="obs-toggle">PINS: ON</button>
              </div>
            </div>

            <div class="panzoom-viewport" id="obs-vp" title="Drag to pan · Scroll to zoom · Click pins to inspect">
              <div class="panzoom-canvas" id="obs-canvas">
                <img id="obs-img" src="${esc(r.img)}" alt="${esc(r.title)}" />
                <div class="anno-layer" id="obs-anno"></div>
              </div>
            </div>

            <div class="legend-bar">
              <div class="legend-items" id="obs-legend"></div>
              <span class="mono" style="font-size:11px;color:var(--ink-faint);">DRAG TO PAN &middot; SCROLL TO ZOOM</span>
            </div>
          </div>
        </div>

        <div class="region-strip" id="region-strip" role="tablist" aria-label="9 Real 2026 Radar Regions">
          ${REGIONS.map(
            (item, idx) => `
            <button type="button" class="region-tab${idx === state.regionIdx ? ' active' : ''}" data-region-idx="${idx}" role="tab" aria-selected="${idx === state.regionIdx}">
              <span class="region-tab-num">${esc(item.num)}</span>
              <span class="region-tab-name">${esc(item.short)}</span>
            </button>`
          ).join('')}
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="eyebrow">What Radar Sees Every 12 Days</p>
          <h2>Three blind spots camera satellites miss.</h2>
          <p class="lead">Optical cameras stop at the cloud tops. Active radar pulses penetrate monsoon storms, smoke, and dense forest canopy — measuring physical ground movement down to centimeters.</p>
          <div class="hairline-grid-3">
            <div class="cell">
              <span class="cell-num">01 / MOUNTAINS &amp; ICE</span>
              <div class="cell-metric">5+ m</div>
              <h3>Unstable Himalayan Slopes</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Tracks creeping hillsides, rock glaciers, and moraine dams across 25,000+ Himalayan glaciers so local labs know where to look first.</p>
            </div>
            <div class="cell">
              <span class="cell-num">02 / CITIES &amp; FAULTS</span>
              <div class="cell-metric">-3.8 cm</div>
              <h3>Sinking Cities &amp; Earthquakes</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Measures aquifer-driven sinking in Mexico City and Delhi NCR alongside sudden 42 cm coseismic fault shifts in Venezuela.</p>
            </div>
            <div class="cell">
              <span class="cell-num">03 / MONSOON &amp; COASTS</span>
              <div class="cell-metric">10 &amp; 24 cm</div>
              <h3>Dual-Band Floods &amp; Wetlands</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Combines NASA L-band flood mapping in Assam with ISRO S-band coastal wetland passes over Vembanad-Kol and Chilika.</p>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Verification Protocol</p>
          <h2>Four gates between raw radar and a partner watchlist.</h2>
          <p class="lead">Raw satellite alerts drown emergency teams in weather noise. Every candidate climbs four transparent stages before it is shared with a local relief or science partner.</p>
          <div class="hairline-grid-4">
            <div class="cell">
              <span class="cell-num">STAGE 01</span>
              <h3>Automated Scan</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Every 12-day pass is scanned automatically for unusual surface displacement or water change.</p>
            </div>
            <div class="cell">
              <span class="cell-num">STAGE 02</span>
              <h3>Noise Filter</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Automated checks rule out rain, atmospheric interference, snow cover, and normal crop cycles.</p>
            </div>
            <div class="cell">
              <span class="cell-num">STAGE 03</span>
              <h3>Human Review</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Independent reviewers check zoomed, annotated cards calibrated with 558 hidden test cases.</p>
            </div>
            <div class="cell">
              <span class="cell-num">STAGE 04</span>
              <h3>Partner Watchlist</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Domain scientists sign off on confirmed findings and deliver watchlists to named authorities.</p>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Open Ecosystem</p>
          <div class="hairline-grid-3">
            <div class="cell">
              <span class="cell-num">CITIZEN SCIENCE</span>
              <h3>5-Second Web Reader</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 18px;">Inspect real zoomed radar passes right in your browser and help separate genuine hazards from noise.</p>
              <a class="mono" style="font-size:12px;color:var(--accent);" href="/read" data-route="/read">OPEN READER &rarr;</a>
            </div>
            <div class="cell">
              <span class="cell-num">AI ASSISTANTS</span>
              <h3>Claude, ChatGPT &amp; Grok MCP</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 18px;">Query verified radar evidence cards and real 2026 maps straight inside your AI assistant.</p>
              <a class="mono" style="font-size:12px;color:var(--accent);" href="/mcp" data-route="/mcp">CONNECT MCP &rarr;</a>
            </div>
            <div class="cell">
              <span class="cell-num">DEVELOPERS &amp; CARTOGRAPHY</span>
              <h3>Open Engine &amp; Maplore Plugin</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 18px;">Zero-dependency pure-Rust HDF5 streaming, formal safety proofs, and drop-in WebAssembly radar tiles.</p>
              <a class="mono" style="font-size:12px;color:var(--accent);" href="/developers" data-route="/developers">DEVELOPER DOCS &rarr;</a>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function bindHome() {
    state.zoom = 1; state.panX = 0; state.panY = 0; state.activePin = 0;
    const pz = attachPanZoom('obs', () => REGIONS[state.regionIdx], (r, pin, idx) => {
      const box = document.getElementById('obs-pin-callout');
      if (box && pin) box.innerHTML = `<strong>Pin ${idx + 1} &middot; ${esc(pin.label)}:</strong> ${esc(pin.note)}`;
    });
    pz.apply(false);
    pz.drawOverlay();

    const strip = document.getElementById('region-strip');
    if (strip) {
      strip.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-region-idx]');
        if (!btn) return;
        const idx = Number(btn.getAttribute('data-region-idx'));
        if (Number.isNaN(idx) || idx === state.regionIdx) return;
        state.regionIdx = idx;
        state.zoom = 1; state.panX = 0; state.panY = 0; state.activePin = 0;
        const r = REGIONS[idx];
        strip.querySelectorAll('button').forEach((b, i) => {
          b.classList.toggle('active', i === idx);
          b.setAttribute('aria-selected', String(i === idx));
        });
        const img = document.getElementById('obs-img');
        if (img) { img.src = r.img; img.alt = r.title; }
        const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
        setTxt('obs-band', r.band);
        setTxt('obs-coords', r.coords);
        setTxt('obs-title', r.title);
        setTxt('obs-stat', r.stat);
        setTxt('obs-summary', r.summary);
        setTxt('obs-hud-region', `${r.num} / 09 · ${r.region.toUpperCase()}`);
        pz.apply(false);
        pz.drawOverlay();
      });
    }
  }

  // ---------------- PAGE 2: VERIFY WORKBENCH (/read) ----------------
  function renderRead() {
    const r = REGIONS[state.regionIdx];
    return `
      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Citizen Verification · 5 Seconds Per Pass</p>
          <h1>Help verify a real radar pass.</h1>
          <p class="lead">Zoom in, click the numbered feature pins to see what to look for, and tell us whether the signal looks like genuine ground or water movement. Hidden historical calibration cases keep accuracy high.</p>

          <div class="hairline-grid-3" style="margin-bottom:24px;">
            <div class="cell" style="padding:18px 22px;">
              <div class="cell-metric">2 Active</div>
              <div style="font-size:12.5px;color:var(--ink-muted);">Live Verification Missions</div>
            </div>
            <div class="cell" style="padding:18px 22px;">
              <div class="cell-metric" id="verify-birdie-num">${esc(state.cycle.active_birdies)}</div>
              <div style="font-size:12.5px;color:var(--ink-muted);">Hidden Accuracy Calibration Cases</div>
            </div>
            <div class="cell" style="padding:18px 22px;">
              <div class="cell-metric" id="verify-session-num">${state.readerCount}</div>
              <div style="font-size:12.5px;color:var(--ink-muted);">Passes Reviewed This Session</div>
            </div>
          </div>

          <div class="verify-layout">
            <div class="obs-viewport-col">
              <div class="hud-bar">
                <span id="vr-hud-title">${esc(r.region.toUpperCase())} &middot; ${esc(r.band)}</span>
                <div class="hud-controls">
                  <button type="button" class="hud-btn" id="vr-zout">&minus;</button>
                  <span id="vr-pct" style="min-width:42px;text-align:center;color:#ffffff;">100%</span>
                  <button type="button" class="hud-btn" id="vr-zin">+</button>
                  <button type="button" class="hud-btn" id="vr-reset">RESET</button>
                  <button type="button" class="hud-btn active" id="vr-toggle">PINS: ON</button>
                  <button type="button" class="hud-btn" id="vr-next">NEXT &rarr;</button>
                </div>
              </div>
              <div class="panzoom-viewport" id="vr-vp" style="min-height:430px;">
                <div class="panzoom-canvas" id="vr-canvas">
                  <img id="vr-img" src="${esc(r.img)}" alt="${esc(r.title)}" />
                  <div class="anno-layer" id="vr-anno"></div>
                </div>
              </div>
              <div class="legend-bar">
                <div class="legend-items" id="vr-legend"></div>
              </div>
            </div>

            <div class="verify-panel">
              <span class="eyebrow" style="margin-bottom:0;">Open For Review</span>
              <h3 style="margin:0;">Does this look like a real ground or water change?</h3>
              <p id="vr-summary" style="font-size:13.5px;color:var(--ink-muted);margin:0;">${esc(r.summary)}</p>
              <div class="pin-callout" id="vr-pin-callout"></div>
              <div class="vote-stack">
                <button type="button" class="btn-sharp btn-green" data-vote="confirm">${I.check} Yes — Real Ground or Water Change</button>
                <button type="button" class="btn-sharp" data-vote="reject">No — Looks Like Noise or Artifact</button>
                <button type="button" class="btn-sharp" data-vote="unsure">Not Sure — Ask Another Reviewer</button>
              </div>
              <div id="vr-feedback" class="vote-feedback" style="display:none;"></div>
              <div class="mono" id="vr-ref" style="font-size:11px;color:var(--ink-faint);margin-top:auto;">Reference pass: Live PostGIS Queue</div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Active Missions</p>
          <div class="hairline-grid-2" id="missions-live-grid"></div>
        </div>
      </section>
    `;
  }

  function bindRead() {
    renderMissionsInto('missions-live-grid');
    state.zoom = 1; state.panX = 0; state.panY = 0; state.activePin = 0;
    const pz = attachPanZoom('vr', () => REGIONS[state.regionIdx], (r, pin, idx) => {
      const box = document.getElementById('vr-pin-callout');
      if (box && pin) box.innerHTML = `<strong>Pin ${idx + 1} &middot; ${esc(pin.label)}:</strong> ${esc(pin.note)}`;
    });

    const syncRegion = (idx, summaryOverride, refText) => {
      state.regionIdx = idx;
      state.zoom = 1; state.panX = 0; state.panY = 0; state.activePin = 0;
      const r = REGIONS[idx];
      const img = document.getElementById('vr-img');
      if (img) img.src = r.img;
      const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
      setTxt('vr-hud-title', `${r.region.toUpperCase()} · ${r.band}`);
      setTxt('vr-summary', summaryOverride || r.summary);
      if (refText) setTxt('vr-ref', refText);
      pz.apply(false);
      pz.drawOverlay();
    };

    const loadLive = async () => {
      try {
        const res = await fetch('/api/v1/verify/next');
        if (!res.ok) return;
        const data = await res.json();
        const card = data.card;
        if (!card) return;
        state.readerCard = card;
        const idx = Math.max(0, REGIONS.findIndex((x) => x.id === card.aoi_id));
        syncRegion(idx, card.committed_json?.summary, `Reference pass: ${(card.granule_ids || ['NASA L-Band 2026'])[0]}`);
      } catch (_) {
        syncRegion(state.regionIdx);
      }
    };

    syncRegion(state.regionIdx);
    loadLive();

    document.getElementById('vr-next')?.addEventListener('click', () => {
      syncRegion((state.regionIdx + 1) % REGIONS.length);
    });

    document.querySelectorAll('button[data-vote]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const verdict = btn.getAttribute('data-vote');
        const fb = document.getElementById('vr-feedback');
        try {
          await fetch('/api/v1/verify/vote', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              work_unit_id: state.readerCard?.work_unit_id || REGIONS[state.regionIdx].id,
              verdict,
              reviewer_id: 'web-reader',
            }),
          });
        } catch (_) {}
        state.readerCount += 1;
        const c = document.getElementById('verify-session-num');
        if (c) c.textContent = String(state.readerCount);
        if (fb) {
          fb.style.display = 'block';
          fb.textContent = 'Review recorded. Advancing to next pass...';
        }
        setTimeout(() => syncRegion((state.regionIdx + 1) % REGIONS.length), 450);
      });
    });
  }

  // ---------------- PAGE 3: SATELLITE (/spacecraft) ----------------
  function renderSpacecraft() {
    return `
      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">NASA / JPL &amp; ISRO / SAC · Launched July 30, 2025</p>
          <h1>Two radars on one 12-meter reflector.</h1>
          <p class="lead">NISAR is the first space mission carrying both a 24 cm L-band radar (NASA) and a 10 cm S-band radar (ISRO) — mapping nearly all of Earth's land and ice every 12 days.</p>
          <div class="hairline-grid-2">
            ${NASA_PHOTOS.map(
              (p) => `
              <figure class="photo-cell" style="margin:0;">
                <img src="${esc(p.img)}" alt="${esc(p.title)}" />
                <figcaption class="photo-body">
                  <span class="cell-num" style="margin-bottom:6px;">${esc(p.credit)}</span>
                  <h3>${esc(p.title)}</h3>
                  <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">${esc(p.caption)}</p>
                </figcaption>
              </figure>`
            ).join('')}
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">ISRO / NRSC Bhoonidhi · 2026 S-Band Release</p>
          <h2>Official ISRO 10 cm S-Band imagery.</h2>
          <p class="lead">Sourced directly from ISRO's public 2026 S-SAR collection — capturing fine wetland boundaries, coastal lagoons, glaciers, and compact circular polarization passes.</p>
          <div class="hairline-grid-2">
            <figure class="photo-cell" style="margin:0;">
              <img src="/assets/isro_sband/vembanad_kol_sband.png" alt="Vembanad-Kol Ramsar Wetland S-band" />
              <figcaption class="photo-body">
                <span class="cell-num" style="margin-bottom:6px;">ISRO BHOONIDHI · 26 JAN 2026</span>
                <h3>Vembanad-Kol Ramsar Wetland, Kerala</h3>
                <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">Fine-scale S-band mapping of backwater channels and below-sea-level coastal paddy fields.</p>
              </figcaption>
            </figure>
            <figure class="photo-cell" style="margin:0;">
              <img src="/assets/isro_sband/chilika_lagoon_sband.png" alt="Chilika Coastal Lagoon S-band" />
              <figcaption class="photo-body">
                <span class="cell-num" style="margin-bottom:6px;">ISRO BHOONIDHI · 29 JAN 2026</span>
                <h3>Chilika Coastal Lagoon, Odisha</h3>
                <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">High-contrast tidal barrier sandbar and brackish lagoon shoreline mapping.</p>
              </figcaption>
            </figure>
            <figure class="photo-cell" style="margin:0;">
              <img src="/assets/isro_sband/rennick_glacier_sband.png" alt="Rennick Glacier Antarctica S-band" />
              <figcaption class="photo-body">
                <span class="cell-num" style="margin-bottom:6px;">ISRO BHOONIDHI · 09 JAN 2026</span>
                <h3>Rennick Glacier, Antarctica</h3>
                <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">Cryosphere ice-stream and crevasse structure imaged by ISRO's 10 cm S-band radar.</p>
              </figcaption>
            </figure>
            <figure class="photo-cell" style="margin:0;">
              <img src="/assets/isro_sband/isro_ssar_crna_20260709.jpg" alt="ISRO S-SAR CRNA July 2026" />
              <figcaption class="photo-body">
                <span class="cell-num" style="margin-bottom:6px;">ISRO DAILY RELEASE · 09 JUL 2026 · CRNA</span>
                <h3>Compact Circular Polarized (CRNA) Pass</h3>
                <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">Parsed natively by OpenNISAR's ISRO V1.2.1 reader (25 MHz compact-circular pol, CRID P00500).</p>
              </figcaption>
            </figure>
          </div>
        </div>
      </section>
    `;
  }

  // ---------------- PAGE 4: AI CONNECTOR (/mcp) ----------------
  function renderMcp() {
    const cli = MCP_CLIENTS[state.mcpClient];
    return `
      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Model Context Protocol · Streamable HTTP</p>
          <h1>Verified Earth radar inside Claude, ChatGPT, and Grok.</h1>
          <p class="lead">Connect one remote endpoint to pull verified 2026 radar evidence cards and real satellite maps directly into any AI chat.</p>

          <div class="code-box" style="margin-bottom:20px;">
            <div class="code-head">
              <span>REMOTE MCP ENDPOINT</span>
              <div style="display:flex;gap:8px;">
                <button type="button" class="hud-btn" data-copy-target="mcp-url">COPY URL</button>
                <a class="hud-btn" href="/.well-known/mcp.json" target="_blank" rel="noopener">MCP.JSON</a>
              </div>
            </div>
            <pre class="code-pre" id="mcp-url">https://opennisar.org/mcp</pre>
          </div>

          <div class="tab-strip" id="mcp-client-tabs">
            ${Object.entries(MCP_CLIENTS)
              .map(([k, v]) => `<button type="button" class="tab-btn${k === state.mcpClient ? ' active' : ''}" data-mcp-client="${k}">${esc(v.label)}</button>`)
              .join('')}
          </div>

          <div class="code-box">
            <div class="code-head">
              <span id="mcp-code-lbl">${esc(cli.label)}</span>
              <button type="button" class="hud-btn" data-copy-target="mcp-code-pre">COPY</button>
            </div>
            <pre class="code-pre" id="mcp-code-pre">${esc(cli.code)}</pre>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Live AI Chat Preview · POST /mcp</p>
          <h2>How evidence cards render inside AI chats.</h2>
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin-bottom:18px;">
            <div class="tab-strip" id="mcp-aoi-tabs" style="margin-bottom:0;">
              ${REGIONS.slice(0, 7)
                .map((r) => `<button type="button" class="tab-btn${r.id === state.mcpAoi ? ' active' : ''}" data-mcp-aoi="${esc(r.id)}">${esc(r.short)}</button>`)
                .join('')}
            </div>
            <div class="tab-strip" id="chat-host-tabs" style="margin-bottom:0;">
              ${Object.entries(CHAT_HOSTS)
                .map(([k, v]) => `<button type="button" class="tab-btn${k === state.chatHost ? ' active' : ''}" data-chat-host="${k}">${esc(v.name)}</button>`)
                .join('')}
            </div>
          </div>

          <div class="hairline-grid-2">
            <div class="chat-shell ${esc(CHAT_HOSTS[state.chatHost].theme)}" id="chat-shell">
              <div class="chat-topbar">
                <span id="chat-host-lbl">${esc(CHAT_HOSTS[state.chatHost].badge)}</span>
                <span id="mcp-status" style="color:var(--green);">200 OK</span>
              </div>
              <div class="chat-body">
                <div class="chat-user-msg" id="chat-prompt">Show me the latest verified NASA radar analysis for Brahmaputra Valley, Assam.</div>
                <div class="chat-tool-pill" id="chat-tool">Called opennisar · get_evidence_card(aoi_id="assam_flood_2026")</div>
                <div class="chat-card">
                  <div style="padding:14px 16px;border-bottom:1px solid var(--line);">
                    <div class="mono" style="font-size:10.5px;color:var(--accent);margin-bottom:4px;" id="chat-cat">MONSOON FLOODS</div>
                    <strong style="display:block;font-size:15px;margin-bottom:4px;" id="chat-title">Cloud-Free Monsoon Flood Map — Assam</strong>
                    <div style="font-size:12.5px;color:var(--accent);font-weight:600;" id="chat-stat">6.9% open floodwater + 9.0% submerged farmland</div>
                  </div>
                  <div class="chat-card-img">
                    <img id="chat-img" src="/assets/maps/map_assam_soil_moisture.png" alt="AI chat evidence card" />
                  </div>
                  <div style="padding:12px 16px;font-size:13px;" id="chat-desc">Querying live PostGIS evidence card...</div>
                </div>
              </div>
            </div>

            <div class="code-box" style="border:none;">
              <div class="code-head">
                <span>LIVE POSTGIS JSON-RPC RESPONSE</span>
                <button type="button" class="hud-btn" data-copy-target="mcp-json-out">COPY JSON</button>
              </div>
              <pre class="code-pre" id="mcp-json-out" style="max-height:560px;overflow-y:auto;">Loading live response...</pre>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  async function callMcp(aoiId) {
    const r = REGIONS.find((x) => x.id === aoiId) || REGIONS[1];
    const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
    setTxt('chat-prompt', `Show me the latest verified NASA radar analysis for ${r.region}.`);
    setTxt('chat-tool', `Called opennisar · get_evidence_card(aoi_id="${aoiId}")`);
    setTxt('chat-cat', r.category.toUpperCase());
    setTxt('chat-title', r.title);
    setTxt('chat-stat', r.stat);
    setTxt('chat-desc', r.summary);
    const img = document.getElementById('chat-img');
    if (img) img.src = r.img;
    try {
      const res = await fetch('/mcp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_evidence_card', arguments: { aoi_id: aoiId } } }),
      });
      setTxt('mcp-status', `${res.status} ${res.ok ? 'OK' : 'ERR'}`);
      const json = await res.json();
      setTxt('mcp-json-out', JSON.stringify(json, null, 2));
    } catch (err) {
      setTxt('mcp-json-out', JSON.stringify({ error: String(err) }, null, 2));
    }
  }

  function bindMcp() {
    document.getElementById('mcp-client-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-mcp-client]');
      if (!b) return;
      const k = b.getAttribute('data-mcp-client');
      state.mcpClient = k;
      document.querySelectorAll('#mcp-client-tabs button').forEach((x) => x.classList.toggle('active', x.getAttribute('data-mcp-client') === k));
      document.getElementById('mcp-code-lbl').textContent = MCP_CLIENTS[k].label;
      document.getElementById('mcp-code-pre').textContent = MCP_CLIENTS[k].code;
    });
    document.getElementById('mcp-aoi-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-mcp-aoi]');
      if (!b) return;
      const id = b.getAttribute('data-mcp-aoi');
      state.mcpAoi = id;
      document.querySelectorAll('#mcp-aoi-tabs button').forEach((x) => x.classList.toggle('active', x.getAttribute('data-mcp-aoi') === id));
      callMcp(id);
    });
    document.getElementById('chat-host-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-chat-host]');
      if (!b) return;
      const k = b.getAttribute('data-chat-host');
      state.chatHost = k;
      document.querySelectorAll('#chat-host-tabs button').forEach((x) => x.classList.toggle('active', x.getAttribute('data-chat-host') === k));
      document.getElementById('chat-shell').className = `chat-shell ${CHAT_HOSTS[k].theme}`.trim();
      document.getElementById('chat-host-lbl').textContent = CHAT_HOSTS[k].badge;
    });
    callMcp(state.mcpAoi);
  }

  // ---------------- PAGE 5: DEVELOPERS (/developers) ----------------
  function renderDevelopers() {
    const pm = PLUGIN_MODES[state.pluginMode];
    return `
      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">For Engineers &amp; Cartographers · #![forbid(unsafe_code)]</p>
          <h1>Zero-FFI pure-Rust HDF5, formal proofs &amp; WASM tiles.</h1>
          <p class="lead">OpenNISAR eliminates the C <code>libhdf5</code> runtime dependency across macOS, Windows, Linux, and browsers — streaming 5 GB NASA granules over HTTPS Byte-Range in 6.82 s at 14.6 MB peak RAM.</p>

          <div class="table-wrap" style="margin-bottom:32px;">
            <table>
              <thead>
                <tr><th>Benchmark (13.2 GB Real Dec 2026 Granules)</th><th>Legacy libhdf5 (C FFI)</th><th>ONR-CORE (Safe Rust + zlib-rs)</th><th>Result</th></tr>
              </thead>
              <tbody>
                <tr><td>External System Libraries (<code>ldd</code>)</td><td class="mono">libhdf5 + libsz + libaec</td><td class="mono">0 external radar libs</td><td class="delta-good">Single static binary</td></tr>
                <tr><td>Release Binary / Startup RSS / Peak Scan RSS</td><td class="mono">3.4 MB / 13.8 MB / 45.8 MB</td><td class="mono">3.3 MB / 4.4 MB / 14.6 MB</td><td class="delta-good">3.1&times; lower RAM</td></tr>
                <tr><td>64-Tile Parallel Render (Mumbai GCOV / Uttarakhand GUNW)</td><td class="mono">44.8 / 48.3 tiles/s</td><td class="mono">171.1 / 179.3 tiles/s</td><td class="delta-good">3.8&times; faster</td></tr>
                <tr><td>Edge <code>#![no_std]</code> Unshuffle / Branchless dB</td><td class="mono">Scalar baseline</td><td class="mono">25.35 GB/s · 1,349.2 Mpx/s</td><td class="delta-good">9.9&times; – 11.2&times;</td></tr>
                <tr><td>ISRO V1.2.1 S-Band &amp; Kani Formal Verification</td><td class="mono">Manual checks</td><td class="mono">6 bugs proved absent · 32/32 tests</td><td class="delta-good">CI-verified</td></tr>
              </tbody>
            </table>
          </div>

          <p class="eyebrow">Maplore Studio Radar Plugin · opennisar-wasm</p>
          <h2>Interactive browser radar tile layer.</h2>
          <div class="studio-grid">
            <div class="obs-viewport-col">
              <div class="hud-bar">
                <span>MAPLORE STUDIO &middot; OPENNISAR-WASM</span>
                <span style="color:var(--green);" id="pl-ms">${esc(pm.tileMs)}</span>
              </div>
              <div style="padding:18px;display:flex;align-items:center;justify-content:center;min-height:320px;">
                <img id="pl-img" src="${esc(pm.img)}" alt="Maplore Studio radar layer" style="max-height:310px;object-fit:contain;opacity:${state.pluginOpacity / 100};filter:contrast(${state.pluginContrast}%);" />
              </div>
              <div class="legend-bar">
                <span id="pl-region">${esc(pm.region)}</span>
                <span class="mono" id="pl-legend">${esc(pm.legend)}</span>
              </div>
            </div>
            <div class="verify-panel">
              <span class="eyebrow" style="margin-bottom:0;">Radar Layer Mode</span>
              <div class="tab-strip" id="pl-mode-tabs" style="margin-bottom:0;">
                ${Object.entries(PLUGIN_MODES)
                  .map(([k, v]) => `<button type="button" class="tab-btn${k === state.pluginMode ? ' active' : ''}" data-pl-mode="${k}" style="font-size:12px;padding:7px 10px;">${esc(v.label)}</button>`)
                  .join('')}
              </div>
              <div>
                <div class="dossier-meta"><span>OPACITY</span><span id="pl-op-val">${state.pluginOpacity}%</span></div>
                <input class="studio-range" id="pl-op" type="range" min="25" max="100" value="${state.pluginOpacity}" />
              </div>
              <div>
                <div class="dossier-meta"><span>CONTRAST</span><span id="pl-ct-val">${state.pluginContrast}%</span></div>
                <input class="studio-range" id="pl-ct" type="range" min="70" max="150" value="${state.pluginContrast}" />
              </div>
              <div class="pin-callout mono" style="font-size:11.5px;word-break:break-all;" id="pl-fn">${esc(pm.fn)}</div>
            </div>
          </div>

          <div class="code-box">
            <div class="code-head">
              <span>plugins/maplore-studio-radar/radar-layer.js</span>
              <button type="button" class="hud-btn" data-copy-target="wasm-code">COPY</button>
            </div>
            <pre class="code-pre" id="wasm-code">import init, * as opennisar from 'opennisar-wasm';
import { OpenNisarRadarLayer } from './plugins/maplore-studio-radar/radar-layer.js';

await init();
const layer = new OpenNisarRadarLayer(opennisar, { mode: 'gunw', wavelengthM: 0.2384, minCoherence: 0.30, clipMm: 80.0 });
const imageData = layer.renderTile(256, 256, { unwrappedPhase, coherence });</pre>
          </div>
        </div>
      </section>
    `;
  }

  function bindDevelopers() {
    const img = document.getElementById('pl-img');
    const apply = () => {
      if (img) {
        img.style.opacity = String(state.pluginOpacity / 100);
        img.style.filter = `contrast(${state.pluginContrast}%)`;
      }
      document.getElementById('pl-op-val').textContent = `${state.pluginOpacity}%`;
      document.getElementById('pl-ct-val').textContent = `${state.pluginContrast}%`;
    };
    document.getElementById('pl-mode-tabs')?.addEventListener('click', (e) => {
      const b = e.target.closest('button[data-pl-mode]');
      if (!b) return;
      const k = b.getAttribute('data-pl-mode');
      state.pluginMode = k;
      const m = PLUGIN_MODES[k];
      document.querySelectorAll('#pl-mode-tabs button').forEach((x) => x.classList.toggle('active', x.getAttribute('data-pl-mode') === k));
      if (img) img.src = m.img;
      document.getElementById('pl-ms').textContent = m.tileMs;
      document.getElementById('pl-region').textContent = m.region;
      document.getElementById('pl-legend').textContent = m.legend;
      document.getElementById('pl-fn').textContent = m.fn;
    });
    document.getElementById('pl-op')?.addEventListener('input', (e) => { state.pluginOpacity = Number(e.target.value); apply(); });
    document.getElementById('pl-ct')?.addEventListener('input', (e) => { state.pluginContrast = Number(e.target.value); apply(); });
  }

  // ---------------- PAGE 6: PARTNERS (/pro) ----------------
  function renderPro() {
    return `
      <section class="section-tight">
        <div class="container">
          <p class="eyebrow">Open-Core + Institutional Infrastructure</p>
          <h1>Public science stays free. Rapid pipelines stay funded.</h1>
          <p class="lead">The public Web Reader, pure-Rust engine, 12-day Cycle Reports, and public MCP connector remain free and open. Institutional partners fund 6-hour urgent-response processing and dedicated regional hubs.</p>
          <div class="hairline-grid-3">
            <div class="cell">
              <span class="cell-num">01 / OPEN &amp; FREE</span>
              <div class="cell-metric">\$0</div>
              <h3>Citizens &amp; Open Science</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);">Zero-install Web Reader, open Rust &amp; WASM engine, 12-day Cycle Reports, and public Claude/ChatGPT MCP server.</p>
            </div>
            <div class="cell">
              <span class="cell-num">02 / ONR-RAPID</span>
              <div class="cell-metric">6-Hour SLA</div>
              <h3>Relief &amp; Research Labs</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);">Urgent-response GPU focusing, dedicated Himalayan &amp; delta watchlists, domain steward sign-off, and alert webhooks.</p>
            </div>
            <div class="cell">
              <span class="cell-num">03 / ENTERPRISE</span>
              <div class="cell-metric">Dedicated</div>
              <h3>Regional Sovereign Hub</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);">Private regional mirror, custom sensitive-site exclusion masks, full provenance audit logs, and private MCP endpoint.</p>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function bindCopy() {
    document.querySelectorAll('button[data-copy-target]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const el = document.getElementById(btn.getAttribute('data-copy-target'));
        if (!el) return;
        try {
          await navigator.clipboard.writeText(el.textContent || '');
          const orig = btn.textContent;
          btn.textContent = 'COPIED';
          setTimeout(() => { btn.textContent = orig; }, 1100);
        } catch (_) {}
      });
    });
  }

  function render(route) {
    const r = normRoute(route);
    updateNavActive(r);
    const app = document.getElementById('app');
    if (!app) return;
    if (r === '/read') { app.innerHTML = renderRead(); bindRead(); }
    else if (r === '/spacecraft') { app.innerHTML = renderSpacecraft(); }
    else if (r === '/mcp') { app.innerHTML = renderMcp(); bindMcp(); }
    else if (r === '/developers') { app.innerHTML = renderDevelopers(); bindDevelopers(); }
    else if (r === '/pro') { app.innerHTML = renderPro(); }
    else { app.innerHTML = renderHome(); bindHome(); }
    bindCopy();
  }

  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-route]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const target = a.getAttribute('data-route');
    if (window.location.pathname !== target) window.history.pushState({}, '', target);
    render(target);
    window.scrollTo({ top: 0, behavior: 'instant' });
  });

  window.addEventListener('popstate', () => render(window.location.pathname));
  render(window.location.pathname);
  hydrateLiveTelemetry();
})();
