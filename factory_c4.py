#!/usr/bin/env python3
"""C4-Zielbild der AI Software Factory. Python 3.10+, nur Standardbibliothek.

    python factory_c4.py
    python factory_c4.py --out docs/architecture/c4
    python factory_c4.py --check

NODES enthält die gemeinsamen Elemente. VIEWS enthält die Anordnung und die
gerichteten Beziehungen pro Sicht. Gleiche IDs bezeichnen dasselbe Element.
Ein Rasterfeld enthält eine ID oder einen Punkt für ein leeres Feld.
Eine Kante verbindet Nachbarn. Für diagonale Kanten verlegt 'unten' oder
'oben' das horizontale Segment unter oder über die Mitte. Die Texte nach | stehen auf zwei Zeilen.
Die C3-Sichten sind Ausschnitte desselben modularen Python-Backends.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path
from xml.etree import ElementTree


@dataclass(frozen=True)
class Node:
    name: str
    kind: str
    summary: str
    detail: str


@dataclass(frozen=True)
class View:
    title: str
    question: str
    rows: tuple[str, ...]
    edges: tuple[tuple[str, ...], ...]
    focus: str
    boundary: str = ""


NODES = {
    "owner": Node("Project Owner", "Person", "Definiert Ziele und erteilt|verbindliche Freigaben.",
                  "Ein Nutzer verwaltet mehrere voneinander unabhängige Projekte. Er entscheidet über die Baseline, wesentliche Änderungen und Experimente."),
    "factory": Node("AI Software Factory", "System", "Plant, koordiniert und prüft|Softwareänderungen.",
                    "Das Command Center verbindet Chat und Projektübersicht. Die Factory arbeitet innerhalb der freigegebenen Anforderungen, Architektur und Budgets weiter."),
    "ide": Node("Entwicklungsumgebung", "Extern", "Ermöglicht lokale Änderungen|und manuelle Reviews.",
                "Direkte Arbeit in der IDE bleibt möglich. Die Factory sieht Änderungen erst, wenn sie im verbundenen Repository verfügbar sind."),
    "git": Node("GitHub", "Extern", "Verwaltet Code, Anforderungen,|Tests und signierte Nachweise.",
                "Jedes ausgewählte Repository bleibt die maßgebliche Projektquelle. Eine neue Revision kann die Gültigkeit bisheriger Nachweise verändern."),
    "ai": Node("KI-Anbieter", "Extern", "Stellen Modelle über die jeweils|verfügbaren Zugänge bereit.",
               "Ziel sind Adapter für OpenAI, Anthropic und Google. Modell, Rolle und Coding Agent werden getrennt konfiguriert. Zugangsarten bleiben anbieterspezifisch."),
    "ci": Node("Unabhängige CI", "Extern", "Prüft eine konkrete Revision|mit geschützten Tests.",
               "Die Prüfplattform ist hier als eigene Vertrauensgrenze modelliert. Sie kann über GitHub Actions laufen. Ein Agent darf die maßgebliche Prüfung nicht verändern."),
    "web": Node("Command Center", "Web-App", "Zeigt Portfolio, Chat, Details|und offene Entscheidungen.",
                "React und TypeScript sind für das Zielbild vorgesehen. Ein ausgewähltes Projekt begrenzt die sichtbaren Quellen. Der Chat schlägt Aktionen vor. Verbindliche Entscheidungen laufen über die Freigabefunktion."),
    "api": Node("Factory Backend", "Python", "Koordiniert Projekte, Agenten,|Regeln und Nachweise.",
                "Entwurf als modularer Monolith. Die API nimmt Befehle und Abfragen entgegen. Die drei Komponentenansichten zeigen Ausschnitte dieses Containers."),
    "db": Node("Factory-Datenbank", "Datenspeicher", "Speichert Laufzeiten, Kosten,|Qualität und Experimente.",
               "Referenzen auf Projekt, Task, Lauf, Modell und Agentenversion verbinden Messwerte mit Ergebnissen. Fehlende Kosten bleiben unbekannt. Die Datenbanktechnologie ist offen."),
    "docs": Node("Wissensspeicher", "Datenspeicher", "Verwaltet Dokumente, Quellen|und getrennte Kontexte.",
                 "Logische Speichergrenze. Ein physisch separater Dienst ist optional. Original, Seite und Version bleiben nachvollziehbar. Eine Quelle ist nur für explizit zugeordnete Projekte verfügbar."),
    "worker": Node("Execution Worker", "Prozess", "Führt begrenzte Aufträge mit|einem eigenen Kontext aus.",
                   "Die Agentenidentität bleibt über mehrere Ausführungen erhalten. Testentwurf und Implementierung laufen mit getrennten Rechten. Hosting, Laufzeit und konkrete Isolation sind offen."),
    "projects": Node("Projektverwaltung", "Komponente", "Verbindet Repositories und|erkennt externe Änderungen.",
                     "Die GitHub-Anmeldung bindet kein Projekt automatisch ein. Die Verwaltung aktualisiert den Projektstand und kennzeichnet veraltete Informationen."),
    "eng": Node("Engineering", "Komponente", "Verknüpft Anforderungen,|Architektur, Tasks und Tests.",
                "Versionierte Beziehungen verbinden Bedarf, Spezifikation, Architekturentscheidung, Code und Verifikation. Die Formate der Artefakte sind noch offen."),
    "orch": Node("Orchestrierung", "Komponente", "Plant Rollen und koordiniert|freigegebene Arbeit.",
                 "Der General Manager macht Vorschläge über Projekte hinweg. Die Projektkoordination plant die Umsetzung. Die genaue Kommunikationsstruktur der Agenten ist offen."),
    "exec": Node("Ausführung", "Komponente", "Vergibt Aufträge und erfasst|Ergebnisse je Versuch.",
                 "Die Ausführung nutzt freigegebene Aufträge und festgelegte Agentenversionen. Sie trennt Arbeitskontexte und meldet Resultate an die unabhängige Prüfung."),
    "agents": Node("Agentenverwaltung", "Komponente", "Versioniert Identitäten, Rollen,|Skills und Modellwahl.",
                   "Ein Agent kann Verbesserungen vorschlagen. Freigegebene Versionen lassen sich vergleichen. Berechtigungen und Pflichtprüfungen liegen außerhalb seiner Selbstkonfiguration."),
    "gov": Node("Governance", "Komponente", "Prüft Rechte, Freigaben und|verbindliche Qualitätsregeln.",
                "Erforderlich sind umgesetzte Anforderungen, bestandene Tests, Code- und Sicherheitsreview, keine relevanten Regressionen, aktuelle Dokumentation, Traceability und reproduzierbare Nachweise. Wesentliche Änderungen gehen zurück an den Nutzer."),
    "verify": Node("Verifikation", "Komponente", "Ordnet Prüfberichte und Reviews|der getesteten Revision zu.",
                   "Die Akzeptanztests werden vor der Implementierung aus der freigegebenen Spezifikation abgeleitet. Unabhängige Prüfungen und kontrolliertes Feedback schützen ihre Aussagekraft."),
    "obs": Node("Messwerterfassung", "Komponente", "Erfasst Kosten, Zeiten und|Qualität pro Ausführung.",
                "Aufrufe und Tool-Nutzung werden soweit sinnvoll erfasst. Aggregationen trennen gemeldete und geschätzte Kosten. KPI-Definitionen und Gewichtungen bleiben offen."),
    "knowledge": Node("Wissensverwaltung", "Komponente", "Wählt passende Quellen für|Projekt, Rolle und Task.",
                      "Persönliche Bibliothek und Projektquellen bleiben getrennt. Nur autorisierte, geprüfte Erfahrungen dürfen projektübergreifend genutzt werden. Welche Inhalte dauerhaft gespeichert werden, ist eine Forschungsfrage."),
    "eval": Node("Evaluation", "Komponente", "Vergleicht Konfigurationen|mit einer definierten Baseline.",
                 "Der Nutzer initiiert ein Experiment über ein GitHub-Issue. Die Factory führt den genehmigten Versuch getrennt vom produktiven Betrieb aus. Eine Übernahme bleibt eine eigene Entscheidung."),
}

VIEWS = {
    "c1": View("Systemkontext", "Wer arbeitet mit der Factory und welche Systeme unterstützen sie?", (
        "owner factory ai",
        "ide git ci",
    ), (
        ("owner", "factory", "Plant und|genehmigt"),
        ("owner", "ide", "Bearbeitet Code"),
        ("ide", "git", "Überträgt|Änderungen"),
        ("factory", "git", "Versioniert Artefakte"),
        ("factory", "ai", "Nutzt Modelle"),
        ("factory", "ci", "Startet Prüfungen", "unten"),
        ("ci", "git", "Liest geprüfte|Revision"),
    ), "factory"),
    "c2": View("Container", "Wo laufen die Anwendungen und wo liegen ihre Daten?", (
        "owner web git",
        "db api ci",
        "docs worker ai",
    ), (
        ("owner", "web", "Bedient im|Browser"),
        ("web", "api", "Nutzt API · HTTPS"),
        ("api", "git", "Synchronisiert · Git / API", "unten"),
        ("api", "db", "Schreibt|Messwerte"),
        ("api", "ci", "Beauftragt CI|über API"),
        ("ci", "git", "Lädt Revision · Git"),
        ("api", "worker", "Vergibt Aufträge · Adapter"),
        ("api", "docs", "Liest erlaubte Quellen", "unten"),
        ("worker", "ai", "Ruft Modell auf|über Adapter"),
    ), "api", "AI Software Factory"),
    "c3-plan": View("Planung und Ausführung", "Wie wird aus einer freigegebenen Idee ein Auftrag für einen Agenten?", (
        "git web worker",
        "projects orch exec",
        "eng gov agents",
    ), (
        ("web", "orch", "Übergibt Ziel und Nutzerentscheidung"),
        ("orch", "projects", "Liest Projektstand"),
        ("projects", "git", "Synchronisiert Projekt · Git / API"),
        ("projects", "eng", "Lädt versionierte Artefakte"),
        ("orch", "gov", "Prüft Freigabe und Budget"),
        ("gov", "eng", "Prüft Baseline"),
        ("orch", "exec", "Beauftragt Lauf"),
        ("exec", "agents", "Lädt freigegebene Agentenversion"),
        ("exec", "worker", "Startet getrennte Arbeitskontexte"),
    ), "orch", "Factory Backend"),
    "c3-check": View("Verifikation und Freigabe", "Welche Nachweise braucht eine Änderung, bevor sie abgeschlossen ist?", (
        "worker ci git",
        "exec verify projects",
        "obs gov eng",
    ), (
        ("worker", "exec", "Meldet Änderung und Laufdaten"),
        ("exec", "verify", "Übergibt Revision"),
        ("verify", "ci", "Fordert unabhängige Prüfung an"),
        ("ci", "git", "Lädt Revision"),
        ("verify", "projects", "Holt Referenzen"),
        ("projects", "git", "Versioniert Nachweise · Git / API"),
        ("projects", "eng", "Ordnet Nachweise dem Task zu"),
        ("verify", "gov", "Liefert Testergebnisse und Reviews"),
        ("gov", "eng", "Prüft Abdeckung"),
        ("gov", "obs", "Meldet Ergebnis"),
        ("exec", "obs", "Meldet Aufwand je Versuch"),
    ), "verify", "Factory Backend"),
    "c3-learn": View("Wissen und Evaluation", "Wie werden Erfahrungen und Kosten nutzbar, ohne Quellen zu vermischen?", (
        "docs db worker",
        "knowledge obs exec",
        "agents orch eval",
    ), (
        ("knowledge", "docs", "Ruft freigegebene Quellen ab"),
        ("agents", "knowledge", "Erfragt projektspezifischen Kontext"),
        ("obs", "db", "Schreibt Messwerte mit Laufreferenz"),
        ("exec", "obs", "Meldet Nutzung"),
        ("exec", "worker", "Startet isolierte Experimente"),
        ("orch", "agents", "Wählt Profil"),
        ("orch", "eval", "Übergibt|Forschungsfrage"),
        ("eval", "exec", "Beauftragt genehmigte Versuche"),
        ("eval", "obs", "Vergleicht Laufdaten", "unten"),
    ), "knowledge", "Factory Backend"),
}

# Darstellung. Alle Koordinaten liegen im SVG-Koordinatensystem.
W, H, DX, DY = 300, 128, 486, 232
WIDTH = 2 * DX + W + 64
COLORS = {
    "Person": "#f8c46f", "Extern": "#becbe0", "System": "#59e1be",
    "Datenspeicher": "#c5a7ff", "Komponente": "#71ceff",
    "Web-App": "#59e1be", "Python": "#59e1be", "Prozess": "#59e1be",
}


def layout(view):
    positions = {}
    for r, row in enumerate(view.rows):
        if len(row.split()) != 3:
            raise ValueError(f"Expected three columns in {row}")
        for c, key in enumerate(row.split()):
            if key == ".":
                continue
            if key not in NODES or key in positions:
                raise ValueError(f"Unknown or repeated node {key}")
            positions[key] = (32 + W//2 + c*DX, 68 + H//2 + r*DY)
    if view.focus not in positions:
        raise ValueError(view.focus)
    for a, b, label, *route in view.edges:
        x, y = positions[a]
        u, v = positions[b]
        if not label or a == b or abs(x-u) > DX or abs(y-v) > DY:
            raise ValueError((a, b, label))
        if bool(route) != (x != u and y != v) or route not in ([], ["unten"], ["oben"]):
            raise ValueError(f"Check route {a} -> {b}")
    return positions


def txt(x, y, label, size=16, color="#eaf2fc", weight=500, anchor="middle"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{color}" font-weight="{weight}">{escape(label)}</text>')


def arrow(start, end, label, route=None):
    x, y = start
    u, v = end
    sx, sy = (1 if u > x else -1), (1 if v > y else -1)
    lx, ly = (x+u)//2, (y+v)//2
    if y == v:
        points = [(x+sx*W//2, y), (u-sx*(W//2+3), v)]
    elif x == u:
        points = [(x, y+sy*H//2), (u, v-sy*(H//2+3))]
    else:
        # Keep diagonal labels separate from adjacent vertical labels.
        ly += 25 if route == "unten" else -25
        p, q = x+sx*111, u-sx*111
        points = [(p, y+sy*H//2), (p, ly), (q, ly), (q, v-sy*(H//2+3))]
    coords = " ".join(f"{a},{b}" for a, b in points)
    parts = [f'<polyline points="{coords}" fill="none" stroke="#92afc8" stroke-width="2" marker-end="url(#tip)"/>']
    lines = label.split("|")
    if len(lines) > 1:
        parts.append(f'<rect x="{lx-63}" y="{ly-19}" width="126" height="38" fill="#0c1828"/>')
    for i, line in enumerate(lines):
        parts.append('<g stroke="#0c1828" stroke-width="9" stroke-linejoin="round" paint-order="stroke">' +
                     txt(lx, ly + 5 + 18*i - 9*(len(lines)-1), line, 15, "#d5e4f5") + '</g>')
    return "".join(parts)


def render(key, view):
    positions = layout(view)
    height = 68 + (len(view.rows)-1)*DY + H + 40
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
         f'font-family="Arial, sans-serif" aria-label="{escape(view.title)}">',
         f'<title>AI Software Factory · {escape(view.title)}</title>',
         '<defs><marker id="tip" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
         '<path d="M0 0 L8 4 L0 8 Z" fill="#92afc8"/></marker></defs>',
         '<rect width="100%" height="100%" fill="#0c1828"/>',
         txt(32, 32, f'{key[:2].upper()}   /   {view.title}', 19, "#e1ebf9", 700, "start"),
         txt(WIDTH-32, 32, "AI SOFTWARE FACTORY    /    ZIELBILD", 13, "#a4bbcf", 600, "end")]
    if view.boundary:
        # C2 encloses the web app, backend, worker and two logical stores.
        # C3 encloses only the components of the backend (lower two rows).
        if key == "c2":
            path, ax, ay = "M 498 48 H 838 V 684 H 12 V 264 H 498 Z", 26, 286
        else:
            path, ax, ay = "M 12 220 H 1324 V 684 H 12 Z", 26, 237
        s += [f'<path d="{path}" stroke="#4e8d9f" stroke-width="1.5" stroke-dasharray="7 5" fill="none"/>',
              txt(ax, ay, view.boundary.upper(), 13, "#83d7cf", 700, "start")]
    for a, b, label, *route in view.edges:
        s.append(arrow(positions[a], positions[b], label, *route))
    for node_id, (x, y) in positions.items():
        node = NODES[node_id]
        color = COLORS[node.kind]
        s += [f'<g data-node="{node_id}" transform="translate({x} {y})">',
              f'<title>{escape(node.detail)}</title>',
              f'<rect x="-150" y="-64" width="{W}" height="{H}" rx="14" fill="#14263b" stroke="{color}" stroke-width="1.5"/>',
              txt(0, -39, node.kind.upper(), 13, color, 700),
              txt(0, -10, node.name, 21, "#f7fbff", 700)]
        for i, line in enumerate(node.summary.split("|")):
            s.append(txt(0, 18 + i*21, line, 17, "#c8d8e9"))
        s.append("</g>")
    s.append("</svg>")
    svg = "".join(s)
    ElementTree.fromstring(svg)
    return svg


PAGE = """<!doctype html>
<html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Software Factory · C4</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#08111e;color:#eef6ff;font:16px/1.5 system-ui,sans-serif}
main{width:min(1360px,96%);margin:26px auto 42px}h1{font-size:clamp(23px,3vw,34px);margin:0;letter-spacing:-.04em}
header,nav,.line{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
header,.line{justify-content:space-between}nav{margin:19px 0}
button,a{font:inherit;font-size:14px;border:1px solid #30445e;color:#bfd0e4;background:#101e31;
padding:9px 13px;border-radius:8px;text-decoration:none;cursor:pointer}
button:hover,a:hover{border-color:#59e1be}button[aria-pressed=true]{color:#052521;background:#65dfc2;border-color:#65dfc2;font-weight:650}
p{margin:6px 0;color:#c5d6e9}.line{margin:10px 0}#canvas{overflow:auto;border-radius:16px;border:1px solid #263f56}
svg{display:block;width:100%;min-width:880px}g[data-node]{cursor:pointer}
g[data-node]:focus{outline:none}g[data-node]:hover rect,g[data-node]:focus rect,g.selected rect{fill:#1e3952;stroke-width:3}
article{border-left:3px solid #65dfc2;padding:0 18px;margin:20px 0}
h2{font-size:19px;margin:0}small{color:#98b3ca}details{margin-top:16px}summary{cursor:pointer;color:#a6cde9}
li{margin:8px 0;color:#c3d4e6}#zoom{display:none;margin-top:8px}
@media(max-width:700px){main{width:93%}nav{gap:5px}button,a{font-size:13px;padding:8px}article{padding:0 10px}}
</style>
<main><header><h1>AI Software Factory</h1><small>C4-Modell · Architekturentwurf</small></header>
<nav aria-label="Ansicht"></nav><div class="line"><p id="question"></p><a id="download" download>SVG speichern ↓</a></div>
<div id="canvas"></div>
<small>Wähle ein Element für Details. Pfeile zeigen die Richtung einer Interaktion. Gestrichelte Linien markieren die System- oder Containergrenze.</small>
<article aria-live="polite"><h2></h2><p id="detail"></p><button id="zoom"></button></article>
<details><summary>Alle Beziehungen dieser Ansicht</summary><ul id="relations"></ul></details>
<details><summary>Annahmen und offene Entscheidungen</summary>
<p>Der Entwurf nimmt einen modularen Python-Kern und getrennte Worker an. Die Verifikation ist als externe CI dargestellt. Die tatsächliche Laufzeitisolation, das Hosting, Datenbankprodukte und die Memory-Strategie sind offen.</p>
<p>Die drei Komponentenansichten zeigen jeweils einen Ausschnitt desselben Backends. Die Pfeile beschreiben Beziehungen, keine zeitliche Reihenfolge. Das Modell wird im Python-Skript gepflegt und liest keine Repositories aus.</p>
</details></main>
<script>
const {nodes, views, diagrams}=__DATA__;
const $=s=>document.querySelector(s);
let current, url;
function selectNode(id) {
  const item=nodes[id];
  document.querySelectorAll('[data-node]').forEach(n=>{
    n.classList.toggle('selected',n.dataset.node===id);
    n.setAttribute('aria-pressed',String(n.dataset.node===id))
  });
  $('h2').textContent=item.name;
  $('#detail').textContent=item.detail;
  const drill={factory:'c2',api:'c3-plan',verify:'c3-check',knowledge:'c3-learn',exec:'c3-check',agents:'c3-learn',orch:'c3-plan'}[id];
  $('#zoom').style.display=drill && drill!==current ? 'inline-block':'none';
  if(drill){$('#zoom').textContent=views[drill].title+' öffnen →';$('#zoom').onclick=()=>go(drill)}
}
function go(k){if(location.hash==='#'+k)draw();else location.hash=k}
function draw(){
  const requested=location.hash.slice(1);
  current=Object.prototype.hasOwnProperty.call(views,requested)?requested:'c1';
  const view=views[current];
  for(const b of document.querySelectorAll('nav button'))b.setAttribute('aria-pressed',String(b.dataset.view===current));
  $('#question').textContent=view.question;
  $('#canvas').innerHTML=diagrams[current];
  if(url)URL.revokeObjectURL(url);
  url=URL.createObjectURL(new Blob([diagrams[current]],{type:'image/svg+xml;charset=utf-8'}));
  $('#download').href=url; $('#download').download=current+'.svg';
  for(const el of document.querySelectorAll('[data-node]')){
    const id=el.dataset.node;
    el.setAttribute('tabindex','0');el.setAttribute('role','button');el.setAttribute('aria-label',nodes[id].name);
    el.onclick=()=>selectNode(id);
    el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();selectNode(id)}};
  }
  $('#relations').replaceChildren();
  for(const [a,b,label] of view.edges){
    const li=document.createElement('li');
    li.textContent=nodes[a].name+' → '+nodes[b].name+' · '+label.replaceAll('|',' ');
    $('#relations').append(li)
  }
  selectNode(view.focus);
  const el=$('.selected');
  $('#canvas').scrollLeft=el.getBoundingClientRect().left-$('#canvas').getBoundingClientRect().left+$('#canvas').scrollLeft+el.getBoundingClientRect().width/2-$('#canvas').clientWidth/2;
}
for(const [id,v] of Object.entries(views)){
  const b=document.createElement('button');b.textContent=id.slice(0,2).toUpperCase()+' · '+v.title;
  b.dataset.view=id;b.onclick=()=>go(id);$('nav').append(b)
}
window.onhashchange=draw;draw();
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("c4"))
    parser.add_argument("--check", action="store_true", help="Nur Modell und SVG prüfen")
    args = parser.parse_args()
    diagrams = {key: render(key, view) for key, view in VIEWS.items()}
    unused = set(NODES).difference(*(layout(v) for v in VIEWS.values()))
    if unused:
        raise ValueError(f"Unbenutzte Elemente: {unused}")
    print(f"{len(NODES)} Elemente, {len(diagrams)} Sichten geprüft.")
    if args.check:
        return
    args.out.mkdir(parents=True, exist_ok=True)
    data = {"nodes": NODES, "views": VIEWS, "diagrams": diagrams}
    payload = json.dumps(data, default=asdict, ensure_ascii=False).replace("<", r"\u003c")
    for key, svg in diagrams.items():
        (args.out / f"{key}.svg").write_text(svg, encoding="utf-8")
    page = args.out / "factory_c4.html"
    page.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
    print(page.resolve())


if __name__ == "__main__":
    main()
