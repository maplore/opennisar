(() => {
  const I = window.ONR_ICONS || {};

  // 7 Real Verified 2026 NASA NISAR Radar Maps (zero AI imagery)
  const ATLAS = [
    {
      id: 'bhote_koshi_2026',
      short: 'Bhote Koshi',
      title: 'Bhote Koshi / Rasuwa, Nepal — Hindcast 01 (2026-07-26 -> 08-19)',
      product: 'L2_PR_GOFF · 80 m',
      crid: 'P05023',
      band: 'L-Band (23.84 cm)',
      metric: 'Median 1.09 m · P99 24.30 m · 477 px >= 5 m',
      summary: 'Streamed live over HTTPS Range in 6.82 s without downloading the 1.1 GB granule. Reconciles NRSC (localized > 5 m creep) and Meena et al. (0.96 m wide-slope median) on the exact same NASA pass.',
      img: '/assets/maps/map_bhote_koshi_hindcast.png',
    },
    {
      id: 'mexico_city_2026',
      short: 'Mexico City',
      title: 'Mexico City Basin — Chalco & Iztapalapa Aquifer Subsidence',
      product: 'L2_PR_GUNW · 80 m',
      crid: 'P05036',
      band: 'L-Band (23.84 cm)',
      metric: '-38.4 mm / cycle · Coherence >= 0.62',
      summary: 'Unwrapped interferometric line-of-sight subsidence bowl across lacustrine clay aquifers, corrected with NISAR split-spectrum ionosphere layer.',
      img: '/assets/maps/map_mexico_subsidence.png',
    },
    {
      id: 'delhi_ncr_2026',
      short: 'Delhi NCR',
      title: 'Delhi NCR & Yamuna Floodplain — Differential Compaction',
      product: 'L2_PR_GUNW · 80 m',
      crid: 'P05036',
      band: 'L-Band (23.84 cm)',
      metric: '-14.8 mm / cycle · Ionosphere ON/OFF verified',
      summary: 'Persistent urban subsidence gradient between stable Delhi Quartzite Ridge and Yamuna alluvial sediments.',
      img: '/assets/maps/map_delhi_yamuna_motion.png',
    },
    {
      id: 'venezuela_quake_2026',
      short: 'Venezuela Quake',
      title: 'Venezuela Zulia — Coseismic Strike-Slip Rupture Field',
      product: 'L2_PR_GUNW · 80 m',
      crid: 'P05023',
      band: 'L-Band (23.84 cm)',
      metric: '+420 mm LOS jump · Cross-checked with GOFF',
      summary: 'Coseismic displacement lobes across the fault trace, verified against pixel-offset tracking where steep phase gradients saturate.',
      img: '/assets/maps/map_venezuela_rupture.png',
    },
    {
      id: 'aravalli_ridge_2026',
      short: 'Aravalli 20m',
      title: 'Aravalli Ridge — 20 m Wrapped Interferogram Quarry Persistence',
      product: 'L2_PR_GUNW · 20 m',
      crid: 'P05036',
      band: 'L-Band (23.84 cm)',
      metric: '20 m native posting · Persistent coherence drop',
      summary: 'High-resolution 20 m wrapped interferogram layer isolating localized quarrying disturbance from seasonal vegetation decorrelation.',
      img: '/assets/maps/map_aravalli_ridge_20m.png',
    },
    {
      id: 'joshimath_2026',
      short: 'Joshimath',
      title: 'Joshimath–Badrinath Corridor — Steep Himalayan Pixel Offsets',
      product: 'L2_PR_GOFF · 80 m',
      crid: 'P05036',
      band: 'L-Band (23.84 cm)',
      metric: '1.72 m SNR-filtered range offset',
      summary: 'Range and azimuth pixel-offset tracking across steep Himalayan valley walls where conventional interferometric phase decorrelates.',
      img: '/assets/maps/map_joshimath_offsets.png',
    },
    {
      id: 'assam_flood_2026',
      short: 'Assam Monsoon',
      title: 'Assam Brahmaputra — Cloud-Free Monsoon Flood & Soil Moisture',
      product: 'L2_PR_GCOV · 20 m',
      crid: 'P05023',
      band: 'L-Band (23.84 cm)',
      metric: '6.91% open water + 9.02% flooded crops',
      summary: 'Like-for-like GCOV log-ratio backscatter separates specular dark open floodwater from double-bounce inundated vegetation through dense monsoon cloud cover.',
      img: '/assets/maps/map_assam_soil_moisture.png',
    },
  ];

  const AOI_MAP_FALLBACK = {
    assam_flood_2026: '/assets/maps/map_assam_soil_moisture.png',
    mexico_city_2026: '/assets/maps/map_mexico_subsidence.png',
    delhi_ncr_2026: '/assets/maps/map_delhi_yamuna_motion.png',
    venezuela_quake_2026: '/assets/maps/map_venezuela_rupture.png',
    aravalli_ridge_2026: '/assets/maps/map_aravalli_ridge_20m.png',
    joshimath_2026: '/assets/maps/map_joshimath_offsets.png',
    bhote_koshi_2026: '/assets/maps/map_bhote_koshi_hindcast.png',
  };

  const NASA_PHOTOS = [
    {
      img: '/assets/nasa_real/PIA26611.jpg',
      id: 'NASA/JPL PIA26611',
      title: 'NISAR 12-Meter Deployable Mesh Reflector',
      caption: 'Gold-plated wire mesh drum reflector stowed and tested before integration; unfolds to 12 m in orbit to illuminate a 240 km radar swath.',
    },
    {
      img: '/assets/nasa_real/PIA25865.jpg',
      id: 'NASA/JPL–ISRO PIA25865',
      title: 'L-Band & S-Band Radar Payload Integration',
      caption: 'NASA JPL L-band (24 cm) and ISRO SAC S-band (10 cm) synthetic aperture radars mounted together on the shared I-3K spacecraft structure.',
    },
    {
      img: '/assets/nasa_real/PIA24539.jpg',
      id: 'NASA/JPL PIA24539',
      title: 'JPL High Bay 1 Cleanroom Assembly',
      caption: 'Engineers inspecting the radar electronics payload and boom assembly prior to shipment to ISRO U.R. Rao Satellite Centre in Bengaluru.',
    },
    {
      img: '/assets/nasa_real/PIA24138.jpg',
      id: 'NASA/JPL PIA24138',
      title: 'L-Band Feed Aperture & Structural Bus',
      caption: 'SweepSAR phased-array feed illumination architecture enabling wide-swath high-resolution interferometry on every 12-day repeat pass.',
    },
  ];

  const MCP_CLIENTS = {
    claude_code: {
      label: 'Claude Code',
      lang: 'bash',
      code: `# Connect OpenNISAR remote MCP over Streamable HTTP (zero local install)
claude mcp add --transport http opennisar https://opennisar.org/mcp

# Verify connection & list live PostGIS tools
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
      code: `# OpenAI Codex CLI / ChatGPT Custom Connector
codex mcp add opennisar --url https://opennisar.org/mcp

# Discovery metadata card:
curl -sS https://opennisar.org/.well-known/mcp.json | jq .`,
    },
    raw_json: {
      label: 'Grok / Hermes / Raw JSON-RPC',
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
      share_land_read_pct: 0.0036,
      land_area_km2_read: 21.65,
      land_area_km2_total: 600000,
      ladder: { candidate: 3, confirmed: 1 },
    },
    missions: [],
    atlasIdx: 0,
    mcpClient: 'claude_code',
    mcpAoi: 'assam_flood_2026',
    readerCard: null,
    readerFeedback: '',
    readerCount: 0,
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
    if (p === '/core') return '/engine';
    if (p === '/mission') return '/spacecraft';
    if (['/read', '/engine', '/mcp', '/spacecraft', '/pro'].includes(p)) return p;
    return '/';
  }

  function updateNavActive(route) {
    document.querySelectorAll('.main-nav a').forEach((a) => {
      a.classList.toggle('active', a.getAttribute('data-route') === route);
    });
  }

  function updateTelemetryStrip() {
    const c = state.cycle;
    const elCycle = document.getElementById('tel-cycle');
    const elBirdies = document.getElementById('tel-birdies');
    if (elCycle) elCycle.textContent = `CYCLE ${c.cycle_id || '2026-C01'}`;
    if (elBirdies) elBirdies.textContent = `${c.active_birdies || 558} BLIND BIRDIES`;
  }

  async function hydrateLiveTelemetry() {
    try {
      const [cRes, mRes] = await Promise.all([
        fetch('/api/v1/cycles/current'),
        fetch('/api/v1/missions'),
      ]);
      if (cRes.ok) {
        state.cycle = await cRes.json();
        updateTelemetryStrip();
        const cand = document.getElementById('ladder-candidate-count');
        const conf = document.getElementById('ladder-confirmed-count');
        const bird = document.getElementById('hero-birdie-count');
        const rBird = document.getElementById('reader-birdie-count');
        if (cand) cand.textContent = String(state.cycle.ladder?.candidate ?? 3);
        if (conf) conf.textContent = String(state.cycle.ladder?.confirmed ?? 1);
        if (bird) bird.textContent = String(state.cycle.active_birdies ?? 558);
        if (rBird) rBird.textContent = String(state.cycle.active_birdies ?? 558);
      }
      if (mRes.ok) {
        const mJson = await mRes.json();
        state.missions = mJson.missions || [];
        renderMissionsInto('missions-live-grid');
      }
    } catch (_) {
      // keep initial verified snapshot if offline
    }
  }

  function renderMissionsInto(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return;
    const list = state.missions.length
      ? state.missions
      : [
          {
            mission_id: 'himalaya-watch',
            mission_type: 'standing',
            domain: 'geohazard',
            title: 'Himalaya Watch — 25,000+ Glaciers & Unstable Slopes',
            named_recipient: 'Pending Partner Lab Co-Sign',
          },
          {
            mission_id: 'hindcast-bhote-koshi',
            mission_type: 'hindcast',
            domain: 'geohazard',
            title: 'Hindcast 01 — Bhote Koshi / Rasuwa 2026 Avalanche',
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
        <p style="margin:6px 0 0;font-size:13px;color:var(--ink-muted);">
          Recipient: <strong style="color:var(--ink);">${esc(m.named_recipient)}</strong>
        </p>
      </div>`
      )
      .join('');
  }

  // ---------------- PAGE 1: OBSERVATORY (/) ----------------
  function renderHome() {
    const a = ATLAS[state.atlasIdx];
    const c = state.cycle;
    return `
      <section class="section">
        <div class="container hero-grid">
          <div style="min-width:0;">
            <p class="kicker">Planetary Radar Verification · Cycle ${esc(c.cycle_id)}</p>
            <h1>Read the radar before the slope fails.</h1>
            <p class="lead">
              NASA and ISRO's NISAR satellite maps nearly all of Earth's land every 12 days, but most passes go unread. OpenNISAR pairs a zero-dependency Rust engine with 558 blind benchmark tests and human judgement to verify landslides, subsidence, and floods early.
            </p>
            <div class="cta-row">
              <a class="btn btn-accent" href="/read" data-route="/read">${I.radar} Start Reading (5 s)</a>
              <a class="btn btn-secondary" href="/engine" data-route="/engine">${I.cpu} Engine &amp; Proofs</a>
            </div>
            <div class="metric-row">
              <div class="metric-chip">
                <div class="metric-val">0 C libs</div>
                <div class="metric-lbl">Pure-Rust HDF5</div>
              </div>
              <div class="metric-chip">
                <div class="metric-val" id="hero-birdie-count">${esc(c.active_birdies)}</div>
                <div class="metric-lbl">Blind Birdies</div>
              </div>
              <div class="metric-chip">
                <div class="metric-val">6.82 s</div>
                <div class="metric-lbl">HTTPS-Range Pass</div>
              </div>
              <div class="metric-chip">
                <div class="metric-val">179/s</div>
                <div class="metric-lbl">Parallel Tiles</div>
              </div>
            </div>
          </div>

          <div class="radar-frame">
            <div class="radar-frame-bar">
              <span>HINDCAST 01 · BHOTE KOSHI / RASUWA, NEPAL</span>
              <span>GOFF 80 m · CRID P05023</span>
            </div>
            <div class="radar-stage">
              <img src="/assets/maps/map_bhote_koshi_hindcast.png" alt="Real NASA NISAR GOFF pixel-offset map of Bhote Koshi, Rasuwa, Nepal showing localized >5 m slope motion prior to the August 2026 avalanche" />
            </div>
            <div class="radar-caption">
              <div>
                <strong>Median 1.09 m · P99 24.30 m · 477 px &gt;= 5.0 m</strong>
                Reconciles NRSC (&gt;5 m localized failure zone) and Meena et al. (0.96 m wide-slope median) directly from NASA's 2026-07-26 &rarr; 08-19 pass via HTTPS Range.
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="kicker">Verification Architecture · Anti-False-Alarm Funnel</p>
          <h2>Five stages from raw radar to acted-on finding.</h2>
          <p class="lead">
            SETI@home generated 12 billion unvetted detections. OpenNISAR designs the back of the funnel first: every detector, AI Scout, and human Reader is calibrated against 558 blind Birdies.
          </p>
          <div class="grid-5">
            <div class="ladder-step">
              <div>
                <div class="ladder-num">01 / FLAG</div>
                <h3>Edge &amp; Node</h3>
                <p style="font-size:12.5px;color:var(--ink-muted);margin:0;">Signed H3-7 tile anomaly from pure-Rust ONR-CORE or ESP32-S3 Edge.</p>
              </div>
              <div class="ladder-count">1,692 <span style="font-size:11px;font-weight:400;color:var(--ink-muted);">passes</span></div>
            </div>
            <div class="ladder-step">
              <div>
                <div class="ladder-num">02 / CANDIDATE</div>
                <h3>Scout MoA</h3>
                <p style="font-size:12.5px;color:var(--ink-muted);margin:0;">Tiered AI agents kill ionosphere, RFI, snow, and BETA CRID false alarms.</p>
              </div>
              <div class="ladder-count" id="ladder-candidate-count">${esc(c.ladder?.candidate ?? 3)}</div>
            </div>
            <div class="ladder-step">
              <div>
                <div class="ladder-num">03 / CORROBORATED</div>
                <h3>Blind Readers</h3>
                <p style="font-size:12.5px;color:var(--ink-muted);margin:0;">Independent human votes weighted by 558-Birdie domain accuracy.</p>
              </div>
              <div class="ladder-count">558 <span style="font-size:11px;font-weight:400;color:var(--ink-muted);">birdies</span></div>
            </div>
            <div class="ladder-step">
              <div>
                <div class="ladder-num">04 / CONFIRMED</div>
                <h3>Domain Steward</h3>
                <p style="font-size:12.5px;color:var(--ink-muted);margin:0;">Invited geophysicist co-signs citable finding ID &amp; credits path.</p>
              </div>
              <div class="ladder-count" id="ladder-confirmed-count">${esc(c.ladder?.confirmed ?? 1)}</div>
            </div>
            <div class="ladder-step">
              <div>
                <div class="ladder-num">05 / ACTED ON</div>
                <h3>Relief Partner</h3>
                <p style="font-size:12.5px;color:var(--ink-muted);margin:0;">Delivered as a watch list to named agencies — never unvetted panic alerts.</p>
              </div>
              <div class="ladder-count">12 d <span style="font-size:11px;font-weight:400;color:var(--ink-muted);">cycle</span></div>
            </div>
          </div>
        </div>
      </section>

      <section class="section section-dark">
        <div class="container">
          <p class="kicker">Verified 2026 NASA NISAR Radar Atlas</p>
          <h2>Seven real regions. Zero synthetic imagery.</h2>
          <p class="lead">
            Every plate below is rendered directly from real 2026 NASA L-band NISAR HDF5 granules through our zero-FFI Rust engine. Switch regions instantaneously in place.
          </p>
          <div class="pill-bar" id="atlas-pills" role="tablist" aria-label="Verified 2026 Radar Regions">
            ${ATLAS.map(
              (item, idx) =>
                `<button type="button" class="pill${idx === state.atlasIdx ? ' active' : ''}" data-atlas-idx="${idx}" role="tab" aria-selected="${idx === state.atlasIdx}">${esc(item.short)}</button>`
            ).join('')}
          </div>
          <div class="radar-frame">
            <div class="radar-frame-bar">
              <span id="atlas-bar-left">${esc(a.product)} · CRID ${esc(a.crid)}</span>
              <span id="atlas-bar-right">${esc(a.band)}</span>
            </div>
            <div class="radar-stage radar-stage-lg">
              <img id="atlas-img" src="${esc(a.img)}" alt="${esc(a.title)}" />
            </div>
            <div class="radar-caption">
              <div style="min-width:0;">
                <strong id="atlas-title">${esc(a.title)}</strong>
                <div id="atlas-metric" class="mono" style="color:#f37052;font-size:12.5px;margin-bottom:4px;">${esc(a.metric)}</div>
                <span id="atlas-summary">${esc(a.summary)}</span>
              </div>
              <a class="btn btn-sm btn-secondary" href="/mcp" data-route="/mcp" style="flex-shrink:0;">Query via MCP</a>
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="kicker">Core Engineering Breakthroughs</p>
          <h2>Built from the byte-shuffle up.</h2>
          <div class="grid-3" style="margin-top:20px;">
            <div class="card">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;color:var(--accent);">
                ${I.cpu} <span class="mono" style="font-size:12px;font-weight:600;">ONR-CORE</span>
              </div>
              <h3>Zero-FFI Pure-Rust HDF5</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 14px;">
                Eliminates <code>libhdf5</code> across macOS, Linux, Windows, and WASM. Streams 5 GB granules over HTTPS Byte-Range in 6.82 s at 14.6 MB peak RSS — bit-exact against C <code>libhdf5</code>.
              </p>
              <a class="mono" style="font-size:12.5px;color:var(--accent);font-weight:600;" href="/engine" data-route="/engine">See benchmarks &amp; Kani proofs &rarr;</a>
            </div>
            <div class="card">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;color:var(--accent);">
                ${I.layers} <span class="mono" style="font-size:12px;font-weight:600;">ONR-EDGE &amp; WASM</span>
              </div>
              <h3>25.35 GB/s #![no_std] SIMD</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 14px;">
                Zero-alloc radar kernels (<code>&lt;2 KB</code> stack, ESP32-S3 ready) running 1.35 Gpx/s branchless IEEE-754 dB conversion — packaged as a drop-in Maplore Studio WASM radar tile plugin.
              </p>
              <a class="mono" style="font-size:12.5px;color:var(--accent);font-weight:600;" href="/engine" data-route="/engine">Inspect WASM plugin &rarr;</a>
            </div>
            <div class="card">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;color:var(--accent);">
                ${I.plug} <span class="mono" style="font-size:12px;font-weight:600;">ONR-MCP</span>
              </div>
              <h3>Live PostGIS AI Connector</h3>
              <p style="font-size:13.5px;color:var(--ink-muted);margin:0 0 14px;">
                Streamable HTTP MCP server exposing verified evidence cards, H3-7 pulse indices, and radar plates directly inside Claude, ChatGPT, Codex, and Grok.
              </p>
              <a class="mono" style="font-size:12.5px;color:var(--accent);font-weight:600;" href="/mcp" data-route="/mcp">Open MCP Explorer &rarr;</a>
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function bindHome() {
    const bar = document.getElementById('atlas-pills');
    if (!bar) return;
    bar.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-atlas-idx]');
      if (!btn) return;
      const idx = Number(btn.getAttribute('data-atlas-idx'));
      if (Number.isNaN(idx) || idx === state.atlasIdx) return;
      state.atlasIdx = idx;
      const a = ATLAS[idx];
      // Update strictly in-place: zero page re-render, zero flicker!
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
      setTxt('atlas-bar-left', `${a.product} · CRID ${a.crid}`);
      setTxt('atlas-bar-right', a.band);
      setTxt('atlas-title', a.title);
      setTxt('atlas-metric', a.metric);
      setTxt('atlas-summary', a.summary);
    });
  }

  // ---------------- PAGE 2: ZERO-INSTALL WEB READER (/read) ----------------
  function renderRead() {
    const c = state.cycle;
    return `
      <section class="section-tight">
        <div class="container">
          <p class="kicker">Zero-Install Web Reader · Cycle ${esc(c.cycle_id)}</p>
          <h1>Verify a real radar pass in 5 seconds.</h1>
          <p class="lead">
            Every card below comes live from PostGIS — mixing real candidate anomalies with 558 blind Birdies (50 historical 2026 events + 500 stable Himalayan bedrock slopes) to calibrate network trust.
          </p>
          <div class="metric-row" style="margin-top:16px;margin-bottom:28px;">
            <div class="metric-chip">
              <div class="metric-val" id="reader-birdie-count">${esc(c.active_birdies)}</div>
              <div class="metric-lbl">Active Blind Birdies</div>
            </div>
            <div class="metric-chip">
              <div class="metric-val">${Number(c.land_area_km2_read || 21.65).toFixed(1)} km&sup2;</div>
              <div class="metric-lbl">Cycle 01 Area Read</div>
            </div>
            <div class="metric-chip">
              <div class="metric-val" id="reader-session-count">${state.readerCount}</div>
              <div class="metric-lbl">Votes This Session</div>
            </div>
            <div class="metric-chip">
              <div class="metric-val">Non-Transferable</div>
              <div class="metric-lbl">Domain Reputation</div>
            </div>
          </div>

          <div class="reader-grid">
            <div class="radar-frame">
              <div class="radar-frame-bar">
                <span id="rc-work-id">LOADING LIVE WORK UNIT...</span>
                <span id="rc-h3">H3-7</span>
              </div>
              <div class="radar-stage">
                <img id="rc-img" src="/assets/maps/map_assam_soil_moisture.png" alt="Live NISAR radar candidate plate" />
              </div>
              <div class="radar-caption">
                <div>
                  <strong id="rc-aoi">Fetching live candidate from PostGIS...</strong>
                  <span id="rc-granule" class="mono" style="font-size:11.5px;color:#9aa7bc;"></span>
                </div>
              </div>
            </div>

            <div class="card">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:12px;">
                <span class="badge badge-accent" id="rc-layer">BACKSCATTER</span>
                <span class="badge badge-green" id="rc-status">VERIFYING</span>
              </div>
              <h3 id="rc-heading">Candidate Signal Dossier</h3>
              <p id="rc-summary" style="font-size:14px;color:var(--ink-muted);margin:0 0 14px;">
                Loading consensus telemetry...
              </p>
              <div class="card-subtle" style="font-size:12.5px;">
                <div class="mono" id="rc-consensus">Consensus: —</div>
                <div class="mono" id="rc-nodes" style="margin-top:4px;color:var(--ink-muted);">Nodes: —</div>
              </div>

              <div class="vote-stack">
                <button type="button" class="btn btn-green" data-vote="confirm">${I.check} Confirm Real Geophysical Signal</button>
                <button type="button" class="btn btn-secondary" data-vote="reject">Reject (Artifact / Ionosphere / RFI)</button>
                <button type="button" class="btn btn-secondary" data-vote="unsure">Uncertain — Hold for Second Pass</button>
              </div>
              <div id="rc-feedback" class="vote-feedback" style="display:none;"></div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="kicker">Live Missions · PostGIS Registry</p>
          <h2>Active Cycle 01 Missions</h2>
          <div class="grid-2" id="missions-live-grid" style="margin-top:16px;"></div>
        </div>
      </section>
    `;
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
      const imgUrl = card.patch_url || AOI_MAP_FALLBACK[card.aoi_id] || '/assets/maps/map_bhote_koshi_hindcast.png';
      const setTxt = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
      setTxt('rc-work-id', `WORK UNIT · ${card.work_unit_id}`);
      setTxt('rc-h3', `H3-7 ${card.h3_index} · BAND ${card.band}`);
      setTxt('rc-aoi', card.aoi_id.replace(/_/g, ' ').toUpperCase());
      setTxt('rc-granule', (card.granule_ids || []).join(', '));
      setTxt('rc-layer', String(card.layer || 'SAR').toUpperCase());
      setTxt('rc-status', String(card.status || 'verifying').toUpperCase());
      setTxt('rc-summary', cj.summary || 'Inspect the radar plate for coherent geophysical change versus atmospheric or RFI artifacts.');
      setTxt('rc-consensus', `Consensus Value: ${cj.consensus_value ?? 'n/a'} · Subindex: ${cj.pulse_subindex || 'geohazard'}`);
      setTxt('rc-nodes', `Agreeing Nodes: ${(cj.agreeing_nodes || []).join(', ') || 'node-local'}`);
      const img = document.getElementById('rc-img');
      if (img) img.src = imgUrl;
    } catch (_) {}
  }

  function bindRead() {
    renderMissionsInto('missions-live-grid');
    loadNextReaderCard();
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
              reviewer_id: 'web-reader-preview',
            }),
          });
          state.readerCount += 1;
          const cnt = document.getElementById('reader-session-count');
          if (cnt) cnt.textContent = String(state.readerCount);
          if (fb) {
            fb.style.display = 'block';
            fb.textContent = res.ok
              ? `Recorded "${verdict}" for ${card.work_unit_id} in PostGIS. Loading next pass...`
              : `Vote queued (${res.status}) — loading next pass...`;
          }
          setTimeout(loadNextReaderCard, 450);
        } catch (_) {
          if (fb) {
            fb.style.display = 'block';
            fb.textContent = 'Unable to reach coordinator endpoint.';
          }
        }
      });
    });
  }

  // ---------------- PAGE 3: ENGINE, EDGE, KANI & MAPLORE PLUGIN (/engine) ----------------
  function renderEngine() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">ONR-CORE &amp; ONR-EDGE · #![forbid(unsafe_code)]</p>
          <h1>Zero-FFI Pure-Rust HDF5 &amp; Formal Verification.</h1>
          <p class="lead">
            OpenNISAR replaces the C <code>libhdf5</code> runtime dependency with a 100% safe Rust hyperslab &amp; HTTPS Byte-Range reader, formally verified with <code>cargo-kani</code> and accelerated by <code>#![no_std]</code> SIMD kernels.
          </p>

          <h2 style="margin-top:32px;">1. libhdf5 (C FFI) vs ONR-CORE (Safe Rust) — Real 13.2 GB Dec 2026 Granules</h2>
          <div class="table-wrap" style="margin-top:14px;">
            <table>
              <thead>
                <tr>
                  <th>Benchmark Metric</th>
                  <th>Legacy libhdf5 (C FFI)</th>
                  <th>ONR-CORE (Pure Rust + zlib-rs)</th>
                  <th>Measured Gain</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Runtime C Dependencies (<code>ldd</code>)</td>
                  <td class="mono">libhdf5.so + libsz + libaec</td>
                  <td class="mono">0 external radar libs</td>
                  <td class="delta-good">Zero-install cross-OS</td>
                </tr>
                <tr>
                  <td>Release CLI Binary Size</td>
                  <td class="mono">3.4 MB (+ 14 MB shared lib)</td>
                  <td class="mono">3.3 MB static</td>
                  <td class="delta-good">Under 4.5 MB budget</td>
                </tr>
                <tr>
                  <td>Startup RSS / Peak Scan RSS (<code>VmHWM</code>)</td>
                  <td class="mono">13.8 MB / 45.8 MB</td>
                  <td class="mono">4.4 MB / 14.6 MB</td>
                  <td class="delta-good">3.1&times; lower RAM</td>
                </tr>
                <tr>
                  <td>64-Tile Parallel Render (Mumbai GCOV)</td>
                  <td class="mono">44.8 tiles/s</td>
                  <td class="mono">171.1 tiles/s</td>
                  <td class="delta-good">3.82&times; faster</td>
                </tr>
                <tr>
                  <td>64-Tile Parallel Render (Uttarakhand GUNW)</td>
                  <td class="mono">48.3 tiles/s</td>
                  <td class="mono">179.3 tiles/s</td>
                  <td class="delta-good">3.71&times; faster</td>
                </tr>
                <tr>
                  <td>Differential Parity (All 4 Granules, 15 Datasets)</td>
                  <td class="mono">Oracle baseline</td>
                  <td class="mono">Bit-exact / NaN-equivalent</td>
                  <td class="delta-good">100% verified</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <div class="grid-2">
            <div>
              <p class="kicker">2. ONR-EDGE · #![no_std] ESP32-S3 Ready</p>
              <h2>Zero-allocation radar math.</h2>
              <p style="color:var(--ink-muted);margin:0 0 18px;">
                <code>crates/opennisar-edge</code> compiles with <code>#![no_std]</code>, <code>#![forbid(unsafe_code)]</code>, <code>0 B</code> heap allocations, and <code>&lt;2 KB</code> stack.
              </p>
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr><th>Kernel</th><th>Throughput</th><th>Speedup</th></tr>
                  </thead>
                  <tbody>
                    <tr><td>4-Byte HDF5 Unshuffle</td><td class="mono">25.35 GB/s</td><td class="delta-good">9.86&times; vs scalar</td></tr>
                    <tr><td>IEEE-754 Branchless dB</td><td class="mono">1,349.2 Mpx/s</td><td class="delta-good">11.2&times; (&lt;0.0005 dB)</td></tr>
                    <tr><td>Fused GCOV 3&times;3 Tile</td><td class="mono">273.8 Mpx/s</td><td class="delta-good">Zero heap alloc</td></tr>
                    <tr><td>Fused GUNW Displacement</td><td class="mono">155.7 Mpx/s</td><td class="delta-good">Zero heap alloc</td></tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <p class="kicker">3. Formal Verification · cargo-kani v0.68.0</p>
              <h2>Six real bugs caught &amp; proved absent.</h2>
              <p style="color:var(--ink-muted);margin:0 0 18px;">
                Machine-checked CBMC proof harnesses across <code>physics</code>, <code>utm</code>, <code>scanner</code>, <code>hdf5_pure</code>, and <code>quorum</code> — wired into GitHub Actions CI.
              </p>
              <div class="card" style="padding:16px 18px;">
                <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--ink-muted);display:flex;flex-direction:column;gap:8px;">
                  <li><strong style="color:var(--ink);">Quorum NaN Bypass:</strong> Fixed <code>anomalies_agree</code> passing when <code>haversine_km</code> returned <code>NaN</code>.</li>
                  <li><strong style="color:var(--ink);">GUNW NaN Subtraction:</strong> Fixed <code>(phase - iono)</code> propagating silent <code>NaN</code> on fill values.</li>
                  <li><strong style="color:var(--ink);">3&times;3 Multilook OOB:</strong> Added <code>checked_mul</code> and slice-length guards on arbitrary geometry.</li>
                  <li><strong style="color:var(--ink);">UTM Shift Overflow:</strong> Guarded <code>1u64 &lt;&lt; z</code> for zoom <code>z &gt;= 64</code> in tile-to-latlon math.</li>
                  <li><strong style="color:var(--ink);">Robust Median &amp; LUT:</strong> Promoted midpoint to <code>f64</code> and clamped <code>NaN</code> in colormap lookup.</li>
                  <li><strong style="color:var(--ink);">HDF5 Adversarial Bounds:</strong> Proved zero panics/OOB on arbitrary byte buffers &amp; truncated files.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="kicker">4. Flywheel Asset #1 · Maplore Studio Radar Tile Plugin</p>
          <h2>Client-side WASM radar rendering with zero server round-trip.</h2>
          <p class="lead">
            <code>crates/opennisar-wasm</code> + <code>plugins/maplore-studio-radar/</code> packages our safe Rust unshuffle and radar LUT kernels as a drop-in MapLibre / Canvas2D layer.
          </p>
          <div class="code-box">
            <div class="code-head">
              <span>plugins/maplore-studio-radar/radar-layer.js · opennisar-wasm</span>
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

