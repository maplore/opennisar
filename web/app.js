let threeModulesPromise = null;
function loadThree() {
  if (!threeModulesPromise) {
    threeModulesPromise = Promise.all([
      import("three"),
      import("three/addons/controls/OrbitControls.js"),
      import("three/addons/loaders/GLTFLoader.js"),
    ]).then(([THREE, oc, gltf]) => ({
      THREE,
      OrbitControls: oc.OrbitControls,
      GLTFLoader: gltf.GLTFLoader,
    }));
  }
  return threeModulesPromise;
}

const appEl = document.getElementById("app");
const state = {
  overview: null,
  aois: [],
  pulse: null,
  events: [],
  verifyCard: null,
  activeViewerDispose: null,
};

const ASSETS = {
  orbitPlate: "/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg",
  macroPlate: "/assets/brand_plates/nisar_cinema_02_hardware_macro_1797593779584.jpg",
  reflectorPlate: "/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg",
  studioPlate: "/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg",
  glb: "/assets/blender/nisar_v7_web.glb",
};

const SUBSYSTEM_CAMERAS = {
  full: { pos: [15.5, 13.5, 21.0], target: [1.8, 5.0, 0.0], label: "Full Deployed Spacecraft (12 m AstroMesh + 9 m Boom + I-3K/RIS)" },
  bus: { pos: [5.4, 3.2, 5.8], target: [0.0, 0.0, 0.0], label: "ISRO I-3K Spacecraft Bus · Gold Kapton MLI · OSR Quartz Mirrors · RCS" },
  ris: { pos: [6.2, 3.4, 5.2], target: [2.8, 0.2, 0.0], label: "JPL Horizontal RIS · Flush Top L-band (24 cm) & S-band (9.4 cm) RF Aperture" },
  reflector: { pos: [11.5, 14.5, 12.5], target: [2.6, 9.8, 0.0], label: "12 m AstroMesh Drum Reflector · 24-Bay Perimeter Truss · Gold Wire Mesh" },
  solar: { pos: [8.5, 4.0, 14.5], target: [0.0, 0.0, 3.5], label: "Twin 3-Panel Triple-Junction GaAs Solar Wings (14.2 m Span · ~5 kW)" },
};

