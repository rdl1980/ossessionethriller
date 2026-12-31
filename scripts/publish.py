"""Pubblica su Instagram il contenuto approvato del giorno.
Uso: python scripts/publish.py [--data AAAA-MM-GG] [--prova]
Variabili: IG_TOKEN (obbligatoria), SITO (indirizzo pubblico), IG_USERNAME (controllo di sicurezza)."""
import argparse, json, os, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ROOT = Path(__file__).resolve().parent.parent
API = os.environ.get("IG_API", "https://graph.instagram.com/v27.0")
SITO = os.environ.get("SITO", "https://rdl1980.github.io/ossessionethriller").rstrip("/")
UTENTE = os.environ.get("IG_USERNAME", "ossessionethriller")
ATTESA = float(os.environ.get("IG_ATTESA", "15"))
REGISTRO = ROOT / "data/pubblicati.json"


def api(metodo, percorso, **dati):
    h = {"Authorization": "Bearer " + os.environ["IG_TOKEN"]}
    r = requests.request(metodo, f"{API}/{percorso}", headers=h, timeout=90,
                         **({"params": dati} if metodo == "GET" else {"data": dati}))
    try:
        j = r.json()
    except ValueError:
        j = {}
    if not r.ok or "error" in j:
        err = j.get("error", {})
        sys.exit(f"Errore Instagram {r.status_code} su {percorso.split('/')[-1]}: {err.get('message', r.text[:200])}")
    return j


def file_media(p):
    d = ROOT / "media" / p["data"]
    return sorted(d.glob("[0-9]*.jpg")) if p["tipo"] == "carosello" else [d / "reel.mp4", d / "cover.jpg"]


def controlla(p):
    f = file_media(p)
    if p["tipo"] not in ("carosello", "reel"):
        sys.exit("Tipo non valido")
    if p["tipo"] == "carosello" and not 2 <= len(f) <= 20:
        sys.exit("Un carosello richiede da 2 a 20 immagini")
    if any(not x.exists() for x in f):
        sys.exit("File media mancanti: esegui scripts/render.py")
    if len(p["caption"]) > 2200 or p["caption"].count("#") > 30:
        sys.exit("Caption oltre i limiti di Instagram")
    return f


def online(u):
    """Meta scarica i file dal sito: devono essere raggiungibili."""
    for _ in range(12):
        if requests.head(u, allow_redirects=True, timeout=30).ok:
            return
        time.sleep(ATTESA)
    sys.exit(f"File non raggiungibile online: {u}")


def pronto(cid):
    for _ in range(40):
        s = api("GET", cid, fields="status_code")["status_code"]
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram ha rifiutato il file (stato {s})")
        time.sleep(ATTESA)
    sys.exit("Tempo scaduto in attesa di Instagram")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", default=datetime.now(ZoneInfo("Europe/Rome")).date().isoformat())
    a.add_argument("--prova", action="store_true", help="controlla tutto senza pubblicare")
    a = a.parse_args()
    f = ROOT / "contenuti" / f"{a.data}.json"
    if not f.exists():
        return print(f"Nessun contenuto per {a.data}")
    p = json.loads(f.read_text(encoding="utf-8"))
    fatti = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}
    if a.data in fatti:
        return print(f"{a.data} risulta già pubblicato")
    file = controlla(p)
    if p["stato"] != "approvato" and not a.prova:
        return print(f"{a.data} non è approvato (stato: {p['stato']}): non pubblico")
    io = api("GET", "me", fields="user_id,username")
    io = io.get("data", [io])[0]
    if io["username"].lower() != UTENTE.lower():
        sys.exit(f"Il token appartiene a @{io['username']}, non a @{UTENTE}")
    uid = io["user_id"]
    link = [f"{SITO}/media/{p['data']}/{x.name}" for x in file]
    for u in link:
        online(u)
    if a.prova:
        return print(f"Prova riuscita: @{io['username']}, {p['tipo']}, {len(link)} file online. Nulla è stato pubblicato.")
    extra = {"caption": p["caption"], "is_ai_generated": "true" if p.get("ia") else "false"}
    if p["tipo"] == "carosello":
        figli = []
        for u, s in zip(link, p["slide"]):
            alt = " ".join(filter(None, [s.get("titolo") or s.get("libro", "").replace("-", " "), s.get("testo")]))
            figli.append(api("POST", f"{uid}/media", image_url=u, is_carousel_item="true", alt_text=alt[:1000])["id"])
        for c in figli:
            pronto(c)
        cid = api("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(figli), **extra)["id"]
    else:
        cid = api("POST", f"{uid}/media", media_type="REELS", video_url=link[0], cover_url=link[1], share_to_feed="true", **extra)["id"]
    pronto(cid)
    mid = api("POST", f"{uid}/media_publish", creation_id=cid)["id"]
    fatti[a.data] = {"id": mid, "tipo": p["tipo"]}
    REGISTRO.write_text(json.dumps(fatti, indent=2), encoding="utf-8")
    print(f"Pubblicato: {p['tipo']} {a.data}, id {mid}")


if __name__ == "__main__":
    main()
