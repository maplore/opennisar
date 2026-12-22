/* OpenNISAR — Shared GSAP Floating Capsule Navigation Micro-Animations
 * Respects prefers-reduced-motion; degrades gracefully if GSAP CDN is unavailable.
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

    function metricsFor(el) {
      return {
        x: el.offsetLeft,
        w: el.offsetWidth
      };
    }

    function syncActive(immediate) {
      var active = nav.querySelector('.tb-lnk.active');
      if (!active) {
        if (hasGsap && !immediate) {
          gsap.to(glider, { opacity: 0, scale: 0.92, duration: 0.25, ease: 'power2.out', overwrite: 'auto' });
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
          scale: 1,
          duration: 0.44,
          ease: 'expo.out',
          overwrite: 'auto'
        });
      } else {
        glider.style.transform = 'translate3d(' + m.x + 'px, 0, 0)';
        glider.style.width = m.w + 'px';
        glider.style.opacity = '1';
      }
    }

    // Expose hook so SPA views (Home <-> Himalayan Watch) animate the glider cleanly
    window.syncOpenNisarNav = function (immediate) {
      syncActive(!!immediate);
    };

    // Hover magnetic glass highlight pill
    links.forEach(function (lnk) {
      lnk.addEventListener('mouseenter', function () {
        var m = metricsFor(lnk);
        var isActive = lnk.classList.contains('active');
        if (isActive) {
          if (hasGsap) {
            gsap.to(hoverPill, { opacity: 0, duration: 0.18, ease: 'power2.out', overwrite: 'auto' });
          } else {
            hoverPill.style.opacity = '0';
          }
          return;
        }
        if (hasGsap) {
          gsap.to(hoverPill, {
            x: m.x,
            width: m.w,
            opacity: 1,
            duration: 0.32,
            ease: 'power3.out',
            overwrite: 'auto'
          });
        } else {
          hoverPill.style.transform = 'translate3d(' + m.x + 'px, 0, 0)';
          hoverPill.style.width = m.w + 'px';
          hoverPill.style.opacity = '1';
        }
      });

      // Subtle magnetic pull on pointer move
      if (hasGsap) {
        lnk.addEventListener('mousemove', function (e) {
          var rect = lnk.getBoundingClientRect();
          var dx = ((e.clientX - rect.left) / rect.width - 0.5) * 4;
          var dy = ((e.clientY - rect.top) / rect.height - 0.5) * 2.5;
          gsap.to(lnk, { x: dx, y: dy, duration: 0.28, ease: 'power2.out', overwrite: 'auto' });
        });
        lnk.addEventListener('mouseleave', function () {
          gsap.to(lnk, { x: 0, y: 0, duration: 0.42, ease: 'elastic.out(1, 0.55)', overwrite: 'auto' });
        });
      }
    });

    nav.addEventListener('mouseleave', function () {
      if (hasGsap) {
        gsap.to(hoverPill, { opacity: 0, duration: 0.22, ease: 'power2.out', overwrite: 'auto' });
      } else {
        hoverPill.style.opacity = '0';
      }
    });

    // Brand orbital radar sweep micro-animation
    var brand = document.querySelector('.tb-brand');
    var brandIcon = brand ? brand.querySelector('svg') : null;
    if (brand && brandIcon && hasGsap) {
      brand.addEventListener('mouseenter', function () {
        gsap.to(brandIcon, { rotation: 90, scale: 1.08, duration: 0.52, ease: 'power3.out', overwrite: 'auto' });
      });
      brand.addEventListener('mouseleave', function () {
        gsap.to(brandIcon, { rotation: 0, scale: 1, duration: 0.58, ease: 'elastic.out(1, 0.6)', overwrite: 'auto' });
      });
    }

    // Subtle magnetic hover on right-side capsule actions
    if (hasGsap) {
      var actions = document.querySelectorAll('.tb-pill, .tb-icon');
      Array.prototype.forEach.call(actions, function (el) {
        el.addEventListener('mousemove', function (e) {
          var r = el.getBoundingClientRect();
          var dx = ((e.clientX - r.left) / r.width - 0.5) * 4;
          var dy = ((e.clientY - r.top) / r.height - 0.5) * 3;
          gsap.to(el, { x: dx, y: dy, duration: 0.26, ease: 'power2.out', overwrite: 'auto' });
        });
        el.addEventListener('mouseleave', function () {
          gsap.to(el, { x: 0, y: 0, duration: 0.45, ease: 'elastic.out(1, 0.55)', overwrite: 'auto' });
        });
      });
    }

    // Initial position (immediate, no flash) + subtle entrance motion
    syncActive(true);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () { syncActive(true); });
    }
    window.addEventListener('resize', function () { syncActive(true); });

    if (hasGsap) {
      gsap.fromTo(nav,
        { y: -8, opacity: 0, scale: 0.97 },
        { y: 0, opacity: 1, scale: 1, duration: 0.52, ease: 'power3.out', clearProps: 'transform' }
      );
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initNav);
  } else {
    initNav();
  }
})();
