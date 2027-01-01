"""Crea caroselli (JPEG 1080x1350) e reel (MP4 1080x1920) dai file in contenuti/.
Uso: python scripts/render.py            tutti quelli senza media
     python scripts/render.py 2027-01-04 --forza"""
import json, subprocess, sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "assets/fonts"
ROSSO, NERO, CHIARO, GRIGIO = (208, 34, 38), (11, 9, 10), (244, 239, 233), (188, 182, 176)
FPS = 30
LIBRI = {b["slug"]: b for b in json.loads((ROOT / "data/libri.json").read_text(encoding="utf-8"))}


@lru_cache(None)
def font(nome, px):
    return ImageFont.truetype(str(F / f"{nome}.ttf"), px)


def righe(testo, f, largo):
    out = []
    for par in testo.split("\n"):
        r = ""
        for w in par.split():
            prova = f"{r} {w}".strip()
            if r and f.getlength(prova) > largo:
                out.append(r); r = w
            else:
                r = prova
        out.append(r)
    return out


def testo(im, xy, s, nome, px, colore, largo, inter=1.12, max_h=None, centro=False):
    """Scrive testo a capo automatico; se non entra in max_h riduce il corpo. Restituisce la y finale."""
    while True:
        f = font(nome, px)
        rr = righe(s, f, largo)
        passo = int(px * inter)
        if (max_h is None or passo * len(rr) <= max_h) and max(map(f.getlength, rr)) <= largo:
            break
        px -= 2
        if px < 24:
            raise SystemExit(f"Testo troppo lungo: {s[:50]}")
    d, (x, y) = ImageDraw.Draw(im), xy
    for r in rr:
        d.text((x + (largo - f.getlength(r)) / 2 if centro else x, y), r, font=f, fill=colore)
        y += passo
    return y


def riempi(im, w, h, cy=.5):
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k) + 1, round(im.height * k) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * cy)
    return im.crop((x, y, x + w, y + h))


def sfuma(im, da, a, forza=1.0):
    """Sfuma verso il nero dalla riga `da` alla riga `a`."""
    m = Image.new("L", (1, im.height))
    m.putdata([int(255 * forza * min(1, max(0, (y - da) / (a - da)))) for y in range(im.height)])
    im.paste(Image.new("RGB", im.size, NERO), (0, 0), m.resize(im.size))
    return im


def fondo(s, w, h):
    if s.get("personaggio"):
        im = Image.open(ROOT / f"assets/personaggi/{s['personaggio']}.jpg").convert("RGB")
        return sfuma(riempi(im, w, h, 0), int(h * .38), int(h * .66), .97)
    if s.get("libro"):
        im = riempi(Image.open(ROOT / LIBRI[s["libro"]]["cover"]).convert("RGB"), w, h)
        im = ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(60))).enhance(.7)
        im = Image.blend(im, Image.new("RGB", (w, h), NERO), .74)
        luce = ImageStat.Stat(im.convert("L")).mean[0]   # copertine chiare: sfondo più scuro, o il rosso non si legge
        return ImageEnhance.Brightness(im).enhance(min(1, 30 / luce))
    im = Image.new("RGB", (w, h), NERO)
    luce = Image.new("L", (w, h), 0)
    ImageDraw.Draw(luce).ellipse((w * .35, -h * .25, w * 1.35, h * .4), fill=120)
    im.paste(Image.new("RGB", (w, h), (96, 16, 18)), (0, 0), luce.filter(ImageFilter.GaussianBlur(170)))
    return im


def copertina(im, slug, h, cx, y):
    c = Image.open(ROOT / LIBRI[slug]["cover"]).convert("RGB")
    c = c.resize((round(c.width * h / c.height), h), Image.LANCZOS)
    x = int(cx - c.width / 2)
    o = Image.new("L", im.size, 0)
    ImageDraw.Draw(o).rectangle((x - 6, y + 16, x + c.width + 6, y + h + 26), fill=200)
    im.paste((0, 0, 0), (0, 0), o.filter(ImageFilter.GaussianBlur(26)))
    im.paste(c, (x, y))


def marchio(im, y, n=None):
    d = ImageDraw.Draw(im)
    f = font("oswald-600-normal", 30)
    d.text((80, y), "OSSESSIONE ", font=f, fill=CHIARO)
    d.text((80 + f.getlength("OSSESSIONE "), y), "THRILLER", font=f, fill=ROSSO)
    if n:
        g = font("space-mono-400-normal", 26)
        d.text((im.width - 80 - g.getlength(n), y + 6), n, font=g, fill=GRIGIO)


