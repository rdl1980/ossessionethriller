"""Controlli automatici sui contenuti prima della pubblicazione.
Uso: python scripts/controlla.py --prossima                 date e tipi da creare (vuoto = niente da fare)
     python scripts/controlla.py 2027-01-11 ... [--testi]   controlla (--testi: senza guardare i media)
     python scripts/controlla.py 2027-01-11 ... --approva   controlla e, se è tutto a posto, imposta "approvato"
Esce con codice 1 se trova anche un solo errore: in quel caso non approva nulla."""
import json, re, subprocess, sys
from datetime import date, timedelta
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CONTENUTI = ROOT / "contenuti"
GIORNI, MARGINE = 7, 7   # quanti giorni creare; si parte solo se ne restano coperti meno di MARGINE
LIBRI = {b["slug"] for b in json.loads((ROOT / "data/libri.json").read_text(encoding="utf-8"))}
CAMPI_SLIDE = {"personaggio", "libro", "etichetta", "titolo", "testo", "secondi"}
VIETATI = {
    "trattino lungo": r"[—–]",
    "prezzo": r"€|\beuro\b",
    "voto": r"\b\d([.,]\d)?\s?/\s?(5|10)\b|★|⭐",
    "link": r"https?://|www\.",
    "libro tenuto da parte": r"ultimo sangue|di dio",
    "numeri della community": r"\d[\d.]*\s*(lettori|follower|iscritti|discussioni)\b",
    "titolo sbagliato di Nesbø": r"uomo della neve",
}


def leggi(g):
    return json.loads((CONTENUTI / f"{g}.json").read_text(encoding="utf-8"))


def prossima(oggi):
    date_note = sorted(date.fromisoformat(f.stem) for f in CONTENUTI.glob("*.json"))
    ultimo = date_note[-1] if date_note else oggi
    if (ultimo - oggi).days >= MARGINE:
        return []
    inizio = max(ultimo, oggi) + timedelta(1)
    tipo = leggi(ultimo)["tipo"] if date_note else "reel"
    out = []
    for i in range(GIORNI):
        tipo = "reel" if tipo == "carosello" else "carosello"
        out.append((str(inizio + timedelta(i)), tipo))
    return out


