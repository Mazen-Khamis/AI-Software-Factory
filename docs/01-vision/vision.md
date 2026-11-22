# Vision – Agentic Software Factory
### A Personal Engineering Command Center for Human–AI Software Development

Stand: Entwurf 6, Kandidat für Version 1.0, 23.11.2026. Änderungen an dieser Datei werden als Entscheidung unter `docs/03-architecture/adr/` festgehalten.

Meine Vision ist es, eine zentrale, KI-gestützte Entwicklungsumgebung aufzubauen, die als unsichtbare Engineering-Infrastruktur im Hintergrund meiner Softwareprojekte arbeitet und gleichzeitig über ein interaktives Dashboard vollständig steuerbar und transparent bleibt.

Die **Agentic Software Factory** soll nicht einfach ein weiteres KI-Tool zur Codegenerierung sein, sondern eine dauerhafte, projektübergreifende Entwicklungsplattform, in der spezialisierte KI-Agenten und menschliche Entwickler als gemeinsames Engineering-Team zusammenarbeiten.

## 1. Die Factory als zentrale Entwicklungsinfrastruktur

Im Kern existiert die Software Factory als eigenständiges Repository mit einer modularen Architektur. Sie enthält die gesamte technische Infrastruktur, die für eine systematische Softwareentwicklung erforderlich ist: Agenten-Orchestrierung, Anforderungsmanagement, Architekturplanung, Implementierung, Testing, Qualitätssicherung, Dokumentation und Wissensmanagement.

Wenn ich ein neues Projekt beginne, muss ich nicht jedes Mal eine neue Entwicklungsumgebung oder einen neuen KI-Agenten-Workflow aufbauen. Stattdessen greift jedes Projekt auf dieselbe Factory zurück, während sein eigener Code, seine Anforderungen, seine Architektur und seine Historie getrennt verwaltet werden.

Die Factory fungiert damit als wiederverwendbare Engineering Engine, die beliebig viele unterschiedliche Softwareprojekte unterstützen kann – von kleinen Automatisierungstools über datengetriebene Anwendungen bis hin zu komplexeren Systemen mit APIs, externen Softwarekomponenten und Hardware-Schnittstellen.

Alles, was zu einem Projekt gehört – Anforderungen, Schnittstellen, Entscheidungen, Plan, Freigaben und Prüfnachweise –, liegt als versionierte Dateien im Repository dieses Projekts. Die Factory selbst enthält keinen Projektinhalt. Ein Projekt bleibt dadurch auch ohne die Factory lesbar und nutzbar. Bestehende Projekte können nachträglich angebunden werden.

Daneben führt die Factory einen eigenen, dauerhaften Betriebszustand: laufende Aufträge, Sitzungen, Benachrichtigungen, Konten und das Kostenprotokoll. Dieser Zustand steuert den Betrieb. Er entscheidet nie über den fachlichen Stand eines Projekts, und sein Verlust darf kein Engineering-Wissen kosten.

## 2. Das Dashboard – mein persönliches Engineering Command Center

Die sichtbare Oberfläche der Factory ist eine webbasierte Steuerungszentrale, die mir jederzeit einen vollständigen Überblick über meine Entwicklungsaktivitäten bietet.

Beim Öffnen der Plattform möchte ich auf einen Blick erkennen können:

- **Project Portfolio:** An welchen Projekten arbeite ich aktuell? Welche befinden sich in der Planung, Entwicklung, Testphase oder warten auf meine Entscheidung?
- **Agent Teams:** Welche spezialisierten KI-Agenten sind einem Projekt zugeordnet? Welche Aufgaben übernehmen sie und wie arbeiten sie zusammen?
- **Live Progress:** Welche Aufgaben werden gerade bearbeitet, welche Ergebnisse wurden erstellt und wo treten Probleme oder Blockaden auf?
- **Engineering Workflow:** Welche Anforderungen sind definiert, welche Architekturentscheidungen wurden getroffen und welche Tests müssen noch durchgeführt werden?
- **Traceability & Evidence:** Welche Anforderung wird von welchem Code umgesetzt und von welchem Test belegt? Was ist tatsächlich geprüft, was nur erzeugt?
- **Change Impact:** Was ist betroffen, wenn ich eine Anforderung, eine Schnittstelle oder ein Bauteil ändere?
- **Cost & Resource Monitoring:** Wie viele Tokens, API-Aufrufe und Rechenressourcen wurden verbraucht? Welche Kosten entstehen pro Agent, Aufgabe und Projekt?
- **Data & Information Flow:** Wie fließen Informationen zwischen Agenten, Entwicklungswerkzeugen, Repositories und externen Schnittstellen?
- **Review & Approval Center:** Welche Entscheidungen benötigen meine Genehmigung? Wo müssen Ergebnisse geprüft, Rückfragen beantwortet oder Änderungen freigegeben werden?
- **Team Communication:** Welche Nachrichten, Rückmeldungen und technischen Diskussionen gibt es zwischen mir, menschlichen Teammitgliedern und KI-Agenten?

