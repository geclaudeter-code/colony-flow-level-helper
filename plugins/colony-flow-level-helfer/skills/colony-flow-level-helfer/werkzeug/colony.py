#!/usr/bin/env python3
"""Colony Flow! - Level-Werkzeug. Braucht nur Python 3, numpy und Pillow.

  python3 colony.py lesen BILD level.txt              Startbild auslesen, Level-Datei anlegen
  python3 colony.py lesen BILD stand.txt --start level.txt   spaeteren Stand auslesen
  python3 colony.py pruefen level.txt                 Stimmen Bild und Kisten zusammen?
  python3 colony.py loesen level.txt                  Zugfolge rechnen, fertige Tabelle ausgeben
  python3 colony.py loesen level.txt --stand stand.txt --gespielt "2.1 1.1" --wartend "Gelb 5 + Rot 0"
  python3 colony.py loesung level.txt                 gespeicherte Loesung als Tabelle ausgeben

Aufbau der Level-Datei: siehe level/VORLAGE.txt
"""
import argparse, heapq, os, random, re, sys, time, warnings
from collections import deque
import numpy as np
from PIL import Image, ImageDraw
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ---------------------------------------------------------------- Bild auslesen
BG = np.array([242, 231, 216], dtype=float)
BG_TOL, MERGE_TOL, SAMPLE_Y, SMALL, SMALL_TOL = 16, 22, 0.45, 8, 16
WOOD = np.array([160, 117, 76], dtype=float)
WOOD_TOL = 32
PALETTE = {
    "Blau": (75, 135, 225), "Himmelblau": (110, 205, 245), "Hellcyan": (207, 247, 252),
    "Mint": (184, 250, 230), "Weiß": (238, 242, 245), "Gelb": (250, 215, 80),
    "Hellorange": (244, 192, 77), "Dunkelorange": (240, 158, 72), "Schwarz": (92, 79, 100),
    "Hellgrün": (136, 177, 113), "Grün": (90, 175, 90), "Dunkelgrün": (70, 136, 95),
    "Tannengrün": (45, 98, 58), "Rot": (188, 67, 77), "Dunkelrot": (161, 61, 70),
    "Hellrot": (232, 105, 110), "Braun": (207, 136, 87), "Terrakotta": (202, 110, 101),
    "Blauviolett": (100, 95, 199), "Dunkellila": (113, 69, 149), "Lila": (155, 60, 163),
    "Pink": (240, 130, 190), "Limette": (196, 234, 117), "Blassgelb": (250, 232, 160),
}

def near_bg(rgb):
    return np.abs(rgb - BG).max(axis=-1) <= BG_TOL


def is_empty(rgb):
    """Brett-Hintergrund oder Schatten: warm, kaum gesaettigt, hell."""
    rgb = np.asarray(rgb, float)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    warm_grey = (r >= g - 4) & (g >= b - 4) & (r - b < 45) & (r > 170)
    return near_bg(rgb) | warm_grey


def find_panel(a):
    """Innere helle Bildflaeche (Brett) im oberen Bildschirmteil finden."""
    h, w, _ = a.shape
    m = near_bg(a.astype(float))
    m[int(h * 0.52):] = False          # Tray, Warteplaetze, Werbung ausschliessen
    rm = m.sum(1)
    rows = np.where(rm >= 0.25 * rm.max())[0]
    y0, y1 = rows.min(), rows.max()
    cm = m[y0:y1 + 1].sum(0)
    cols = np.where(cm >= 0.15 * cm.max())[0]
    return cols.min(), y0, cols.max(), y1


def estimate_pitch(sub, lo=12, hi=60):
    g = np.abs(np.diff(sub.astype(float).mean(2), axis=1)).sum(0)
    g = g - g.mean()
    ac = np.correlate(g, g, "full")[len(g) - 1:]
    hi = min(hi, len(ac) - 1)
    return lo + int(np.argmax(ac[lo:hi]))


def refine_pitch(sub, p0):
    g = np.abs(np.diff(sub.astype(float).mean(2), axis=1)).sum(0)
    best = None
    for p in np.arange(p0 - 1.5, p0 + 1.5, 0.05):
        for ph in np.arange(0, p, 0.5):
            idx = np.arange(ph, len(g), p).astype(int)
            idx = idx[idx < len(g)]
            s = g[idx].mean()
            if best is None or s > best[0]:
                best = (s, p, ph)
    return best[1], best[2]