async function fetchJson(url, opts) {
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function hydrateData() {
  try {
    const [ov, aoiRes, pulseRes, evRes, cardRes] = await Promise.all([
      fetchJson("/api/v1/overview"),
      fetchJson("/api/v1/aois"),
      fetchJson("/api/v1/pulse"),
      fetchJson("/api/v1/events"),
      fetchJson("/api/v1/verify/next"),
    ]);
    state.overview = ov;
    state.aois = aoiRes.aois || [];
    state.pulse = pulseRes;
    state.events = evRes.events || [];
    state.verifyCard = cardRes.card || null;
  } catch (err) {
    console.error("Failed to hydrate PostGIS data:", err);
  }
}

function fmtNum(n) {
  return typeof n === "number" ? n.toLocaleString("en-US") : "—";
}

async function mount3DViewer(container, initialKey = "full") {
  if (state.activeViewerDispose) {
    state.activeViewerDispose();
    state.activeViewerDispose = null;
  }
  container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;font-family:var(--mono);font-size:12px;color:var(--muted);">Loading WebGL 3D spacecraft (nisar_v7_web.glb)...</div>`;
  let THREE, OrbitControls, GLTFLoader;
  try {
    ({ THREE, OrbitControls, GLTFLoader } = await loadThree());
  } catch (err) {
    container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;padding:24px;text-align:center;font-family:var(--mono);font-size:12px;color:var(--muted);">3D WebGL module unavailable (${err.message}).</div>`;
    return { focusSubsystem: () => {} };
  }
  container.innerHTML = "";
  const w = container.clientWidth || 640;
  const h = container.clientHeight || 400;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x05080f);

  const camera = new THREE.PerspectiveCamera(38, w / h, 0.1, 200);
  const preset = SUBSYSTEM_CAMERAS[initialKey] || SUBSYSTEM_CAMERAS.full;
  camera.position.set(...preset.pos);

  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setSize(w, h);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.domElement.className = "viewer-canvas";
  container.appendChild(renderer.domElement);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.target.set(...preset.target);
  controls.update();

  // Orbital 3-point lighting matching our Cycles rig
  const sun = new THREE.DirectionalLight(0xfff5e4, 3.6);
  sun.position.set(22, 24, 18);
  scene.add(sun);

  const earthshine = new THREE.DirectionalLight(0x55a8ff, 1.45);
  earthshine.position.set(0, -18, 6);
  scene.add(earthshine);

  const rim = new THREE.DirectionalLight(0x9ec5ff, 1.1);
  rim.position.set(-20, 12, -16);
  scene.add(rim);

  scene.add(new THREE.AmbientLight(0x22304a, 0.75));

  const loader = new GLTFLoader();
  let modelRoot = null;
  loader.load(ASSETS.glb, (gltf) => {
    modelRoot = gltf.scene;
    scene.add(modelRoot);
  });

  let rafId = 0;
  let autoSpin = true;
  controls.addEventListener("start", () => { autoSpin = false; });

  function animate() {
    rafId = requestAnimationFrame(animate);
    if (modelRoot && autoSpin) {
      modelRoot.rotation.y += 0.0022;
    }
    controls.update();
    renderer.render(scene, camera);
  }
  animate();

  const onResize = () => {
    if (!container.clientWidth) return;
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
  };
  window.addEventListener("resize", onResize);

  const focusSubsystem = (key) => {
    const p = SUBSYSTEM_CAMERAS[key] || SUBSYSTEM_CAMERAS.full;
    autoSpin = false;
    camera.position.set(...p.pos);
    controls.target.set(...p.target);
    controls.update();
  };

  state.activeViewerDispose = () => {
    cancelAnimationFrame(rafId);
    window.removeEventListener("resize", onResize);
    controls.dispose();
    renderer.dispose();
  };

  return { focusSubsystem };
}

/* -------------------- 7 CANONICAL ROUTES -------------------- */