Das Dashboard soll kein passives Reporting-Tool sein, sondern eine interaktive Steuerungsoberfläche. Ich möchte jederzeit in einen laufenden Entwicklungsprozess eingreifen, Aufgaben priorisieren, Entscheidungen treffen, Ergebnisse prüfen oder direkt mit dem zuständigen Agenten kommunizieren können.

Alles, was das Dashboard kann, ist auch über die Kommandozeile und für Coding-Agents über eine Schnittstelle erreichbar. Was das Dashboard über den fachlichen Stand eines Projekts zeigt, stammt aus den Projektdateien und den Prüfläufen. Was es über den laufenden Betrieb zeigt, stammt aus dem Betriebszustand der Factory.

## 3. Ein digitales Engineering-Team, das im Hintergrund arbeitet

Für jedes Projekt stellt die Factory automatisch ein geeignetes Team spezialisierter KI-Agenten zusammen beziehungsweise aktiviert die erforderlichen Rollen innerhalb einer vordefinierten Orchestrierungsstruktur.

Die Agenten übernehmen unterschiedliche Verantwortlichkeiten, beispielsweise Requirements Engineering, Software Architecture, Implementation, Testing, Code Review und Documentation.

Entscheidend ist, dass die Agenten nicht isoliert arbeiten. Sie folgen einem kontrollierten Entwicklungsprozess mit definierten Schnittstellen, überprüfbaren Ergebnissen und klaren Freigabepunkten.

Ich selbst sowie eingeladene Partner oder Mitentwickler bleiben aktive Mitglieder dieses Teams. Wir können technische Entscheidungen treffen, Anforderungen verändern, Code überprüfen oder bestimmte Arbeitsschritte selbst übernehmen.

Die Factory soll sich deshalb nicht wie eine klassische Chatoberfläche anfühlen, in der ich einem KI-Modell immer wieder neue Aufgaben gebe, sondern wie die Zusammenarbeit mit einem tatsächlichen, strukturiert organisierten Software-Engineering-Team.

Für dieses Team gelten fünf feste Regeln:

- Die Rollen und ihr Ablauf sind von der Factory vorgegeben. Ich konfiguriere kein Agententeam.
- Rollen übergeben ihre Arbeit über Artefakte (Anforderungen, Schnittstellen, Plan, Code, Nachweise), nicht über freie Unterhaltungen untereinander.
- Den Code schreibt ein austauschbarer Coding-Agent, angebunden über eine standardisierte Adapter-Schnittstelle.
- Agenten schlagen vor, Menschen entscheiden. Als geprüft gilt nur, was ein unabhängiger Prüflauf belegt, nicht was ein Agent über seine eigene Arbeit sagt.
- Wer Code schreibt, legt nicht fest, woran er gemessen wird. Akzeptanzkriterien und Abnahmetests entstehen vor der Umsetzung, durch eine andere Rolle. Der umsetzende Agent kann sie lesen, aber nicht ändern.

## 4. Eine visuelle Darstellung der gesamten Entwicklungsorganisation

Ein besonders wichtiger Teil meiner Vorstellung ist, dass die internen Abläufe der Factory visuell erlebbar werden.

Ich möchte beispielsweise eine interaktive Darstellung des Agententeams sehen, in der einzelne Agenten als miteinander verbundene Einheiten erscheinen. Auf dieser Oberfläche lässt sich erkennen, welcher Agent aktuell woran arbeitet, welche Informationen er benötigt und mit welchen anderen Agenten er kommuniziert.

Zusätzlich soll eine dynamische Workflow-Ansicht die gesamte Entwicklung eines Projekts darstellen – von der ursprünglichen Idee über Requirements und Architecture bis hin zu Implementation, Verification und Deployment.

Eine weitere Ansicht visualisiert den Datenfluss, die Abhängigkeiten und die Kommunikationswege zwischen den verschiedenen Komponenten.

Dadurch entsteht eine Art digitaler Kontrollraum, der komplexe Softwareentwicklungsprozesse verständlich und nachvollziehbar macht.

Jede dieser Darstellungen zeigt den tatsächlichen Zustand: welche Rolle gerade aktiv ist, welche Artefakte sie liest und schreibt und an wen sie übergibt.

## 5. Die visuelle Identität – ein futuristisches Developer Environment

Auch das Design soll die Vision widerspiegeln.

Ich stelle mir eine hochwertige Dark-Mode-Oberfläche vor, die von modernen Developer Tools, Cybersecurity Operations Centers und futuristischen Hacker-Interfaces inspiriert ist.

Die Benutzeroberfläche könnte mit dunklen Anthrazit- und Schwarztönen, dezenten Neon-Akzenten, animierten Netzwerkverbindungen, technischen Rastermustern und interaktiven Node-Graphen arbeiten.