def bild_zerlegen(args):
    """Findet Raster und Farben. Rueckgabe: Farbnummern, leer, Truhe, Farbwerte, Raster."""
    a = np.asarray(Image.open(args.bild).convert("RGB"))
    px0, py0, px1, py1 = find_panel(a)
    panel = a[py0:py1, px0:px1]
    content = ~is_empty(panel.astype(float))
    # Rand der Flaeche (Rahmen-Schatten) ignorieren
    mg = 6
    content[:mg] = content[-mg:] = False
    content[:, :mg] = content[:, -mg:] = False
    ys, xs = np.where(content)
    if len(xs) == 0:
        raise SystemExit("Keine Bloecke gefunden. Ist das ein Screenshot vom Spielfeld?")
    # Ameisen neben dem Bild ignorieren: nur Spalten/Zeilen mit nennenswertem Inhalt
    cc_ = content.sum(0); rc_ = content.sum(1)
    xs = np.where(cc_ >= 0.12 * cc_.max())[0]; ys = np.where(rc_ >= 0.03 * rc_.max())[0]
    bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()

    strip = panel[by0:by1, bx0:bx1]

    def best_pitch(st, lo=12, hi=60):
        """Feldgroesse entlang der x-Achse von st (mit Schutz vor Oberschwingungen)."""
        p0 = estimate_pitch(st, lo, hi)
        p, ph = refine_pitch(st, p0)
        if p / 2 >= max(10, lo):
            g = np.abs(np.diff(st.astype(float).mean(2), axis=1)).sum(0)
            def score(pp, phh):
                return g[np.arange(phh, len(g), pp).astype(int)].mean()
            ph2, p2 = refine_pitch(st, p / 2)[::-1]
            if score(p2, ph2) >= 0.8 * score(p, ph):
                p, ph = p2, ph2
        return p, ph

    # Die Bloecke sind schraeg von oben gezeichnet: Feldhoehe (pitchy) ist
    # deutlich kleiner als Feldbreite (pitch). Beide getrennt bestimmen!
    if args.grid:
        g_ = [float(v) for v in args.grid.split(",")]
        gx0, gy0, pitch = g_[:3]
        pitchy = g_[3] if len(g_) > 3 else best_pitch(strip.transpose(1, 0, 2), int(0.7 * pitch), int(1.1 * pitch) + 1)[0]
    else:
        pitch, phx = best_pitch(strip)
        pitchy = best_pitch(strip.transpose(1, 0, 2), int(0.7 * pitch), int(1.1 * pitch) + 1)[0]
        # y-Phase: dunkle Fugen unter den Seitenflaechen der Bloecke = Zeilengrenzen
        lum = strip.astype(float).mean(2)
        filled = ~is_empty(strip.astype(float))
        prof = np.where(filled, lum, np.nan)
        with np.errstate(all="ignore"):
            prof = np.nanmean(prof, 1)
        prof = np.nan_to_num(prof, nan=np.nanmax(prof))
        cand = []
        for ph in np.arange(0, pitchy, 0.5):
            idx = np.arange(ph, len(prof), pitchy).astype(int)
            cand.append((prof[idx].mean(), ph))
        phy = min(cand)[1]
        gx0 = px0 + bx0 + phx
        gy0 = py0 + by0 + phy
        # Rasterursprung auf die Inhaltskante zurueckschieben
        gx0 -= np.floor((gx0 - (px0 + bx0)) / pitch + 0.5) * pitch
        gy0 -= np.floor((gy0 - (py0 + by0)) / pitchy + 0.5) * pitchy
    # Feldfarben
    r = max(2, int(min(pitch, pitchy) * 0.18))

    def dims(ox, oy):
        c = int(round((px0 + bx1 - ox) / pitch))
        # unten liegt der Schatten der letzten Reihe -> abrunden
        rr = int(np.floor((py0 + by1 - oy) / pitchy + 0.25))
        return c, rr

    # Rasterphase nachjustieren: Messfelder sollen auf einfarbigen Blockflaechen liegen
    # (sonst landen Messpunkte auf Kanten zwischen zwei Bloecken -> falsche Farben/Luecken)
    if not args.exakt:
        A = a.astype(float)
        S1 = np.pad(A, ((1, 0), (1, 0), (0, 0))).cumsum(0).cumsum(1)
        S2 = np.pad(A * A, ((1, 0), (1, 0), (0, 0))).cumsum(0).cumsum(1)
        H, W = A.shape[:2]

        def stats(ox, oy, cc, rr):
            jj, ii = np.meshgrid(np.arange(cc), np.arange(rr))
            cx = (ox + (jj + 0.5) * pitch).astype(int)
            cy = (oy + (ii + SAMPLE_Y) * pitchy).astype(int)
            x0_ = np.clip(cx - r, 0, W); x1_ = np.clip(cx + r, 0, W)
            y0_ = np.clip(cy - r, 0, H); y1_ = np.clip(cy + r, 0, H)
            n = np.maximum((x1_ - x0_) * (y1_ - y0_), 1)[..., None]
            def box(Sx):
                return Sx[y1_, x1_] - Sx[y0_, x1_] - Sx[y1_, x0_] + Sx[y0_, x0_]
            m = box(S1) / n
            v = box(S2) / n - m * m
            sd = np.sqrt(np.maximum(v, 0)).max(-1)
            filled = ~is_empty(m)
            return sd, filled

        c0, r0 = dims(gx0, gy0)
        sd0, f0 = stats(gx0, gy0, c0, r0)
        base = float(sd0[f0].mean()) if f0.any() else 1e9
        cands = []
        lim = pitchy * 0.3
        for dy in np.arange(-lim, lim + 0.01, 1.0):
            for dx in np.arange(-lim, lim + 0.01, 1.0):
                ox, oy = gx0 + dx, gy0 + dy
                if dims(ox, oy) != (c0, r0):
                    continue
                sd, filled = stats(ox, oy, c0, r0)
                if filled.sum() < 0.97 * f0.sum():
                    continue
                cands.append((float(sd[filled].mean()), dx, dy))
        if cands:
            sc, dx, dy = min(cands, key=lambda c: (c[0], abs(c[1]) + abs(c[2])))
            if sc < 0.85 * base:          # nur bei deutlicher Verbesserung verschieben
                gx0 += dx
                gy0 += dy

    cols, rows = dims(gx0, gy0)

    def sample(ox, oy, sy):
        cells = np.zeros((rows, cols, 3))
        empty = np.zeros((rows, cols), bool)
        for i in range(rows):
            for j in range(cols):
                cx = int(ox + (j + 0.5) * pitch)
                cy = int(oy + (i + sy) * pitchy)
                patch = a[cy - r: cy + r, cx - r: cx + r].reshape(-1, 3).astype(float)
                c = np.median(patch, 0) if patch.size else BG
                cells[i, j] = c
                empty[i, j] = bool(is_empty(c))
        return cells, empty

    sy = SAMPLE_Y
    cells, empty = sample(gx0, gy0, sy)

    # Seitenflaechen entfernen: dunklere Kopie des Blocks darueber, darunter leer
    front = np.zeros_like(empty)
    for i in range(1, rows):
        for j in range(cols):
            if empty[i, j] or empty[i - 1, j]:
                continue
            below_empty = i == rows - 1 or empty[i + 1, j]
            if not below_empty:
                continue
            ratio = (cells[i, j] + 1) / (cells[i - 1, j] + 1)
            if ratio.min() >= 0.55 and ratio.max() <= 0.98 and ratio.mean() <= 0.88:
                front[i, j] = True
    empty |= front

    # Farbtoene clustern (gierig, dann Mittelwerte nachziehen)
    centers = []
    labels = -np.ones((rows, cols), int)
    for _ in range(3):
        if centers:
            C = np.array(centers)
        for i in range(rows):
            for j in range(cols):
                if empty[i, j]:
                    continue
                c = cells[i, j]
                if centers:
                    d = np.abs(C - c).max(1)
                    k = int(d.argmin())
                    if d[k] <= MERGE_TOL:
                        labels[i, j] = k
                        continue
                centers.append(c.copy())
                C = np.array(centers)
                labels[i, j] = len(centers) - 1
        new = []
        remap = {}
        for k in range(len(centers)):
            m = labels == k
            if m.any():
                remap[k] = len(new)
                new.append(cells[m].mean(0))
        labels = np.vectorize(lambda v: remap.get(v, -1))(labels)
        centers = new

    # Randzeilen/-spalten entfernen, die nur aus Schatten-Clustern bestehen
    def only_here(sel):
        lab = labels[sel]
        lab = lab[lab >= 0]
        if len(lab) == 0:
            return True
        own = [k for k in set(lab.tolist()) if (labels == k).sum() == (lab == k).sum()]
        return np.isin(lab, own).mean() > 0.5
    changed = True
    while changed and rows > 2 and cols > 2:
        changed = False
        for side in ("bottom", "top", "left", "right"):
            sel = {"bottom": (slice(rows - 1, rows), slice(None)), "top": (slice(0, 1), slice(None)),
                   "left": (slice(None), slice(0, 1)), "right": (slice(None), slice(cols - 1, cols))}[side]
            if only_here(sel):
                if side == "bottom":
                    rows -= 1
                elif side == "top":
                    gy0 += pitchy; rows -= 1
                elif side == "left":
                    gx0 += pitch; cols -= 1
                else:
                    cols -= 1
                rs = slice(1, None) if side == "top" else slice(0, rows)
                cs = slice(1, None) if side == "left" else slice(0, cols)
                if side in ("top", "bottom"):
                    labels, empty, cells = labels[rs][:rows], empty[rs][:rows], cells[rs][:rows]
                else:
                    labels, empty, cells = labels[:, cs][:, :cols], empty[:, cs][:, :cols], cells[:, cs][:, :cols]
                changed = True
                break
    used = sorted(set(labels[labels >= 0].tolist()))
    remap = {k: n for n, k in enumerate(used)}
    centers = [centers[k] for k in used]
    labels = np.vectorize(lambda v: remap.get(v, -1))(labels)

    # Kleine Cluster (Kanten, Schattierung, Ameisen) dem naechsten grossen Ton zuordnen
    sizes = np.array([(labels == k).sum() for k in range(len(centers))])
    big = [k for k in range(len(centers)) if sizes[k] >= SMALL]
    if big:
        Cb = np.array([centers[k] for k in big])
        for k in range(len(centers)):
            if sizes[k] < SMALL:
                d = np.abs(Cb - centers[k]).max(1)
                if d.min() <= SMALL_TOL:
                    labels[labels == k] = big[int(d.argmin())]
    used = sorted(set(labels[labels >= 0].tolist()))
    remap = {k: n for n, k in enumerate(used)}
    centers = [np.mean(cells[labels == k], 0) for k in used]
    labels = np.vectorize(lambda v: remap.get(v, -1))(labels)

    # Truhe erkennen: Rechteck aus Holz-Feldern. Truhenfelder sind Hindernis
    # (nicht leer, nicht offen) und werden NICHT als Bloecke gezaehlt.
    chest = np.zeros((rows, cols), bool)
    if args.truhe:
        for part in args.truhe.split(";"):
            z1, s1, z2, s2 = [int(v) for v in part.split(",")]
            chest[z1 - 1:z2, s1 - 1:s2] = True
    else:
        wood = (~empty) & (np.abs(cells - WOOD).max(-1) <= WOOD_TOL)
        seen = np.zeros_like(wood)
        for i0 in range(rows):
            for j0 in range(cols):
                if not wood[i0, j0] or seen[i0, j0]:
                    continue
                comp = []
                q = deque([(i0, j0)]); seen[i0, j0] = True
                while q:
                    i, j = q.popleft(); comp.append((i, j))
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            ni, nj = i + di, j + dj
                            if 0 <= ni < rows and 0 <= nj < cols and wood[ni, nj] and not seen[ni, nj]:
                                seen[ni, nj] = True; q.append((ni, nj))
                ii = [c[0] for c in comp]; jj = [c[1] for c in comp]
                h_ = max(ii) - min(ii) + 1; w_ = max(jj) - min(jj) + 1
                if len(comp) >= 3 and h_ >= 2 and w_ >= 2 and len(comp) >= 0.3 * h_ * w_:
                    t, b_, l_, rt = min(ii), max(ii), min(jj), max(jj)

                    def frame(c):
                        # Holz oder dunkler Truhenrahmen (braun: Rot > Blau, dunkel)
                        return (not is_empty(c)) and (np.abs(c - WOOD).max() <= WOOD_TOL
                                                       or (c[0] - c[2] >= 10 and c.mean() < 140))
                    grown = True
                    while grown:
                        grown = False
                        if b_ + 1 < rows and all(frame(cells[b_ + 1, j]) for j in range(l_, rt + 1)):
                            b_ += 1; grown = True
                        if t - 1 >= 0 and all(frame(cells[t - 1, j]) for j in range(l_, rt + 1)):
                            t -= 1; grown = True
                        if l_ - 1 >= 0 and all(frame(cells[i, l_ - 1]) for i in range(t, b_ + 1)):
                            l_ -= 1; grown = True
                        if rt + 1 < cols and all(frame(cells[i, rt + 1]) for i in range(t, b_ + 1)):
                            rt += 1; grown = True
                    chest[t:b_ + 1, l_:rt + 1] = True
    labels[chest] = -1
    empty[chest] = False
    if chest.any():
        used = sorted(set(labels[labels >= 0].tolist()))
        remap = {k: n for n, k in enumerate(used)}
        centers = [np.mean(cells[labels == k], 0) for k in used]
        labels = np.vectorize(lambda v: remap.get(v, -1))(labels)

    return labels, empty, chest, centers, (gx0, gy0, pitch, pitchy), a.shape[1]


BUCHSTABEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def norm(t):
    t = t.strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", t)


def cmd_lesen(o):
    if o.start:
        return stand_lesen(o)
    ns = argparse.Namespace(bild=o.bild, grid=o.raster, exakt=False, truhe=o.truhe)
    labels, empty, chest, centers, g, breite = bild_zerlegen(ns)
    rows, cols = labels.shape
    gross = [k for k in range(len(centers)) if (labels == k).sum() >= 1]
    gross.sort(key=lambda k: -(labels == k).sum())
    names, used, pal = {}, set(), list(PALETTE.items())
    for k in gross:                                  # naechster freier Farbname
        for n, _ in sorted(pal, key=lambda e: np.abs(np.array(e[1], float) - centers[k]).max()):
            if n not in used:
                names[k] = n; used.add(n); break
    if len(gross) > 26:
        sys.exit("Mehr als 26 Farben erkannt: Raster falsch. Mit --raster X0,Y0,BREITE,HOEHE neu versuchen.")
    nr = {k: i for i, k in enumerate(gross)}
    grid = [["." if empty[i, j] else "1" if chest[i, j] else BUCHSTABEN[nr[labels[i, j]]] if labels[i, j] >= 0 else "?"
             for j in range(cols)] for i in range(rows)]
    out = ["LEVEL ?", "STATUS offen", "RASTER %.1f %.1f %.2f %.2f %d" % (g + (breite,))]
    out += ["TON %s %d %d %d" % ((BUCHSTABEN[nr[k]],) + tuple(int(v) for v in centers[k])) for k in gross] + ["", "FARBEN"]
    for k in gross:
        out.append("%s = %s" % (BUCHSTABEN[nr[k]], names[k]))
    out += ["", "KISTEN", "Sp1: ?", "Sp2: ?", "Sp3: ?", "Sp4: ?", "Sp5: ?", "", "BILD"] + ["".join(z) for z in grid]
    if os.path.exists(o.aus) and not o.ueberschreiben:
        sys.exit("%s gibt es schon. Anderen Namen nehmen oder --ueberschreiben." % o.aus)
    open(o.aus, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("Gespeichert: %s (%d Zeilen x %d Spalten)\n" % (o.aus, rows, cols))
    print("Farbe | Name (geraten) | RGB | Bloecke")
    for k in gross:
        n = int((labels == k).sum())
        print("%s | %s | %s | %d%s" % (BUCHSTABEN[nr[k]], names[k], tuple(int(v) for v in centers[k]), n,
                                      "   <- selten: im Bild pruefen (Schluessel? Ameise?)" if n < 5 else ""))
    if chest.any():
        print("\nTruhe erkannt (Felder '1'). Bitte Zeile ergaenzen: TRUHE 1 = FARBE ZAHL")
    offen, st = set(), [(-1, -1)]
    while st:
        i, j = st.pop()
        for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if -1 <= a <= rows and -1 <= b <= cols and (a, b) not in offen and (not (0 <= a < rows and 0 <= b < cols) or grid[a][b] == "."):
                offen.add((a, b)); st.append((a, b))
    luecken = [(i + 1, j + 1) for i in range(rows) for j in range(cols) if grid[i][j] == "." and (i, j) not in offen]
    if luecken:
        print("\nACHTUNG: leere Felder mitten im Bild (Zeile, Spalte): " + ", ".join(map(str, luecken[:20])))
        print("Beim Schluessel richtig. Sonst im Kontrollbild nachsehen und die fehlende Farbe eintragen.")
    print("\nJETZT: 1. Kontrollbild ansehen  2. Farbnamen anpassen  3. KISTEN eintragen  4. pruefen")
    kontrollbild(o.bild, grid, g, os.path.splitext(o.aus)[0] + "_kontrolle.png")


def kontrollbild(bild, grid, g, ziel):
    x0, y0, b, h = g
    im = Image.open(bild).convert("RGB"); d = ImageDraw.Draw(im)
    for i, z in enumerate(grid):
        for j, c in enumerate(z):
            if c != ".":
                x, y = x0 + j * b, y0 + i * h
                d.rectangle([x, y, x + b, y + h], outline=(0, 0, 0)); d.text((x + b * .3, y + h * .1), c, fill=(0, 0, 0))
    im = im.crop((int(max(0, x0 - 20)), int(max(0, y0 - 20)), int(x0 + len(grid[0]) * b + 20), int(y0 + len(grid) * h + 20)))
    im.save(ziel); print("Kontrollbild: " + ziel)


def stand_lesen(o):
    """Spaeteren Stand lesen. Farbe und Lage jedes Blocks sind bekannt, nur 'noch da?' wird geprueft."""
    lv = Level(o.start)
    if not lv.raster:
        sys.exit("In %s fehlt die Zeile RASTER." % o.start)
    f = np.asarray(Image.open(o.bild).convert("RGB")).astype(float)
    x0, y0, b, h, breite = lv.raster; k = f.shape[1] / breite; r = max(1, round(2 * k))

    def probe(x, y):
        x, y = int(round(x * k)), int(round(y * k))
        return np.median(f[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1].reshape(-1, 3), 0)
    R, C = lv.R, lv.C
    s = np.array([[probe(x0 + (j + .42) * b, y0 + (i + .55) * h) for j in range(C)] for i in range(R)])
    rand = [probe(x0 - .8 * b, y0 + i * h) for i in range(R)] + [probe(x0 + (C + .8) * b, y0 + i * h) for i in range(R)]
    bg = np.median(np.array(rand), 0)
    d = np.abs(s - bg).max(2); span = np.percentile(d, 95)
    alt = np.array([[BUCHSTABEN.find(c) for c in z] for z in lv.bild])
    ref = np.full((26, 3), -999.)
    for c in range(26):
        S = s[(alt == c) & (d > span * .12)]
        if len(S):
            nah = [(np.abs(S - q).max(1) <= max(2, span * .06)).sum() for q in S]
            ref[c] = np.median(S[np.abs(S - S[int(np.argmax(nah))]).max(1) <= max(2, span * .06)], 0)
    for c, t in lv.ton.items():                       # Farbe aus dem Startbild gilt, sonst taeuscht eine fast leere Farbe
        if np.abs(ref[c] - np.array(t)).max() > 30: ref[c] = -999.
    for c in range(26):                               # Schatten auf dem Hintergrund ist keine Blockfarbe
        t = float((ref[c] @ bg) / (bg @ bg))
        if .6 < t < .99 and np.abs(ref[c] - t * bg).max() <= 8: ref[c] = -999.
    own = np.where(alt >= 0, np.abs(s - ref[np.maximum(alt, 0)]).max(2), 999)
    da = (own <= max(4, span * .09)) & (own < d)
    neu = [[c if (c in "123456789*?" or (alt[i, j] >= 0 and da[i, j])) else "." for j, c in enumerate(z)] for i, z in enumerate(lv.bild)]
    open(o.aus, "w", encoding="utf-8").write("BILD\n" + "\n".join("".join(z) for z in neu) + "\n")
    print("Gespeichert: %s\nNoch im Bild:" % o.aus)
    for c, n in lv.farben.items():
        print("  %s %d" % (n, sum(z.count(c) for z in neu)))
    print("Diese Zahlen muessen zu den restlichen Kisten passen. 'loesen' prueft das.")


def ansicht(lv, bild, stand, ziel):
    """Ein einziges Pruefbild: links das Pixelbild mit den erkannten Buchstaben, rechts der Bereich mit Warteplaetzen und Kisten."""
    im = Image.open(bild).convert("RGB"); x0, y0, b, h, breite = lv.raster; k = im.width / breite; x0, y0, b, h = x0 * k, y0 * k, b * k, h * k
    grid = [z.strip() for z in open(stand, encoding="utf-8") if z.strip() and z.strip() != "BILD"]
    l = im.crop((int(x0 - b), int(y0 - h), int(x0 + (lv.C + 1) * b), int(y0 + (lv.R + 1) * h))); f = 1100 / l.height; l = l.resize((int(l.width * f), 1100)); d = ImageDraw.Draw(l)
    for i, z in enumerate(grid):
        for j, c in enumerate(z):
            if c != ".": d.text(((j + 1.3) * b * f, (i + 1.1) * h * f), c, fill=(0, 0, 0), stroke_width=1, stroke_fill=(255, 255, 255))
    u = im.crop((0, int(y0 + (lv.R + 1) * h), im.width, im.height)); u = u.resize((int(u.width * 1100 / u.height), 1100))
    a = Image.new("RGB", (l.width + u.width + 10, 1100)); a.paste(l, (0, 0)); a.paste(u, (l.width + 10, 0)); a.save(ziel); print("Pruefbild: " + ziel)


def stand_pruefen(start, lv):
    """Je Farbe gilt: Start - gespielte Kisten + wartender Rest = Stand. Findet Lesefehler, auch wenn noch Kisten verdeckt sind."""
    weg = {n for n in lv.truhen if any(n in z for z in start.bild) and not any(n in z for z in lv.bild)}; fehler = []
    if any(not start.unter.get(n) for n in weg):
        print("Pruefung der Blockzahlen nicht moeglich: Truhe offen, ihr Inhalt (UNTER) ist nicht eingetragen."); return True
    for c, n in lv.farben.items():
        soll = sum(z.count(c) for z in start.bild) + sum(start.unter[t].count(c) for t in weg) - sum(x for g in lv.gespielt for f, x in start.gruppen[g] if f == c) + sum(x for k in lv.wartend for f, x in k if f == c)
        ist = sum(z.count(c) for z in lv.bild)
        if soll != ist: fehler.append("%s (%s): gelesen %d, muesste %d sein" % (n, c, ist, soll))
    print("STAND PASST: alle Farben stimmen mit den gespielten Kisten ueberein." if not fehler else "STAND PASST NICHT:\n  " + "\n  ".join(fehler) + "\nUrsache: Stand falsch gelesen, --gespielt/--wartend unvollstaendig, oder es lief noch eine Ameise.")
    return not fehler


# ---------------------------------------------------------------- Level-Datei
class Level:
    def __init__(self, pfad):
        self.farben, self.spalten, self.bild, self.truhen, self.ton = {}, [], [], {}, {}
        self.raster, self.nummer, self.status, self.loesung, self.hinweise = None, "?", "offen", [], []
        self.unter = {}                                  # Truhen-Nummer -> Farben unter der Truhe, zeilenweise
        teil = None
        for nr, z in enumerate(open(pfad, encoding="utf-8"), 1):
            z = z.rstrip("\r\n"); t = z.strip()
            if not t or t.startswith("//"):
                continue
            w = t.split()[0].upper()
            if re.match(r"^(LEVEL |STATUS |RASTER |TON [A-Z] |TRUHE \d+ *=)", t) and teil != "BILD":
                rest = t[len(w):].strip()
                if w == "LEVEL": self.nummer = rest
                elif w == "STATUS": self.status = rest
                elif w == "TON": self.ton[BUCHSTABEN.find(rest[0])] = [float(v) for v in rest.split()[1:]]
                elif w == "RASTER": self.raster = [float(v) for v in rest.split()]
                else: self.truhen[rest.split("=")[0].strip()] = rest.split("=")[1].strip()
                continue
            if t.upper() in ("FARBEN", "KISTEN", "BILD", "LOESUNG", "LÖSUNG", "HINWEISE", "UNTER"):
                teil = t.upper().replace("Ö", "OE"); continue
            if teil == "FARBEN":
                a, b = t.split("=", 1); self.farben[a.strip()] = b.strip()
            elif teil == "KISTEN":
                self.spalten.append((nr, t.split(":", 1)[1] if ":" in t else t))
            elif teil == "BILD": self.bild.append(t)
            elif teil == "UNTER":
                a, b = t.split(":", 1); self.unter[a.strip()] = self.unter.get(a.strip(), "") + b.replace(" ", "")
            elif teil == "LOESUNG": self.loesung += t.replace(",", " ").split()
            elif teil == "HINWEISE": self.hinweise.append(t)
            else: sys.exit("Zeile %d nicht verstanden: %s\nJede Level-Datei folgt dem Muster in level/VORLAGE.txt." % (nr, t))
        self.R = len(self.bild); self.C = max((len(z) for z in self.bild), default=0)
        for i, z in enumerate(self.bild):
            if len(z) != self.C: sys.exit("BILD Zeile %d hat %d statt %d Zeichen." % (i + 1, len(z), self.C))
        self.namen = {norm(n): c for c, n in self.farben.items()}
        self._kisten()

    def farbe(self, n, wo):
        if n.strip() in self.farben: return n.strip()
        c = self.namen.get(norm(n))
        if c is None: sys.exit("%s: Farbe '%s' steht nicht unter FARBEN (%s)." % (wo, n.strip(), ", ".join(self.farben.values())))
        return c

    def gruppe_lesen(self, t, wo):
        k = []
        for p in t.split("+"):
            m = re.match(r"^\s*(.+?)\s+(\d+)\s*$", p)
            if not m: return None                     # Farbe oder Zahl unbekannt
            k.append((self.farbe(m.group(1), wo), int(m.group(2))))
        return k

    def _kisten(self):
        """gruppen[id] = [(Farbe, Zahl), ...]; spalte = Liste aus id, 'SCHLOSS' oder '?'."""
        self.gruppen, self.sp, self.staemme, geteilt = {}, [], [], {}
        for s, (nr, t) in enumerate(self.spalten, 1):
            liste, i = [], 0
            for p in t.split("|"):
                p = p.strip()
                if not p: continue
                if norm(p) == "schloss": liste.append("SCHLOSS"); continue
                m = re.match(r"^STAMM\s+(.+?)\s+(\d+)$", p, re.I)
                if m:
                    f = -1 if norm(m.group(1)) == "alle" else BUCHSTABEN.index(self.farbe(m.group(1), "Sp%d" % s))
                    liste.append("STAMM%d" % len(self.staemme)); self.staemme.append((f, int(m.group(2)))); continue
                i += 1; tag = None
                m = re.match(r"^#(\w+)\s+(.*)$", p)
                if m: tag, p = m.group(1), m.group(2)
                if tag in geteilt: liste.append(geteilt[tag]); continue
                k = None if p == "?" else self.gruppe_lesen(p, "Sp%d" % s)
                if k is None: liste.append("?"); continue
                g = "%d.%d" % (s, i); self.gruppen[g] = k; liste.append(g)
                if tag: geteilt[tag] = g
            self.sp.append(liste)

    def text(self, g):
        return " + ".join("%s %d" % (self.farben[c], n) for c, n in self.gruppen[g])


def truhen_stand(lv, neu, zaehler=None):
    """Truhenzaehler vom Start auf den Stand umrechnen: Start minus Bloecke, die seitdem in der Farbe der Truhe verschwunden sind.
    zaehler = abgelesene Zahlen, z. B. "1=158" (mehrere mit Komma). Sie haben Vorrang."""
    gelesen = {}
    for x in (zaehler or "").split(","):
        if x.strip():
            m = re.fullmatch(r"\s*(\d)\s*=\s*(\d+)\s*", x)
            if not m or m[1] not in lv.truhen: sys.exit("--truhe-zaehler nicht verstanden: '%s'. Beispiel: 1=158" % x.strip())
            gelesen[m[1]] = int(m[2])
    da = lambda b, n: any(n in z for z in b)
    offen = [n for n in lv.truhen if da(lv.bild, n) and not da(neu, n)]      # seit dem Start geoeffnet: ihr Inhalt zaehlt mit
    for n, t in list(lv.truhen.items()):
        if not da(neu, n): continue
        f, zahl = t.rsplit(None, 1); farben = list(lv.farben) if norm(f) == "alle" else [lv.farbe(f, "TRUHE")]
        alt = sum(z.count(c) for z in lv.bild for c in farben) + sum(u.count(c) for m in offen for u in [lv.unter.get(m, lv.unter.get(int(m), ""))] for c in farben)
        rest = int(zahl) - (alt - sum(z.count(c) for z in neu for c in farben)); wert = gelesen.get(n, rest)
        if n not in gelesen and rest <= 0: sys.exit("Truhe %s muesste nach dem Stand schon offen sein (Zaehler %d). Ist sie offen: die Felder '%s' im Stand durch die sichtbaren Farben ersetzen. Sonst die Zahl angeben: --truhe-zaehler %s=ZAHL" % (n, rest, n, n))
        if n in gelesen and abs(wert - rest) > 0: print("HINWEIS: Truhe %s steht auf %d, nach dem Stand waeren es %d. Stand noch einmal nachzaehlen." % (n, wert, rest))
        else: print("Truhe %s: Zaehler jetzt %d (Start %s)." % (n, wert, zahl))
        lv.truhen[n] = "%s %d" % (f, wert)


def anwenden(lv, o):
    """Stand, gespielte Zuege und wartende Kisten uebernehmen."""
    lv.wartend = []
    if getattr(o, "stand", None):
        b = [z.strip() for z in open(o.stand, encoding="utf-8") if z.strip() and z.strip() != "BILD"]
        if len(b) != lv.R: sys.exit("Stand hat %d Zeilen, Level hat %d." % (len(b), lv.R))
        truhen_stand(lv, b, getattr(o, "truhe_zaehler", None)); lv.bild = b
    lv.gespielt = (getattr(o, "gespielt", None) or "").replace(",", " ").split()
    offen = getattr(o, "schloss_offen", False)
    for g in lv.gespielt:
        ok = False
        for s in lv.sp:
            while len(s) > 1 and s[0][:5] in ("SCHLO", "STAMM") and g in s and s.index(g) == sum(1 for x in s if x[:5] in ("SCHLO", "STAMM")): s.pop(0)   # war schon offen
            if s and s[0] == g: s.pop(0); ok = True
        lv.staemme = [(f, n - sum(1 for c, _ in lv.gruppen.get(g, []) if f in (-1, BUCHSTABEN.index(c)))) for f, n in lv.staemme]
        if not ok: sys.exit("--gespielt: %s steht nicht vorne. Reihenfolge pruefen." % g)
    if offen:
        for s in lv.sp:
            if s and s[0] == "SCHLOSS": s.pop(0)
    for t in (getattr(o, "wartend", None) or "").split("|"):
        if t.strip(): lv.wartend.append(lv.gruppe_lesen(t, "--wartend") or sys.exit("--wartend nicht verstanden: " + t))
    # noch wartende Kisten zaehlen fuer den Baumstamm erst, wenn sie fertig sind
    lv.staemme = [(f, n + sum(1 for k in lv.wartend for c, r in k if r > 0 and f in (-1, BUCHSTABEN.index(c)))) for f, n in lv.staemme]
    # offene Baumstaemme vorne entfernen
    for s in lv.sp:
        while s and s[0].startswith("STAMM") and lv.staemme[int(s[0][5:])][1] <= 0: s.pop(0)


def bilanz(lv, zeigen=True):
    """Vergleicht Bloecke im Bild mit den Kisten. True = passt genau."""
    offen = {g for s in lv.sp for g in s if g in lv.gruppen}
    soll = {c: 0 for c in lv.farben}
    for k in [lv.gruppen[g] for g in offen] + lv.wartend:
        for c, n in k: soll[c] += n
    unbekannt = any("?" in s for s in lv.sp); gut = True; zeilen = []
    for c, n in lv.farben.items():
        ist = sum(z.count(c) for z in lv.bild) + sum(u.count(c) for n, u in lv.unter.items() if any(n in z for z in lv.bild)); d = ist - soll[c]
        if d == 0: t = "passt"
        elif d > 0: t = "%d Bloecke ohne Kiste" % d + (" (steckt in den unbekannten Kisten)" if unbekannt else "")
        else: t = "FEHLER: %d Bloecke zu wenig im Bild" % -d + (" (unter der Truhe?)" if lv.truhen else "")
        if d: gut = False
        zeilen.append("%-14s Bild %4d   Kisten %4d   %s" % (n, ist, soll[c], t))
    if zeigen:
        print("\n".join(zeilen))
        frag = sum(z.count("?") for z in lv.bild)
        if frag: print("ACHTUNG: %d Felder mit '?' im BILD. Bitte die richtige Farbe eintragen." % frag)
        if any("SCHLOSS" in s for s in lv.sp) and not any("*" in z for z in lv.bild):
            print("ACHTUNG: Es gibt ein SCHLOSS, aber keinen Schluessel. Im BILD ein leeres Feld beim Schluessel mit * markieren.")
        if gut: print("\nERGEBNIS: Alles passt genau. Weiter mit: loesen")
        elif unbekannt: print("\nERGEBNIS: Es gibt noch unbekannte Kisten. 'loesen' schlaegt einen Erkundungsversuch vor.")
        else: print("\nERGEBNIS: Passt NICHT. Erst Zahlen, Farben und '?'-Kisten korrigieren, dann loesen.")
    return gut


# ---------------------------------------------------------------- Simulation
ZU, AUF, FEST = 254, 255, 253          # eingeschlossen leer / offen / unbekannter Block
# Laufzeit einer Ameise bis zum Block: Grundzeit + Faktor * Entfernung (in Takten; 1 Takt = 1 neue Ameise je Kiste)
MODELLE = [(4, .4, 1), (6, .3, 1), (12, .1, 0), (2, .3, 0), (8, .2, 0), (2, .5, 1)]


class Spiel:
    def __init__(self, lv):
        self.lv = lv; R, C = lv.R, lv.C; self.W = W = C + 2; self.N = (R + 2) * W
        g = bytearray([ZU]) * self.N; self.key = -1; self.truhe = {}
        for i, z in enumerate(lv.bild):
            for j, c in enumerate(z):
                p = (i + 1) * W + j + 1
                if c == "*": self.key = p
                elif c == "?": g[p] = FEST
                elif c.isdigit(): g[p] = 200 + int(c); self.truhe.setdefault(int(c), []).append(p)
                elif c != ".": g[p] = BUCHSTABEN.index(c)
        self.unter = {}                                  # Feld -> Farbe, die nach dem Oeffnen der Truhe erscheint
        for n, l in self.truhe.items():
            u = lv.unter.get(str(n), "")
            if u and len(u) != len(l): sys.exit("UNTER %d hat %d statt %d Felder." % (n, len(u), len(l)))
            for q, f in zip(l, u or "." * len(l)): self.unter[q] = ZU if f == "." else BUCHSTABEN.index(f)
        self.nb = []
        for p in range(self.N):
            z, s = divmod(p, W)
            self.nb.append([q for q, ok in ((p + W, z <= R), (p - W, z > 0), (p + 1, s <= C), (p - 1, s > 0)) if ok])
        self.prio = [(R + 1 - p // W) * W + p % W for p in range(self.N)]     # unten links zuerst
        self.vonprio = {v: p for p, v in enumerate(self.prio)}
        b, h = (lv.raster[2], lv.raster[3]) if lv.raster else (1.155, 1)
        self.dist = []
        for p in range(self.N):
            z, s = divmod(p, W); dx = abs(s - (C + 1) / 2) * b / h; dy = R + 9 - z
            self.dist.append((dx + dy, (dx * dx + dy * dy) ** .5))
        self._flut(g, 0)
        zaehler = []
        for n in sorted(self.truhe):
            t = lv.truhen.get(str(n))
            if not t: sys.exit("Zeile fehlt: TRUHE %d = FARBE ZAHL (oder ALLE ZAHL)" % n)
            f, zahl = t.rsplit(None, 1)
            zaehler.append((n, -1 if norm(f) == "alle" else BUCHSTABEN.index(lv.farbe(f, "TRUHE")), int(zahl)))
        plaetze = tuple((("w", i), BUCHSTABEN.index(c), n) for i, k in enumerate(lv.wartend) for c, n in k)
        auf = self.key >= 0 and g[self.key] == AUF
        self.start = (bytes(g), plaetze, tuple(0 for _ in lv.sp), auf, tuple(zaehler), tuple(n for _, n in lv.staemme))
        self.grp = {i: [(BUCHSTABEN.index(c), n) for c, n in k] for i, k in lv.gruppen.items()}
        self.modell(0, 0)

    def modell(self, m, seed):
        a, f, art = MODELLE[m % len(MODELLE)]; rnd = random.Random(seed)
        self.lauf = [max(1, int(a + f * d[art] + (rnd.uniform(-5, 5) if seed else 0) + .5)) for d in self.dist]

    def _flut(self, g, p):
        neu = [p]; g[p] = AUF; st = [p]
        while st:
            for q in self.nb[st.pop()]:
                if g[q] == ZU: g[q] = AUF; st.append(q); neu.append(q)
        return neu

    def kopf(self, z, s):
        """Naechste antippbare Gruppe der Spalte, sonst None."""
        l, i = self.lv.sp[s], z[2][s]
        while i < len(l) and l[i][:5] in ("SCHLO", "STAMM"):
            if (not z[3]) if l[i] == "SCHLOSS" else z[5][int(l[i][5:])] > 0: return None
            i += 1
        return l[i] if i < len(l) and l[i] != "?" else None

    def moeglich(self, z):
        r = []
        for s in range(len(self.lv.sp)):
            g = self.kopf(z, s)
            if g is None or g in r: continue
            if all(self.kopf(z, t) == g for t, l in enumerate(self.lv.sp) if g in l[z[2][t]:]) and len(z[1]) + len(self.grp[g]) <= 5:
                r.append(g)
        return r

    def zug(self, z, gid):
        g, box, ptr, auf, zaehler, stamm = z; g = bytearray(g); ptr = list(ptr)
        for s, l in enumerate(self.lv.sp):
            if self.kopf(z, s) == gid: ptr[s] = l.index(gid, ptr[s]) + 1
        box = [list(b) for b in box] + [[gid, c, n] for c, n in self.grp[gid]]
        vorher = [b[2] for b in box]; aktiv = {b[1] for b in box if b[2] > 0}; nb, prio, von, lauf = self.nb, self.prio, self.vonprio, self.lauf
        heap = {c: [] for c in aktiv}; drin = set(); cnt = [list(x) for x in zaehler]
        for c in aktiv:
            p = g.find(c)
            while p >= 0:
                if any(g[q] == AUF for q in nb[p]): heap[c].append(prio[p]); drin.add(p)
                p = g.find(c, p + 1)
            heapq.heapify(heap[c])
        ev, T = [], 0

        def frei(p):
            for a in self._flut(g, p):
                for q in nb[a]:
                    c = g[q]
                    if c in aktiv and q not in drin: drin.add(q); heapq.heappush(heap[c], prio[q])
        while True:
            while ev and ev[0][0] <= T:
                p = heapq.heappop(ev)[1]; c = g[p]; frei(p)
                for t in cnt:
                    if t[2] > 0 and (t[1] < 0 or t[1] == c):
                        t[2] -= 1
                        if t[2] == 0:
                            for q in self.truhe[t[0]]: g[q] = self.unter[q]
                            for q in self.truhe[t[0]]:
                                if g[q] in aktiv and q not in drin and any(g[a] == AUF for a in nb[q]): drin.add(q); heapq.heappush(heap[g[q]], prio[q])
                                if g[q] == ZU and any(g[a] == AUF for a in nb[q]): frei(q)
            los = False
            for b in box:
                if b[2] > 0 and heap[b[1]]:
                    p = von[heapq.heappop(heap[b[1]])]; b[2] -= 1; heapq.heappush(ev, (T + lauf[p], p)); los = True
            if los: T += 1
            elif ev: T = max(T + 1, ev[0][0])
            else: break
        stamm = tuple(max(0, n - sum(1 for b, v in zip(box, vorher) if v > 0 and b[2] == 0 and f in (-1, b[1])))
                      for n, (f, _) in zip(stamm, self.lv.staemme))
        wartet = {b[0] for b in box if b[2] > 0}
        box = tuple(tuple(b) for b in box if b[0] in wartet)
        return bytes(g), box, tuple(ptr), auf or (self.key >= 0 and g[self.key] == AUF), tuple(tuple(t) for t in cnt), stamm

    def aufgedeckt(self, z):
        """Wie viele Kisten wurden aus Spalten mit unbekannten Kisten entfernt?"""
        return sum(len(self.grp[g]) for s, l in enumerate(self.lv.sp) if "?" in l for g in l[:z[2][s]] if g in self.grp)


def suche(sp, breite, je, ende, ziel_aufdecken):
    """Strahlsuche. Rueckgabe: Liste moeglicher Zugfolgen."""
    alle = len({g for l in sp.lv.sp for g in l if g in sp.grp}); schicht = [(0, sp.start, ())]
    beste, stufen = [], []
    for tiefe in range(alle):
        neu, gesehen = {}, set()
        for summe, z, weg in schicht:
            for gid in sp.moeglich(z):
                if time.time() > ende: return beste
                n = sp.zug(z, gid); k = hash(n)
                if k in gesehen: continue
                gesehen.add(k); neu.setdefault((n[2]), []).append((summe + len(n[1]), n, weg + (gid,)))
        if not neu: break
        schicht = []
        for l in neu.values(): l.sort(key=lambda e: (e[0], len(e[1][1]))); schicht += l[:je]
        schicht.sort(key=lambda e: (e[0] * 10 + len(e[1][1]))); schicht = schicht[:breite]
        if ziel_aufdecken:
            # am liebsten mit leeren Plaetzen enden, notfalls mit hoechstens 2 wartenden Kisten
            stufen += [(min(len(e[1][1]), 1), -sp.aufgedeckt(e[1]), tiefe, e[0], e[2]) for e in schicht if len(e[1][1]) <= 2]
            beste = [e[4] for e in sorted(stufen)[:12]]
            if tiefe == 7: return beste            # hoechstens 8 Zuege, dann neuer Screenshot
        elif tiefe == alle - 1: return [e[2] for e in schicht if not e[1][1]][:25]
    return beste


def quote(sp, weg, laeufe, rest=0):
    """Spielt die Zugfolge in vielen Varianten. Rueckgabe: Erfolge, Reste je Zug."""
    gut, reste = 0, [dict() for _ in weg]
    for i in range(laeufe):
        sp.modell(i, 1000 + i); z = sp.start; ok = True; lauf = []
        for gid in weg:
            if gid not in sp.moeglich(z): ok = False; break
            z = sp.zug(z, gid); lauf.append(z[1])
        if ok and len(z[1]) <= rest:
            gut += 1
            for r, box in zip(reste, lauf):
                d = {}
                for g, c, n in box: d[(g, c)] = d.get((g, c), 0) + n
                for k, v in d.items(): r.setdefault(k, []).append(v)
                r["n"] = r.get("n", 0) + 1; r["belegt"] = max(r.get("belegt", 0), len(box))
    return gut, reste


def tabelle(sp, weg, laeufe=30, rest=0):
    lv = sp.lv; gut, reste = quote(sp, weg, laeufe, rest)
    print("| Nr. | Kiste | Wo | Wann | Prognose |\n|---|---|---|---|---|")
    ptr = [0] * len(lv.sp); vor = {(b[0], b[1]) for b in sp.start[1] if b[2] > 0}; name = lambda c: lv.farben[BUCHSTABEN[c]]
    for i, g in enumerate(weg):
        da = [s for s, l in enumerate(lv.sp) if ptr[s] < len(l)]
        wo = [s for s in da if g in lv.sp[s][ptr[s]:]]
        ort = "Sp. " + " + ".join(str(da.index(s) + 1) for s in wo) + " von %d" % len(da)
        for s in wo: ptr[s] = lv.sp[s].index(g, ptr[s]) + 1
        r = reste[i]; n = r.get("n", 0) or 1; jetzt = {k for k in r if isinstance(k, tuple) and max(r[k])}; t = []
        for k in sorted(jetzt, key=str):
            v = r[k] + [0] * (n - len(r[k])); a, b = min(v), max(v)
            if b: t.append("%s %s Rest" % (name(k[1]), "%d" % a if a == b else "%d–%d" % (a, b)))
        fertig_ = [name(c) for (h, c) in vor if (h, c) not in jetzt and h != g]
        p = "alle raus" if not t else "; ".join(t) + ", wartet"
        if fertig_: p += "; wartendes %s wird fertig" % ", ".join(sorted(set(fertig_)))
        if r.get("belegt", 0): p += " (%d von 5 Plätzen belegt)" % r["belegt"]
        print("| %d | %s | %s | %s | %s |" % (len(lv.gespielt) + i + 1, lv.text(g), ort,
              "sofort" if i == 0 else "wenn keine Ameise mehr läuft", p))
        vor = jetzt
    return gut


def cmd_loesen(o):
    lv = Level(o.level); anwenden(lv, o)
    if not lv.bild: sys.exit("Kein BILD in der Datei. Erst 'lesen' mit einem Screenshot vom Levelstart.")
    unbekannt = any("?" in s for s in lv.sp); passt = bilanz(lv, zeigen=False)
    if not passt and not unbekannt:
        bilanz(lv); sys.exit(1)
    if any(z.count("?") for z in lv.bild): print("ACHTUNG: '?' im BILD. Ergebnis ist unsicher.\n")
    sp = Spiel(lv); rest = 2 if unbekannt else 0; t0 = time.time(); ende = t0 + o.zeit * .75; kand = {}; runde = 0
    while time.time() < ende:
        stufe, m = divmod(runde, len(MODELLE)); sp.modell(m, runde if stufe else 0)
        for w in suche(sp, 60 * 3 ** min(stufe, 3), 6 * 2 ** min(stufe, 5), ende, unbekannt):
            if w not in kand: kand[w] = quote(sp, w, 24, rest)[0]
        runde += 1
        if unbekannt and runde >= 4: break
        if any(n == 24 and quote(sp, w, 60, rest)[0] >= 59 for w, n in kand.items()): break
    if not kand:
        print("KEINE LÖSUNG GEFUNDEN nach %d Sekunden." % (time.time() - t0))
        print("Ist der Versuch schon weit gespielt: Antwort 'Neustart'. Sonst mit --zeit 600 wiederholen oder BILD und KISTEN prüfen."); sys.exit(2)
    wert = lambda w: sum(len(lv.gruppen[g]) for g in w if any("?" in l and g in l for l in lv.sp)) if unbekannt else 0
    # Erkunden: erst sicher, dann am Ende leere Plaetze, dann moeglichst viel aufdecken
    leer = {w: (quote(sp, w, 24, 0)[0] >= 23 if unbekannt else True) for w in kand}
    grob = sorted(kand, key=lambda w: (kand[w], leer[w], wert(w), -len(w)), reverse=True)[:8]
    fein = max((quote(sp, w, 60, rest)[0], leer[w], wert(w), -len(w), w) for w in grob); weg = fein[4]
    print("ERKUNDUNGSVERSUCH: Diese Züge decken neue Kisten auf. Danach Screenshot schicken.\n" if unbekannt else "VOLLSTÄNDIGE LÖSUNG\n")
    tabelle(sp, weg, 30, rest)
    print("\nErfolgsquote: %d von 60 simulierten Durchläufen." % fein[0])
    print("Zugfolge für die Level-Datei: " + " ".join(lv.gespielt + list(weg)))
    if fein[0] < 48: print("HINWEIS: Quote unter 80 %. Mit --zeit 600 nach einer besseren Folge suchen.")


def cmd_loesung(o):
    lv = Level(o.level)
    if not lv.loesung: sys.exit("Keine LOESUNG gespeichert. Status: " + lv.status)
    o.stand = o.gespielt = o.wartend = None; anwenden(lv, o); sp = Spiel(lv)
    print("LEVEL %s - gespeicherte Lösung (Status: %s)\n" % (lv.nummer, lv.status)); tabelle(sp, tuple(lv.loesung))


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); u = a.add_subparsers(dest="b", required=True)
    p = u.add_parser("lesen"); p.add_argument("bild"); p.add_argument("aus"); p.add_argument("--start"); p.add_argument("--raster")
    p.add_argument("--truhe", help="Z1,S1,Z2,S2 (ab 1), mehrere mit ;"); p.add_argument("--ueberschreiben", action="store_true"); p.set_defaults(f=cmd_lesen)
    for n, f in (("pruefen", None), ("loesen", cmd_loesen), ("loesung", cmd_loesung)):
        p = u.add_parser(n); p.add_argument("level"); p.set_defaults(f=f)
        if n != "loesung":
            p.add_argument("--stand"); p.add_argument("--gespielt"); p.add_argument("--wartend"); p.add_argument("--schloss-offen", action="store_true"); p.add_argument("--truhe-zaehler", help="abgelesene Zahl auf der Truhe, z. B. 1=158")
        if n == "loesen": p.add_argument("--zeit", type=float, default=100)
    o = a.parse_args()
    if o.b == "pruefen":
        lv = Level(o.level); anwenden(lv, o)
        if lv.bild: bilanz(lv)
        else: print("KISTEN sind lesbar, aber das BILD fehlt. Mit 'lesen' ein Startbild auslesen und KISTEN + HINWEISE hineinkopieren.")
    else: o.f(o)


if __name__ == "__main__":
    main()