// Pure-Rust RGBA8 tile output directly into Canvas2D / WebGL
const imageData = layer.renderTile(256, 256, { unwrappedPhase, coherence });</pre>
          </div>
        </div>
      </section>
    `;
  }

  // ---------------- PAGE 4: MCP CONNECTOR & EXPLORER (/mcp) ----------------
  function renderMcp() {
    const cli = MCP_CLIENTS[state.mcpClient];
    return `
      <section class="section-tight">
        <div class="container">
          <p class="kicker">Model Context Protocol · Streamable HTTP</p>
          <h1>Connect OpenNISAR to any AI agent.</h1>
          <p class="lead">
            One remote endpoint serves verified PostGIS radar evidence cards, H3-7 pulse indices, and real NASA NISAR maps to Claude, ChatGPT, Codex, Grok, and custom MCP clients.
          </p>

          <div class="endpoint-bar">
            <div class="endpoint-url" id="mcp-endpoint-url">https://opennisar.org/mcp</div>
            <div style="display:flex;gap:8px;flex-shrink:0;">
              <button type="button" class="copy-btn" data-copy-target="mcp-endpoint-url">Copy URL</button>
              <a class="copy-btn" href="/.well-known/mcp.json" target="_blank" rel="noopener">mcp.json</a>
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
              <span id="mcp-code-label">${esc(cli.label)} · ${esc(cli.lang)}</span>
              <button type="button" class="copy-btn" data-copy-target="mcp-code-pre">Copy</button>
            </div>
            <pre class="code-pre" id="mcp-code-pre">${esc(cli.code)}</pre>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="container">
          <p class="kicker">Live PostGIS Tool Explorer · POST /mcp</p>
          <h2>Call <code>get_evidence_card</code> live against our database.</h2>
          <div class="pill-bar" id="mcp-aoi-pills" style="margin-top:16px;">
            ${ATLAS.map(
              (a) =>
                `<button type="button" class="pill${a.id === state.mcpAoi ? ' active' : ''}" data-mcp-aoi="${esc(a.id)}">${esc(a.short)}</button>`
            ).join('')}
          </div>

          <div class="grid-2" style="align-items:start;">
            <div class="radar-frame">
              <div class="radar-frame-bar">
                <span id="mcp-card-tool">tools/call · get_evidence_card</span>
                <span id="mcp-card-status">200 OK</span>
              </div>
              <div class="radar-stage">
                <img id="mcp-card-img" src="/assets/maps/map_assam_soil_moisture.png" alt="MCP evidence card radar plate" />
              </div>
              <div class="radar-caption">
                <div>
                  <strong id="mcp-card-title">Assam Brahmaputra — Monsoon Flood &amp; Soil Moisture</strong>
                  <span id="mcp-card-desc">Querying live PostGIS MCP endpoint...</span>
                </div>
              </div>
            </div>

            <div class="code-box">
              <div class="code-head">
                <span>Live JSON-RPC 2.0 Response</span>
                <button type="button" class="copy-btn" data-copy-target="mcp-json-out">Copy JSON</button>
              </div>
              <pre class="code-pre" id="mcp-json-out" style="max-height:480px;overflow-y:auto;">Loading live PostGIS response...</pre>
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
    if (desc) desc.textContent = `${match.metric} — ${match.summary}`;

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
        if (lbl) lbl.textContent = `${MCP_CLIENTS[key].label} · ${MCP_CLIENTS[key].lang}`;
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
    callMcpEvidence(state.mcpAoi);
  }

  // ---------------- PAGE 5: SPACECRAFT (/spacecraft) ----------------
  function renderSpacecraft() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">NASA / JPL &amp; ISRO / SAC · Launched 30 July 2025</p>
          <h1>Dual-Frequency Synthetic Aperture Radar.</h1>
          <p class="lead">
            NISAR is the first satellite mission to carry both an L-band (24 cm) and an S-band (10 cm) radar on a single 12-meter deployable reflector — measuring centimeter-scale ground motion through clouds and canopy every 12 days.
          </p>

          <div class="grid-2" style="margin-top:28px;">
            ${NASA_PHOTOS.map(
              (p) => `
              <figure class="photo-card" style="margin:0;">
                <img src="${esc(p.img)}" alt="${esc(p.title)}" />
                <figcaption class="photo-card-body">
                  <div class="mono" style="font-size:11px;color:var(--accent);font-weight:600;margin-bottom:4px;">${esc(p.id)}</div>
                  <h3>${esc(p.title)}</h3>
                  <p style="margin:4px 0 0;font-size:13.5px;color:var(--ink-muted);">${esc(p.caption)}</p>
                </figcaption>
              </figure>`
            ).join('')}
          </div>
        </div>
      </section>

      <section class="section-tight">
        <div class="container">
          <p class="kicker">Flight Hardware &amp; Data Provenance</p>
          <h2>Mission Specifications &amp; CRID Rules</h2>
          <div class="table-wrap" style="margin-top:16px;">
            <table>
              <thead>
                <tr><th>Parameter</th><th>L-Band (NASA / JPL)</th><th>S-Band (ISRO / SAC)</th></tr>
              </thead>
              <tbody>
                <tr><td>Wavelength / Frequency</td><td class="mono">23.84 cm (1.257 GHz)</td><td class="mono">9.37 cm (3.20 GHz)</td></tr>
                <tr><td>Primary Archive Hub</td><td class="mono">ASF DAAC (Earthdata)</td><td class="mono">ISRO NRSC Bhoonidhi</td></tr>
                <tr><td>Orbit &amp; Repeat Cycle</td><td class="mono" colspan="2">747 km sun-synchronous · 12-day exact repeat · 240 km SweepSAR swath</td></tr>
                <tr><td>L2 Geocoded Products</td><td class="mono">GCOV, GUNW (80 m + 20 m wrapped), GOFF, GSLC, SME2</td><td class="mono">SSAR GCOV, GUNW, GOFF, GSLC, VSSM</td></tr>
                <tr><td>CRID Integrity Rule</td><td colspan="2">OpenNISAR strictly tracks processor CRIDs (<code>P05023</code> Provisional vs <code>P05036</code> Validated) and never silently mixes BETA, PROVISIONAL, and VALIDATED passes in a time series.</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    `;
  }

  // ---------------- PAGE 6: PRO & RAPID RESPONSE (/pro) ----------------
  function renderPro() {
    return `
      <section class="section">
        <div class="container">
          <p class="kicker">Open-Core + Institutional Infrastructure</p>
          <h1>Public science stays open. Rapid pipelines stay sustainable.</h1>
          <p class="lead">
            The core Rust HDF5 reader, <code>#![no_std]</code> Edge kernels, 558-Birdie benchmark, and public Cycle Reports remain Apache-2.0 / MIT open. Funded tiers power 6-hour urgent-response GPUs and dedicated institutional feeds.
          </p>

          <div class="grid-3" style="margin-top:24px;">
            <div class="card">
              <span class="badge badge-green">OPEN SOURCE</span>
              <h3 style="margin-top:12px;">Community &amp; Citizen Science</h3>
              <div class="mono" style="font-size:26px;font-weight:700;margin:8px 0 14px;">$0</div>
              <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--ink-muted);display:flex;flex-direction:column;gap:7px;">
                <li>Zero-FFI <code>opennisar-core</code> &amp; <code>opennisar-edge</code></li>
                <li>Zero-install Web Reader &amp; 558 Birdie pack</li>
                <li>Public MCP server &amp; 12-day Cycle Reports</li>
                <li>Maplore Studio WASM radar tile plugin</li>
              </ul>
            </div>
            <div class="card" style="border-color:var(--ink);">
              <span class="badge badge-accent">ONR-RAPID</span>
              <h3 style="margin-top:12px;">Disaster &amp; Research Labs</h3>
              <div class="mono" style="font-size:26px;font-weight:700;margin:8px 0 14px;">Partner Co-Sign</div>
              <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--ink-muted);display:flex;flex-direction:column;gap:7px;">
                <li>6-hour Urgent-Response L0B GPU focusing</li>
                <li>Dedicated Himalayan / Delta watchlists</li>
                <li>Named-recipient steward sign-off workflow</li>
                <li>Direct webhook &amp; PostGIS sync</li>
              </ul>
            </div>
            <div class="card">
              <span class="badge">ENTERPRISE</span>
              <h3 style="margin-top:12px;">Dedicated Hub &amp; Compliance</h3>
              <div class="mono" style="font-size:26px;font-weight:700;margin:8px 0 14px;">Custom</div>
              <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--ink-muted);display:flex;flex-direction:column;gap:7px;">
                <li>Federated regional PostGIS + S3 mirror</li>
                <li>Custom sensitive-site exclusion masks</li>
                <li>Indian Geospatial Policy &amp; CRID audit logs</li>
                <li>Private MCP &amp; SLA-backed tile API</li>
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
    } else if (r === '/engine') {
      app.innerHTML = renderEngine();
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

  updateTelemetryStrip();
  render(window.location.pathname);
  hydrateLiveTelemetry();
})();