Im Hintergrund könnten abstrahierte Datenströme, Systemaktivitäten und Verbindungen zwischen Agenten sichtbar sein. Statusänderungen, neue Ergebnisse oder notwendige Freigaben würden unmittelbar in der Oberfläche erscheinen.

Trotz dieser technischen, beinahe filmischen Ästhetik muss die Plattform übersichtlich, professionell und funktional bleiben. Die Visualisierungen sollen nicht ausschließlich dekorativ sein, sondern tatsächliche Informationen über den Zustand und die Arbeitsweise der Factory vermitteln.

Das Ziel ist eine Oberfläche, die sich wie das Command Center einer hochentwickelten Softwareorganisation anfühlt.

## 6. Projektübergreifende Steuerung und kontinuierliche Weiterentwicklung

Die Factory ist nicht auf ein einzelnes Projekt begrenzt.

Ich möchte parallel mehrere Projekte verwalten und innerhalb weniger Sekunden zwischen ihnen wechseln können. Jedes Projekt besitzt seine eigene Entwicklungsumgebung, sein eigenes Agententeam, seine eigenen Aufgaben, Kosten, Entscheidungen und technischen Artefakte.

Die gemeinsame Factory-Infrastruktur bleibt dabei bestehen.

Langfristig soll die Factory außerdem aus abgeschlossenen und laufenden Projekten lernen können. Erfolgreiche Architekturmuster, häufige Fehler, Testergebnisse und Erfahrungen mit verschiedenen Entwicklungsstrategien können in einer kontrollierten Knowledge Base gespeichert und für zukünftige Projekte wiederverwendet werden.

Diese projektübergreifende Learning Engine soll die Qualität, Effizienz und Kosteneffektivität der Entwicklung kontinuierlich verbessern, ohne ungeprüfte Erkenntnisse automatisch zu übernehmen.

Vertrauliche Projekte dürfen aus der Knowledge Base lesen, geben aber nichts an sie ab.

## 7. Ein Kern, zwei Betriebsarten

Die Factory hat einen Kern und zwei Arten, ihn zu betreiben:

- **Lokal:** Kommandozeile und Dashboard auf meinem eigenen Rechner, für alle Projekte, auch vertrauliche.
- **Gehostet:** dasselbe Dashboard unter einer öffentlichen Adresse, für offene Projekte und eingeladene Nutzer.

Jedes Projekt hat eine Vertraulichkeitsstufe: offen, eingeschränkt oder nur lokal. Sie legt fest, welche Modelle, welche Prüfumgebung und welche Betriebsart erlaubt sind.

## 8. Wie sich die Arbeit anfühlt – die durchgehende Journey

Ein Durchlauf von der Idee bis zur ersten Änderung. Er zeigt, was ich tue, was die Factory tut und was ich danach in der Hand habe.

| Schritt | Was ich tue | Was die Factory tut | Was ich danach habe |
| --- | --- | --- | --- |
| J1 Idee | Ich lege im Command Center ein Projekt an und beschreibe in einem Absatz, was das Tool können soll. | Sie erkennt die Projektart und stellt höchstens sieben gezielte Rückfragen zu dem, was meine Beschreibung offenlässt. | Fragen statt stiller Annahmen |
| J2 Klärung | Ich beantworte die Fragen oder sage „entscheide du". | Sie schreibt Anforderungen mit prüfbaren Kriterien und markiert, was sie angenommen hat. | Eine Spezifikation, die ich lesen kann |
| J3 Freigabe 1 | Ich lese, korrigiere und gebe frei. | Sie hält fest, welchen Stand genau ich freigegeben habe. | Einen verbindlichen Stand |
| J4 Entwurf | Ich sehe Bausteine, Schnittstellen und die wenigen Entscheidungen, die sie mir vorlegt. | Sie plant die Aufgaben in sinnvoller Reihenfolge und schreibt aus den freigegebenen Kriterien die Abnahmetests, die jede Aufgabe bestehen muss. | Architektur, Plan und Abnahmetests |
| J5 Freigabe 2 | Ich entscheide die offenen Punkte und gebe Plan und Abnahmetests frei. | Sie macht die erste Aufgabe startbereit. | Einen Plan, der umgesetzt werden darf |
| J6 Umsetzung | Ich starte und arbeite an etwas anderem. | Ein Coding-Agent setzt Aufgabe für Aufgabe um, jede auf einem eigenen Zweig. Eine unabhängige Prüfung läuft. Sie meldet sich nur bei einer Frage, einer Blockade oder einem Ergebnis zur Freigabe. | Live-Sicht auf Fortschritt und Kosten |
| J7 Review | Ich öffne die anstehende Freigabe. | Sie zeigt, was geändert wurde, welche Anforderungen betroffen sind, welche Tests bestanden haben, was noch nicht belegt ist und welche Risiken auffallen. | Eine Entscheidungsgrundlage in einer Ansicht |
| J8 Freigabe 3 | Ich gebe frei oder lehne mit Begründung ab. | Bei Freigabe wird gemergt. Bei Ablehnung fließt meine Begründung in den nächsten Versuch. | Einen geprüften, nachvollziehbaren Stand |
| J9 Änderung | Wochen später beschreibe ich in einem Satz, was sich ändern soll. | Bevor etwas angefasst wird, zeigt sie, welche Anforderungen, Schnittstellen, Bausteine und Tests betroffen sind – und welche nicht. | Eine informierte Entscheidung, ob und wie |
| J10 Rückkehr | Ich komme nach einer Pause zurück oder wechsle das Projekt. | Sie zeigt, was fertig und belegt ist, was offen ist und was auf mich wartet. | Den Stand, ohne in Chatverläufen zu suchen |

