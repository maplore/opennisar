#!/usr/bin/env python3
"""
Build the offline-first SQLite FTS5 place index from GeoNames cities5000 (CC BY 4.0)
plus OpenNISAR curated AOIs / geophysical landmarks.
Zero runtime dependency on public Nominatim; < 3 ms lookup with non-English alt names
and population-ordered multi-country disambiguation.
"""
import json, os, pathlib, sqlite3, unicodedata, zipfile

DATA_DIR = pathlib.Path(os.environ.get("OPENNISAR_GEOCODER_DIR", "./data/geocoder"))
DB_PATH = DATA_DIR / "places.sqlite"
CARDS_PATH = pathlib.Path(os.environ.get("EVIDENCE_CARDS_PATH", "./assets/mcp/evidence_cards.json"))


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    out = []
    for ch in s.lower():
        if ch.isalnum() or ch.isspace():
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def main():
    countries = {}
    with open(DATA_DIR / "countryInfo.txt", encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 5:
                countries[parts[0]] = parts[4]

    admin1 = {}
    with open(DATA_DIR / "admin1CodesASCII.txt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                admin1[parts[0]] = parts[1]

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE places (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            name TEXT NOT NULL,
            ascii_name TEXT NOT NULL,
            norm_name TEXT NOT NULL,
            admin1 TEXT,
            country_code TEXT,
            country TEXT,
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            population INTEGER NOT NULL DEFAULT 0,
            default_radius_km REAL NOT NULL DEFAULT 10.0,
            feature_class TEXT,
            alt_names TEXT
        );
        CREATE INDEX idx_places_norm ON places(norm_name);
        CREATE INDEX idx_places_cc ON places(country_code);
        CREATE TABLE place_aliases (
            alias_norm TEXT NOT NULL,
            place_id INTEGER NOT NULL
        );
        CREATE INDEX idx_aliases_norm ON place_aliases(alias_norm);
        CREATE VIRTUAL TABLE places_fts USING fts5(
            name, ascii_name, alt_names, admin1, country,
            content=places, content_rowid=id
        );
    """)

    rows = []
    # 1. Load GeoNames cities5000
    with zipfile.ZipFile(DATA_DIR / "cities5000.zip") as zf:
        with zf.open("cities5000.txt") as f:
            for raw in f:
                parts = raw.decode("utf-8", errors="ignore").rstrip("\n").split("\t")
                if len(parts) < 15:
                    continue
                gid = parts[0]
                name = parts[1]
                asci = parts[2] or name
                alts = parts[3]
                lat = float(parts[4])
                lon = float(parts[5])
                fclass = parts[6]
                cc = parts[8]
                adm = admin1.get(f"{cc}.{parts[10]}", "")
                ctry = countries.get(cc, cc)
                pop = int(parts[14]) if parts[14].isdigit() else 0
                rows.append(("geonames", gid, name, asci, norm_key(asci), adm, cc, ctry, lat, lon, pop, 10.0, fclass, alts))

    # 2. Load OpenNISAR curated AOIs (evidence_cards.json) + well-known geophysical landmarks
    curated_extra = [
        ("Campi Flegrei", "Campi Flegrei,Phlegraean Fields,Pozzuoli,Rione Terra", "Campania", "IT", "Italy", 40.821, 14.121, 5.0, "volcano"),
        ("Santorini", "Santorini,Thera,Thira,Santorini Caldera", "South Aegean", "GR", "Greece", 36.40, 25.42, 10.0, "volcano"),
        ("Kilauea", "Kilauea,Kilauea Volcano,Halemaumau,Hawaii Volcanoes", "Hawaii", "US", "United States", 19.41, -155.28, 10.0, "volcano"),
        ("Aletsch Glacier", "Aletsch,Aletsch Glacier,Grosser Aletschgletscher,Aletschgletscher", "Valais", "CH", "Switzerland", 46.45, 8.05, 10.0, "glacier"),
        ("Yellowstone", "Yellowstone,Yellowstone Caldera,Yellowstone National Park", "Wyoming", "US", "United States", 44.60, -110.50, 10.0, "volcano"),
        ("Grindavik", "Grindavik,Grindavík,Svartsengi,Reykjanes", "Southern Peninsula", "IS", "Iceland", 63.88, -22.40, 10.0, "volcano"),
        ("Mount Etna", "Etna,Mt Etna,Mount Etna,Monte Etna", "Sicily", "IT", "Italy", 37.75, 15.00, 10.0, "volcano"),
        ("San Joaquin Valley", "San Joaquin,San Joaquin Valley,Tule Subbasin,Corcoran", "California", "US", "United States", 36.05, -119.50, 15.0, "basin"),
        ("South Lhonak", "South Lhonak,South Lhonak Lake,Lhonak Glacier", "Sikkim", "IN", "India", 27.91, 88.20, 8.0, "glacier"),
        ("Joshimath", "Joshimath,Jyotirmath,Joshimath Badrinath", "Uttarakhand", "IN", "India", 30.555, 79.566, 8.0, "town"),
        ("Rasuwa", "Rasuwa,Bhote Koshi,Rasuwagadhi,Langtang Lirung", "Bagmati", "NP", "Nepal", 28.27, 85.46, 10.0, "glacier"),
        ("Jakobshavn Glacier", "Jakobshavn,Jakobshavn Isbrae,Sermeq Kujalleq,Ilulissat Glacier", "Avannaata", "GL", "Greenland", 69.17, -49.80, 12.0, "glacier"),
        ("Pine Island Glacier", "Pine Island,Pine Island Glacier", "West Antarctica", "AQ", "Antarctica", -75.15, -100.00, 15.0, "glacier"),
        ("Sierra Negra", "Sierra Negra,Sierra Negra Volcano,Isabela Volcano", "Galapagos", "EC", "Ecuador", -0.83, -91.17, 10.0, "volcano"),
        ("Sakurajima", "Sakurajima,Aira Caldera", "Kagoshima", "JP", "Japan", 31.58, 130.66, 10.0, "volcano"),
        ("Palos Verdes", "Palos Verdes,Portuguese Bend,Rancho Palos Verdes", "California", "US", "United States", 33.745, -118.365, 6.0, "landslide"),
        ("Bingham Canyon", "Bingham Canyon,Bingham Canyon Mine,Kennecott Mine", "Utah", "US", "United States", 40.523, -112.151, 8.0, "mine"),
        ("Chuquicamata", "Chuquicamata,Chuquicamata Mine", "Antofagasta", "CL", "Chile", -22.29, -68.90, 8.0, "mine"),
        ("North Jakarta", "North Jakarta,Jakarta Utara,Muara Baru,Pluit", "Jakarta", "ID", "Indonesia", -6.12, 106.80, 10.0, "city"),
        ("Delhi NCR", "Delhi NCR,New Delhi,National Capital Region,Dwarka,Kapashera", "Delhi", "IN", "India", 28.60, 77.15, 15.0, "city"),
        ("Aravalli", "Aravalli,Aravalli Range,Aravalli Belt", "Haryana", "IN", "India", 28.25, 77.05, 15.0, "region"),
    ]
    for idx, (nm, alts, adm, cc, ctry, la, lo, rk, fc) in enumerate(curated_extra):
        rows.append(("opennisar_landmark", f"lm_{idx}", nm, nm, norm_key(nm), adm, cc, ctry, la, lo, 500_000, rk, fc, alts))

    if CARDS_PATH.exists():
        cards = json.loads(CARDS_PATH.read_text())
        for aid, c in cards.items():
            bb = c.get("bbox")
            if not bb or len(bb) != 4:
                continue
            clon, clat = 0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3])
            nm = c.get("aoi_name") or aid
            rows.append(("opennisar_curated", aid, nm, nm, norm_key(nm), "", "", "", clat, clon, 250_000, 10.0, "curated_aoi", f"{aid},{nm}"))

    cur.executemany("""
        INSERT INTO places (source, source_id, name, ascii_name, norm_name, admin1, country_code, country, lat, lon, population, default_radius_km, feature_class, alt_names)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)

    # Populate alias lookup table for instant exact match on alternate/non-English names
    alias_rows = []
    for pid, name, asci, alts in cur.execute("SELECT id, name, ascii_name, alt_names FROM places"):
        seen = set()
        for cand in [name, asci] + (alts.split(",") if alts else []):
            nk = norm_key(cand)
            if nk and len(nk) >= 2 and nk not in seen:
                seen.add(nk)
                alias_rows.append((nk, pid))
    cur.executemany("INSERT INTO place_aliases (alias_norm, place_id) VALUES (?, ?)", alias_rows)

    cur.execute("INSERT INTO places_fts(places_fts) VALUES('rebuild')")
    conn.commit()
    total = cur.execute("SELECT COUNT(*) FROM places").fetchone()[0]
    total_a = cur.execute("SELECT COUNT(*) FROM place_aliases").fetchone()[0]
    conn.close()
    print(f"Built {DB_PATH}: {total} places, {total_a} normalized aliases ({DB_PATH.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