function renderHome() {
  const ov = state.overview || {};
  const prod = ov.granules_by_product || {};
  appEl.innerHTML = `
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <span class="eyebrow">NASA–ISRO NISAR · DUAL-BAND L+S RADAR</span>
          <h1>Open Planetary Radar Intelligence.</h1>
          <p class="lead">
            <strong>OpenNISAR</strong> turns NASA L-band (24 cm) and ISRO S-band (9.4 cm) synthetic aperture radar into five provenance-verified geophysical layers—built in Rust, indexed in PostGIS, and open via CLI, MCP, and distributed H3 verification.
          </p>
          <div class="btn-row">
            <a href="/pulse" data-route="/pulse" class="btn btn-primary">Explore ONR-PULSE</a>
            <a href="/mcp" data-route="/mcp" class="btn">Connect ONR-MCP</a>
            <a href="/mission" data-route="/mission" class="btn">Inspect 3D Spacecraft</a>
          </div>
        </div>

        <div class="stage-card">
          <div class="stage-bar">
            <span class="stage-title" id="hero-stage-label">IMAX ORBITAL PLATE · 747 KM DAWN–DUSK SUN-SYNCHRONOUS</span>
            <div class="btn-row">
              <button class="btn btn-sm active" id="btn-hero-plate">Cinema Plate</button>
              <button class="btn btn-sm" id="btn-hero-3d">Interactive 3D GLB</button>
            </div>
          </div>
          <div class="stage-media" id="hero-stage-media">
            <img src="${ASSETS.orbitPlate}" alt="NISAR spacecraft orbiting over the Himalayas" />
          </div>
          <div class="stage-caption">
            <span>12 m AstroMesh Reflector · 240 km SweepSAR Swath · 12-Day Repeat</span>
            <span class="gold">Drag to orbit in 3D mode</span>
          </div>
        </div>
      </div>
    </section>

    <section class="telemetry-strip">
      <div class="container telemetry-grid">
        <div class="tel-cell">
          <div class="tel-label">Live Indexed Granules</div>
          <div class="tel-val">${fmtNum(ov.granules_count)}</div>
          <div class="tel-sub">GUNW ${fmtNum(prod.GUNW || 0)} · GCOV ${fmtNum(prod.GCOV || 0)}</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">Pilot Validation AOIs</div>
          <div class="tel-val">${fmtNum(ov.aois_count)}</div>
          <div class="tel-sub">India · Mexico · Venezuela</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">ONR-PULSE H3 Cells</div>
          <div class="tel-val emerald">${fmtNum(ov.committed_cells)}</div>
          <div class="tel-sub">${fmtNum(ov.verifying_cells)} in verification queue</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">ONR-RAPID Triggers</div>
          <div class="tel-val cyan">${fmtNum(ov.rapid_events_count)}</div>
          <div class="tel-sub">USGS PAGER Orange / Red</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">Spatial Scale Policy</div>
          <div class="tel-val" style="font-size:18px;padding-top:4px;">H3-7 (~5 km)</div>
          <div class="tel-sub">Neighbourhood scale only</div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">ONR-CORE · FIVE SCIENTIFIC LAYERS</span>
            <h2>One Rust physics engine. Five traceable products.</h2>
          </div>
          <span class="mono muted" style="font-size:12px;">Native grids preserved · Layers join at polygon / H3 level</span>
        </div>
        <div class="grid-5">
          <div class="card">
            <span class="badge badge-gold">GUNW · 80 m</span>
            <h3>1. Displacement</h3>
            <p class="muted" style="font-size:13px;">Toggleable ionosphere, troposphere &amp; solid-Earth tide corrections. Sequential chain sum with gap &amp; phase-jump flags.</p>
          </div>
          <div class="card">
            <span class="badge badge-cyan">GUNW · 20 m</span>
            <h3>2. Coherence Change</h3>
            <p class="muted" style="font-size:13px;">Per-pixel 20 m history with seasonal harmonic gating, requiring 2-pair persistence or backscatter confirmation.</p>
          </div>
          <div class="card">
            <span class="badge badge-gold">GOFF / GUNW · 80 m</span>
            <h3>3. Pixel Offsets</h3>
            <p class="muted" style="font-size:13px;">SNR-filtered, MAD-cleaned range &amp; azimuth offsets in metres—cross-checked against phase where coherent.</p>
          </div>
          <div class="card">
            <span class="badge badge-emerald">GCOV · 10–20 m</span>
            <h3>4. Backscatter Change</h3>
            <p class="muted" style="font-size:13px;">Like-for-like gamma-0 dB log-ratios emitting both open-water darkening and flooded-vegetation brightening + HV/HH.</p>
          </div>
          <div class="card">
            <span class="badge badge-amber">SME2 · 200 m · PROVISIONAL</span>
            <h3>5. Soil Moisture</h3>
            <p class="muted" style="font-size:13px;">EASE-Grid 2.0 L-band retrievals honouring every quality flag, explicitly labeled PROVISIONAL until validated.</p>
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">THE ONR-* ARCHITECTURE</span>
            <h2>Built for citizens, developers, researchers, and agencies.</h2>
          </div>
        </div>
        <div class="grid-3">
          <a href="/node" data-route="/node" class="card">
            <span class="badge badge-gold">ONR-NODE</span>
            <h3>Idle Compute &amp; Visual Verification</h3>
            <p class="muted" style="font-size:13px;">Process 5 km H3 radar work units when machines sit idle, validate flagged anomalies in 5 seconds, and earn Co-Discovery Citations.</p>
          </a>
          <a href="/mcp" data-route="/mcp" class="card">
            <span class="badge badge-cyan">ONR-MCP</span>
            <h3>Streamable-HTTP Agent Access</h3>
            <p class="muted" style="font-size:13px;">Query live neighbourhood-scale ground motion, catalog coverage, and granule provenance directly from Claude, Cursor, or custom clients.</p>
          </a>
          <a href="/pro" data-route="/pro" class="card">
            <span class="badge badge-emerald">ONR-PRO &amp; ONR-RAPID</span>
            <h3>Custom AOIs, 6 h UR &amp; Sovereign</h3>
            <p class="muted" style="font-size:13px;">Automated USGS PAGER disaster feeds, downloadable Parquet/COG evidence dossiers, dual-band L+S cross-checks, and on-prem Rust deployments.</p>
          </a>
        </div>
      </div>
    </section>
  `;

  const media = document.getElementById("hero-stage-media");
  const label = document.getElementById("hero-stage-label");
  const btnPlate = document.getElementById("btn-hero-plate");
  const btn3d = document.getElementById("btn-hero-3d");

  btnPlate.onclick = () => {
    if (state.activeViewerDispose) { state.activeViewerDispose(); state.activeViewerDispose = null; }
    btnPlate.classList.add("active"); btn3d.classList.remove("active");
    label.textContent = "IMAX ORBITAL PLATE · 747 KM DAWN–DUSK SUN-SYNCHRONOUS";
    media.innerHTML = `<img src="${ASSETS.orbitPlate}" alt="NISAR spacecraft orbiting over the Himalayas" />`;
  };
  btn3d.onclick = () => {
    btn3d.classList.add("active"); btnPlate.classList.remove("active");
    label.textContent = "INTERACTIVE 3D MASTER · nisar_v7_web.glb · DRAG TO ORBIT / SCROLL TO ZOOM";
    mount3DViewer(media, "full");
  };
}