Was ich dabei nicht tun muss: Agenten konfigurieren, Prompts schreiben, Tests den Anforderungen zuordnen, Dokumentation pflegen oder mir merken, was besprochen wurde. Meine Zeit fließt in Entscheidungen, nicht in Bedienung.

## 9. Wie die Factory arbeitet und Entscheidungen vorbereitet – das Operating Model

**Wer entscheidet was**

| Art der Entscheidung | Beispiele | Wer entscheidet |
| --- | --- | --- |
| Routine innerhalb eines freigegebenen Plans | Reihenfolge der Aufgaben, Inhalt eines Auftrags, Wiederholung nach einem Infrastrukturfehler, günstigeres Modell für einfache Schritte | Die Factory allein, protokolliert |
| Fachliche und technische Weichen | Anforderungen, Architektur, Schnittstellen, neue Abhängigkeit, Plan | Die Factory bereitet vor, ich entscheide |
| Jede Code-Änderung | Merge eines Aufgabenzweigs | Die Factory bereitet vor, ich entscheide |
| Risiken und Ausnahmen | Prüfung auslassen, Prozessstufe senken, Budget erhöhen, Toleranz lockern | Nur ich, mit Begründung |
| Rahmen eines Projekts | Vertraulichkeitsstufe, erlaubte Agenten und Modelle, wer freigeben darf | Nur ich |

**Wie eine Entscheidung vorbereitet wird.** Jede Vorlage hat dieselbe Form:

1. Worum es geht, in einem Satz, und warum jetzt.
2. Die Optionen, mindestens zwei, wenn es eine echte Wahl ist.
3. Eine Empfehlung mit Begründung.
4. Die Belege: Tests, Nachweise, betroffene Artefakte.
5. Folgen, Risiken und Kosten.
6. Was geschieht, wenn ich nicht entscheide: Die Arbeit wartet.

**Wann die Factory anhält und fragt.** Bei fehlender Information; bei einem Widerspruch zwischen Anforderungen; nach einer gescheiterten Prüfung (später: nach zwei gescheiterten Korrekturversuchen); wenn ein Agent außerhalb seines erlaubten Bereichs geändert hat; an der Budgetgrenze; wenn eine Freigabe durch eine spätere Änderung verfallen ist; wenn eine neue Abhängigkeit nötig wird; wenn eine Prüfung nicht ausgeführt werden kann.

**Der Takt.** Im Command Center gibt es einen Posteingang für Entscheidungen mit drei Arten von Einträgen: Fragen, Freigaben, Blockaden. Dazwischen arbeitet die Factory selbständig innerhalb dessen, was freigegeben ist. Ohne meine Antwort wartet sie. Sie entscheidet nie stellvertretend.

**Rollen und Übergaben**

| Rolle | Aufgabe | Übergibt an | Ergebnis |
| --- | --- | --- | --- |
| Requirements Analyst | Klärt und schreibt Anforderungen | Mich (Freigabe 1) | Anforderungen |
| Architect | Bausteine, Schnittstellen, Entscheidungsvorlagen | Planner | Architektur |
| Planner | Aufgaben, Reihenfolge, Testpflichten | Test Designer | Plan |
| Test Designer | Schreibt vor der Umsetzung Abnahmetests aus den freigegebenen Kriterien | Mich (Freigabe 2) | Abnahmetests, für den Implementer lesbar, aber nicht änderbar |
| Implementer | Setzt eine Aufgabe um (austauschbarer Coding-Agent); darf eigene Tests ergänzen, die Abnahmetests aber nicht ändern | Verifier | Zweig mit Code und eigenen Tests |
| Verifier | Führt Abnahmetests und Prüfungen in einer unabhängigen Umgebung aus (kein KI-Urteil) | Reviewer | Nachweis |
| Reviewer | Fasst Änderung, Belege, Lücken und Risiken zusammen | Mich (Freigabe 3) | Entscheidungsvorlage |
| Diagnoser (nach dem MVP) | Ordnet Fehlschläge ein und bereitet die Korrektur vor | Implementer oder mich | Diagnose |

