![geclaudeter-code – Colony-Flow-Skill für Claude](geclaudeter-code-banner.png)

# Colony Flow! Level-Helper

Ein Claude-Skill, der Screenshots eines Colony-Flow!-Levels ausliest, das Level simuliert und eine Tipp-Reihenfolge als Tabelle ausgibt. Der Skill ist auf Deutsch.

## Installation

**Claude Code**

```
/plugin marketplace add geclaudeter-code/colony-flow-level-helper
/plugin install colony-flow-level-helper@geclaudeter-code-skills
```

**Claude-App:** Den Ordner `plugins/colony-flow-level-helper/skills/colony-flow-level-helper` als ZIP packen und als eigenen Skill hochladen.

## Voraussetzungen

- Python 3 mit `numpy` und `Pillow`
- `g++` für den schnellen Planer (ohne `g++` rechnet ein langsamerer Python-Weg)

## Benutzung

Screenshot vom Levelstart schicken und nach den nächsten Zügen fragen. Verdeckte Kisten werden in Varianten durchgerechnet, die Prozentwerte dazu sind Schätzungen.

Fertige Level-Lösungen sind nicht enthalten. Eigene Level werden nach `level/VORLAGE.txt` angelegt.

## Hinweis

Inoffizielles Fanprojekt, keine Verbindung zu ABI Games. Colony Flow! ist ein Produkt des jeweiligen Rechteinhabers.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
