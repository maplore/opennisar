# ONR-NODE — Calm-Tech Ambient Screensaver & Verification UX Specification

**Status:** Canonical v1.0 Design Spec (Private `maplore/opennisar`)  
**References & Standards:** Amber Case (*Calm Technology*, Xerox PARC / O'Reilly), Apple Aerial (macOS Sonoma), NASA Eyes on the Earth, Earth.nullschool, Dieter Rams (*Less, but better*).

---

## 1. Core UX Philosophy: Calm Ambient Presence, Not Dashboard Clutter
A screensaver lives in a person's room while they work, read, talk, or sleep. Traditional distributed-compute screensavers (flashing FFT bars, spinning neon wireframes, dense tables) violate peripheral awareness and get uninstalled within 48 hours. **ONR-NODE** follows five non-negotiable rules:

1. **Zero-UI by Default (Apple Aerial Rule):** On idle entry, the screen presents pure, low-luminance orbital stillness — Earth's dawn–dusk solar terminator (NISAR's actual 6:00 AM / 6:00 PM Sun-synchronous orbit), soft atmospheric Rayleigh scattering, and a slow, meditative ground-track arc. No chrome bars, no progress bars, no neon green stats.
2. **Typography as Quiet Texture:** Location and mission context appear as a two-line whisper anchored in the bottom-left safe zone (`16px` clean sans + `11px` low-contrast `Geist Mono` at `45%` opacity), fading out completely after 12 seconds in Pure Ambient mode.
3. **Glance-and-Go State Language (3 States Only):**
   - **Calm / Scanning:** Soft amber-indigo dusk limb, gentle topographic contour drift.
   - **Discovery Ready:** Subtle warm vermilion (`#CD523D`) pulse on a single 5 km tile — never a flashing alarm; queued quietly for the user's 5-second check when they return.
   - **Offline / Standby:** Graceful degradation (Calm Tech rule #4) — never shows an error banner; smoothly displays the live orbital dawn–dusk horizon with a quiet clock.
4. **Hardware & Room Respect:**
   - **Instant Wake:** Any mouse move or keypress exits screensaver mode within `< 16 ms` and suspends compute threads immediately.
   - **Thermal & Battery Discipline:** Runs only on AC power (configurable), capped at `<= 15%` idle GPU/CPU budget so laptop fans remain completely silent (`0 dB` delta).
   - **OLED Burn-In Protection:** All subtle corner typography performs a `±4 px` micro-pixel drift every 30 seconds; peak luminance stays muted (`<= 65%` white) for dark-room comfort.
5. **5-Second Human Verification Ergonomics ("Verify & Claim"):**
   - Never interrupts the screensaver. When the user wakes their device (or opens the web companion), a single crisp before/after radar card asks one binary question (*Confirm Real Change* vs. *Seasonal / Normal*) with real 2-of-3 quorum status and instant Co-Discovery Citation credit.

---

## 2. Live Web & Desktop Parity
- **Web Preview (`opennisar.org/node`):** Embeds the exact same 60 fps WebGL/Canvas ambient shader with an opt-in hover toolbar (`Zero-UI`, `Glance Telemetry`, `5 km Radar Focus`, and **`Launch Fullscreen ↗`**) so anyone can test-drive the real screensaver on their monitor before installing the native Tauri desktop binary (`opennisar-node`).
- **Desktop Daemon (`crates/opennisar-node`):** Already compiled and verified against `opennisar-coordinator` (`POST /api/v1/work-units/lease` -> local `ONR-CORE` phase/backscatter math -> `POST /api/v1/work-units/submit` -> 2-of-3 quorum -> `POST /api/v1/verify/vote` -> `GET /api/v1/pulse`).
