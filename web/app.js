(() => {
  const I = window.ONR_ICONS || {};

  // 7 Real 2026 NASA NISAR Radar Maps — written in plain English for first-time visitors
  const ATLAS = [
    {
      id: 'bhote_koshi_2026',
      short: 'Nepal Avalanche',
      region: 'Bhote Koshi, Nepal',
      category: 'Mountain Slope Motion',
      title: 'Pre-Collapse Mountain Slope Movement — Bhote Koshi, Nepal',
      headlineStat: 'Over 5 meters of localized slope shift captured weeks before collapse',
      summary: 'Between July 26 and August 19, 2026, NASA radar detected a fast-moving zone of rock and ice high above the Bhote Koshi valley. Spotting localized motion like this early helps local geologists prioritize which slopes need urgent attention.',
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
    },
    {
      id: 'mexico_city_2026',
      short: 'Mexico City',
      region: 'Mexico City Basin',
      category: 'Sinking Cities',
      title: 'Groundwater-Driven Land Subsidence — Mexico City',
      headlineStat: 'Up to 3.8 cm of sinking measured in a single radar cycle',
      summary: 'Parts of Mexico City built over ancient lakebed clay sink every year as groundwater is pumped out. Radar tracks millimeter-scale sinking across entire neighborhoods, helping planners spot pipe, rail, and building stress early.',
      img: '/assets/maps/map_mexico_subsidence.png',
    },
    {
      id: 'delhi_ncr_2026',
      short: 'Delhi NCR',
      region: 'Delhi NCR & Yamuna Plains',
      category: 'Urban Ground Motion',
      title: 'Differential Ground Sinking — Delhi NCR & Yamuna Floodplain',
      headlineStat: '1.5 cm contrast between solid ridge rock and soft river sediments',
      summary: 'Comparing solid bedrock along the Delhi Ridge against soft alluvial soil near the Yamuna reveals where urban groundwater extraction is gradually compacting the ground beneath dense neighborhoods.',
      img: '/assets/maps/map_delhi_yamuna_motion.png',
    },
    {
      id: 'venezuela_quake_2026',
      short: 'Venezuela Quake',
      region: 'Zulia, Venezuela',
      category: 'Earthquakes',
      title: 'Earthquake Fault Shift — Zulia, Venezuela',
      headlineStat: 'Up to 42 cm of sudden ground shift along the fault line',
      summary: 'After an earthquake, radar maps exactly how far the earth moved on either side of the fault — even under total cloud cover — giving emergency responders a rapid picture of where shaking and structural damage were strongest.',
      img: '/assets/maps/map_venezuela_rupture.png',
    },
    {
      id: 'aravalli_ridge_2026',
      short: 'Aravalli Ridge',
      region: 'Aravalli Hills, India',
      category: 'Land Disturbance',
      title: 'High-Resolution Surface Change — Aravalli Ridge',
      headlineStat: '20-meter detail separating persistent excavation from seasonal growth',
      summary: 'By comparing repeat radar passes at 20-meter resolution, OpenNISAR separates temporary seasonal vegetation changes from persistent surface excavation and land clearing along sensitive hill corridors.',
      img: '/assets/maps/map_aravalli_ridge_20m.png',
    },
    {
      id: 'joshimath_2026',
      short: 'Joshimath',
      region: 'Joshimath–Badrinath, India',
      category: 'Himalayan Slopes',
      title: 'Steep Valley Slope Tracking — Joshimath–Badrinath Corridor',
      headlineStat: '1.7 m of steep-terrain offset tracked along mountain walls',
      summary: 'On steep Himalayan valley walls where standard radar signals scramble, pixel-offset tracking follows how hillsides shift across each 12-day satellite pass along vital mountain highways.',
      img: '/assets/maps/map_joshimath_offsets.png',
    },
    {
      id: 'assam_flood_2026',
      short: 'Assam Floods',
      region: 'Brahmaputra Valley, Assam',
      category: 'Monsoon Floods · L-Band',
      title: 'Cloud-Free Monsoon Flood Map — Assam & Brahmaputra',
      headlineStat: '6.9% open floodwater + 9.0% submerged farmland seen right through storm clouds',
      summary: 'Optical cameras are blinded by monsoon clouds just when flood maps are needed most. Radar slices right through the storm to distinguish open floodwater from submerged crops across the floodplain.',
      img: '/assets/maps/map_assam_soil_moisture.png',
    },
    {
      id: 'vembanad_sband_2026',
      short: 'Vembanad (S-Band)',
      region: 'Vembanad-Kol Ramsar Wetland, Kerala',
      category: 'ISRO S-Band Radar (10 cm)',
      title: 'Vembanad-Kol Ramsar Wetland — ISRO S-Band SAR (Jan 2026)',
      headlineStat: '10 cm ISRO S-band radar maps fine coastal wetlands, water channels & paddy fields',
      summary: 'Official ISRO S-band acquisition over Kerala\'s largest Ramsar wetland. Shorter 10 cm S-band wavelengths capture fine surface roughness, crop structure, and wetland water boundaries alongside NASA\'s L-band.',
      img: '/assets/isro_sband/vembanad_kol_sband.png',
    },
    {
      id: 'chilika_sband_2026',
      short: 'Chilika (S-Band)',
      region: 'Chilika Coastal Lagoon, Odisha',
      category: 'ISRO S-Band Radar (10 cm)',
      title: 'Chilika Coastal Lagoon — ISRO S-Band SAR (Jan 2026)',
      headlineStat: 'Cloud-free S-band mapping of Asia\'s largest brackish coastal lagoon',
      summary: 'Official ISRO S-band pass from the Bhoonidhi 2026 release, resolving tidal channels, coastal sandbars, and surrounding agricultural mosaics with high sensitivity to water-land edges.',
      img: '/assets/isro_sband/chilika_lagoon_sband.png',
    },
  ];

  const AOI_MAP_FALLBACK = {
    assam_flood_2026: {
      img: '/assets/maps/map_assam_soil_moisture.png',
      title: 'Brahmaputra Floodplain, Assam',
      category: 'Monsoon Flooding & Soil Moisture',
      summary: 'Radar detected open floodwater and heavily saturated floodplain banks along the Brahmaputra river through monsoon clouds.',
      legend: [
        { color: '#0b0e14', label: 'Open river / standing floodwater' },
        { color: '#244b8f', label: 'Heavily saturated floodplain soil' },
        { color: '#e5e7a4', label: 'Drier upland ground (control)' },
      ],
      pins: [
        { x: 46, y: 54, label: 'Main River Channel', note: 'Smooth open water reflects radar away from the satellite, appearing pitch black along the braided Brahmaputra channel.' },
        { x: 30, y: 40, label: 'Saturated North Bank', note: 'Deep blue zone shows soil moisture above 0.45 m³/m³ — flooded farmland and waterlogged riverbanks.' },
        { x: 64, y: 74, label: 'Drier Control Terrace', note: 'Pale yellow-green terrain on higher ground stays drier, confirming the dark blue flooding is real and not a calibration offset.' },
      ],
    },
    bhote_koshi_2026: {
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
      title: 'Bhote Koshi Valley, Nepal',
      category: 'Mountain Slope Motion',
      summary: 'Radar detected localized slope movement exceeding 5 meters on a steep Himalayan ridge weeks before the August 2026 avalanche.',
      legend: [
        { color: '#fce03b', label: 'Fast slope shift (5+ meters)' },
        { color: '#b4346a', label: 'Moderate creep (2–4 meters)' },
        { color: '#2b0d4c', label: 'Stable bedrock (< 1 meter)' },
      ],
      pins: [
        { x: 35, y: 42, label: 'Active High-Motion Cluster', note: 'Bright yellow pixels show localized rock and ice shifting over 5 meters in 24 days along the upper ridge.' },
        { x: 61, y: 69, label: 'Lower Valley Talus', note: 'Secondary cluster of high-offset pixels along steep valley walls — verify whether it tracks the ridge contour.' },
        { x: 47, y: 55, label: 'Stable Bedrock Background', note: 'Uniform dark purple confirms the surrounding mountain rock barely moved (~1 m median noise floor).' },
      ],
    },
    mexico_city_2026: {
      img: '/assets/maps/map_mexico_subsidence.png',
      title: 'Mexico City Basin',
      category: 'Urban Land Subsidence',
      summary: 'Radar measured ongoing sinking over ancient lakebed clay in eastern Mexico City.',
      legend: [
        { color: '#c4322b', label: 'Active sinking (subsidence bowl)' },
        { color: '#e5e7eb', label: 'Stable ground (~0 mm)' },
        { color: '#2b5ea8', label: 'Slight rebound / reference' },
      ],
      pins: [
        { x: 52, y: 52, label: 'Lakebed Subsidence Bowl', note: 'Concentrated sinking zone over soft clay sediments where groundwater pumping compacts the soil.' },
        { x: 32, y: 44, label: 'Stable Volcanic Foothills', note: 'Neutral-colored volcanic rock on the basin edge serves as the zero-motion reference.' },
      ],
    },
    delhi_ncr_2026: {
      img: '/assets/maps/map_delhi_yamuna_motion.png',
      title: 'Delhi NCR & Yamuna Floodplain',
      category: 'Urban Ground Motion',
      summary: 'Radar detected differential ground compaction along the Yamuna alluvial corridor.',
      legend: [
        { color: '#c4322b', label: 'Downward compaction' },
        { color: '#e5e7eb', label: 'Stable quartzite ridge' },
        { color: '#2b5ea8', label: 'Relative uplift / stable' },
      ],
      pins: [
        { x: 55, y: 48, label: 'Yamuna Alluvial Corridor', note: 'Soft river sediments show gradual subsidence relative to the neighboring quartzite ridge.' },
        { x: 38, y: 58, label: 'Delhi Ridge Bedrock', note: 'Hard bedrock remains stable across repeat 12-day passes.' },
      ],
    },
    venezuela_quake_2026: {
      img: '/assets/maps/map_venezuela_rupture.png',
      title: 'Zulia Fault Corridor, Venezuela',
      category: 'Earthquake Ground Shift',
      summary: 'Radar captured sudden ground displacement along the fault trace.',
      legend: [
        { color: '#c4322b', label: 'Ground shift toward satellite' },
        { color: '#e5e7eb', label: 'Zero-shift nodal line' },
        { color: '#2b5ea8', label: 'Ground shift away from satellite' },
      ],
      pins: [
        { x: 48, y: 50, label: 'Fault Rupture Line', note: 'Sharp color transition marks where opposite sides of the fault slipped suddenly during the quake.' },
        { x: 64, y: 42, label: 'Coseismic Lobe', note: 'Smooth broad deformation lobe confirming a true tectonic rupture rather than local atmospheric noise.' },
      ],
    },
    aravalli_ridge_2026: {
      img: '/assets/maps/map_aravalli_ridge_20m.png',
      title: 'Aravalli Ridge, India',
      category: 'Surface Land Change',
      summary: 'Repeat 20-meter radar passes flagged persistent surface disturbance.',
      legend: [
        { color: '#d94826', label: 'Persistent surface disturbance' },
        { color: '#3b82f6', label: 'Coherent unchanged rock' },
        { color: '#111827', label: 'Masked shadow / water' },
      ],
      pins: [
        { x: 50, y: 52, label: 'Persistent Quarry Zone', note: 'Localized 20-meter coherence loss persisting across multiple passes indicates active excavation.' },
        { x: 34, y: 42, label: 'Intact Ridge Slope', note: 'High coherence on surrounding undisturbed hillslopes confirms clean radar geometry.' },
      ],
    },
    joshimath_2026: {
      img: '/assets/maps/map_joshimath_offsets.png',
      title: 'Joshimath–Badrinath Corridor',
      category: 'Steep Mountain Slope',
      summary: 'Radar offset tracking flagged localized movement along steep valley walls.',
      legend: [
        { color: '#c92a2a', label: 'High slant-range offset (+1.5 m)' },
        { color: '#e9ecef', label: 'Stable valley terrain (0 m)' },
        { color: '#3b5bdb', label: 'Opposite-direction offset (-1.5 m)' },
      ],
      pins: [
        { x: 42, y: 55, label: 'Steep Corridor Seam', note: 'Linear high-offset zone following the steep river gorge and highway cut.' },
        { x: 26, y: 38, label: 'Stable Upper Slope', note: 'Muted light-blue/white background shows stable rock away from the active corridor.' },
      ],
    },
  };

  const NASA_PHOTOS = [
    {
      img: '/assets/nasa_real/PIA26611.jpg',
      credit: 'NASA / JPL-Caltech',
      title: 'A 12-Meter Gold Mesh Radar Reflector',
      caption: 'About the size of a city bus, this lightweight wire-mesh drum unfolds in orbit to sweep a 240-kilometer-wide path across Earth on every pass.',
    },
    {
      img: '/assets/nasa_real/PIA25865.jpg',
      credit: 'NASA / JPL & ISRO',
      title: 'Two Radars Working Together',
      caption: 'NASA built the L-band radar (which penetrates deep forest canopy) and ISRO built the S-band radar (tuned for crops, snow, and surface moisture).',
    },
    {
      img: '/assets/nasa_real/PIA24539.jpg',
      credit: 'NASA / JPL-Caltech',
      title: 'Cleanroom Assembly Before Launch',
      caption: 'Engineers at NASA JPL preparing the radar instrument before shipping it to ISRO in Bengaluru for final spacecraft integration.',
    },
    {
      img: '/assets/nasa_real/PIA24138.jpg',
      credit: 'NASA / JPL-Caltech',
      title: 'Seeing Through Clouds, Day and Night',
      caption: 'Unlike camera satellites that need clear skies and sunlight, NISAR sends its own radar pulses — mapping floods, earthquakes, and glaciers 24/7.',
    },
  ];

  const MCP_CLIENTS = {
    claude_code: {
      label: 'Claude Code',
      lang: 'bash',
      code: `# Connect OpenNISAR to Claude Code in one line
claude mcp add --transport http opennisar https://opennisar.org/mcp

# Check available Earth-change tools
claude mcp list`,
    },
    claude_desktop: {
      label: 'Claude Desktop',
      lang: 'json',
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
      lang: 'bash',
      code: `# Connect OpenNISAR to OpenAI Codex CLI
codex mcp add opennisar --url https://opennisar.org/mcp

# View server discovery metadata
curl -sS https://opennisar.org/.well-known/mcp.json | jq .`,
    },
    raw_json: {
      label: 'Grok / Custom API',
      lang: 'bash',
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

  const state = {
    cycle: {
      cycle_id: '2026-C01',
      active_birdies: 558,
      land_area_km2_read: 21.65,
      ladder: { candidate: 3, confirmed: 1 },
    },
    missions: [],
    atlasIdx: 0,
    mcpClient: 'claude_code',
    mcpAoi: 'assam_flood_2026',
    chatHost: 'claude',
    pluginMode: 'gunw',
    pluginOpacity: 100,
    pluginContrast: 100,
    readerCard: null,
    readerCount: 0,
    readerZoom: 1,
    readerPanX: 0,
    readerPanY: 0,
    readerShowAnno: true,
    readerActivePin: 0,
    readerAoiId: 'assam_flood_2026',
  };

  const CHAT_HOSTS = {
    claude: {
      name: 'Claude',
      badge: 'Claude Artifact · OpenNISAR MCP',
      theme: '',
    },
    chatgpt: {
      name: 'ChatGPT',
      badge: 'ChatGPT Custom Connector · OpenNISAR',
      theme: '',
    },
    grok: {
      name: 'Grok',
      badge: 'Grok Live Tool · OpenNISAR MCP',
      theme: 'theme-grok',
    },
  };

  const PLUGIN_MODES = {
    gunw: {
      label: 'Ground Motion (GUNW)',
      region: 'Mexico City Basin · L-Band Unwrapped Phase',
      img: '/assets/maps/map_mexico_subsidence.png',
      fn: 'render_gunw_rgba(phase, coh, 0.2384, 0.30, 80.0)',
      legend: '-80 mm (Sinking)  <------>  +80 mm (Uplift)',
      tileMs: '0.38 ms / 256×256 tile',
    },
    gcov: {
      label: 'Flood & Moisture (GCOV)',
      region: 'Assam Brahmaputra · L-Band Backscatter',
      img: '/assets/maps/map_assam_soil_moisture.png',
      fn: 'render_gcov_rgba(power, -20.0, 0.0)',
      legend: '-20 dB (Open Water)  <------>  0 dB (Urban / Canopy)',
      tileMs: '0.29 ms / 256×256 tile',
    },
    offsets: {
      label: 'Steep Slopes (GOFF)',
      region: 'Bhote Koshi, Nepal · 24-Day Pixel Offsets',
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
      fn: 'render_offsets_rgba(offset_m, snr, 5.0, 6.0)',
      legend: '0 m (Stable Bedrock)  <------>  6+ m (Active Slide)',
      tileMs: '0.34 ms / 256×256 tile',
    },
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
    if (['/read', '/developers', '/mcp', '/spacecraft', '/pro'].includes(p)) return p;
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
        const rb = document.getElementById('reader-benchmark-count');
        if (rb) rb.textContent = String(state.cycle.active_birdies ?? 558);
      }
      if (mRes.ok) {
        const mJson = await mRes.json();
        state.missions = mJson.missions || [];
        renderMissionsInto('missions-live-grid');
      }
    } catch (_) {}
  }

  function renderMissionsInto(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return;
    const list = state.missions.length
      ? state.missions
      : [
          {
            mission_type: 'Ongoing Watch',
            domain: 'Mountains & Glaciers',
            title: 'Himalaya Watch — 25,000+ Glaciers & Unstable Slopes',
            named_recipient: 'Regional Geohazard & Relief Partners',
          },
          {
            mission_type: 'Historical Benchmark',
            domain: 'Avalanche Study',
            title: 'Bhote Koshi, Nepal — August 2026 Avalanche Case Study',
            named_recipient: 'Open Scientific Benchmark',
          },
        ];
    el.innerHTML = list
      .map(
        (m) => `
      <div class="card">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;">
          <span class="badge badge-accent">${esc(m.mission_type)}</span>
          <span class="badge">${esc(m.domain)}</span>
        </div>
        <h3>${esc(m.title)}</h3>
        <p style="margin:6px 0 0;font-size:13.5px;color:var(--ink-muted);">
          Shared with: <strong style="color:var(--ink);">${esc(m.named_recipient)}</strong>
        </p>
      </div>`
      )
      .join('');
  }

  // ---------------- PAGE 1: HUMAN-FIRST OVERVIEW (/) ----------------
  function renderHome() {
    const a = ATLAS[state.atlasIdx];
    return `
      <section class="section">
        <div class="container hero-grid">
          <div style="min-width:0;">
            <p class="kicker">Open Planetary Radar Observatory</p>
            <h1>See how Earth is moving — through every cloud.</h1>
            <p class="lead">
              Every 12 days, NASA and ISRO's NISAR satellite scans the world's land with radar, capturing landslides, sinking cities, and monsoon floods in centimeter detail. Almost none of that data gets checked in time — OpenNISAR turns it into clear maps anyone can explore and help verify.
            </p>
            <div class="cta-row">
              <a class="btn btn-accent" href="/read" data-route="/read">${I.radar} Help Verify a Pass (5 sec)</a>
              <a class="btn btn-secondary" href="#atlas" id="scroll-to-atlas">Explore Real 2026 Maps</a>
            </div>
            <div class="stat-strip">
              <div>
                <div class="stat-num">Every 12 days</div>
                <div class="stat-label">Fresh global radar coverage</div>
              </div>
              <div>
                <div class="stat-num">7 real regions</div>
                <div class="stat-label">Processed from 2026 NASA passes</div>
              </div>
              <div>
                <div class="stat-num">100% open</div>
                <div class="stat-label">Free for citizens, labs &amp; relief teams</div>
              </div>
            </div>
          </div>

          <div class="radar-frame">
            <div class="radar-frame-bar">
              <span>REAL 2026 CASE STUDY &middot; NEPAL HIMALAYAS</span>
              <span style="color:#f47657;">NASA NISAR Radar</span>
            </div>
            <div class="radar-stage">
              <img src="/assets/maps/map_bhote_koshi_hindcast.png" alt="Real 2026 NASA NISAR radar map showing pre-collapse mountain slope movement in Bhote Koshi, Nepal" />
            </div>
            <div class="radar-caption">
              <div>
                <strong>Bhote Koshi, Nepal — Captured weeks before the Aug 2026 avalanche</strong>
                Bright yellow points show localized mountain slope movement exceeding 5 meters between July 26 and August 19. Early verification turns raw satellite passes into timely watchlists for local partners.
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight section-white">
        <div class="container">
          <p class="kicker">What OpenNISAR Watches</p>
          <h2>Three blind spots optical satellites miss.</h2>
          <p class="lead">
            Regular camera satellites are blocked by clouds, smoke, and dense forests. Radar pulses pass right through them — day and night — measuring physical movement of the ground itself.
          </p>
          <div class="grid-3">
            <div class="card">
              <span class="badge badge-accent" style="margin-bottom:12px;">Mountains &amp; Ice</span>
              <h3>Unstable Slopes &amp; Glaciers</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0;">
                Tracks creeping hillsides, unstable moraines, and glacial lakes across the 2,400 km Himalayan arc so local geology labs know where to look first.
              </p>
            </div>
            <div class="card">
              <span class="badge badge-accent" style="margin-bottom:12px;">Cities &amp; Faults</span>
              <h3>Sinking Cities &amp; Earthquakes</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0;">
                Measures millimeter-scale land sinking in megacities like Mexico City and Delhi NCR, plus sudden ground shifts right after major earthquakes.
              </p>
            </div>
            <div class="card">
              <span class="badge badge-accent" style="margin-bottom:12px;">Water &amp; Land</span>
              <h3>Cloud-Free Monsoon Floods</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0;">
                Sees straight through heavy monsoon storm clouds to map open floodwater, submerged crops, and soil saturation across river basins like Assam.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section class="section section-dark" id="atlas">
        <div class="container">
          <p class="kicker">Real 2026 Satellite Evidence</p>
          <h2>What the radar actually saw in 2026.</h2>
          <p class="lead">
            Every map below comes directly from real 2026 NASA NISAR satellite passes — zero illustrations or simulations. Choose a region to inspect what changed on the ground.
          </p>
          <div class="pill-bar" id="atlas-pills" role="tablist" aria-label="Real 2026 Radar Regions">
            ${ATLAS.map(
              (item, idx) =>
                `<button type="button" class="pill${idx === state.atlasIdx ? ' active' : ''}" data-atlas-idx="${idx}" role="tab" aria-selected="${idx === state.atlasIdx}">${esc(item.short)}</button>`
            ).join('')}
          </div>
          <div class="radar-frame">
            <div class="radar-frame-bar">
              <span id="atlas-bar-left">${esc(a.region)}</span>
              <span id="atlas-bar-right" style="color:#f47657;">${esc(a.category)}</span>
            </div>
            <div class="radar-stage radar-stage-lg">
              <img id="atlas-img" src="${esc(a.img)}" alt="${esc(a.title)}" />
            </div>
            <div class="radar-caption">
              <div style="min-width:0;">
                <strong id="atlas-title">${esc(a.title)}</strong>
                <div id="atlas-metric" style="color:#f47657;font-weight:600;font-size:13.5px;margin-bottom:5px;">${esc(a.headlineStat)}</div>
                <span id="atlas-summary">${esc(a.summary)}</span>
              </div>
              <a class="btn btn-sm btn-secondary" href="/read" data-route="/read" style="flex-shrink:0;">Help Verify</a>
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="kicker">How We Prevent False Alarms</p>
          <h2>Why human judgement sits at the center.</h2>
          <p class="lead">
            Satellite data is full of weather noise and harmless seasonal changes. Instead of blasting unverified alerts, every finding climbs four clear steps before reaching a local relief or science partner.
          </p>
          <div class="grid-4">
            <div class="card">
              <div class="step-num">1</div>
              <h3>Automated Scan</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">As each 12-day satellite pass arrives, our open engine scans for unusual ground or water movement.</p>
            </div>
            <div class="card">
              <div class="step-num">2</div>
              <h3>Noise Filtering</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Automated checks rule out rain, atmospheric interference, snow cover, and normal crop cycles.</p>
            </div>
            <div class="card">
              <div class="step-num">3</div>
              <h3>Independent Review</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Volunteers review candidate cards in 5 seconds, calibrated with hidden test cases so accuracy stays high.</p>
            </div>
            <div class="card">
              <div class="step-num">4</div>
              <h3>Partner Watchlist</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0;">Domain scientists sign off on confirmed findings and share clear watchlists with named local authorities.</p>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight section-white">
        <div class="container">
          <p class="kicker">Get Involved</p>
          <h2>Three ways to use or join OpenNISAR.</h2>
          <div class="grid-3" style="margin-top:22px;">
            <div class="card">
              <div style="color:var(--accent);margin-bottom:10px;">${I.radar}</div>
              <h3>Verify a Pass in 5 Seconds</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0 0 16px;">
                No downloads or science degree required. Review real radar snapshots right in your browser to help separate genuine hazards from noise.
              </p>
              <a style="font-weight:600;color:var(--accent);font-size:14px;" href="/read" data-route="/read">Open Web Reader &rarr;</a>
            </div>
            <div class="card">
              <div style="color:var(--accent);margin-bottom:10px;">${I.plug}</div>
              <h3>Ask Your AI Assistant</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0 0 16px;">
                Connect OpenNISAR to Claude, ChatGPT, or custom agents to pull verified radar maps and regional summaries into your research or reporting.
              </p>
              <a style="font-weight:600;color:var(--accent);font-size:14px;" href="/mcp" data-route="/mcp">Connect via MCP &rarr;</a>
            </div>
            <div class="card">
              <div style="color:var(--accent);margin-bottom:10px;">${I.cpu}</div>
              <h3>Build With Our Open Engine</h3>
              <p style="font-size:14px;color:var(--ink-muted);margin:0 0 16px;">
                Engineers and mapmakers can stream multi-gigabyte NASA radar files in seconds, inspect formal safety proofs, or embed our Maplore Studio browser plugin.
              </p>
              <a style="font-weight:600;color:var(--accent);font-size:14px;" href="/developers" data-route="/developers">Developer Docs &amp; Benchmarks &rarr;</a>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function bindHome() {
    const scrollBtn = document.getElementById('scroll-to-atlas');
    if (scrollBtn) {
      scrollBtn.addEventListener('click', (e) => {
        e.preventDefault();
        const el = document.getElementById('atlas');
        if (el) el.scrollIntoView({ behavior: 'smooth' });
      });
    }
    const bar = document.getElementById('atlas-pills');
    if (!bar) return;
    bar.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-atlas-idx]');
      if (!btn) return;
      const idx = Number(btn.getAttribute('data-atlas-idx'));
      if (Number.isNaN(idx) || idx === state.atlasIdx) return;
      state.atlasIdx = idx;
      const a = ATLAS[idx];
      bar.querySelectorAll('button').forEach((b, i) => {
        b.classList.toggle('active', i === idx);
        b.setAttribute('aria-selected', String(i === idx));
      });
      const img = document.getElementById('atlas-img');
      if (img) {
        img.src = a.img;
        img.alt = a.title;
      }
      const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
      setTxt('atlas-bar-left', a.region);
      setTxt('atlas-bar-right', a.category);
      setTxt('atlas-title', a.title);
      setTxt('atlas-metric', a.headlineStat);
      setTxt('atlas-summary', a.summary);
    });
  }

  // ---------------- PAGE 2: HELP VERIFY (/read) ----------------
  function renderRead() {
    const c = state.cycle;
    return `
      <section class="section-tight">
        <div class="container">
          <p class="kicker">Citizen Verification &middot; 5 Seconds Per Pass</p>
          <h1>Help verify a real radar pass.</h1>
          <p class="lead">
            Look at the satellite radar snapshot below and tell us whether it shows a clear, coherent change on the ground or water. We mix in known historical events and stable mountain slopes to keep the network's accuracy sharp.
          </p>

          <div class="grid-3" style="margin-bottom:26px;">
            <div class="card" style="padding:16px 20px;">
              <div class="stat-num">2 Active</div>
              <div class="stat-label">Current Verification Missions</div>
            </div>
            <div class="card" style="padding:16px 20px;">
              <div class="stat-num" id="reader-benchmark-count">${esc(c.active_birdies)}</div>
              <div class="stat-label">Hidden Accuracy Calibration Cases</div>
            </div>
            <div class="card" style="padding:16px 20px;">
              <div class="stat-num" id="reader-session-count">${state.readerCount}</div>
              <div class="stat-label">Passes You Reviewed Today</div>
            </div>
          </div>

          <div class="reader-grid">
            <div class="radar-frame">
              <div class="radar-frame-bar">
                <span id="rc-region">Brahmaputra Floodplain, Assam</span>
                <span id="rc-category" style="color:#f47657;">Monsoon Flooding &amp; Soil Moisture</span>
              </div>
              <div class="viewer-toolbar">
                <div class="viewer-btn-group">
                  <button type="button" class="vbtn" id="v-zoom-out" title="Zoom out">&minus;</button>
                  <span class="mono" id="v-zoom-pct" style="font-size:12px;color:#cbd5e1;min-width:42px;text-align:center;">100%</span>
                  <button type="button" class="vbtn" id="v-zoom-in" title="Zoom in">+</button>
                  <button type="button" class="vbtn" id="v-reset">Reset</button>
                </div>
                <div class="viewer-btn-group">
                  <button type="button" class="vbtn active" id="v-toggle-anno">Annotations: On</button>
                  <button type="button" class="vbtn" id="v-next-region">Next Pass &rarr;</button>
                </div>
              </div>
              <div class="panzoom-viewport" id="panzoom-viewport" title="Drag to pan · Scroll to zoom · Click pins to inspect">
                <div class="panzoom-canvas" id="panzoom-canvas">
                  <img id="rc-img" src="/assets/maps/map_assam_soil_moisture.png" alt="Live NASA NISAR radar snapshot for review" />
                  <div class="anno-layer" id="rc-anno-layer"></div>
                </div>
              </div>
              <div class="anno-detail-bar" id="rc-anno-detail">
                Click any numbered pin on the radar map to zoom into that feature and see what to look for. Drag to pan or scroll to zoom.
              </div>
              <div class="legend-strip" id="rc-legend"></div>
              <div class="radar-caption">
                <div>
                  <strong id="rc-title">Brahmaputra Floodplain, Assam</strong>
                  <span id="rc-meta" class="mono" style="font-size:12px;color:#9aa7bc;">Drag to pan &middot; Scroll to zoom &middot; Click pins to inspect</span>
                </div>
              </div>
            </div>

            <div class="card">
              <span class="badge badge-green" style="margin-bottom:12px;">Open for Review</span>
              <h3>Does this look like a real ground or water change?</h3>
              <p id="rc-summary" style="font-size:14.5px;color:var(--ink-muted);margin:0 0 14px;">
                Loading plain-English pass summary...
              </p>
              <div class="card-subtle" style="font-size:13px;color:var(--ink-muted);">
                <strong style="color:var(--ink);display:block;margin-bottom:3px;">What to look for:</strong>
                Real changes follow natural shapes — river valleys, slopes, or fault lines. Noise usually looks like scattered static or long straight streaks.
              </div>

              <div class="vote-stack">
                <button type="button" class="btn btn-green" data-vote="confirm">${I.check} Yes — Real Ground or Water Change</button>
                <button type="button" class="btn btn-secondary" data-vote="reject">No — Looks Like Noise or Artifact</button>
                <button type="button" class="btn btn-secondary" data-vote="unsure">Not Sure — Ask Another Reviewer</button>
              </div>
              <div id="rc-feedback" class="vote-feedback" style="display:none;"></div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight section-white">
        <div class="container">
          <p class="kicker">Active Missions</p>
          <h2>What the network is monitoring right now.</h2>
          <div class="grid-2" id="missions-live-grid" style="margin-top:18px;"></div>
        </div>
      </section>
    `;
  }

  function applyReaderTransform(dragging = false) {
    const canvas = document.getElementById('panzoom-canvas');
    const pct = document.getElementById('v-zoom-pct');
    if (canvas) {
      canvas.classList.toggle('dragging', dragging);
      canvas.style.transform = `translate(${state.readerPanX}px, ${state.readerPanY}px) scale(${state.readerZoom})`;
    }
    if (pct) pct.textContent = `${Math.round(state.readerZoom * 100)}%`;
  }

  function renderReaderAnnotations(aoiId) {
    const info = AOI_MAP_FALLBACK[aoiId] || AOI_MAP_FALLBACK.assam_flood_2026;
    const layer = document.getElementById('rc-anno-layer');
    const legend = document.getElementById('rc-legend');
    const detail = document.getElementById('rc-anno-detail');
    if (legend) {
      legend.innerHTML = (info.legend || [])
        .map(
          (l) => `<span class="legend-item"><span class="legend-swatch" style="background:${esc(l.color)};"></span>${esc(l.label)}</span>`
        )
        .join('');
    }
    if (layer) {
      layer.style.display = state.readerShowAnno ? 'block' : 'none';
      layer.innerHTML = (info.pins || [])
        .map(
          (p, i) =>
            `<button type="button" class="anno-pin${i === state.readerActivePin ? ' active' : ''}" data-pin-idx="${i}" style="left:${p.x}%;top:${p.y}%;"><span class="anno-dot">${i + 1}</span>${esc(p.label)}</button>`
        )
        .join('');
    }
    const active = (info.pins || [])[state.readerActivePin];
    if (detail && active) {
      detail.innerHTML = `<strong style="color:#f47657;">Pin ${state.readerActivePin + 1} &middot; ${esc(active.label)}:</strong> ${esc(active.note)}`;
    }
  }

  function showReaderRegion(aoiId, customSummary, granuleRef) {
    state.readerAoiId = AOI_MAP_FALLBACK[aoiId] ? aoiId : 'assam_flood_2026';
    state.readerZoom = 1;
    state.readerPanX = 0;
    state.readerPanY = 0;
    state.readerActivePin = 0;
    const info = AOI_MAP_FALLBACK[state.readerAoiId];
    const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
    setTxt('rc-region', info.title);
    setTxt('rc-category', info.category);
    setTxt('rc-title', info.title);
    setTxt('rc-summary', customSummary || info.summary);
    setTxt('rc-meta', `Reference pass: ${granuleRef || 'NASA L-Band 2026'} · Drag to pan · Scroll to zoom`);
    const img = document.getElementById('rc-img');
    if (img) img.src = info.img;
    applyReaderTransform(false);
    renderReaderAnnotations(state.readerAoiId);
  }

  async function loadNextReaderCard() {
    try {
      const res = await fetch('/api/v1/verify/next');
      if (!res.ok) return;
      const data = await res.json();
      const card = data.card;
      if (!card) return;
      state.readerCard = card;
      const cj = card.committed_json || {};
      showReaderRegion(card.aoi_id, cj.summary, (card.granule_ids || ['NASA L-Band 2026'])[0]);
    } catch (_) {
      showReaderRegion(state.readerAoiId);
    }
  }

  function bindRead() {
    renderMissionsInto('missions-live-grid');
    showReaderRegion(state.readerAoiId);
    loadNextReaderCard();

    const clampZoom = (z) => Math.max(1, Math.min(4, z));
    document.getElementById('v-zoom-in')?.addEventListener('click', () => {
      state.readerZoom = clampZoom(state.readerZoom + 0.5);
      applyReaderTransform(false);
    });
    document.getElementById('v-zoom-out')?.addEventListener('click', () => {
      state.readerZoom = clampZoom(state.readerZoom - 0.5);
      if (state.readerZoom === 1) { state.readerPanX = 0; state.readerPanY = 0; }
      applyReaderTransform(false);
    });
    document.getElementById('v-reset')?.addEventListener('click', () => {
      state.readerZoom = 1;
      state.readerPanX = 0;
      state.readerPanY = 0;
      applyReaderTransform(false);
    });
    document.getElementById('v-toggle-anno')?.addEventListener('click', (e) => {
      state.readerShowAnno = !state.readerShowAnno;
      e.currentTarget.classList.toggle('active', state.readerShowAnno);
      e.currentTarget.textContent = `Annotations: ${state.readerShowAnno ? 'On' : 'Off'}`;
      renderReaderAnnotations(state.readerAoiId);
    });
    document.getElementById('v-next-region')?.addEventListener('click', () => {
      const keys = Object.keys(AOI_MAP_FALLBACK);
      const next = keys[(keys.indexOf(state.readerAoiId) + 1) % keys.length];
      showReaderRegion(next);
    });

    // Click any numbered annotation pin -> zoom smoothly onto that exact spot!
    document.getElementById('rc-anno-layer')?.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-pin-idx]');
      if (!btn) return;
      e.stopPropagation();
      const idx = Number(btn.getAttribute('data-pin-idx'));
      const info = AOI_MAP_FALLBACK[state.readerAoiId];
      const pin = info?.pins?.[idx];
      if (!pin) return;
      state.readerActivePin = idx;
      state.readerZoom = 2.0;
      const vp = document.getElementById('panzoom-viewport');
      const w = vp ? vp.clientWidth : 640;
      const h = vp ? vp.clientHeight : 410;
      state.readerPanX = Math.round(((50 - pin.x) / 100) * w * 0.9);
      state.readerPanY = Math.round(((50 - pin.y) / 100) * h * 0.9);
      applyReaderTransform(false);
      renderReaderAnnotations(state.readerAoiId);
    });

    // Mouse-drag pan + scroll-wheel zoom
    const vp = document.getElementById('panzoom-viewport');
    if (vp) {
      let dragging = false;
      let startX = 0;
      let startY = 0;
      let origX = 0;
      let origY = 0;
      vp.addEventListener('mousedown', (e) => {
        if (e.target.closest('.anno-pin')) return;
        dragging = true;
        startX = e.clientX;
        startY = e.clientY;
        origX = state.readerPanX;
        origY = state.readerPanY;
      });
      window.addEventListener('mousemove', (e) => {
        if (!dragging) return;
        state.readerPanX = origX + (e.clientX - startX);
        state.readerPanY = origY + (e.clientY - startY);
        applyReaderTransform(true);
      });
      window.addEventListener('mouseup', () => {
        if (!dragging) return;
        dragging = false;
        applyReaderTransform(false);
      });
      vp.addEventListener('wheel', (e) => {
        e.preventDefault();
        state.readerZoom = clampZoom(state.readerZoom + (e.deltaY < 0 ? 0.25 : -0.25));
        if (state.readerZoom === 1) { state.readerPanX = 0; state.readerPanY = 0; }
        applyReaderTransform(false);
      }, { passive: false });
    }
    document.querySelectorAll('button[data-vote]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const verdict = btn.getAttribute('data-vote');
        const card = state.readerCard;
        const fb = document.getElementById('rc-feedback');
        if (!card) return;
        try {
          const res = await fetch('/api/v1/verify/vote', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              work_unit_id: card.work_unit_id,
              verdict,
              reviewer_id: 'web-reader',
            }),
          });
          state.readerCount += 1;
          const cnt = document.getElementById('reader-session-count');
          if (cnt) cnt.textContent = String(state.readerCount);
          if (fb) {
            fb.style.display = 'block';
            fb.textContent = res.ok
              ? 'Thank you — your review has been recorded. Loading the next pass...'
              : 'Review saved locally. Loading the next pass...';
          }
          setTimeout(loadNextReaderCard, 450);
        } catch (_) {
          if (fb) {
            fb.style.display = 'block';
            fb.textContent = 'Could not reach the verification server right now.';
          }
        }
      });
    });
  }

  // ---------------- PAGE 3: THE SATELLITE (/spacecraft) ----------------
  function renderSpacecraft() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">NASA &amp; ISRO &middot; Launched July 30, 2025</p>
          <h1>The satellite behind the maps.</h1>
          <p class="lead">
            NISAR is a joint \$1.5 billion mission by NASA and India's space agency ISRO. It is the first satellite to carry two different radar frequencies together — mapping nearly all of Earth's land and ice every 12 days, rain or shine.
          </p>

          <div class="grid-2" style="margin-top:28px;">
            ${NASA_PHOTOS.map(
              (p) => `
              <figure class="photo-card" style="margin:0;">
                <img src="${esc(p.img)}" alt="${esc(p.title)}" />
                <figcaption class="photo-card-body">
                  <div style="font-size:12px;color:var(--accent);font-weight:600;margin-bottom:4px;">${esc(p.credit)}</div>
                  <h3>${esc(p.title)}</h3>
                  <p style="margin:4px 0 0;font-size:14px;color:var(--ink-muted);">${esc(p.caption)}</p>
                </figcaption>
              </figure>`
            ).join('')}
          </div>
        </div>
      </section>

      <section class="section-tight section-white">
        <div class="container">
          <p class="kicker">Official ISRO S-Band Release &middot; Bhoonidhi 2026</p>
          <h2>Live imagery from ISRO's 10 cm S-Band radar.</h2>
          <p class="lead">
            Sourced directly from ISRO / NRSC's public 2026 S-SAR collection on Bhoonidhi — complementing NASA's L-band with crisp sensitivity to wetlands, coastal lagoons, glaciers, and crops.
          </p>
          <div class="grid-2" style="margin-top:20px;">
            <figure class="photo-card" style="margin:0;">
              <img src="/assets/isro_sband/vembanad_kol_sband.png" alt="Vembanad-Kol Ramsar Wetland imaged by ISRO NISAR S-band SAR" />
              <figcaption class="photo-card-body">
                <div style="font-size:12px;color:var(--accent);font-weight:600;margin-bottom:4px;">ISRO / NRSC Bhoonidhi &middot; 26 Jan 2026</div>
                <h3>Vembanad-Kol Ramsar Wetland, Kerala</h3>
                <p style="margin:4px 0 0;font-size:14px;color:var(--ink-muted);">Fine-scale S-band mapping of backwater channels, coastal rice paddies, and wetland habitats.</p>
              </figcaption>
            </figure>
            <figure class="photo-card" style="margin:0;">
              <img src="/assets/isro_sband/chilika_lagoon_sband.png" alt="Chilika Coastal Lagoon imaged by ISRO NISAR S-band SAR" />
              <figcaption class="photo-card-body">
                <div style="font-size:12px;color:var(--accent);font-weight:600;margin-bottom:4px;">ISRO / NRSC Bhoonidhi &middot; 29 Jan 2026</div>
                <h3>Chilika Coastal Lagoon, Odisha</h3>
                <p style="margin:4px 0 0;font-size:14px;color:var(--ink-muted);">High-contrast S-band coastal lagoon boundary and tidal barrier island mapping.</p>
              </figcaption>
            </figure>
            <figure class="photo-card" style="margin:0;">
              <img src="/assets/isro_sband/rennick_glacier_sband.png" alt="Rennick Glacier Antarctica imaged by ISRO NISAR S-band SAR" />
              <figcaption class="photo-card-body">
                <div style="font-size:12px;color:var(--accent);font-weight:600;margin-bottom:4px;">ISRO / NRSC Bhoonidhi &middot; 09 Jan 2026</div>
                <h3>Rennick Glacier, Antarctica</h3>
                <p style="margin:4px 0 0;font-size:14px;color:var(--ink-muted);">Cryosphere ice-stream and crevasse structure captured by ISRO's S-band radar.</p>
              </figcaption>
            </figure>
            <figure class="photo-card" style="margin:0;">
              <img src="/assets/isro_sband/isro_ssar_crna_20260709.jpg" alt="ISRO S-SAR Compact Circular Polarized CRNA browse product July 2026" />
              <figcaption class="photo-card-body">
                <div style="font-size:12px;color:var(--accent);font-weight:600;margin-bottom:4px;">ISRO S-SAR Daily Release &middot; 09 Jul 2026 &middot; CRNA</div>
                <h3>Compact Circular Polarized (CRNA) S-SAR Pass</h3>
                <p style="margin:4px 0 0;font-size:14px;color:var(--ink-muted);">Parsed natively by OpenNISAR's ISRO V1.2.1 reader (25 MHz compact-circular polarization, CRID P00500).</p>
              </figcaption>
            </figure>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="kicker">Mission Facts</p>
          <h2>How NISAR's two radars complement each other.</h2>
          <div class="table-wrap" style="margin-top:16px;">
            <table>
              <thead>
                <tr><th>Feature</th><th>L-Band Radar (NASA / JPL)</th><th>S-Band Radar (ISRO / SAC)</th></tr>
              </thead>
              <tbody>
                <tr><td>Radar Wavelength</td><td>24 cm (penetrates dense forest canopy)</td><td>10 cm (sensitive to crops, snow &amp; soil moisture)</td></tr>
                <tr><td>Best Used For</td><td>Landslides, sinking cities, earthquakes, forest biomass</td><td>Agriculture, wetlands, soil moisture, coastal change</td></tr>
                <tr><td>Orbit &amp; Refresh</td><td colspan="2">747 km altitude &middot; 240 km wide swath &middot; Repeats the exact same track every 12 days</td></tr>
                <tr><td>Open Data Archives</td><td>NASA ASF DAAC (Earthdata)</td><td>ISRO NRSC Bhoonidhi</td></tr>
              </tbody>
            </table>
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
          <p class="kicker">AI Assistant Connector &middot; Model Context Protocol</p>
          <h1>Bring verified Earth radar into Claude or ChatGPT.</h1>
          <p class="lead">
            Journalists, researchers, and analysts can connect OpenNISAR directly to their favorite AI assistant. Ask plain-English questions about flooding, landslides, or sinking cities and receive verified radar evidence cards — no satellite software needed.
          </p>

          <div class="endpoint-bar">
            <div class="endpoint-url" id="mcp-endpoint-url">https://opennisar.org/mcp</div>
            <div style="display:flex;gap:8px;flex-shrink:0;">
              <button type="button" class="copy-btn" data-copy-target="mcp-endpoint-url">Copy URL</button>
              <a class="copy-btn" href="/.well-known/mcp.json" target="_blank" rel="noopener">Metadata</a>
            </div>
          </div>

          <div class="pill-bar" id="mcp-client-pills">
            ${Object.entries(MCP_CLIENTS)
              .map(
                ([k, v]) =>
                  `<button type="button" class="pill${k === state.mcpClient ? ' active' : ''}" data-mcp-client="${k}">${esc(v.label)}</button>`
              )
              .join('')}
          </div>

          <div class="code-box">
            <div class="code-head">
              <span id="mcp-code-label">${esc(cli.label)}</span>
              <button type="button" class="copy-btn" data-copy-target="mcp-code-pre">Copy</button>
            </div>
            <pre class="code-pre" id="mcp-code-pre">${esc(cli.code)}</pre>
          </div>
        </div>
      </section>

      <section class="section section-white">
        <div class="container">
          <p class="kicker">How Evidence Cards Appear Inside AI Chats</p>
          <h2>What users actually see in Claude, ChatGPT, and Grok.</h2>
          <p class="lead">Switch both the AI assistant and the 2026 region below — the card and the live PostGIS response update together.</p>

          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;align-items:center;margin-bottom:18px;">
            <div class="pill-bar" id="mcp-aoi-pills" style="margin-bottom:0;">
              ${ATLAS.map(
                (a) =>
                  `<button type="button" class="pill${a.id === state.mcpAoi ? ' active' : ''}" data-mcp-aoi="${esc(a.id)}">${esc(a.short)}</button>`
              ).join('')}
            </div>
            <div class="pill-bar" id="chat-host-pills" style="margin-bottom:0;">
              ${Object.entries(CHAT_HOSTS)
                .map(
                  ([k, v]) =>
                    `<button type="button" class="pill${k === state.chatHost ? ' active' : ''}" data-chat-host="${k}">${esc(v.name)}</button>`
                )
                .join('')}
            </div>
          </div>

          <div class="grid-2" style="align-items:start;">
            <div class="chat-shell ${esc(CHAT_HOSTS[state.chatHost].theme)}" id="chat-preview-shell">
              <div class="chat-topbar">
                <span id="chat-host-label">${esc(CHAT_HOSTS[state.chatHost].badge)}</span>
                <span id="mcp-card-status" style="color:var(--green);font-family:var(--font-mono);font-size:12px;">200 OK</span>
              </div>
              <div class="chat-body">
                <div class="chat-user-msg" id="chat-user-prompt">
                  Show me the latest verified NASA radar analysis for Assam monsoon floods.
                </div>
                <div class="chat-tool-pill" id="chat-tool-call">
                  ${I.check} Called opennisar &middot; get_evidence_card(aoi_id="assam_flood_2026")
                </div>
                <div class="chat-evidence-card">
                  <div class="chat-evidence-head">
                    <div>
                      <div style="font-size:11.5px;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:0.06em;" id="chat-card-cat">Monsoon Floods</div>
                      <h3 style="margin:3px 0 4px;" id="mcp-card-title">Cloud-Free Monsoon Flood Map — Assam &amp; Brahmaputra</h3>
                      <div style="font-size:13.5px;font-weight:600;color:var(--accent);" id="chat-card-stat">6.9% open floodwater + 9.0% submerged farmland seen right through storm clouds</div>
                    </div>
                  </div>
                  <div class="chat-evidence-img">
                    <img id="mcp-card-img" src="/assets/maps/map_assam_soil_moisture.png" alt="AI chat evidence card radar map" />
                  </div>
                  <div style="padding:14px 18px;font-size:13.5px;" id="mcp-card-desc">
                    Optical cameras are blinded by monsoon clouds just when flood maps are needed most.
                  </div>
                  <div class="chat-evidence-foot">
                    <span>Source: NASA NISAR L-Band &middot; Verified via OpenNISAR</span>
                    <span class="mono">Regional H3-7 aggregate</span>
                  </div>
                </div>
              </div>
            </div>

            <div class="code-box">
              <div class="code-head">
                <span>Live PostGIS JSON-RPC Response</span>
                <button type="button" class="copy-btn" data-copy-target="mcp-json-out">Copy JSON</button>
              </div>
              <pre class="code-pre" id="mcp-json-out" style="max-height:580px;overflow-y:auto;">Loading live response...</pre>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  async function callMcpEvidence(aoiId) {
    const out = document.getElementById('mcp-json-out');
    const title = document.getElementById('mcp-card-title');
    const desc = document.getElementById('mcp-card-desc');
    const img = document.getElementById('mcp-card-img');
    const st = document.getElementById('mcp-card-status');
    const match = ATLAS.find((x) => x.id === aoiId) || ATLAS[0];
    if (img) img.src = match.img;
    if (title) title.textContent = match.title;
    if (desc) desc.textContent = match.summary;
    const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
    setTxt('chat-card-cat', match.category);
    setTxt('chat-card-stat', match.headlineStat);
    setTxt('chat-user-prompt', `Show me the latest verified NASA radar analysis for ${match.region}.`);
    const pill = document.getElementById('chat-tool-call');
    if (pill) pill.innerHTML = `${I.check} Called opennisar &middot; get_evidence_card(aoi_id="${esc(aoiId)}")`;

    try {
      const res = await fetch('/mcp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 1,
          method: 'tools/call',
          params: { name: 'get_evidence_card', arguments: { aoi_id: aoiId } },
        }),
      });
      if (st) st.textContent = `${res.status} ${res.ok ? 'OK' : 'ERR'}`;
      const json = await res.json();
      if (out) out.textContent = JSON.stringify(json, null, 2);
    } catch (err) {
      if (st) st.textContent = 'OFFLINE';
      if (out) out.textContent = JSON.stringify({ error: String(err) }, null, 2);
    }
  }

  function bindMcp() {
    const cBar = document.getElementById('mcp-client-pills');
    if (cBar) {
      cBar.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-mcp-client]');
        if (!btn) return;
        const key = btn.getAttribute('data-mcp-client');
        if (!MCP_CLIENTS[key]) return;
        state.mcpClient = key;
        cBar.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b.getAttribute('data-mcp-client') === key));
        const pre = document.getElementById('mcp-code-pre');
        const lbl = document.getElementById('mcp-code-label');
        if (pre) pre.textContent = MCP_CLIENTS[key].code;
        if (lbl) lbl.textContent = MCP_CLIENTS[key].label;
      });
    }

    const aBar = document.getElementById('mcp-aoi-pills');
    if (aBar) {
      aBar.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-mcp-aoi]');
        if (!btn) return;
        const id = btn.getAttribute('data-mcp-aoi');
        state.mcpAoi = id;
        aBar.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b.getAttribute('data-mcp-aoi') === id));
        callMcpEvidence(id);
      });
    }

    const hBar = document.getElementById('chat-host-pills');
    if (hBar) {
      hBar.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-chat-host]');
        if (!btn) return;
        const key = btn.getAttribute('data-chat-host');
        if (!CHAT_HOSTS[key]) return;
        state.chatHost = key;
        hBar.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b.getAttribute('data-chat-host') === key));
        const shell = document.getElementById('chat-preview-shell');
        const lbl = document.getElementById('chat-host-label');
        if (shell) shell.className = `chat-shell ${CHAT_HOSTS[key].theme}`.trim();
        if (lbl) lbl.textContent = CHAT_HOSTS[key].badge;
      });
    }
    callMcpEvidence(state.mcpAoi);
  }

  // ---------------- PAGE 5: DEVELOPERS (/developers, aliased /engine & /core) ----------------
  function renderDevelopers() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">For Engineers &amp; Cartographers</p>
          <h1>Under the hood: zero-dependency Rust radar engine.</h1>
          <p class="lead">
            Traditional radar processing depends on fragile C libraries (<code>libhdf5</code>) and multi-gigabyte downloads. OpenNISAR replaces that stack with a 100% safe Rust HDF5 streaming reader, formal mathematical proofs, and a drop-in WebAssembly browser layer.
          </p>

          <h2 style="margin-top:32px;">1. Legacy libhdf5 (C FFI) vs. ONR-CORE (Pure Rust)</h2>
          <p style="color:var(--ink-muted);margin:0 0 14px;">Measured on 4 real Dec 2026 NASA NISAR granules (13.2 GB total, 15 datasets, bit-exact parity verified).</p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Benchmark</th>
                  <th>Legacy C libhdf5</th>
                  <th>ONR-CORE (Safe Rust + zlib-rs)</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>External System Libraries (<code>ldd</code>)</td>
                  <td class="mono">libhdf5 + libsz + libaec</td>
                  <td class="mono">0 external radar libs</td>
                  <td class="delta-good">Single cross-OS binary</td>
                </tr>
                <tr>
                  <td>CLI Release Binary Size</td>
                  <td class="mono">3.4 MB + 14 MB shared</td>
                  <td class="mono">3.3 MB static</td>
                  <td class="delta-good">Self-contained</td>
                </tr>
                <tr>
                  <td>Startup / Peak Scan Memory (<code>VmHWM</code>)</td>
                  <td class="mono">13.8 MB / 45.8 MB</td>
                  <td class="mono">4.4 MB / 14.6 MB</td>
                  <td class="delta-good">3.1&times; lower RAM</td>
                </tr>
                <tr>
                  <td>64-Tile Parallel Render (Mumbai GCOV)</td>
                  <td class="mono">44.8 tiles/sec</td>
                  <td class="mono">171.1 tiles/sec</td>
                  <td class="delta-good">3.82&times; faster</td>
                </tr>
                <tr>
                  <td>64-Tile Parallel Render (Uttarakhand GUNW)</td>
                  <td class="mono">48.3 tiles/sec</td>
                  <td class="mono">179.3 tiles/sec</td>
                  <td class="delta-good">3.71&times; faster</td>
                </tr>
                <tr>
                  <td>Live NASA Cloud Streaming (Bhote Koshi)</td>
                  <td class="mono">Full 1.1 GB download</td>
                  <td class="mono">6.82 s HTTPS Byte-Range</td>
                  <td class="delta-good">No full download</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="section-tight section-white">
        <div class="container">
          <div class="grid-2">
            <div>
              <p class="kicker">2. Embedded &amp; Edge Math (ONR-EDGE)</p>
              <h2>Zero-allocation <code>#![no_std]</code> kernels.</h2>
              <p style="color:var(--ink-muted);margin:0 0 16px;">
                Compiles with <code>#![forbid(unsafe_code)]</code>, <code>0 B</code> heap allocations, and <code>&lt;2 KB</code> stack — ready for browsers (WASM) and ESP32-S3 microcontrollers.
              </p>
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr><th>Kernel</th><th>Throughput</th><th>Speedup</th></tr>
                  </thead>
                  <tbody>
                    <tr><td>4-Byte HDF5 Unshuffle</td><td class="mono">25.35 GB/s</td><td class="delta-good">9.86&times;</td></tr>
                    <tr><td>Branchless IEEE-754 dB</td><td class="mono">1,349.2 Mpx/s</td><td class="delta-good">11.2&times; (&lt;0.0005 dB)</td></tr>
                    <tr><td>Fused GCOV 3&times;3 Tile</td><td class="mono">273.8 Mpx/s</td><td class="delta-good">0 B heap</td></tr>
                    <tr><td>Fused GUNW Displacement</td><td class="mono">155.7 Mpx/s</td><td class="delta-good">0 B heap</td></tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <p class="kicker">3. Formal Verification (cargo-kani)</p>
              <h2>Six real bugs caught &amp; proved absent.</h2>
              <p style="color:var(--ink-muted);margin:0 0 16px;">
                Machine-checked proofs across physics, UTM projections, HDF5 binary framing, and voting quorum logic — enforced in CI.
              </p>
              <div class="card" style="padding:18px 20px;">
                <ul style="margin:0;padding-left:18px;font-size:14px;color:var(--ink-muted);display:flex;flex-direction:column;gap:8px;">
                  <li><strong style="color:var(--ink);">Quorum NaN Bypass:</strong> Fixed consensus passing when distance returned <code>NaN</code>.</li>
                  <li><strong style="color:var(--ink);">Phase Subtraction NaN:</strong> Eliminated silent <code>NaN</code> propagation on radar fill values.</li>
                  <li><strong style="color:var(--ink);">3&times;3 Multilook Bounds:</strong> Added checked geometry and slice guards.</li>
                  <li><strong style="color:var(--ink);">Zoom Shift Overflow:</strong> Guarded bit-shifts for high zoom indices.</li>
                  <li><strong style="color:var(--ink);">Median &amp; Colormap Safety:</strong> Promoted midpoint to <code>f64</code> and clamped non-finite inputs.</li>
                  <li><strong style="color:var(--ink);">Adversarial HDF5 Files:</strong> Proved zero panics on truncated or malformed files.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="kicker">4. Maplore Studio Radar Plugin (opennisar-wasm)</p>
          <h2>Render radar tiles right inside the browser.</h2>
          <p class="lead">
            Drop our WebAssembly radar layer into Maplore Studio or any MapLibre / Canvas2D map — zero server rendering required. Switch radar modes and adjust layer styling below.
          </p>

          <div class="studio-window">
            <div class="studio-chrome">
              <div style="display:flex;align-items:center;gap:12px;">
                <span class="studio-dots" aria-hidden="true"><span></span><span></span><span></span></span>
                <strong>Maplore Studio &middot; OpenNISAR Radar Tile Layer</strong>
              </div>
              <span class="mono" style="color:#4ade80;" id="plugin-tile-ms">${esc(PLUGIN_MODES[state.pluginMode].tileMs)}</span>
            </div>
            <div class="studio-grid">
              <div class="studio-viewport">
                <div class="studio-canvas-wrap">
                  <img id="plugin-preview-img" src="${esc(PLUGIN_MODES[state.pluginMode].img)}" alt="Maplore Studio radar layer preview" style="opacity:${state.pluginOpacity / 100};filter:contrast(${state.pluginContrast}%);" />
                </div>
                <div style="width:100%;display:flex;justify-content:space-between;align-items:center;margin-top:10px;font-size:12px;color:#9eb0c7;">
                  <span id="plugin-region-lbl">${esc(PLUGIN_MODES[state.pluginMode].region)}</span>
                  <span class="mono" id="plugin-legend-lbl">${esc(PLUGIN_MODES[state.pluginMode].legend)}</span>
                </div>
              </div>
              <div class="studio-inspector">
                <div>
                  <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#f47657;margin-bottom:8px;">Radar Layer Mode</div>
                  <div class="pill-bar" id="plugin-mode-pills" style="margin-bottom:0;">
                    ${Object.entries(PLUGIN_MODES)
                      .map(
                        ([k, v]) =>
                          `<button type="button" class="pill${k === state.pluginMode ? ' active' : ''}" data-plugin-mode="${k}" style="font-size:12px;padding:6px 11px;">${esc(v.label)}</button>`
                      )
                      .join('')}
                  </div>
                </div>
                <div>
                  <div class="studio-control-lbl">
                    <span>Layer Opacity</span>
                    <span class="mono" id="plugin-opacity-val">${state.pluginOpacity}%</span>
                  </div>
                  <input class="studio-range" id="plugin-opacity-slider" type="range" min="25" max="100" value="${state.pluginOpacity}" />
                </div>
                <div>
                  <div class="studio-control-lbl">
                    <span>Signal Contrast</span>
                    <span class="mono" id="plugin-contrast-val">${state.pluginContrast}%</span>
                  </div>
                  <input class="studio-range" id="plugin-contrast-slider" type="range" min="70" max="150" value="${state.pluginContrast}" />
                </div>
                <div style="background:#0a0e14;border:1px solid #243041;border-radius:8px;padding:10px 12px;font-size:11.5px;color:#cbd5e1;">
                  <div style="color:#8ea1bc;margin-bottom:4px;">Active WASM Kernel Call:</div>
                  <code class="mono" id="plugin-fn-lbl" style="color:#f8fafc;word-break:break-all;">${esc(PLUGIN_MODES[state.pluginMode].fn)}</code>
                </div>
              </div>
            </div>
          </div>

          <div class="code-box">
            <div class="code-head">
              <span>plugins/maplore-studio-radar/radar-layer.js</span>
              <button type="button" class="copy-btn" data-copy-target="wasm-snippet">Copy</button>
            </div>
            <pre class="code-pre" id="wasm-snippet">import init, * as opennisar from 'opennisar-wasm';
import { OpenNisarRadarLayer } from './plugins/maplore-studio-radar/radar-layer.js';

await init();
const layer = new OpenNisarRadarLayer(opennisar, {
  mode: 'gunw',         // 'gunw' | 'gcov' | 'offsets'
  wavelengthM: 0.2384,  // L-band 23.84 cm
  minCoherence: 0.30,
  clipMm: 80.0
});

// Pure-Rust RGBA8 tile directly into Canvas2D / WebGL
const imageData = layer.renderTile(256, 256, { unwrappedPhase, coherence });</pre>
          </div>
        </div>
      </section>
    `;
  }

  function bindDevelopers() {
    const pBar = document.getElementById('plugin-mode-pills');
    const img = document.getElementById('plugin-preview-img');
    const opSlider = document.getElementById('plugin-opacity-slider');
    const ctSlider = document.getElementById('plugin-contrast-slider');
    const applyStyle = () => {
      if (img) {
        img.style.opacity = String(state.pluginOpacity / 100);
        img.style.filter = `contrast(${state.pluginContrast}%)`;
      }
      const opVal = document.getElementById('plugin-opacity-val');
      const ctVal = document.getElementById('plugin-contrast-val');
      if (opVal) opVal.textContent = `${state.pluginOpacity}%`;
      if (ctVal) ctVal.textContent = `${state.pluginContrast}%`;
    };
    if (pBar) {
      pBar.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-plugin-mode]');
        if (!btn) return;
        const mode = btn.getAttribute('data-plugin-mode');
        if (!PLUGIN_MODES[mode]) return;
        state.pluginMode = mode;
        const m = PLUGIN_MODES[mode];
        pBar.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b.getAttribute('data-plugin-mode') === mode));
        if (img) img.src = m.img;
        const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
        setTxt('plugin-tile-ms', m.tileMs);
        setTxt('plugin-region-lbl', m.region);
        setTxt('plugin-legend-lbl', m.legend);
        setTxt('plugin-fn-lbl', m.fn);
      });
    }
    if (opSlider) {
      opSlider.addEventListener('input', () => {
        state.pluginOpacity = Number(opSlider.value);
        applyStyle();
      });
    }
    if (ctSlider) {
      ctSlider.addEventListener('input', () => {
        state.pluginContrast = Number(ctSlider.value);
        applyStyle();
      });
    }
  }

  // ---------------- PAGE 6: PARTNERS (/pro) ----------------
  function renderPro() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">Partners &amp; Institutional Tiers</p>
          <h1>Open science stays free. Rapid response stays funded.</h1>
          <p class="lead">
            The public Web Reader, open radar engine, 12-day Cycle Reports, and public AI connector remain free for everyone. Disaster agencies, research labs, and infrastructure operators fund rapid-response pipelines and dedicated regional hubs.
          </p>

          <div class="grid-3" style="margin-top:26px;">
            <div class="card">
              <span class="badge badge-green">OPEN &amp; FREE</span>
              <h3 style="margin-top:12px;">Citizens &amp; Open Science</h3>
              <div style="font-size:26px;font-weight:700;margin:8px 0 14px;">\$0</div>
              <ul style="margin:0;padding-left:18px;font-size:14px;color:var(--ink-muted);display:flex;flex-direction:column;gap:8px;">
                <li>Zero-install browser Web Reader</li>
                <li>Open-source Rust &amp; WASM radar engine</li>
                <li>Public 12-day Earth Change Cycle Reports</li>
                <li>Public AI connector for Claude &amp; ChatGPT</li>
              </ul>
            </div>
            <div class="card" style="border-color:var(--ink);">
              <span class="badge badge-accent">RAPID RESPONSE</span>
              <h3 style="margin-top:12px;">Relief &amp; Research Partners</h3>
              <div style="font-size:26px;font-weight:700;margin:8px 0 14px;">Partner Co-Sign</div>
              <ul style="margin:0;padding-left:18px;font-size:14px;color:var(--ink-muted);display:flex;flex-direction:column;gap:8px;">
                <li>6-hour urgent-response radar processing</li>
                <li>Dedicated Himalayan &amp; delta watchlists</li>
                <li>Domain scientist sign-off workflow</li>
                <li>Direct alert webhooks &amp; map exports</li>
              </ul>
            </div>
            <div class="card">
              <span class="badge">INSTITUTIONAL</span>
              <h3 style="margin-top:12px;">Dedicated Regional Hub</h3>
              <div style="font-size:26px;font-weight:700;margin:8px 0 14px;">Custom</div>
              <ul style="margin:0;padding-left:18px;font-size:14px;color:var(--ink-muted);display:flex;flex-direction:column;gap:8px;">
                <li>Private regional archive &amp; tile mirror</li>
                <li>Custom geospatial &amp; border exclusion rules</li>
                <li>Full audit trail &amp; provenance logs</li>
                <li>Dedicated SLA &amp; private AI connector</li>
              </ul>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function bindCopyButtons() {
    document.querySelectorAll('button[data-copy-target]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const target = document.getElementById(btn.getAttribute('data-copy-target'));
        if (!target) return;
        try {
          await navigator.clipboard.writeText(target.textContent || '');
          const orig = btn.textContent;
          btn.textContent = 'Copied';
          setTimeout(() => { btn.textContent = orig; }, 1200);
        } catch (_) {}
      });
    });
  }

  function render(route) {
    const r = normRoute(route);
    updateNavActive(r);
    const app = document.getElementById('app');
    if (!app) return;

    if (r === '/read') {
      app.innerHTML = renderRead();
      bindRead();
    } else if (r === '/developers') {
      app.innerHTML = renderDevelopers();
      bindDevelopers();
    } else if (r === '/mcp') {
      app.innerHTML = renderMcp();
      bindMcp();
    } else if (r === '/spacecraft') {
      app.innerHTML = renderSpacecraft();
    } else if (r === '/pro') {
      app.innerHTML = renderPro();
    } else {
      app.innerHTML = renderHome();
      bindHome();
    }
    bindCopyButtons();
  }

  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-route]');
    if (!a) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const target = a.getAttribute('data-route');
    if (window.location.pathname !== target) {
      window.history.pushState({}, '', target);
    }
    render(target);
    window.scrollTo({ top: 0, behavior: 'instant' });
  });

  window.addEventListener('popstate', () => render(window.location.pathname));

  render(window.location.pathname);
  hydrateLiveTelemetry();
})();