def normale(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def controlla_testi(g, p):
    e, sl, cap = [], p.get("slide", []), p.get("caption", "")
    tipo = p.get("tipo")
    if p.get("data") != g:
        e.append("la data interna non coincide col nome del file")
    if p.get("stato") not in ("da_approvare", "approvato"):
        e.append("stato non valido")
    if tipo == "carosello":
        if not 5 <= len(sl) <= 7:
            e.append(f"carosello con {len(sl)} slide (5-7)")
    elif tipo == "reel":
        tot = sum(s.get("secondi", 3.5) for s in sl)
        if len(sl) != 5:
            e.append(f"reel con {len(sl)} scene (5)")
        if not 17 <= tot <= 20:
            e.append(f"reel di {tot} secondi (17-20)")
    else:
        e.append("tipo non valido")
    if not sl:
        return e + ["nessuna slide"]
    if sl[0].get("personaggio") not in ("mr-thriller", "lady-thriller"):
        e.append("la prima slide deve avere mr-thriller o lady-thriller")
    if any(s.get("personaggio") for s in sl) and p.get("ia") is not True:
        e.append("manca ia: true")
    if "?" not in (sl[-1].get("titolo") or "") + (sl[-1].get("testo") or ""):
        e.append("l'ultima slide deve contenere una domanda")
    for i, s in enumerate(sl, 1):
        if set(s) - CAMPI_SLIDE:
            e.append(f"slide {i}: campi sconosciuti {sorted(set(s) - CAMPI_SLIDE)}")
        if s.get("libro"):
            if s["libro"] not in LIBRI:
                e.append(f"slide {i}: libro assente dal catalogo ({s['libro']})")
            if not s.get("testo"):
                e.append(f"slide {i}: manca il testo")
        elif not s.get("titolo"):
            e.append(f"slide {i}: manca il titolo")
    tag = re.findall(r"#\w+", cap)
    if not cap.strip() or len(cap) > 2200:
        e.append("caption vuota o oltre 2200 caratteri")
    if not 5 <= len(tag) <= 7:
        e.append(f"{len(tag)} hashtag (5-7)")
    tutto = "\n".join([cap] + [str(s.get(k, "")) for s in sl for k in ("etichetta", "titolo", "testo")])
    for nome, r in VIETATI.items():
        m = re.search(r, tutto, re.I)
        if m:
            e.append(f"{nome}: «{m.group(0)}»")
    titolo = normale(sl[0].get("titolo", ""))
    for f in CONTENUTI.glob("*.json"):
        if f.stem == g:
            continue
        q = leggi(f.stem)
        if normale(q["slide"][0].get("titolo", "")) == titolo:
            e.append(f"stessa apertura del {f.stem}")
        if normale(q["caption"]) == normale(cap):
            e.append(f"stessa caption del {f.stem}")
    ieri = CONTENUTI / f"{date.fromisoformat(g) - timedelta(1)}.json"
    if ieri.exists() and leggi(ieri.stem)["tipo"] == tipo:
        e.append("stesso tipo del giorno prima")
    return e


def controlla_media(g, p):
    d, e = ROOT / "media" / g, []
    json_t = (CONTENUTI / f"{g}.json").stat().st_mtime
    if p["tipo"] == "carosello":
        f = sorted(d.glob("[0-9]*.jpg"))
        if len(f) != len(p["slide"]):
            return [f"{len(f)} immagini per {len(p['slide'])} slide"]
        attesi = [(x, (1080, 1350)) for x in f]
    else:
        f = [d / "reel.mp4", d / "cover.jpg"]
        if not all(x.exists() for x in f):
            return ["mancano reel.mp4 o cover.jpg"]
        attesi = [(f[1], (1080, 1920))]
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", str(f[0])],
                           capture_output=True, text=True)
        j = json.loads(r.stdout or "{}")
        v = [s for s in j.get("streams", []) if s["codec_type"] == "video"]
        if not v or (v[0]["width"], v[0]["height"]) != (1080, 1920):
            e.append("reel illeggibile o non 1080x1920")
        elif not any(s["codec_type"] == "audio" for s in j["streams"]):
            e.append("reel senza audio")
        elif abs(float(j["format"]["duration"]) - sum(s.get("secondi", 3.5) for s in p["slide"])) > .5:
            e.append("durata del reel diversa dalle scene: rigenera con --forza")
    for x, dim in attesi:
        with Image.open(x) as im:
            if im.size != dim or im.format != "JPEG":
                e.append(f"{x.name}: {im.format} {im.size}, atteso JPEG {dim}")
    if p["stato"] == "da_approvare" and any(x.stat().st_mtime < json_t for x in f):
        e.append("media più vecchi dei testi: rigenera con --forza")
    return e


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--prossima" in sys.argv:
        for g, t in prossima(date.today()):
            print(g, t)
        return
    giorni = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not giorni:
        sys.exit("Indica almeno una data")
    if "--approva" in sys.argv and "--testi" in sys.argv:
        sys.exit("--approva richiede il controllo completo")
    errori, letti = 0, {}
    for g in giorni:
        try:
            p = letti[g] = leggi(g)
            e = controlla_testi(g, p)
            if "--testi" not in sys.argv and not e:
                e = controlla_media(g, p)
        except (OSError, ValueError, KeyError, TypeError) as x:
            e = [f"file non leggibile: {x!r}"]
        errori += len(e)
        print(g, "ok" if not e else "ERRORI")
        for x in e:
            print("  -", x)
    if errori:
        sys.exit(1)
    if "--approva" in sys.argv:
        for g, p in letti.items():
            p["stato"] = "approvato"
            (CONTENUTI / f"{g}.json").write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print("Approvati:", ", ".join(letti))


if __name__ == "__main__":
    main()