**Unabhängigkeit der Prüfung.** Sie hat zwei Ebenen. Erstens die Umgebung: Geprüft wird in einem Lauf, den der umsetzende Agent nicht kontrolliert. Zweitens die Kriterien: Akzeptanzkriterien, Referenzwerte und Abnahmetests stehen vor der Umsetzung fest; er kann sie lesen, aber nicht ändern. Eine Grenze bleibt: Stammen Abnahmetests und Code vom selben Modell, können sie denselben Irrtum teilen. Deshalb gebe ich Kriterien, Referenzwerte und Abnahmetests selbst frei.

**Was die Factory nie tut.** Ohne Freigabe mergen. Eine Freigabe festhalten, die kein Mensch erteilt hat. Einen Nachweis festhalten, der nicht aus einem ausgeführten Prüflauf stammt. Annahmen verschweigen. „Funktioniert" melden ohne ausgeführten Nachweis. Eine Vertraulichkeitsstufe umgehen. Gelerntes ungeprüft übernehmen.

## 10. Mehrwert gegenüber einem guten Coding-Agenten allein

Verglichen wird unter gleichen Bedingungen: dasselbe Modell, dieselben Werkzeuge einschließlich Shell und Testausführung, dieselben Informationen, dasselbe Budget und ein Auftrag nach guter Praxis (planen, nachfragen, Tests schreiben). Der Unterschied liegt nicht darin, was der Agent kann. Er liegt darin, was garantiert ist und was über die Sitzung hinaus bestehen bleibt.

| Situation | Guter Coding-Agent allein | Mit der Factory | Wie wir es nachweisen |
| --- | --- | --- | --- |
| Projektstart | Kann nachfragen und planen; ob und was davon festgehalten wird, hängt von Auftrag und Sitzung ab | Rückfragen und freigegebene Anforderungen mit Kriterien sind Pflicht, bevor Code entsteht | Anteil der Anforderungen mit zugeordnetem, ausgeführtem Test |
| „Fertig" | Kann Tests schreiben und ausführen; er legt aber selbst fest, woran er gemessen wird | Kriterien und Abnahmetests stehen vorher fest; er kann sie lesen, aber nicht ändern; geprüft wird in einer unabhängigen Umgebung | S2: Bestehen des verdeckten Evaluations-Testsets beim ersten Versuch |
| Änderung | Kann den Code durchsuchen und Betroffenes finden; ohne festgehaltene Verknüpfungen und ohne Aussage zur Vollständigkeit | Zeigt vorab, was betroffen ist und was nicht, aus festgehaltenen und aus dem Code gelesenen Verknüpfungen | S1: Trefferquote bei vorbereiteten Änderungen |
| Pause oder Übergabe | Was nicht bewusst dokumentiert wurde, steckt im Chatverlauf | Anforderungen, Entscheidungen und Nachweise liegen im Repository | S3 und S4 |
| Mehrere Projekte | Getrennte Sitzungen ohne Gesamtbild | Ein Posteingang für alle Entscheidungen | S6 |
| Kosten | Je nach Agent und Abrechnung sichtbar, meist als Gesamtsumme | Pro Schritt protokolliert, mit Budgetgrenze | Abgleich mit der Abrechnung des Anbieters |
| Gesamtaufwand | Wenig Vorarbeit; Aufwand entsteht beim Nachprüfen und Korrigieren | Mehr Aufwand vorn durch Klärung und Freigaben, dafür weniger hinten | S7: aktive Zeit des Menschen und Durchlaufzeit |

Bis S1 und S2 gemessen sind, ist dieser Mehrwert eine Hypothese. Die erste Messung ist explorativ (Abschnitt 15).

Die Factory lohnt sich nicht für Wegwerf-Skripte und Ein-Datei-Tools, und nicht, wenn es schnell gehen muss und Fehler billig sind. Sie kostet Wartezeit an den Freigaben und zusätzliche Modellaufrufe. Ihr Nutzen liegt bei Tools mit mehreren Teilen, die länger als ein Wochenende leben.

## 11. Das MVP – strikt abgegrenzt

Das MVP beweist genau eine Sache: dass die Journey aus Abschnitt 8 für eine Projektart durchgehend funktioniert und sich gegen einen Agenten allein messen lässt.

