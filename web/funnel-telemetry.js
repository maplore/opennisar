/* OpenNISAR Zero-PII Step-Level Funnel Telemetry (GA4 G-2V8CMGG2EE) */
(function () {
  if (window.__onrFunnelInit) return;
  window.__onrFunnelInit = true;

  const isMobile = window.innerWidth <= 860 || /iPhone|Android|Mobile/i.test(navigator.userAgent);
  const deviceType = isMobile ? 'mobile' : 'desktop';

  function getSurface() {
    const p = location.pathname;
    if (p.includes('/pulse/')) return 'pulse';
    if (p.includes('/bulletin/')) return 'cases';
    if (p.includes('/about/')) return 'about';
    if (p.startsWith('/mcp')) return 'mcp_docs';
    return document.body.classList.contains('home-orbit') ? 'home' : 'watch';
  }

  function classifyReferrer() {
    const r = (document.referrer || '').toLowerCase();
    if (!r) return 'direct';
    if (r.includes('news.ycombinator.com') || r.includes('ycombinator.com')) return 'hacker_news';
    if (r.includes('t.co') || r.includes('x.com') || r.includes('twitter.com')) return 'x_tco';
    if (r.includes('maplore.in')) return 'maplore_hub';
    if (r.includes('ambarmesh.com')) return 'ambar_mesh';
    if (r.includes('github.com')) return 'github';
    if (r.includes('bing.com')) return 'bing';
    if (r.includes('google.')) return 'google';
    if (r.includes('claude.ai') || r.includes('chatgpt.com') || r.includes('openai.com')) return 'ai_client';
    if (r.includes('opennisar.org')) return 'internal';
    return 'other';
  }

  function emit(eventName, params) {
    try {
      if (typeof window.gtag === 'function') {
        window.gtag('event', eventName, Object.assign({
          device_type: deviceType,
          surface: getSurface(),
          viewport_w: window.innerWidth
        }, params || {}));
      }
    } catch (_) {}
  }

  // 1. Landing event (external or direct entry)
  const refSource = classifyReferrer();
  if (refSource !== 'internal') {
    emit('funnel_landing', { referrer_source: refSource, landing_path: location.pathname + location.hash });
  }

  // 2. Delegated click instrumentation across ALL surfaces (Home, Watch, Pulse, Cases, About)
  let swipeTracked = false;
  document.addEventListener('click', (e) => {
    const el = e.target && e.target.closest ? e.target.closest('a, button') : null;
    if (!el) return;
    const href = (el.getAttribute('href') || '').trim();
    const id = el.id || '';
    const txt = (el.textContent || '').trim().slice(0, 48);

    // Outbound developer / ecosystem activations
    if (href.includes('github.com/maplore/opennisar')) {
      emit('funnel_outbound_activate', { target: 'github_repo', label: txt });
    } else if (href.includes('api.opennisar.org/mcp') || href === '/mcp' || href === '/mcp/') {
      emit('funnel_outbound_activate', { target: 'mcp_endpoint', label: txt });
    } else if (href.includes('maplore.in/ground-check')) {
      emit('funnel_outbound_activate', { target: 'maplore_ground_check', label: txt });
    } else if (href.includes('maplore.in')) {
      emit('funnel_outbound_activate', { target: 'maplore_hub', label: txt });
    } else if (href.includes('ambarmesh.com')) {
      emit('funnel_outbound_activate', { target: 'ambar_mesh', label: txt });
    }

    // Data & provenance downloads (GeoTIFF, STAC, Receipts)
    if (href.endsWith('.tif') || href.endsWith('.tiff') || id === 'btnCogDl' || id === 'drCog') {
      emit('funnel_data_export', { asset_type: 'geotiff', href: href.slice(0, 120) });
    } else if (href.includes('/stac/') || id === 'stacItemLink' || id === 'drStac') {
      emit('funnel_data_export', { asset_type: 'stac', href: href.slice(0, 120) });
    } else if (href.includes('/receipts/') && href.endsWith('.csv')) {
      emit('funnel_data_export', { asset_type: 'csv_receipt', href: href.slice(0, 120) });
    } else if (href.includes('/receipts/') && href.endsWith('.json')) {
      emit('funnel_data_export', { asset_type: 'json_receipt', href: href.slice(0, 120) });
    }

    // Pass verification / Citizen-SETI engagement
    if (id === 'btnVerify' || /verify this pass/i.test(txt)) {
      const place = (document.getElementById('placeName')?.textContent || '').trim();
      emit('funnel_verify_pass', { site_name: place.slice(0, 64) });
    }

    // Corridor inspection triggers (Watch picker, search, arc, Pulse drawer, Cases Inspect 3D)
    if (el.classList.contains('p-item') || el.classList.contains('sh-opt')) {
      emit('funnel_corridor_inspect', { trigger: el.classList.contains('p-item') ? 'picker' : 'hero_search', label: txt });
    } else if (href.includes('?q=') || href.includes('&q=')) {
      emit('funnel_corridor_inspect', { trigger: getSurface() + '_to_3d', label: txt });
    } else if (el.dataset && el.dataset.mode === 'Watch') {
      emit('funnel_corridor_inspect', { trigger: 'nav_watch', label: 'Himalayan Watch' });
    }

    // Pulse interactions (SHA-256 copy, filters)
    if (/copy/i.test(txt) && getSurface() === 'pulse') {
      emit('funnel_pulse_interact', { action: 'copy_sha256' });
    } else if (el.classList.contains('s-tab') || el.classList.contains('pd-tab')) {
      emit('funnel_pulse_interact', { action: 'filter_tab', label: txt });
    }
  }, { passive: true });

  // 3. Track Optical <-> NISAR swipe curtain engagement (once per page)
  document.addEventListener('input', (e) => {
    if (!swipeTracked && e.target && e.target.type === 'range') {
      swipeTracked = true;
      emit('funnel_cases_interact', { action: 'swipe_compare' });
    }
  }, { passive: true });

  // 4. Catch silent mobile/WebGL runtime failures
  let errCount = 0;
  window.addEventListener('error', (ev) => {
    if (errCount++ < 3) {
      emit('funnel_runtime_error', { error_kind: 'js_error', msg: String(ev.message || '').slice(0, 100) });
    }
  });
  window.addEventListener('webglcontextlost', () => {
    emit('funnel_runtime_error', { error_kind: 'webgl_lost', msg: 'WebGL context lost' });
  });

  window.opennisarTrack = emit;
})();