def blocco_testi(im, s, y, basso):
    L = im.width - 160
    if s.get("etichetta"):
        y = testo(im, (80, y), s["etichetta"].upper(), "space-mono-700-normal", 34, ROSSO, L, 1.7, 58)
    y = testo(im, (80, y), s["titolo"].upper(), "oswald-700-normal", 124, CHIARO, L, 1.16, (basso - y) * (.7 if s.get("testo") else 1)) + 34
    if s.get("testo"):
        y = testo(im, (80, y), s["testo"], "spectral-400-normal", 58, GRIGIO, L, 1.32, basso - y)
    return y


def contenuto(im, s, alto, basso):
    """Disegna i testi nella fascia verticale alto..basso."""
    L = im.width - 160
    if s.get("libro"):
        b = LIBRI[s["libro"]]
        hc = int((basso - alto) * .52)
        copertina(im, s["libro"], hc, im.width / 2, alto)
        y = alto + hc + 44
        y = testo(im, (80, y), s.get("etichetta", b["autore"]).upper(), "space-mono-700-normal", 34, ROSSO, L, 1.5, 52)
        y = testo(im, (80, y), s.get("titolo", b["titolo"]).upper(), "oswald-700-normal", 84, CHIARO, L, 1.18, 110) + 20
        testo(im, (80, y), s["testo"], "spectral-400-normal", 52, GRIGIO, L, 1.3, basso - y)
        return
    y = int(alto + (basso - alto) * (.5 if s.get("personaggio") else 0))
    # prima passata a vuoto per misurare l'altezza, poi testo centrato (o appoggiato in basso sotto il volto)
    libero = basso - blocco_testi(im.copy(), s, y, basso)
    blocco_testi(im, s, y + max(0, int(libero * (.6 if s.get("personaggio") else .45))), basso + 4)


def carosello(p, out):
    n = len(p["slide"])
    for i, s in enumerate(p["slide"], 1):
        im = fondo(s, 1080, 1350)
        contenuto(im, s, 90, 1210)
        marchio(im, 1262, f"{i}/{n}")
        im.save(out / f"{i:02d}.jpg", quality=92, subsampling=0)


def reel(p, out):
    """Testi fuori dalle zone coperte dall'interfaccia (circa 220px sopra e 420px sotto)."""
    W, H = 1080, 1920
    scene = []
    for s in p["slide"]:
        bg = fondo(s, W, H)
        velo = bg.copy()
        contenuto(velo, s, 230, 1440)
        marchio(velo, 1476)
        scene.append((bg, velo, s.get("secondi", 3.5)))
    tot = sum(d for *_, d in scene)
    audio = (f"anoisesrc=c=brown:a=0.35:d={tot}:r=48000[n];sine=f=55:d={tot}:r=48000,volume=0.5[a];"
             f"sine=f=82.4:d={tot}:r=48000,tremolo=f=0.25:d=0.8,volume=0.22[b];"
             f"[n]lowpass=f=260[n2];[n2][a][b]amix=3:normalize=0,afade=t=in:d=1.2,afade=t=out:st={tot-1.5}:d=1.5,volume=0.8,aformat=channel_layouts=stereo[out]")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-filter_complex", audio, "-map", "0:v", "-map", "[out]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-flags", "+cgop", "-g", "60", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", "-use_editlist", "0", "-t", str(tot), str(out / "reel.mp4")], stdin=subprocess.PIPE)
    for bg, velo, dur in scene:
        nf = round(dur * FPS)
        for k in range(nf):
            z = 1 + .035 * k / nf
            a = min(1, k / 14)                      # il testo entra in mezzo secondo
            im = velo if a == 1 else Image.blend(bg, velo, a)
            m = (W / z, H / z)
            x, y = (W - m[0]) / 2, (H - m[1]) / 2
            im = im.resize((W, H), Image.BILINEAR, box=(x, y, x + m[0], y + m[1]))
            if k >= nf - 6:
                im = Image.blend(im, Image.new("RGB", (W, H), NERO), (k - nf + 7) / 7)
            ff.stdin.write(im.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg non riuscito")
    scene[0][1].save(out / "cover.jpg", quality=92)


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    for f in sorted((ROOT / "contenuti").glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        out = ROOT / "media" / p["data"]
        if arg and p["data"] not in arg:
            continue
        if out.exists() and any(out.iterdir()) and "--forza" not in sys.argv:
            continue
        out.mkdir(parents=True, exist_ok=True)
        for v in out.iterdir():
            v.unlink()
        (carosello if p["tipo"] == "carosello" else reel)(p, out)
        print(p["data"], p["tipo"], "ok")


if __name__ == "__main__":
    main()
