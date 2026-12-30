#!/usr/bin/env python3
"""Colony Flow! - sicherer Plan trotz verdeckter Kisten.

  python3 planen.py level.txt
  python3 planen.py level.txt --stand stand.txt --gespielt "2.1 1.1" --wartend "Gelb 5 + Rot 0"

Sind Kisten verdeckt, werden viele moegliche Varianten erzeugt, die zu den uebrigen Bloecken im Bild passen.
Empfohlen werden die Zuege, nach denen der Sieg in moeglichst vielen Varianten noch erreichbar ist.
Sind alle Kisten bekannt, kommt die komplette Loesung. Braucht g++ (motor.cpp wird automatisch uebersetzt).
"""
import argparse, copy, hashlib, os, random, re, shutil, statistics, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colony as K

HIER = os.path.dirname(os.path.abspath(__file__)); KERNE = max(1, os.cpu_count() or 1); LANG = False      # LANG: laengere Folgen, weniger Screenshots, etwas weniger sicher


def motor_bauen():
    q = os.path.join(HIER, "motor.cpp"); z = os.path.join(tempfile.gettempdir(), "colony_motor_" + hashlib.md5(open(q, "rb").read()).hexdigest()[:10])
    if not os.path.exists(z):
        if not shutil.which("g++"): sys.exit("g++ fehlt. Stattdessen 'colony.py loesen' benutzen.")
        subprocess.check_call(["g++", "-O3", "-march=native", "-std=c++17", q, "-o", z + ".neu"]); os.replace(z + ".neu", z)
    return z


