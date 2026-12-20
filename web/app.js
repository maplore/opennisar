(() => {
  const ITEMS = [
    {
      k: 'GUNW STACK',
      short: 'Campi Flegrei',
      band: 'NASA L-BAND · 48-DAY STACK',
      title: 'Campi Flegrei Caldera, Naples Italy',
      coords: '40.827°N, 14.139°E',
      leftTag: 'SINGLE 12-DAY PASS (DEC 2 → DEC 14, 2026)',
      leftImg: '/assets/maps/engine_campi_flegrei_it.png',
      rightTag: '4-PASS 48-DAY VELOCITY STACK (MM / YR)',
      rightImg: '/assets/maps/engine_vel_campi_flegrei_it.png',
      finding: 'Pozzuoli / Solfatara volcanic uplift bullseye (+128 mm/yr p95) across 16,075 coherent pixels — streamed across 4 NASA granules in 21.2 s.',
      desc: 'Stacking four sequential 12-day passes cancels single-pass atmospheric noise so volcanic ground inflation stands out sharply against the Bay of Naples.',
    },
    {
      k: 'GUNW STACK',
      short: 'San Joaquin CA',
      band: 'NASA L-BAND · 48-DAY STACK',
      title: 'San Joaquin Valley Aquifer, California',
      coords: '36.112°N, 119.584°W',
      leftTag: 'SINGLE 12-DAY PASS (DEC 1 → DEC 13, 2026)',
      leftImg: '/assets/maps/engine_san_joaquin_ca.png',
      rightTag: '4-PASS 48-DAY VELOCITY STACK (MM / YR)',
      rightImg: '/assets/maps/engine_vel_san_joaquin_ca.png',
      finding: 'East–west aquifer subsidence gradient (-159 mm/yr p05 across 24,599 valid pixels) — streamed across 4 sequential NASA granules in 26.7 s.',
      desc: 'Resolves individual agricultural field parcels and groundwater drawdown bowls directly from NASA ASF CloudFront without downloading 12 GB of HDF5 files.',
    },
    {
      k: 'GUNW STACK',
      short: 'Delhi NCR',
      band: 'NASA L-BAND · 60-DAY STACK',
      title: 'Delhi NCR & Yamuna Alluvial Corridor',
      coords: '28.613°N, 77.277°E',
      leftTag: 'SINGLE PASS YAMUNA MOTION (IONO-CORRECTED)',
      leftImg: '/assets/maps/map_delhi_yamuna_motion.png',
      rightTag: '4-PASS 60-DAY VELOCITY STACK (MM / YR)',
      rightImg: '/assets/maps/engine_vel_delhi_ncr.png',
      finding: '24,210 valid velocity pixels (-91 mm/yr p05 along alluvial pockets) — streamed across 4 NASA granules in 23.8 s.',
      desc: 'Combines 20 m urban surface coherence with 80 m multi-pass displacement to distinguish stable Delhi Quartzite Ridge bedrock from soft alluvial sediments.',
    },
    {
      k: 'GUNW STACK',
      short: 'Mexico City',
      band: 'NASA L-BAND · 48-DAY STACK',
      title: 'Mexico City Basin Aquifer Subsidence',
      coords: '19.391°N, 99.042°W',
      leftTag: 'VALIDATED BASIN SUBSIDENCE MAP',
      leftImg: '/assets/maps/map_mexico_subsidence.png',
      rightTag: '4-PASS VELOCITY STACK (MM / YR)',
      rightImg: '/assets/maps/engine_vel_mexico_city.png',
      finding: 'Ongoing lacustrine clay compaction across eastern Mexico City — streamed directly from live 2026 Validated P05036 granules.',
      desc: 'Tracks millimeter-scale sinking over ancient lakebed sediments where groundwater extraction stresses urban rail, pipes, and foundations.',
    },
    {
      k: 'GOFF HINDCAST',
      short: 'Bhote Koshi',
      band: 'NASA L-BAND · PIXEL OFFSETS',
      title: 'Bhote Koshi / Rasuwa, Nepal — Avalanche Hindcast & Dec Pass',
      coords: '28.271°N, 85.377°E',
      leftTag: 'PRE-COLLAPSE HINDCAST (JUL 26 → AUG 19, 2026)',
      leftImg: '/assets/maps/map_bhote_koshi_hindcast.png',
      rightTag: 'LIVE DEC 2 → DEC 14, 2026 VALIDATED PASS',
      rightImg: '/assets/maps/engine_bhote_koshi.png',
      finding: 'Pre-collapse pass captured 477 pixels moving >= 5 m (P99 24.3 m, median 1.09 m) in 6.82 s — reconciling NRSC and Meena et al. on the same NASA granule.',
      desc: 'Pixel-offset tracking captures meter-scale rock and ice motion on steep Himalayan slopes where conventional radar phase decorrelates.',
    },
    {
      k: 'GCOV CHANGE',
      short: 'Amazon Brazil',
      band: 'NASA L-BAND · GCOV Δγ0 dB',
      title: 'Rondônia Amazon Forest, Brazil — 48-Day Backscatter Change',
      coords: '9.750°S, 63.050°W',
      leftTag: '48-DAY ΔHH BACKSCATTER (OCT 28 → DEC 15, 2026)',
      leftImg: '/assets/maps/engine_gcov_amazon_rondonia.png',
      rightTag: 'SOUTH LHONAK GLACIAL MORAINE (DEC 3 → DEC 15)',
      rightImg: '/assets/maps/engine_south_lhonak.png',
      finding: '57,600 / 57,600 valid pixels (median +1.31 dB, 4.5% darkening, 26.7% brightening) computed in 14.3 s via #![no_std] fast_linear_to_db.',
      desc: 'Same-frame L-band backscatter log-ratio isolates clearing polygons and wet-season flooded understory right through tropical cloud cover.',
    },
    {
      k: 'ISRO S-BAND',
      short: 'Vembanad · S',
      band: 'ISRO S-BAND · 10 CM',
      title: 'Vembanad-Kol Ramsar Wetland & Chilika Lagoon — ISRO Bhoonidhi 2026',
      coords: '9.600°N, 76.400°E',
      leftTag: 'VEMBANAD-KOL WETLAND, KERALA (26 JAN 2026)',
      leftImg: '/assets/isro_sband/vembanad_kol_sband.png',
      rightTag: 'CHILIKA COASTAL LAGOON, ODISHA (29 JAN 2026)',
      rightImg: '/assets/isro_sband/chilika_lagoon_sband.png',
      finding: 'Official ISRO 10 cm S-band releases — parsed natively by opennisar-core ISRO V1.2.1 support (CLNA/CRNA compact-pol, losDeformation, CRID P00500).',
      desc: 'Shorter 10 cm S-band wavelengths complement NASA L-band with crisp sensitivity to wetlands, coastal sandbars, and paddy agriculture.',
    },
    {
      k: 'HIMALAYAS',
      short: 'Kinnaur & Assam',
      band: 'NASA L-BAND · GOFF + GCOV',
      title: 'Kinnaur NH-5 Landslide Corridor & Assam Brahmaputra Floodplain',
      coords: '31.529°N, 78.268°E',
      leftTag: 'KINNAUR NIGULSARI CORRIDOR (DEC 3 → DEC 15)',
      leftImg: '/assets/maps/engine_kinnaur_nigulsari.png',
      rightTag: 'ASSAM MONSOON FLOODPLAIN & MOISTURE',
      rightImg: '/assets/maps/map_assam_soil_moisture.png',
      finding: 'Kinnaur valley floor median 0.65 m flanked by active steep slopes; Assam monsoon pass detects 6.9% open floodwater + 9.0% submerged crops.',
      desc: 'Demonstrates one unified pure-Rust engine covering steep mountain pixel offsets and cloud-free river basin flood mapping.',
    },
  ];

  const MCP_SNIPPETS = {
    claude: `claude mcp add --transport http opennisar https://opennisar.org/mcp`,
    desktop: `{\n  "mcpServers": {\n    "opennisar": {\n      "url": "https://opennisar.org/mcp",\n      "transport": "streamable-http"\n    }\n  }\n}`,
    codex: `codex mcp add opennisar --url https://opennisar.org/mcp`,
    curl: `curl -sS -X POST https://opennisar.org/mcp \\\n  -H "Content-Type: application/json" \\\n  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_evidence_card","arguments":{"aoi_id":"assam_flood_2026"}}}'`,
  };

  let activeIdx = 0;
  let splitMode = true;
  let activeCli = 'claude';
  let currentCard = null;
  let votes = 0;

  function renderRegionBar() {
    const bar = document.getElementById('region-bar');
    if (!bar) return;
    bar.innerHTML = ITEMS.map(
      (it, i) => `<button type="button" class="r-tab${i === activeIdx ? ' active' : ''}" data-idx="${i}"><span class="r-tab-k">${it.k}</span><span class="r-tab-v">${it.short}</span></button>`
    ).join('');
  }

  function showRegion(idx) {
    activeIdx = idx;
    const it = ITEMS[idx];
    document.querySelectorAll('#region-bar .r-tab').forEach((b, i) => b.classList.toggle('active', i === idx));
    const set = (id, v) => { const n = document.getElementById(id); if (n) n.textContent = v; };
    set('mw-band', it.band);
    set('mw-title', it.title);
    set('mw-coords', it.coords);
    set('mw-left-tag', it.leftTag);
    set('mw-right-tag', it.rightTag);
    set('mw-finding', it.finding);
    set('mw-desc', it.desc);
    const lImg = document.getElementById('mw-img-left');
    const rImg = document.getElementById('mw-img-right');
    if (lImg) lImg.src = it.leftImg;
    if (rImg) rImg.src = it.rightImg;
  }

  document.getElementById('region-bar')?.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-idx]');
    if (btn) showRegion(Number(btn.getAttribute('data-idx')));
  });

  document.getElementById('mw-mode-split')?.addEventListener('click', () => {
    splitMode = true;
    document.getElementById('mw-stage')?.classList.remove('single');
    document.getElementById('mw-mode-split')?.classList.add('active');
    document.getElementById('mw-mode-single')?.classList.remove('active');
  });
  document.getElementById('mw-mode-single')?.addEventListener('click', () => {
    splitMode = false;
    document.getElementById('mw-stage')?.classList.add('single');
    document.getElementById('mw-mode-single')?.classList.add('active');
    document.getElementById('mw-mode-split')?.classList.remove('active');
  });

  // Live PostGIS verification strip
  async function loadVerify() {
    try {
      const [cRes, vRes] = await Promise.all([fetch('/api/v1/cycles/current'), fetch('/api/v1/verify/next')]);
      if (cRes.ok) {
        const c = await cRes.json();
        const b = document.getElementById('v-birdies');
        if (b && c.active_birdies) b.textContent = String(c.active_birdies);
      }
      if (vRes.ok) {
        const v = await vRes.json();
        if (v.card) {
          currentCard = v.card;
          const set = (id, t) => { const n = document.getElementById(id); if (n) n.textContent = t; };
          set('v-region', String(v.card.aoi_id || 'assam_flood_2026').replace(/_/g, ' ').toUpperCase());
          set('v-granule', (v.card.granule_ids || ['NASA L-BAND 2026'])[0]);
          set('v-summary', v.card.committed_json?.summary || 'Confirm whether this radar pass shows coherent geophysical change.');
        }
      }
    } catch (_) {}
  }

  document.querySelectorAll('button[data-vote]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const verdict = btn.getAttribute('data-vote');
      try {
        await fetch('/api/v1/verify/vote', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ work_unit_id: currentCard?.work_unit_id || 'wu-assam-h3-002', verdict, reviewer_id: 'web-reader' }),
        });
      } catch (_) {}
      votes += 1;
      const cnt = document.getElementById('v-count');
      if (cnt) cnt.textContent = String(votes);
      const fb = document.getElementById('v-feedback');
      if (fb) {
        fb.style.display = 'block';
        fb.textContent = `Recorded "${verdict}" in PostGIS. Loading next pass...`;
      }
      setTimeout(loadVerify, 450);
    });
  });

  // MCP snippet & live query
  function syncMcpCode() {
    const pre = document.getElementById('mcp-code');
    if (pre) pre.textContent = MCP_SNIPPETS[activeCli];
  }
  document.getElementById('mcp-tabs')?.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-cli]');
    if (!b) return;
    activeCli = b.getAttribute('data-cli');
    document.querySelectorAll('#mcp-tabs button').forEach((x) => x.classList.toggle('active', x.getAttribute('data-cli') === activeCli));
    syncMcpCode();
  });
  document.getElementById('mcp-copy')?.addEventListener('click', async (e) => {
    try {
      await navigator.clipboard.writeText(MCP_SNIPPETS[activeCli]);
      e.currentTarget.textContent = 'Copied';
      setTimeout(() => { e.currentTarget.textContent = 'Copy'; }, 1000);
    } catch (_) {}
  });
  document.getElementById('mcp-test-btn')?.addEventListener('click', async () => {
    const out = document.getElementById('mcp-live-out');
    if (out) out.textContent = 'Querying live PostGIS MCP endpoint...';
    try {
      const res = await fetch('/mcp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'get_evidence_card', arguments: { aoi_id: 'assam_flood_2026' } } }),
      });
      const j = await res.json();
      if (out) out.textContent = JSON.stringify(j, null, 2);
    } catch (err) {
      if (out) out.textContent = String(err);
    }
  });

  renderRegionBar();
  showRegion(0);
  syncMcpCode();
  loadVerify();
})();