| Bereich | Im MVP |
| --- | --- |
| Projektart | Engineering-Tool in Python mit Kommandozeile; Referenzprojekt ist ein Fachwerkrechner |
| Journey | J1 bis J9 für ein neues Projekt |
| Rollen | Analyst, Architect, Planner, Test Designer, Reviewer, Verifier und ein Implementer |
| Coding-Agent | OpenCode, automatisch gestartet in einer Cloud-Umgebung |
| Agent-Schnittstelle | Standardisierte Adapter-Schnittstelle mit Konformitätstests; ein Adapter für OpenCode und ein Test-Adapter, der dieselben Tests besteht |
| Prüfung | Unabhängig in CI, gegen vorab festgelegte Abnahmetests, die der Agent lesen, aber nicht ändern kann |
| Projektdateien | Im Repository des Projekts, mit abgeleitetem Prüfstatus |
| Betriebszustand | Dauerhafter Speicher für Aufträge, Sitzungen, Benachrichtigungen, Konten und Kosten |
| Command Center | Fünf Ansichten: Portfolio, Workflow eines Projekts, Posteingang mit Review, Traceability & Evidence, Kosten |
| Betriebsart | Gehostet für eingeladene Nutzer mit offenen Projekten; derselbe Kern ist lokal startbar |
| Vergleich | „Agent allein" gegen „Agent mit Factory" an vier vorbereiteten Änderungen, unter gleichen Bedingungen, als explorative Erstmessung |

**Ausbaustufen.** Das MVP entsteht in vier Stufen. Die erste technische Ausbaustufe ist der Durchstich; erst wenn er steht, beginnt die nächste.

| Stufe | Inhalt | Bewusst noch von Hand oder ausgelassen | Fertig, wenn |
| --- | --- | --- | --- |
| A Durchstich | Eine Anforderung des Fachwerkrechners geht einmal durch die ganze Kette: Anforderungsdatei, Freigabe, Abnahmetest, Auftrag, OpenCode in der Cloud, unabhängige Prüfung, Nachweis, Freigabe, Merge. Bedienung über die Kommandozeile. | Anforderung, Plan und Abnahmetest schreibe ich selbst. Keine Rollen außer Implementer und Verifier. Kein Dashboard, nur lokal. | Der Durchlauf gelingt zweimal hintereinander aus einem frischen Klon, und ein Befehl zeigt die Kette von der Anforderung über den Test zum Nachweis |
| B Rollen und Freigaben | Analyst, Architect, Planner, Test Designer und Reviewer; alle drei Freigaben; mehrere Aufgaben; Änderungsvorschau | Kein Dashboard | J1 bis J9 laufen für den Fachwerkrechner über die Kommandozeile |
| C Command Center, gehostet | Die fünf Ansichten; Betriebszustand; Anmeldung für eingeladene Nutzer | Alles, was unter „Nicht im MVP" steht | Eine eingeladene Person durchläuft J1 bis J9 im Browser |
| D Vergleich | Explorative Erstmessung an vier Änderungen mit verdecktem Evaluations-Testset | Allgemeine Aussagen über andere Projekte | Ergebnisse für S1, S2, S5 und S7 liegen vor |

Nicht im MVP:

- weitere Projektarten, die Übernahme bestehender Repositories, lizenzierte Software;
- weitere Coding-Agenten und der interaktive Betrieb im eigenen Editor;
- lokale Abschottung im Container, lokale Modelle, andere Vertraulichkeitsstufen als „offen";
- Knowledge Base und Lernen, Diagnoser und automatische Korrekturversuche;
- Team Communication und das direkte Ansprechen einer Rolle;
- Agententeam-Graph, Datenfluss-Ansicht und die filmische Gestaltung (ein ruhiges, dunkles Design genügt);
- mehrere gleichzeitige Läufe, offene Registrierung.

Das MVP ist fertig, wenn:

1. eine eingeladene Person J1 bis J9 ohne meine Hilfe durchläuft;
2. der Demo-Lauf sich aus einem frischen Klon wiederholen lässt;
3. für S1, S2, S5 und S7 Vergleichsergebnisse vorliegen, gleich wie sie ausfallen;
4. jede Anforderung des MVP auf einen bestandenen Test zurückgeführt werden kann.

Was nicht in der Tabelle steht, ist nicht im MVP. Wer etwas hinzufügen will, hält das als Entscheidung fest und streicht dafür etwas anderes.

## 12. Das langfristige Ziel

Ich möchte nicht nur Software mit KI entwickeln. Ich möchte eine eigene, dauerhaft verfügbare Software-Engineering-Infrastruktur schaffen, mit der ich unterschiedliche technische Ideen systematisch in funktionsfähige, überprüfte und wartbare Softwareprodukte umsetzen kann.

Die Agentic Software Factory verbindet dafür drei wesentliche Elemente:

**Eine wiederverwendbare Engineering Engine, ein kollaboratives Team aus Menschen und KI-Agenten sowie ein zentrales Command Center zur vollständigen Steuerung und Überwachung sämtlicher Entwicklungsprozesse.**

Damit wird die Factory langfristig zu meiner persönlichen, KI-gestützten Softwareentwicklungsorganisation – einer Plattform, mit der ich meine eigenen Projekte gemeinsam mit menschlichen Partnern und spezialisierten KI-Agenten planen, entwickeln, überprüfen und kontinuierlich verbessern kann.

## 13. Ziele

