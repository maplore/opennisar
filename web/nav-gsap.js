/* OpenNISAR — Smooth, Anchored GSAP Floating Capsule Navigation
 * Zero page-load drop, zero magnetic text jitter, zero fly-in from x=0.
 * Respects prefers-reduced-motion; degrades gracefully without GSAP.
 */
(function () {
  function initNav() {
    var nav = document.querySelector('.tb-nav');
    if (!nav) return;

    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var hasGsap = typeof window.gsap !== 'undefined' && !reduced;

    var glider = nav.querySelector('.tb-glider');
    if (!glider) {
      glider = document.createElement('span');
      glider.className = 'tb-glider';
      glider.setAttribute('aria-hidden', 'true');
      nav.insertBefore(glider, nav.firstChild);
    }

    var hoverPill = nav.querySelector('.tb-hover');
    if (!hoverPill) {
      hoverPill = document.createElement('span');
      hoverPill.className = 'tb-hover';
      hoverPill.setAttribute('aria-hidden', 'true');
      nav.insertBefore(hoverPill, glider);
    }

    var links = Array.prototype.slice.call(nav.querySelectorAll('.tb-lnk'));
    if (!links.length) return;

    var hoverInside = false;
    var prefetched = new Set();

    function prefetchHref(href) {
      if (!href || href.charAt(0) !== '/' || href.indexOf('#') !== -1 || prefetched.has(href)) return;
      prefetched.add(href);
      var link = document.createElement('link');
      link.rel = 'prefetch';
      link.as = 'document';
      link.href = href;
      document.head.appendChild(link);
    }

    function metricsFor(el) {
      return { x: el.offsetLeft, w: el.offsetWidth };
    }

    function syncActive(immediate) {
      var active = nav.querySelector('.tb-lnk.active');
      if (!active) {
        if (hasGsap && !immediate) {
          gsap.to(glider, { opacity: 0, duration: 0.2, ease: 'power2.out', overwrite: 'auto' });
        } else {
          glider.style.opacity = '0';
        }
        return;
      }
      var m = metricsFor(active);
      if (hasGsap && !immediate) {
        gsap.to(glider, {
          x: m.x,
          width: m.w,
          opacity: 1,
          duration: 0.32,
          ease: 'power3.out',
          overwrite: 'auto'
        });
      } else if (hasGsap) {
        gsap.set(glider, { x: m.x, width: m.w, opacity: 1 });
      } else {
        glider.style.transform = 'translate3d(' + m.x + 'px, 0, 0)';
        glider.style.width = m.w + 'px';
        glider.style.opacity = '1';
      }
    }

    window.syncOpenNisarNav = function (immediate) {
      syncActive(!!immediate);
    };

    links.forEach(function (lnk) {
      lnk.addEventListener('mouseenter', function () {
        if (lnk.tagName === 'A') prefetchHref(lnk.getAttribute('href'));
        var m = metricsFor(lnk);
        if (lnk.classList.contains('active')) {
          if (hasGsap) {
            gsap.to(hoverPill, { opacity: 0, duration: 0.16, ease: 'power2.out', overwrite: 'auto' });
          } else {
            hoverPill.style.opacity = '0';
          }
          return;
        }
        if (hasGsap) {
          if (!hoverInside) {
            // Snap silently to first hovered item before fading in (prevents fly-in from x=0)
            gsap.set(hoverPill, { x: m.x, width: m.w });
            gsap.to(hoverPill, { opacity: 1, duration: 0.18, ease: 'power2.out', overwrite: 'auto' });
            hoverInside = true;
          } else {
            gsap.to(hoverPill, {
              x: m.x,
              width: m.w,
              opacity: 1,
              duration: 0.26,
              ease: 'power3.out',
              overwrite: 'auto'
            });
          }
        } else {
          hoverPill.style.transform = 'translate3d(' + m.x + 'px, 0, 0)';
          hoverPill.style.width = m.w + 'px';
          hoverPill.style.opacity = '1';
        }
      });
    });

    nav.addEventListener('mouseleave', function () {
      hoverInside = false;
      if (hasGsap) {
        gsap.to(hoverPill, { opacity: 0, duration: 0.18, ease: 'power2.out', overwrite: 'auto' });
      } else {
        hoverPill.style.opacity = '0';
      }
    });

    // Subtle, smooth orbital arc rotation on brand hover (zero bounce)
    var brand = document.querySelector('.tb-brand');
    var brandIcon = brand ? (brand.querySelector('.tb-mark') || brand.querySelector('svg')) : null;
    if (brand && brandIcon && hasGsap) {
      brand.addEventListener('mouseenter', function () {
        gsap.to(brandIcon, { rotation: 90, duration: 0.42, ease: 'power2.out', overwrite: 'auto' });
      });
      brand.addEventListener('mouseleave', function () {
        gsap.to(brandIcon, { rotation: 0, duration: 0.42, ease: 'power2.out', overwrite: 'auto' });
      });
    }

    // Immediate rock-solid initial placement (no jump, no drop-in)
    syncActive(true);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () { syncActive(true); });
    }
    window.addEventListener('resize', function () { syncActive(true); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initNav);
  } else {
    initNav();
  }
})();
