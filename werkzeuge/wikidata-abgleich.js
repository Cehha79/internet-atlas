// Gleicht die Kabel aus daten/kabel.js mit Wikidata ab (freie Daten, CC0) und meldet Abweichungen bei Länge,
// Jahr der Inbetriebnahme und Stilllegung. Ändert nichts an den Daten: Jede Abweichung wird an der Quelle des
// Betreibers geprüft, bevor etwas geändert wird. Braucht Internet.
// Aufruf im Projektordner: node werkzeuge/wikidata-abgleich.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const wurzel = path.resolve(__dirname, "..");
const fenster = {};
vm.runInNewContext(fs.readFileSync(path.join(wurzel, "daten/kabel.js"), "utf8"), { window: fenster });
const kabel = fenster.NETZ_KABEL || [];

// Alle Einträge, die ein Seekabel sind (Q506572 oder eine Unterklasse davon), mit Namen und den drei Angaben.
const abfrage = `
SELECT ?k ?name ?laenge ?beginn ?ende WHERE {
  ?k wdt:P31/wdt:P279* wd:Q506572 .
  ?k rdfs:label ?name . FILTER(LANG(?name) = "en")
  OPTIONAL { ?k p:P2043/psv:P2043 [ wikibase:quantityAmount ?laenge ; wikibase:quantityUnit wd:Q828224 ] . }
  OPTIONAL { ?k wdt:P729 ?beginn . }
  OPTIONAL { ?k wdt:P730 ?ende . }
}`;

const klein = text => String(text || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
  .replace(/\(.*?\)/g, " ").replace(/\b(cable|system|submarine|fiber|fibre|optic)\b/g, " ").replace(/[^a-z0-9]+/g, "");
const jahr = wert => (wert ? Number(String(wert).slice(0, 4)) : null);

(async () => {
  const antwort = await fetch("https://query.wikidata.org/sparql?format=json&query=" + encodeURIComponent(abfrage), {
    headers: { "User-Agent": "netz-atlas-abgleich/1.0", Accept: "application/sparql-results+json" }
  });
  if (!antwort.ok) throw new Error("Wikidata antwortet mit " + antwort.status);
  const daten = await antwort.json();
  const eintraege = new Map();
  for (const z of daten.results.bindings) {
    const schluessel = klein(z.name.value);
    if (!schluessel) continue;
    const e = eintraege.get(schluessel) || { id: z.k.value.split("/").pop(), name: z.name.value };
    if (z.laenge) e.laenge = Math.round(Number(z.laenge.value));
    if (z.beginn) e.beginn = jahr(z.beginn.value);
    if (z.ende) e.ende = jahr(z.ende.value);
    eintraege.set(schluessel, e);
  }
  let gefunden = 0;
  const abweichungen = [];
  for (const k of kabel) {
    const namen = [k.name, k.name.replace(/\(.*?\)/g, ""), (k.name.match(/\((.*?)\)/) || [])[1]].filter(Boolean);
    const e = namen.map(n => eintraege.get(klein(n))).find(Boolean);
    if (!e) continue;
    gefunden++;
    if (e.laenge && k.laengeKm && Math.abs(e.laenge - k.laengeKm) / k.laengeKm > 0.1) abweichungen.push(k.name + ": Länge " + k.laengeKm + " km, Wikidata " + e.laenge + " km (" + e.id + ")");
    if (e.beginn && jahr(k.inBetrieb) && e.beginn !== jahr(k.inBetrieb)) abweichungen.push(k.name + ": in Betrieb " + jahr(k.inBetrieb) + ", Wikidata " + e.beginn + " (" + e.id + ")");
    if (e.ende && !k.ausserBetrieb) abweichungen.push(k.name + ": bei uns ohne Stilllegung, Wikidata " + e.ende + " (" + e.id + ")");
    if (k.laengeKm === null && e.laenge) abweichungen.push(k.name + ": Länge bei uns offen, Wikidata " + e.laenge + " km (" + e.id + ") – an der Quelle des Betreibers prüfen");
  }
  console.log(eintraege.size + " Seekabel in Wikidata, " + gefunden + " von " + kabel.length + " Kabeln der Auswahl gefunden.");
  console.log(abweichungen.length ? abweichungen.length + " Abweichungen (an der Quelle prüfen, Wikidata ist keine Primärquelle):\n  " + abweichungen.join("\n  ") : "Keine Abweichungen.");
})().catch(fehler => {
  console.error("Abgleich fehlgeschlagen: " + fehler.message);
  process.exit(1);
});