function renderPulse() {
  const p = state.pulse || { subindices: {}, recent_cells: [], committed_work_units: 0 };
  const s = p.subindices || {};
  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <span class="eyebrow">ONR-PULSE · LIVE OPEN PLANETARY PULSE INDEX</span>
        <h1>Verified Earth Change at H3-7 Scale.</h1>
        <p class="lead">Every committed cell passes 2-of-3 physical quorum agreement and carries full NASA/ISRO granule provenance. Data below is served live from PostGIS.</p>

        <div class="grid-4" style="margin-bottom:36px;">
          <div class="card">
            <span class="badge badge-gold">Geohazard &amp; Crust</span>
            <div class="tel-val">${fmtNum(s.geohazard_crust || 0)}</div>
            <p class="muted" style="font-size:12px;margin-top:6px;">Displacement &amp; pixel offsets (subsidence, fault creep, slope motion).</p>
          </div>
          <div class="card">
            <span class="badge badge-cyan">Cryosphere &amp; Water</span>
            <div class="tel-val">${fmtNum(s.cryosphere_water || 0)}</div>
            <p class="muted" style="font-size:12px;margin-top:6px;">Soil moisture (PROVISIONAL), inundation, and glacial lake tracking.</p>
          </div>
          <div class="card">
            <span class="badge badge-emerald">Biosphere &amp; Canopy</span>
            <div class="tel-val">${fmtNum(s.biosphere_canopy || 0)}</div>
            <p class="muted" style="font-size:12px;margin-top:6px;">L-band volume scattering, canopy disturbance, and flooded vegetation.</p>
          </div>
          <div class="card">
            <span class="badge badge-amber">Humanity &amp; Infrastructure</span>
            <div class="tel-val">${fmtNum(s.humanity_infrastructure || 0)}</div>
            <p class="muted" style="font-size:12px;margin-top:6px;">Coherence loss, quarrying, corridor stability, and urban subsidence.</p>
          </div>
        </div>

        <h2 style="margin-bottom:14px;">Live Pilot AOI Catalog Coverage (PostGIS)</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>AOI ID</th>
                <th>Region</th>
                <th>Bands</th>
                <th class="num">GUNW</th>
                <th class="num">GCOV</th>
                <th class="num">GOFF</th>
                <th class="num">SME2</th>
                <th class="num">Total</th>
              </tr>
            </thead>
            <tbody>
              ${state.aois.map((a) => `
                <tr>
                  <td class="mono gold">${a.aoi_id}</td>
                  <td><strong>${a.name}</strong><div class="muted" style="font-size:12px;">${a.purpose}</div></td>
                  <td class="mono">${a.band_scope}</td>
                  <td class="num">${fmtNum(a.gunw_count)}</td>
                  <td class="num">${fmtNum(a.gcov_count)}</td>
                  <td class="num">${fmtNum(a.goff_count)}</td>
                  <td class="num">${fmtNum(a.sme2_count)}</td>
                  <td class="num"><strong>${fmtNum(a.total_granules)}</strong></td>
                </tr>
              `).join("") || `<tr><td colspan="8" class="muted">No AOIs synced yet.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  `;
}

function renderNode() {
  const card = state.verifyCard;
  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <span class="eyebrow">ONR-NODE · DISTRIBUTED COMPUTE &amp; 3-NODE QUORUM</span>
        <h1>Turn Idle GPUs into Planetary Radar Nodes.</h1>
        <p class="lead">Instead of mirroring 80 TB/day of raw HDF5 granules, ONR-COORDINATOR dispatches self-contained 5 km H3 Work Units. Every anomaly requires 2-of-3 independent node consensus before entering visual verification.</p>

        <div class="grid-2">
          <div class="card">
            <span class="badge badge-gold">Live Verification Queue · PostGIS</span>
            <h3>5-Second Visual Verification Card</h3>
            ${card ? `
              <div style="margin:14px 0;padding:14px;border:1px solid var(--hairline);background:#04060A;">
                <div class="mono" style="font-size:12px;color:var(--gold);">${card.work_unit_id}</div>
                <div class="mono muted" style="font-size:11px;margin-top:4px;">H3: ${card.h3_index} · Layer: ${card.layer} · Band: ${card.band} · AOI: ${card.aoi_id || "global"}</div>
                <pre class="console" style="margin-top:10px;max-height:180px;">${JSON.stringify(card.committed_json || {}, null, 2)}</pre>
              </div>
              <div class="btn-row">
                <button class="btn btn-primary" id="btn-verify-yes">Confirm Surface Anomaly</button>
                <button class="btn" id="btn-verify-no">Reject (Seasonal / Noise)</button>
              </div>
              <div id="verify-status" class="mono muted" style="font-size:12px;margin-top:10px;"></div>
            ` : `
              <p class="muted" style="margin-top:10px;font-size:13px;">No work units currently waiting in <code>status = 'verifying'</code>. All quorum-passed tiles have been committed to <strong>ONR-PULSE</strong>.</p>
            `}
          </div>

          <div class="card card-img">
            <img src="${ASSETS.reflectorPlate}" alt="NISAR 12m AstroMesh reflector in orbit" />
            <div class="card-body">
              <span class="badge badge-cyan">Biome Guilds &amp; Co-Discovery Citations</span>
              <h3>Adopt a Biome. Earn Permanent Citations.</h3>
              <p class="muted" style="font-size:13px;">Dedicate idle cycles to the Himalayan Glaciers, Western Ghats, Sundarbans, or Gangetic Basin. Whenever researchers export a dataset containing your verified H3 cell, your node receives a permanent Co-Discovery Citation.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;

  if (card) {
    const sendVote = async (confirmed) => {
      const stEl = document.getElementById("verify-status");
      stEl.textContent = "Submitting vote to PostGIS...";
      try {
        const res = await fetchJson("/api/v1/verify/vote", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ work_unit_id: card.work_unit_id, confirmed, note: "Verified via opennisar.org/node" }),
        });
        stEl.textContent = `Committed: ${res.work_unit_id} -> status=${res.status}`;
        await hydrateData();
        setTimeout(() => renderNode(), 700);
      } catch (e) {
        stEl.textContent = `Error: ${e.message}`;
      }
    };
    document.getElementById("btn-verify-yes").onclick = () => sendVote(true);
    document.getElementById("btn-verify-no").onclick = () => sendVote(false);
  }
}

