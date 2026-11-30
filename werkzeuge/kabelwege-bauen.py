# Erzeugt daten/kabelwege.js: die tatsächliche Lage von Datenkabeln in europäischen Gewässern aus EMODnet Human Activities
# (Datensatz „Telecommunication cables, actual routes“, zusammengeführt von Cogea aus nationalen Quellen).
# Nutzung frei, auch gewerblich, wenn EMODnet Human Activities und die Primärquellen genannt werden.
# Die Quelldateien liegen nicht im Projekt. Laden je Ebene (Name wie unten in EBENEN) über:
#   https://ows.emodnet-humanactivities.eu/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=emodnet:<Ebene>&outputFormat=application/json&srsName=EPSG:4326
# Aufruf im Projektordner: python3 -I werkzeuge/kabelwege-bauen.py <Ordner mit den Dateien <Ebene>.json>
import json, pathlib, sys

wurzel = pathlib.Path(__file__).resolve().parent.parent
quelle = pathlib.Path(sys.argv[1])
TOLERANZ = 3  # Hundertstelgrad, rund 3 km
EBENEN = {
    "bshcontiscables": "BSH CONTIS (Deutschland)",
    "cicacables": "CICA (Spanien)",
    "shomcables": "SHOM (Frankreich)",
    "sigcables": "SIGCables (Frankreich)",
    "maltacables": "IOI-MOC (Malta)",
    "ukfibrecables": "OGA (Vereinigtes Königreich)",
}

def abstand(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / (dx * dx + dy * dy) ** 0.5

def douglas_peucker(punkte):
    if len(punkte) < 3:
        return punkte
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

linien = []
quellen = []
for ebene, name in EBENEN.items():
    datei = quelle / f"{ebene}.json"
    if not datei.exists():
        continue
    quellen.append(name)
    nummer = len(quellen) - 1
    for merkmal in json.loads(datei.read_text())["features"]:
        geom = merkmal.get("geometry")
        if not geom:
            continue
        teile = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
        for teil in teile:
            punkte = []
            for x, y, *_ in teil:
                p = (round(x * 100), round(y * 100))
                if not punkte or punkte[-1] != p:
                    punkte.append(p)
            punkte = douglas_peucker(punkte)
            if len(punkte) >= 2:
                linien.append([nummer] + [wert for p in punkte for wert in p])

text = (
    "// Tatsächliche Lage von Datenkabeln in europäischen Gewässern, erzeugt von werkzeuge/kabelwege-bauen.py aus\n"
    "// EMODnet Human Activities (Cogea, nationale Quellen); vereinfacht auf rund 3 km. Nicht von Hand ändern.\n"
    "// linien: erste Zahl = Nummer der Quelle in quellen, danach abwechselnd Länge und Breite in Hundertstelgrad.\n"
    "window.NETZ_KABELWEGE = " + json.dumps({"stand": "2026-11-30", "quellen": quellen, "linien": linien}, ensure_ascii=False, separators=(",", ":")) + ";\n"
)
(wurzel / "daten/kabelwege.js").write_text(text, encoding="utf-8")
print("daten/kabelwege.js:", len(linien), "Linien,", sum((len(l) - 1) // 2 for l in linien), "Punkte,", len(text.encode()), "Bytes, Quellen:", ", ".join(quellen))