| ID | Ziel |
| --- | --- |
| G1 | **Nachverfolgbarkeit.** Jede Anforderung lässt sich bis zum Code, der sie umsetzt, und zum Prüfnachweis, der sie belegt, verfolgen – und zurück. |
| G2 | **Reproduzierbarkeit.** Zu jedem Commit lassen sich Build und Prüfung mit demselben Ergebnis wiederholen: festgelegte Umgebung, feste Startwerte, aufgezeichnete Eingaben. Nicht zugesagt ist, dass ein KI-Modell denselben Code noch einmal erzeugt. Für die Erzeugung wird stattdessen die Herkunft festgehalten: Modell, Version, Auftrag und Parameter. |
| G3 | **Geprüft statt behauptet.** Nichts gilt als fertig ohne Nachweis aus einem Lauf, den der Agent nicht kontrolliert hat, gegen Kriterien und Abnahmetests, die er nicht selbst festgelegt hat. |
| G4 | **Menschliche Kontrolle.** Nichts wird spezifiziert, geplant oder gemergt ohne ausdrückliche, festgehaltene Freigabe. Routineausführung läuft selbständig innerhalb der freigegebenen Grenzen. |
| G5 | **Änderungssicherheit.** Vor einer Änderung zeigt die Factory, was betroffen ist. |
| G6 | **Unabhängigkeit.** Coding-Agenten werden über eine standardisierte Adapter-Schnittstelle angebunden. Ein Agent gilt als unterstützt, wenn sein Adapter die Konformitätstests dieser Schnittstelle besteht. Ein Projekt bleibt ohne die Factory nutzbar, weil seine Artefakte einfache Dateien in Git sind. |
| G7 | **Transparenz von Kosten und Aufwand.** Jeder Modellaufruf wird protokolliert, Budgets werden durchgesetzt. Die Review-Zeit des Menschen und die Durchlaufzeit werden erfasst. |
| G8 | **Ein Command Center.** Alle Projekte, ihr Stand, offene Entscheidungen und Kosten sind an einem Ort sichtbar und steuerbar. |

## 14. Prinzipien

| ID | Prinzip |
| --- | --- |
| P1 | Engineering-Artefakte liegen im Projekt-Repository; es ist für sie die einzige Quelle der Wahrheit. Der Betriebszustand (Aufträge, Sitzungen, Benachrichtigungen, Konten, Kosten) hat einen eigenen dauerhaften Speicher und entscheidet nie über den fachlichen Stand. |
| P2 | Der fachliche Prüfstatus (freigegeben, umgesetzt, geprüft, veraltet) wird aus Freigaben und Nachweisen abgeleitet, nie von Hand gesetzt. Betriebszustände eines Auftrags (läuft, blockiert, wartet auf Freigabe) führt die Factory in ihrem Betriebszustand. |
| P3 | Agenten schlagen vor, Menschen entscheiden. |
| P4 | Der Aufwand richtet sich nach dem Projekt (drei Prozessstufen). |
| P5 | Vorhandene Agenten, Sandboxes und Werkzeuge werden wiederverwendet. Gebaut wird nur die Engineering-Schicht. |
| P6 | Vertrauliche Arbeit bleibt dort, wo ihr Eigentümer es erlaubt (drei Vertraulichkeitsstufen). |
| P7 | Jede Projektart legt fest, was „geprüft" bedeutet (Projektprofile). |
| P8 | Einfach vor raffiniert. Jede Erweiterung muss ihren Nutzen in einer Messung zeigen. |
| P9 | Jede Visualisierung zeigt echten Zustand. Nichts ist nur Dekoration. |
| P10 | Wer umsetzt, legt nicht fest, woran er gemessen wird. |

## 15. Woran wir erkennen, dass es funktioniert

| ID | Erfolgskriterium | Vorläufiger Zielwert (Annahme) |
| --- | --- | --- |
| S1 | Bei vorbereiteten Änderungen am Referenzprojekt erkennt die Factory betroffene Teile besser als ein Agent allein. | Trefferquote im Mittel um mindestens 0,15 höher (Entscheidungsschwelle, kein Signifikanznachweis) |
| S2 | Änderungen bestehen ein verdecktes Evaluations-Testset mit der Factory häufiger beim ersten Versuch als ohne. | Höher im Vergleich |
| S3 | Wer ein Projekt nicht gebaut hat, kann jede Anforderung bis zum bestandenen Nachweis verfolgen. | Unter einer Minute |
| S4 | Ein fertiges Projekt lässt sich aus einem frischen Klon neu bauen und prüfen, mit demselben Prüfergebnis. | Ein Befehl |
| S5 | Die Kosten pro akzeptierter Änderung bleiben nahe an denen eines Agenten allein. | Höchstens das 1,5-Fache |
| S6 | Im Dashboard ist innerhalb kurzer Zeit erkennbar, welches Projekt eine Entscheidung von mir braucht. | Unter zehn Sekunden |
| S7 | Der Aufwand je akzeptierter Änderung – aktive Zeit des Menschen und Durchlaufzeit – ist mit der Factory nicht wesentlich höher als ohne. | Jeweils höchstens das 1,5-Fache |