function renderMission() {
  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <span class="eyebrow">THE INSTRUMENT &amp; PHYSICS · NASA JPL + ISRO URSC</span>
        <h1>Dual-Band SweepSAR at 747 km Altitude.</h1>
        <p class="lead">Explore the live 3D spacecraft architecture below—built to match NISAR's horizontal octagonal RIS, flush top L+S RF aperture, 9 m carbon-fiber boom, and 12 m AstroMesh gold wire-mesh drum reflector.</p>

        <div class="stage-card" style="margin-bottom:32px;">
          <div class="stage-bar">
            <span class="stage-title" id="mission-3d-label">${SUBSYSTEM_CAMERAS.full.label}</span>
            <span class="mono gold" style="font-size:11px;">nisar_v7_web.glb · WebGL</span>
          </div>
          <div class="stage-media" id="mission-3d-canvas" style="aspect-ratio:16/8;"></div>
          <div class="subsystem-bar" id="subsystem-btns">
            <button class="btn btn-sm active" data-sub="full">Full Spacecraft</button>
            <button class="btn btn-sm" data-sub="bus">01 · ISRO I-3K Bus</button>
            <button class="btn btn-sm" data-sub="ris">02 · Horizontal RIS &amp; L/S Feed</button>
            <button class="btn btn-sm" data-sub="reflector">03 · 12 m AstroMesh Drum</button>
            <button class="btn btn-sm" data-sub="solar">04 · GaAs Solar Wings</button>
          </div>
        </div>

        <div class="grid-2">
          <div class="card card-img">
            <img src="${ASSETS.macroPlate}" alt="NISAR flight hardware macro" />
            <div class="card-body">
              <span class="badge badge-gold">L-Band (24 cm · JPL) + S-Band (9.4 cm · ISRO)</span>
              <h3>Why Two Frequencies Change Everything</h3>
              <p class="muted" style="font-size:13px;">L-band penetrates dense forest canopies and stays coherent over vegetated slopes; S-band delivers ~2.5× higher phase sensitivity to subtle urban motion and provides an independent physical cross-check on L-band ionospheric corrections.</p>
            </div>
          </div>
          <div class="card card-img">
            <img src="${ASSETS.reflectorPlate}" alt="NISAR 12m AstroMesh drum reflector" />
            <div class="card-body">
              <span class="badge badge-cyan">SweepSAR · 240 km Swath · Split-Spectrum</span>
              <h3>Ionosphere, Troposphere &amp; Honest Provenance</h3>
              <p class="muted" style="font-size:13px;">NISAR's dual-frequency A+B bandwidth allows split-spectrum ionospheric phase estimation. ONR-CORE keeps ionosphere, troposphere, and solid-Earth tide corrections explicitly testable on and off, and never interpolates silently across missing 12-day pairs.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  `;

  const canvasWrap = document.getElementById("mission-3d-canvas");
  const labelEl = document.getElementById("mission-3d-label");
  let viewerApi = { focusSubsystem: () => {} };
  mount3DViewer(canvasWrap, "full").then((api) => { viewerApi = api; });
  document.querySelectorAll("#subsystem-btns button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#subsystem-btns button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const k = btn.dataset.sub;
      labelEl.textContent = SUBSYSTEM_CAMERAS[k].label;
      viewerApi.focusSubsystem(k);
    };
  });
}

