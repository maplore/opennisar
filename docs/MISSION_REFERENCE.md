# NISAR Spacecraft, SweepSAR Physics & Ground Segment Reference

Distilled from the ESA eoPortal NISAR technical dossier (`eoportal.org/ftp/satellite-missions/n/NISAR-25032021/NISAR.html`) and verified against NASA–ISRO L2 product metadata (`spec 1.6.0`).

---

## 1. Spacecraft Anatomy & Physical Appearance (For 3D Modelling & Telemetry)

- **Total Launch Mass:** `~2,800 kg`
- **Power:** Two 3-panel deployable solar arrays extending from opposite sides of the bus, supplying **`~4 kW`**.
- **Primary Structural Stack:**
  1. **ISRO I-3K Spacecraft Bus** (bottom): Attitude control (`< 273 arcsec` pointing), propulsion (3-year nominal science ops, 5-year consumables), S-SAR electronics.
  2. **RIS (Radar Instrument Structure):** Octagonal payload structure mounted atop the bus, housing NASA JPL's L-SAR electronics, GPS receivers (precision orbit determination + onboard timing), **9 Tbit EOL Solid-State Recorder (SSR)**, **3.5 Gbps Ka-band telecom**, and dual L-band (`2×12` patch array, 24 T/R modules) + S-band (`2×24` patch array, 48 T/R modules) feed assemblies.
  3. **RAB (Radar Antenna Boom):** **`9 m` (30 ft)** deployable structural boom extending from the RIS.
  4. **RAR (Radar Antenna Reflector):** **`12 m` (40 ft) diameter** Northrop Grumman AstroMesh® deployable gold-plated wire-mesh drum reflector shared simultaneously by both L-band and S-band feeds (largest reflector ever flown on a NASA Earth mission).
  5. **Passive Laser Retroreflector:** NASA-supplied precision orbit calibration target.

---

## 2. Orbit, Geometry & Downlink Network

| Parameter | Specification |
|---|---|
| **Orbit Type** | Sun-synchronous, **dawn–dusk** (polar), `747 km` altitude |
| **Exact Repeat Cycle** | **12 days** (global land & ice coverage) |
| **Orbit Control Tube** | **`< 350 m`** (enables high-coherence repeat-pass InSAR) |
| **Pointing Control** | **`< 273 arcsec`** |
| **Imaging Swath** | **`> 240 km`** across all nominal modes |
| **Incidence Angle** | **`33° – 47°`** (`33.88° – 47.2°` nominal SweepSAR) |
| **Look Direction** | **Left-looking** nominal (with Left/Right roll capability for North/South polar coverage) |
| **Observation Duty Cycle** | `> 30%` (L-band global; S-band targeted over India + global science sites) |
| **Daily Raw Data Downlink** | `~26 Tbit/day` (`3.5 Gbps` Ka-band, 30–45 min/orbit; `1 Gbps` direct to India) |

### Ground Downlink Stations
| Agency | Station | ID | Coordinates | Altitude | Role |
|---|---|---|---|---|---|
| NASA | Alaska (Fairbanks) | `AS3` | `64.859°N, 147.854°W` | `431 m` | Primary (Max Utilization) |
| NASA | Svalbard | `SG2` | `78.230°N, 15.398°E` | `499 m` | Primary (Max Utilization) |
| NASA | Punta Arenas | `PA` | `52.938°S, 70.857°W` | `17 m` | Secondary / Backup |
| ISRO | Shadnagar | `SAN` | `17.028°N, 78.188°E` | `625 m` | Primary (India Direct) |
| ISRO | Antarctica (Bharati) | `ANT` | `69.394°S, 76.173°E` | `0 m` | Primary (Polar) |

---

## 3. Dual-Band SweepSAR Physics & Performance Specs

**SweepSAR (Scan-on-Receive):** Illuminates the entire `> 240 km` swath with a wide transmit beam, then digitally steers narrow receive beams across the 12 m reflector in real time to follow the radar echo across the ground — achieving both wide swath and high resolution (`3–10 m` range, `~7 m` azimuth) simultaneously without ScanSAR scalloping.

| Parameter | L-Band (NASA JPL) | S-Band (ISRO) |
|---|---|---|
| **Center Frequency** | `1.257 GHz ± 40 MHz` *(verified `1.239 GHz` in `freqA`)* | `3.200 GHz ± 37.5 MHz` |
| **Wavelength ($\lambda$)** | `~23.8 – 24.2 cm` *(always read from `centerFrequency`)* | `~9.37 cm` *(always read from `centerFrequency`)* |
| **Feed Array** | `2 × 12` patch array (`24` T/R modules, 12/pol) | `2 × 24` patch array (`48` T/R modules) |
| **Range Bandwidths** | `5 MHz`, `20+5 MHz`, `40+5 MHz`, `80 MHz` *(5 MHz split-spectrum sideband for ionosphere estimation!)* | `10 MHz`, `25 MHz`, `37.5 MHz`, `75 MHz` |
| **Polarizations** | Single (`HH`/`VV`), Dual (`HH/HV`, `VV/VH`), Quad, Compact, Split-band Dual | Single (`HH`/`VV`), Dual (`HH/HV`, `VV/VH`), Compact (`RH/RV`), Quasi-Quad (`QQP`) |
| **Resolution** | `~7 m` azimuth, `3–48 m` slant range (mode-dependent) | `~7 m` azimuth, `3–24 m` slant range |
| **PRF / Doppler BW** | `~1,650 Hz` PRF / `1,100 Hz` processed Doppler BW | Mode-dependent |
| **Noise Floor (NESZ / $\sigma_0$)** | **`-25 dB`** baseline (`<-20 dB` threshold) | **`-25 dB`** baseline (`-20 dB` threshold) |
| **Ambiguities** | `<-23 dB` (SP/DP), `<-17 dB` (QP) | `<-20 dB` (all modes except QQP) |
| **Physical Strengths** | Penetrates dense forest canopy & soil; high temporal coherence; strong ionosphere sensitivity (corrected via split-spectrum `frequencyB`) | Sensitive to light vegetation, crops, coastal roughness; `~2.5×` more phase per mm of ground motion; minimal ionospheric delay (ideal independent cross-check for L-band iono correction) |