**So wird S1 gemessen.** Für jede vorbereitete Änderung steht vor dem Lauf fest, welche Artefakte tatsächlich betroffen sind: Anforderungen, Schnittstellen, Bausteine und Tests. Diese Liste erstellt jemand, der die Factory dafür nicht einstellt. Die Trefferquote ist die Zahl der richtig genannten betroffenen Artefakte geteilt durch die Zahl aller tatsächlich betroffenen. Die Genauigkeit (richtig genannte geteilt durch alle genannten) wird mit ausgewiesen, damit „alles nennen" nicht gewinnt. Jede Änderung läuft dreimal je Bedingung. Berichtet werden die Werte je Änderung und ihr Mittel.

**Gleiche Bedingungen.** Der Vergleichsagent nutzt dasselbe Modell, dieselben Werkzeuge einschließlich Testausführung, dieselben Informationen und dasselbe Budget.

**Zwei Arten von Tests.** Abnahmetests gehören zum Projekt: Sie werden vor der Umsetzung freigegeben und sind dem umsetzenden Agenten bekannt. Das Evaluations-Testset gehört zur Messung: Es wird vorab von jemandem geschrieben, der keine der beiden Bedingungen einstellt, bleibt für beide Bedingungen verdeckt und dient nur der Bewertung von S2.

**Aufwand.** In beiden Bedingungen wird gleich gemessen: die aktive Zeit des Menschen (formulieren, antworten, prüfen, korrigieren) und die Durchlaufzeit von der Änderungsanfrage bis zur akzeptierten Änderung. Bessere Ergebnisse bei deutlich höherem Gesamtaufwand gelten nicht als Erfolg.

**Einordnung.** Vier Änderungen an einem Referenzprojekt sind ein Machbarkeitsnachweis. Die erste Evaluation ist explorativ. Sie erlaubt keine allgemeinen Aussagen über andere Projekte oder Projektarten. Die Zielwerte sind Schwellen für die Entscheidung, ob weitergebaut wird.

Werden S1 und S2 nach dem Bau des Kerns nicht erreicht, wird der Ansatz überdacht, bevor weiter ausgebaut wird.

## 16. Nicht-Ziele

| ID | Kein Ziel |
| --- | --- |
| N1 | Ein neuer Coding-Agent oder Editor. |
| N2 | Autonomie bei folgenreichen Entscheidungen. Für sie ist eine menschliche Freigabe Pflicht. Routineausführung läuft selbständig innerhalb freigegebener Grenzen. |
| N3 | Ein App-Generator für Nutzer ohne technischen Hintergrund. |
| N4 | Die Steuerung physischer Geräte. |
| N5 | Ein kommerzielles Produkt in der ersten Phase. |
| N6 | Frei konfigurierbare oder sich untereinander unterhaltende Agententeams. |

## 17. Rahmenbedingungen aus dem Kurs

Aus dem Projektauftrag übernommen; gegen die tatsächliche Aufgabenstellung zu bestätigen.

| ID | Vorgabe | Folge |
| --- | --- | --- |
| C1 | Öffentlich erreichbares MVP mit geschützten Konten und Daten | Gehostete Betriebsart |
| C2 | Werkzeuge: GitHub, Codespaces, OpenCode, OpenRouter | OpenCode ist ein unterstützter Agent; OpenRouter ist der erste Modellanbieter; das Repository hat einen Devcontainer |
| C3 | Nur synthetische oder öffentliche Daten; keine Secrets in Repository, Frontend oder Logs | Gehostete Betriebsart nur für offene Projekte |
| C4 | Evaluation und Business Case mit Gesamtkosten | Vergleich „Agent allein" gegen „Agent mit Factory"; Kostenprotokoll |
| C5 | Protokoll der KI-Nutzung | `docs/ai-use-log.md` ab dem ersten Commit |
| C6 | Termine: 4.12. Pitch, 11.12. Architekturskizze, 15.1. MVP v0, 29.1. MVP v1 und Evaluation, 12.2. Business-Case-Entwurf, 26.2. finales MVP und Governance, 5.3. Demo Day, 19.3. Business Case | Legt fest, welcher Teil wann gezeigt wird |

## 18. Offene Fragen

- Ob der Capstone allein oder im Team entsteht und wer freigeben darf.
- Ob eine gehostete Betriebsart für eingeladene Nutzer die Vorgabe C1 erfüllt.
- Die Lizenz der Factory (wird später entschieden).

## 19. Verwendung dieses Dokuments

Anforderungen verweisen auf Ziele (G), Prinzipien (P) und Kursvorgaben (C) über deren Kennungen. Eine Anforderung, die auf nichts davon verweist, gehört nicht in die Factory.