function renderMcp() {
  const origin = window.location.origin;
  const cfg = JSON.stringify({
    mcpServers: {
      opennisar: {
        url: `${origin}/mcp`,
        transport: "streamable-http",
      },
    },
  }, null, 2);

  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <span class="eyebrow">ONR-MCP · STREAMABLE-HTTP MODEL CONTEXT PROTOCOL</span>
        <h1>Query Live NISAR Provenance from Any AI Agent.</h1>
        <p class="lead">Read-only neighbourhood-scale geophysical telemetry backed directly by PostGIS. Every tool response carries exact NASA/ISRO granule IDs, band, track, direction, CRID, and maturity.</p>

        <div class="grid-2">
          <div class="card">
            <span class="badge badge-cyan">Client Configuration · /.well-known/mcp.json</span>
            <h3>Connect Claude, Cursor, or Custom Agents</h3>
            <pre class="console" style="margin:12px 0;">${cfg}</pre>
            <div class="btn-row">
              <a href="/.well-known/mcp.json" target="_blank" rel="noopener" class="btn btn-sm">Open /.well-known/mcp.json</a>
            </div>
          </div>

          <div class="card">
            <span class="badge badge-gold">Live Interactive Tool Runner · POST /mcp</span>
            <h3>Execute Real JSON-RPC 2.0 Calls</h3>
            <div style="display:flex;gap:10px;margin:12px 0;flex-wrap:wrap;">
              <select id="mcp-tool" class="btn" style="flex:1;">
                <option value="list_aois">list_aois()</option>
                <option value="get_catalog_summary">get_catalog_summary(aoi_id="delhi_ncr")</option>
                <option value="get_granule_provenance">get_granule_provenance(aoi_id="mexico_city")</option>
                <option value="get_zonal_stats">get_zonal_stats(aoi_id="mexico_city")</option>
                <option value="get_rapid_events">get_rapid_events()</option>
              </select>
              <button class="btn btn-primary" id="mcp-run">Run tools/call</button>
            </div>
            <pre class="console" id="mcp-output">// Click "Run tools/call" to query live PostGIS over /mcp</pre>
          </div>
        </div>
      </div>
    </section>
  `;

  document.getElementById("mcp-run").onclick = async () => {
    const tool = document.getElementById("mcp-tool").value;
    const out = document.getElementById("mcp-output");
    out.textContent = "// Executing JSON-RPC 2.0 POST /mcp ...";
    const args = tool === "get_catalog_summary" ? { aoi_id: "delhi_ncr" }
      : (tool === "get_granule_provenance" || tool === "get_zonal_stats") ? { aoi_id: "mexico_city", limit: 6 }
      : {};
    try {
      const res = await fetchJson("/mcp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: tool, arguments: args } }),
      });
      const txt = res?.result?.content?.[0]?.text || JSON.stringify(res, null, 2);
      out.textContent = txt;
    } catch (e) {
      out.textContent = `Error: ${e.message}`;
    }
  };
}

function renderRapid() {
  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <span class="eyebrow">ONR-RAPID · AUTOMATED DISASTER EVENT MODE</span>
        <h1>6-Hour Urgent Response. Automatic PR Supersession.</h1>
        <p class="lead">Polls the USGS PAGER feed for Orange and Red earthquake alerts, retrieves Urgent Response (UR) NISAR granules within ~6 hours, archives inputs before the 30-day UR deletion window, and regenerates cleanly when Standard (PR) products land.</p>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Title</th>
                <th>PAGER</th>
                <th class="num">Mag</th>
                <th>Occurred (UTC)</th>
                <th>Pipeline Status</th>
              </tr>
            </thead>
            <tbody>
              ${state.events.map((ev) => `
                <tr>
                  <td class="mono gold">${ev.event_id}</td>
                  <td>${ev.title}</td>
                  <td class="mono">${ev.pager_level}</td>
                  <td class="num">${ev.magnitude != null ? ev.magnitude.toFixed(1) : "—"}</td>
                  <td class="mono muted">${new Date(ev.occurred_at).toISOString().replace("T", " ").slice(0, 19)}</td>
                  <td class="mono emerald">${ev.status}</td>
                </tr>
              `).join("") || `<tr><td colspan="6" class="muted">No active USGS PAGER Orange/Red events in the current feed window. Run <code>opennisar event poll</code> to refresh.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  `;
}

function renderPro() {
  appEl.innerHTML = `
    <section class="section">
      <div class="container">
        <div class="hero-grid" style="margin-bottom:44px;">
          <div>
            <span class="eyebrow">ONR-PRO · PUBLIC FACTS, SOVEREIGN &amp; B2B INTELLIGENCE</span>
            <h1>Publish the Physics. Operationalize Your AOIs.</h1>
            <p class="lead">OpenNISAR's Rust engine (<code>ONR-CORE</code>) and neighbourhood-scale public MCP are open forever. ONR-PRO funds continuous infrastructure monitoring, 6-hour disaster briefings, and air-gapped agency deployments.</p>
          </div>
          <div class="stage-card">
            <div class="stage-media" style="aspect-ratio:16/9;">
              <img src="${ASSETS.studioPlate}" alt="NISAR dark studio hardware plate" />
            </div>
          </div>
        </div>

        <div class="grid-4">
          <div class="card">
            <span class="badge">Open / Community</span>
            <div class="tel-val">$0</div>
            <p class="muted" style="font-size:13px;margin:10px 0;">Apache-2.0 Rust CLI + <code>opennisar-core</code> library + Free Public MCP (pilot AOIs, 100 req/day).</p>
          </div>
          <div class="card">
            <span class="badge badge-cyan">Researcher &amp; Journalist</span>
            <div class="tel-val">$49–$99<span class="muted" style="font-size:13px;">/mo</span></div>
            <p class="muted" style="font-size:13px;margin:10px 0;">Hosted Pro MCP + API, up to 10 custom AOIs, Parquet/CSV time-series exports, and 6 h UR disaster briefings.</p>
          </div>
          <div class="card">
            <span class="badge badge-gold">B2B · Infra &amp; Insurance</span>
            <div class="tel-val">$499–$1.5k<span class="muted" style="font-size:13px;">/mo</span></div>
            <p class="muted" style="font-size:13px;margin:10px 0;">Up to 100 corridors/polygons, webhook alerts, persistence-confirmed change flags, and dual-band L+S cross-checks.</p>
          </div>
          <div class="card">
            <span class="badge badge-emerald">Government &amp; Sovereign</span>
            <div class="tel-val" style="font-size:20px;padding-top:4px;">Custom SLA</div>
            <p class="muted" style="font-size:13px;margin:10px 0;">Single-binary on-prem Rust + PostGIS deployment, air-gapped compatible, direct Bhoonidhi S-band + ASF L-band ingestion.</p>
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderRoute(pathname) {
  if (state.activeViewerDispose) {
    state.activeViewerDispose();
    state.activeViewerDispose = null;
  }
  const path = pathname.replace(/\/+$/, "") || "/";
  document.querySelectorAll("#main-nav a").forEach((a) => {
    a.classList.toggle("active", a.getAttribute("data-route") === path);
  });
  switch (path) {
    case "/pulse": renderPulse(); break;
    case "/node": renderNode(); break;
    case "/mission": renderMission(); break;
    case "/mcp": renderMcp(); break;
    case "/rapid": renderRapid(); break;
    case "/pro": renderPro(); break;
    default: renderHome(); break;
  }
  window.scrollTo(0, 0);
}

document.addEventListener("click", (e) => {
  const link = e.target.closest("a[data-route]");
  if (!link) return;
  e.preventDefault();
  const dest = link.getAttribute("data-route");
  if (dest !== window.location.pathname) {
    history.pushState({}, "", dest);
  }
  renderRoute(dest);
});

window.addEventListener("popstate", () => renderRoute(window.location.pathname));

(async () => {
  // Render immediately so page is never blank, then refresh with live PostGIS telemetry
  renderRoute(window.location.pathname);
  await hydrateData();
  renderRoute(window.location.pathname);
})();