class Motor:
    """Ein Prozess je Variante. ids = Liste der Gruppen-IDs, Index = Nummer im Motor."""
    def __init__(self, lv, ids):
        sp = K.Spiel(lv); self.ids = ids; self.nr = {g: i for i, g in enumerate(ids)}
        b, h = (lv.raster[2], lv.raster[3]) if lv.raster else (1.155, 1); g, box, _, auf, za, st = sp.start
        o = [lv.R, lv.C, b, h] + list(g) + [sp.key, int(auf), len(za)]
        for n, f, z in za: o += [f, z, len(sp.truhe[n])] + sp.truhe[n] + [sp.unter[q] for q in sp.truhe[n]]
        o.append(len(st))
        for (f, _), n in zip(lv.staemme, st): o += [f, n]
        o.append(len(ids))
        for i in ids:
            o.append(len(sp.grp[i]))
            for x in sp.grp[i]: o += x
        o.append(len(lv.sp))
        for l in lv.sp:
            l = [-1 if x == "SCHLOSS" else -10 - int(x[5:]) if x.startswith("STAMM") else self.nr[x] for x in l if x != "?"]; o += [len(l)] + l
        o.append(len(box))
        for w, c, n in box: o += [5000 + w[1], c, n]
        fd, self.datei = tempfile.mkstemp(); os.close(fd); open(self.datei, "w").write(" ".join(map(str, o)))
        self.p = subprocess.Popen([motor_bauen(), self.datei], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def _ruf(self, *a):
        self.p.stdin.write(" ".join(map(str, a)) + "\n"); self.p.stdin.flush()

    def loesungen(self, weg=(), breite=1500, je=60, modell=0, hoechstens=20):
        self._ruf("S", breite, je, modell, hoechstens, *[self.nr[g] for g in weg]); r = []
        while True:
            z = self.p.stdout.readline().split()
            if not z or z[0] == "ENDE": return r
            r.append(tuple(self.ids[int(x)] for x in z[1:]))

    def erkunden(self, breite, je, modell):
        self._ruf("X", breite, je, modell, 0); r = []
        while True:
            z = self.p.stdout.readline().split()
            if not z or z[0] == "ENDE": return r
            r.append((int(z[1]), int(z[2]), tuple(self.ids[int(x)] for x in z[3:])))

    def quote(self, weg, laeufe=60, rest=0):
        self._ruf("Q", laeufe, rest, *[self.nr[g] for g in weg]); return int(self.p.stdout.readline().split()[1]) / laeufe

    def ende(self):
        try: self.p.stdin.close(); self.p.wait(5)
        except Exception: self.p.kill()
        os.path.exists(self.datei) and os.remove(self.datei)


def beste_quote(m, weg=(), breite=1500, modelle=(0, 2), laeufe=60, nimm=8):
    """(beste Quote, Folge) fuer eine Variante nach den Zuegen weg."""
    b = (0, ())
    for mo in modelle:
        l = m.loesungen(weg, breite, 60, mo, 40); l = l[::max(1, len(l) // nimm)][:nimm]
        for w in l: b = max(b, (m.quote(w, laeufe), w))
        if b[0] >= .97: break
    return b


def teilweise(lv, pfad):
    """'Weiß 25 + ?' = Kiste mit Roehre zu einem noch verdeckten Partner. Rueckgabe {(Spalte, Nummer des '?'): [(Farbe, Zahl)]}"""
    r = {}
    for s, (nr, t) in enumerate(lv.spalten):
        k = 0
        for p in [x.strip() for x in t.split("|") if x.strip()]:
            p = re.sub(r"^#\w+\s+", "", p)
            if K.norm(p) == "schloss" or p.upper().startswith("STAMM") or (p != "?" and lv.gruppe_lesen(p, "Sp%d" % (s + 1)) is not None): continue
            t2 = [lv.gruppe_lesen(x, "") for x in p.split("+") if re.search(r"\d\s*$", x)]
            if t2: r[(s, k)] = [x[0] for x in t2 if x]
            k += 1
    return r


def rest_farben(lv, teil):
    offen = {g for s in lv.sp for g in s if g in lv.gruppen}; r = {c: sum(z.count(c) for z in lv.bild) + sum(u.count(c) for n, u in lv.unter.items() if any(n in z for z in lv.bild)) for c in lv.farben}
    for k in [lv.gruppen[g] for g in offen] + lv.wartend + list(teil.values()):
        for c, n in k: r[c] -= n
    return r


def verborgen(lv):
    """Unbekannte Felder: '?' im BILD und Truhen ohne UNTER. Rueckgabe [(Truhe oder '?', Zeile, Spalte)]"""
    return [(c, i, j) for i, z in enumerate(lv.bild) for j, c in enumerate(z) if c == "?" or (c.isdigit() and not lv.unter.get(c))]


def fuellen(lv, teil, seed):
    """Unbekannte Felder mit Farben belegen: zuerst, was den Kisten noch fehlt, dann in Streifen oder Flecken wie im restlichen Bild."""
    f = verborgen(lv)
    if not f: return lv
    rnd = random.Random(seed * 7 + 1); v = copy.deepcopy(lv); rest = rest_farben(lv, teil); topf = [c for c, n in rest.items() for _ in range(max(0, -n))]
    if len(topf) > len(f): topf = rnd.sample(topf, len(f))
    haeufig = [c for z in lv.bild for c in z if c in lv.farben] or list(lv.farben); frei = len(f) - len(topf)
    if any("?" in s for s in lv.sp):                         # sonst sind alle Kisten bekannt, der Rest ist wirklich leer
        while frei > 0:
            n = min(frei, rnd.randint(5, 25)); topf += [rnd.choice(haeufig)] * n; frei -= n
    art = rnd.randrange(3); zahl = {c: topf.count(c) for c in set(topf)}; folge = [c for c in rnd.sample(sorted(zahl), len(zahl)) for _ in range(zahl[c])]
    if art == 2:                                         # gemischt statt in Flaechen
        for _ in range(len(folge) // 3):
            a, b = rnd.randrange(len(folge)), rnd.randrange(len(folge)); folge[a], folge[b] = folge[b], folge[a]
    folge += ["."] * (len(f) - len(folge)); ort = sorted(f, key=lambda x: (x[0], x[1], x[2]) if art != 1 else (x[0], x[2], x[1])); wert = dict(zip(ort, folge))
    v.bild = ["".join(wert[("?", i, j)] if c == "?" else c for j, c in enumerate(z)) for i, z in enumerate(lv.bild)]
    for n in {x[0] for x in f if x[0] != "?"}: v.unter[n] = "".join(wert[x] for x in f if x[0] == n)
    return v


def variante(lv, teil, seed):
    """Fuellt alle '?' mit Kisten, die genau zu den uebrigen Bloecken passen."""
    lv = fuellen(lv, teil, seed); rnd = random.Random(seed); rest = rest_farben(lv, teil); alle = {}
    for k in lv.gruppen.values():
        for c, n in k: alle.setdefault(c, []).append(n)
    mitte = statistics.median([n for l in alle.values() for n in l]) if alle else 25; kisten = []
    for c, r in rest.items():
        if r <= 0: continue
        basis = statistics.median(alle[c]) if c in alle else mitte; n = max(1, int(r / basis + rnd.uniform(.25, .75)))
        g = [r // n + (1 if i < r % n else 0) for i in range(n)]
        for _ in range(n):
            a, b = rnd.randrange(n), rnd.randrange(n); d = rnd.randint(0, 3)
            if g[a] > d + 3 and a != b: g[a] -= d; g[b] += d
        kisten += [(c, x) for x in g]
    rnd.shuffle(kisten); v = copy.deepcopy(lv); paar = sum(len(k) > 1 for k in lv.gruppen.values()) / max(1, len(lv.gruppen)); hz = [0]

    def neu(k):
        hz[0] += 1; g = "v%d" % hz[0]; v.gruppen[g] = k; return g
    platz = [(s, i) for s, l in enumerate(lv.sp) for i, x in enumerate(l) if x == "?"]; fuell = {}
    for s, i in platz:                                      # feste Plaetze zuerst
        nr = lv.sp[s][:i].count("?"); fest = teil.get((s, nr))
        if (fest or i < len(lv.sp[s]) - 1) and kisten: fuell[(s, i)] = [neu((fest or []) + [kisten.pop()])]
        elif fest: fuell[(s, i)] = [neu(list(fest))]
        else: fuell[(s, i)] = []
    enden = [(s, i) for s, i in platz if i == len(lv.sp[s]) - 1]
    if enden:
        lang = {e: len(lv.spalten) and len([x for x in lv.spalten[e[0]][1].split("|")]) + len(fuell[e]) for e in enden}
        while kisten:
            if len(enden) > 1 and len(kisten) > 1 and LANG and rnd.random() < .06:      # Roehre in eine andere Spalte
                g = neu([kisten.pop(), kisten.pop()])
                for e in rnd.sample(enden, 2): fuell[e].append(g); lang[e] += 1
                continue
            e = min(enden, key=lambda e: lang[e] + rnd.uniform(0, 4)); n = 2 if rnd.random() < paar * .8 and len(kisten) > 1 else 1
            fuell[e].append(neu([kisten.pop() for _ in range(n)])); lang[e] += 1
    for s, l in enumerate(v.sp): v.sp[s] = [y for i, x in enumerate(l) for y in (fuell[(s, i)] if x == "?" else [x])]
    return v


def schnitte(lv, weg, sicht=3):
    """Stellen in der Zugfolge, an denen eine neue Kiste sichtbar wird; endet vor dem ersten verdeckten Zug."""
    r, ptr = [], [0] * len(lv.sp)
    def zahl(s): 
        l = lv.sp[s]; l = l[:l.index("?")] if "?" in l else l
        return sum(1 if sum(g in x for x in lv.sp) > 1 else len(lv.gruppen[g]) for g in l[ptr[s]:] if g in lv.gruppen)
    sicht_s = [min(sicht, zahl(s)) for s in range(len(lv.sp))]
    for i, g in enumerate(weg):
        if g not in lv.gruppen: break
        neu = False
        for s, l in enumerate(lv.sp):
            if g in l:
                vor = min(zahl(s), sicht_s[s]); ptr[s] = l.index(g) + 1
                if "?" in l and zahl(s) < vor: neu = True
        if neu: r.append(i + 1)
    return r


def planen(lv, teil, zeit=150, varianten=12, laut=True):
    """Rueckgabe (Zugfolge, Anteil Varianten mit Sieg, Quote der Zugfolge, vollstaendig?)"""
    ende = time.time() + zeit; bekannt = [g for g in lv.gruppen if any(g in s for s in lv.sp)]
    if not any("?" in s for s in lv.sp):
        if verborgen(lv):                                # Lage unter der Truhe unbekannt: Folge, die in vielen Varianten aufgeht
            ms = [Motor(fuellen(lv, teil, 100 + i), bekannt) for i in range(varianten)]; best = (0, 0, ()); kand = {}
            with ThreadPoolExecutor(KERNE) as ex:
                for l in ex.map(lambda m: [w for mo in (0, 2) for w in m.loesungen((), 1500, 60, mo, 60)[::10]], ms):
                    for w in l: kand[w] = 1
                for w in kand:
                    q = list(ex.map(lambda m: m.quote(w, 40), ms)); best = max(best, (sum(q) / len(q), sum(x >= .5 for x in q) / len(q), w))
                    if time.time() > ende: break
            for m in ms: m.ende()
            return best[2], best[1], best[0], True
        m = Motor(lv, bekannt); best = (0, ())
        for breite, je in ((1500, 60), (8000, 200), (30000, 600)):
            with_ = [(mo, m.loesungen((), breite, je, mo, 60)) for mo in range(6)]
            for _, l in with_:
                for w in l[::max(1, len(l) // 12)]:
                    if best[0] < 1 or m.quote(w, 60) == 1: best = max(best, (m.quote(w, 300 if m.quote(w, 60) > .9 else 60), w))
            if best[0] >= .97 or time.time() > ende: break
        m.ende(); return best[1], float(best[0] > 0), best[0], True
    ms = []
    for i in range(varianten):
        v = variante(lv, teil, 100 + i); ms.append(Motor(v, bekannt + [g for g in v.gruppen if g.startswith("v")]))
    with ThreadPoolExecutor(KERNE) as ex:
        # 1. jede Variante loesen, Anfaenge bis zur naechsten neuen Kiste sammeln
        def erst(m): return [w for mo in (0, 2) for w in m.loesungen((), 1500, 60, mo, 60)]
        kand = {}; anfang = {}
        for m, l in zip(ms, ex.map(erst, ms)):
            anfang[m] = l
            for w in {x[:n] for x in l for n in schnitte(lv, x)[:6 if LANG else 3]}: kand[w] = kand.get(w, 0) + 1
        for m in ms[:3]:                                    # falls kaum etwas aufgeht: sichere Erkundung
            for occ, su, w in m.erkunden(300, 20, 0)[-40:]:
                for n in schnitte(lv, w)[:1]: kand.setdefault(w[:n], 0)
        grob = sorted(kand, key=lambda w: (-kand[w], len(w))); kurz = [w for w in grob if len(schnitte(lv, w)) <= 1][:14]; auswahl = kurz + [w for w in grob if w not in kurz][:10]
        # 2. jeden Anfang gegen alle Varianten pruefen
        erg = []; spitze = 0
        def eine(m, w):                                     # erst bekannte Loesungen dieser Variante pruefen, nur sonst neu suchen
            b = 0; l = [x for x in anfang[m] if x[:len(w)] == w]
            for x in l[::max(1, len(l) // 4)][:4]:
                b = max(b, m.quote(x, 40))
                if b >= .9: return b
            return max(b, beste_quote(m, w, 350, (0, 2), 40, 5)[0])
        for w in auswahl:
            if erg and time.time() > ende: break
            top = max((e[0] for e in erg), default=0); lang = max((len(e[3]) for e in erg if e[0] >= .98), default=0)
            if lang and len(w) <= lang: continue             # kann die beste Folge nicht mehr verdraengen
            sicher = min(ms[0].quote(w, 60, 5), ms[1].quote(w, 60, 5))
            if sicher < .9: continue
            q = []
            for i in range(0, len(ms), KERNE * 2):          # abbrechen, sobald der Kandidat den besten nicht mehr einholen kann
                q += ex.map(lambda m: eine(m, w), ms[i:i + KERNE * 2])
                if (sum(q) + len(ms) - len(q)) / len(ms) < top - .05: break
            if len(q) < len(ms): continue
            erg.append((sum(q) / len(q), sum(x >= .5 for x in q) / len(q), sicher, w))
        # 3. Folge verlaengern, solange sie in fast allen Varianten offen bleibt (weniger Screenshots)
        def pruefe(w):
            sicher = min(ms[0].quote(w, 60, 5), ms[1].quote(w, 60, 5))
            if sicher < .95: return None
            q = [x[0] for x in ex.map(lambda m: beste_quote(m, w, 500, (0, 2), 30, 4), ms)]; return (sum(q) / len(q), sum(x >= .5 for x in q) / len(q), sicher, w)
        if erg:
            top = max(e[0] for e in erg); b = max((e for e in erg if e[0] >= top - .02), key=lambda e: (len(e[3]), e[0])); ende2 = max(ende, time.time() + zeit * .5)
            for _ in range(4 if LANG else 0):
                n = len(b[3]); f = {}
                for m in ms:
                    for mo in (0, 2):
                        for x in m.loesungen(b[3], 500, 60, mo, 30):
                            for i in [i for i in schnitte(lv, x) if i > n][:2]: f[x[:i]] = f.get(x[:i], 0) + 1
                neu = [r for r in (pruefe(w) for w in sorted(f, key=lambda w: -f[w])[:5] if time.time() < ende2) if r and r[0] >= top - .04]
                if not neu: break
                b = max(neu, key=lambda r: (r[0], len(r[3]))); erg = [b]
    for m in ms: m.ende()
    if not erg: return (), 0, 0, False
    top = max(e[0] for e in erg)
    # fast gleich gut: die laengste Folge (weniger Screenshots)
    e = max((e for e in erg if e[0] >= top - (.05 if LANG else .02)), key=lambda e: (len(e[3]), e[0]))
    return e[3], e[1], e[2], False


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("level")
    a.add_argument("--stand"); a.add_argument("--bild", help="neuer Screenshot: Stand wird selbst ausgelesen und geprueft"); a.add_argument("--gespielt"); a.add_argument("--wartend"); a.add_argument("--schloss-offen", action="store_true"); a.add_argument("--truhe-zaehler", help="abgelesene Zahl auf der Truhe, z. B. 1=158"); a.add_argument("--zeit", type=float, default=60); a.add_argument("--varianten", type=int, default=12)
    a.add_argument("--lang", action="store_true", help="laengere Zugfolgen, weniger Screenshots, etwas weniger sicher")
    global LANG
    o = a.parse_args(); LANG = o.lang; lv = K.Level(o.level); teil = teilweise(lv, o.level)
    if o.bild:
        o.stand = o.stand or os.path.splitext(o.level)[0] + "_stand.txt"
        K.stand_lesen(argparse.Namespace(start=o.level, bild=o.bild, aus=o.stand)); K.ansicht(lv, o.bild, o.stand, os.path.splitext(o.level)[0] + "_ansicht.png")
    start = copy.deepcopy(lv); K.anwenden(lv, o)
    if o.stand and not K.stand_pruefen(start, lv): sys.exit("Erst den Stand korrigieren (%s), dann ohne --bild mit --stand wiederholen." % o.stand)
    if o.schloss_offen: lv.sp = [[x for x in l if x != "SCHLOSS"] for l in lv.sp]
    if not lv.bild: sys.exit("Kein BILD in der Datei.")
    r = rest_farben(lv, teil); offen = any("?" in s for s in lv.sp)
    unklar = len(verborgen(lv))
    if -sum(n for n in r.values() if n < 0) > unklar or (not offen and (any(n > 0 for n in r.values()) or not unklar and any(r.values()))): K.bilanz(lv); sys.exit("Erst Bild und Kisten korrigieren.")
    if unklar: print("HINWEIS: %d Felder sind unbekannt (Truhe ohne UNTER oder '?'). Sie werden je Variante anders belegt." % unklar)
    weg, anteil, q, voll = planen(lv, teil, o.zeit, o.varianten); lv = fuellen(lv, teil, 100)
    if not weg: print("KEIN WEG GEFUNDEN. Bild und Kisten pruefen, sonst Neustart."); sys.exit(2)
    print("VOLLSTÄNDIGE LÖSUNG\n" if voll else "PLAN BIS ZUR NÄCHSTEN NEUEN KISTE\n"); K.tabelle(K.Spiel(lv), weg, 60, 0 if voll else 5)
    if voll: print("\nErfolgsquote bis zum Sieg: %d %% der simulierten Durchläufe." % round(q * 100))
    else:
        print("\nDiese Züge gehen in %d %% der Durchläufe auf. In %d %% der %d Varianten für die verdeckten Kisten ist der Sieg danach noch gut erreichbar." % (round(q * 100), round(anteil * 100), o.varianten))
        print("Danach Screenshot schicken.")
    print("Zugfolge für die Level-Datei: " + " ".join(lv.gespielt + list(weg)))


if __name__ == "__main__":
    main()
