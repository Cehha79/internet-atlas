# Erzeugt daten/tiefen.js aus drei Dateien mit Meerestiefen von Natural Earth (1:10 Mio., gemeinfrei).
# Die Quelldateien liegen nicht im Projekt (zusammen rund 20 MB). Laden von:
#   https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_bathymetry_K_200.geojson
#   https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_bathymetry_I_2000.geojson
#   https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_bathymetry_G_4000.geojson
# Aufruf im Projektordner: python3 -I werkzeuge/tiefen-bauen.py <Ordner mit den drei Dateien>
# Ergebnis: je Tiefe die Flächen tiefer als 200, 2000 und 4000 m, auf 0,3 Grad gerundet und nach Douglas-Peucker
# mit einer Abweichung von höchstens 0,5 Grad vereinfacht (Punkte, die kaum von der Geraden abweichen, fallen weg).
import json, pathlib, sys

wurzel = pathlib.Path(__file__).resolve().parent.parent
quelle = pathlib.Path(sys.argv[1])
RASTER = 3  # Zehntelgrad
TOLERANZ = 5  # Zehntelgrad
STUFEN = [(200, "K_200"), (2000, "I_2000"), (4000, "G_4000")]

def flaeche(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2

def vereinfachen(ring):
    punkte = []
    for x, y in ring:
        p = (round(x * 10 / RASTER) * RASTER, round(y * 10 / RASTER) * RASTER)
        if not punkte or punkte[-1] != p:
            punkte.append(p)
    if len(punkte) > 1 and punkte[0] == punkte[-1]:
        punkte.pop()
    return punkte

def abstand(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / (dx * dx + dy * dy) ** 0.5

def douglas_peucker(punkte):
    behalten = [False] * len(punkte)
    behalten[0] = behalten[-1] = True
    stapel = [(0, len(punkte) - 1)]
    while stapel:
        a, b = stapel.pop()
        weitester, index = 0, None
        for i in range(a + 1, b):
            d = abstand(punkte[i], punkte[a], punkte[b])
            if d > weitester:
                weitester, index = d, i
        if index is not None and weitester > TOLERANZ:
            behalten[index] = True
            stapel += [(a, index), (index, b)]
    return [p for p, ja in zip(punkte, behalten) if ja]

ergebnis = {}
for tiefe, name in STUFEN:
    geo = json.loads((quelle / f"ne_10m_bathymetry_{name}.geojson").read_text())
    ringe = []
    for merkmal in geo["features"]:
        geom = merkmal["geometry"]
        vielecke = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for vieleck in vielecke:
            aussen = vereinfachen(vieleck[0])
            if len(aussen) > 8:
                # Ring an der Stelle teilen, die am weitesten vom Anfang entfernt ist, damit Anfang und Ende erhalten bleiben.
                mitte = max(range(len(aussen)), key=lambda i: (aussen[i][0] - aussen[0][0]) ** 2 + (aussen[i][1] - aussen[0][1]) ** 2)
                aussen = douglas_peucker(aussen[:mitte + 1])[:-1] + douglas_peucker(aussen[mitte:] + [aussen[0]])[:-1]
            # Kleine Flächen unter rund 4 Quadratgrad fallen weg; Löcher werden nicht gezeichnet.
            if len(aussen) >= 4 and flaeche(aussen) >= 400:
                ringe.append([wert for punkt in aussen for wert in punkt])
    ergebnis[str(tiefe)] = ringe

text = (
    "// Meerestiefen für die Karten, erzeugt von werkzeuge/tiefen-bauen.py aus den gemeinfreien Daten von\n"
    "// Natural Earth (1:10 Mio.), vereinfacht. Nicht von Hand ändern.\n"
    "// Je Tiefe (200, 2000, 4000 m) die Flächen, die tiefer sind; Umrisse abwechselnd Länge und Breite in Zehntelgrad.\n"
    "window.NETZ_TIEFEN = " + json.dumps(ergebnis, separators=(",", ":")) + ";\n"
)
(wurzel / "daten/tiefen.js").write_text(text)
print("daten/tiefen.js:", {k: len(v) for k, v in ergebnis.items()}, "Umrisse,", sum(len(r) // 2 for v in ergebnis.values() for r in v), "Punkte,", len(text), "Bytes")
