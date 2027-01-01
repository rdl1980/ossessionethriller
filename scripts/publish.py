"""Pubblica su Instagram, tramite Buffer, il contenuto approvato del giorno.
Uso: python scripts/publish.py [--data AAAA-MM-GG] [--prova]
Con --prova carica i file e crea una bozza in Buffer: su Instagram non esce nulla.
Variabili: BUFFER_API_KEY (obbligatoria), IG_USERNAME (controllo di sicurezza)."""
import argparse, base64, json, os, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ROOT = Path(__file__).resolve().parent.parent
API = os.environ.get("BUFFER_API", "https://api.buffer.com")
CARICA = os.environ.get("BUFFER_UPLOADS", "https://uploads.buffer.com/uploads")
UTENTE = os.environ.get("IG_USERNAME", "ossessionethriller")
ATTESA = float(os.environ.get("BUFFER_ATTESA", "15"))
REGISTRO = ROOT / "data/pubblicati.json"

Q_ACCOUNT = "query { account { organizations { id } } }"
Q_CANALI = """query($org: OrganizationId!) { channels(input: {organizationId: $org}) {
  id name service type isDisconnected isLocked } }"""
Q_RECENTI = """query($org: OrganizationId!, $canale: ChannelId!) {
  posts(first: 50, input: {organizationId: $org, filter: {channelIds: [$canale], status: [sent, sending, scheduled]},
    sort: [{field: createdAt, direction: desc}]}) { edges { node { id text status externalLink } } } }"""
Q_CREA = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }"""
Q_STATO = "query($id: PostId!) { post(input: {id: $id}) { status externalLink error { message } } }"


def chiave():
    k = os.environ.get("BUFFER_API_KEY", "").strip()
    if not k:
        sys.exit("Manca il secret BUFFER_API_KEY")
    return {"Authorization": "Bearer " + k}


def api(query, **variabili):
    r = requests.post(API, headers=chiave(), json={"query": query, "variables": variabili}, timeout=90)
    try:
        j = r.json()
    except ValueError:
        j = {}
    if not r.ok or j.get("errors") or not j.get("data"):
        err = (j.get("errors") or [{}])[0].get("message", r.text[:200])
        sys.exit(f"Errore Buffer {r.status_code}: {err}")
    return j["data"]


def file_media(p):
    d = ROOT / "media" / p["data"]
    return sorted(d.glob("[0-9]*.jpg")) if p["tipo"] == "carosello" else [d / "reel.mp4"]


def controlla(p):
    f = file_media(p)
    if p["tipo"] not in ("carosello", "reel"):
        sys.exit("Tipo non valido")
    if p["tipo"] == "carosello" and (len(f) != len(p["slide"]) or not 2 <= len(f) <= 10):
        sys.exit(f"Carosello con {len(f)} immagini per {len(p['slide'])} slide")
    if any(not x.exists() for x in f):
        sys.exit("File media mancanti: esegui scripts/render.py")
    if len(p["caption"]) > 2200 or p["caption"].count("#") > 30:
        sys.exit("Caption oltre i limiti di Instagram")
    return f


def canale():
    """Trova l'account Instagram giusto tra i canali collegati a Buffer."""
    for o in api(Q_ACCOUNT)["account"]["organizations"]:
        for c in api(Q_CANALI, org=o["id"])["channels"]:
            if c["service"] == "instagram" and c["name"].lstrip("@").lower() == UTENTE.lower():
                if c["isDisconnected"] or c["isLocked"]:
                    sys.exit(f"@{UTENTE} va ricollegato su Buffer")
                if c["type"] == "profile":
                    sys.exit(f"@{UTENTE} risulta personale: Buffer non può pubblicare da solo")
                return o["id"], c["id"]
    sys.exit(f"@{UTENTE} non è collegato a Buffer")


def carica(org, f):
    b = lambda s: base64.b64encode(s.encode()).decode()
    h = {**chiave(), "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
         "Upload-Metadata": f"filename {b(f.name)},organizationId {b(org)}"}
    dati = f.read_bytes()
    r = requests.post(CARICA, headers={**h, "Upload-Length": str(len(dati))}, data=dati, timeout=300)
    try:
        j = r.json()
    except ValueError:
        j = {}
    if not r.ok or j.get("status") != "ready":
        sys.exit(f"Caricamento di {f.name} non riuscito ({r.status_code}): {r.text[:200]}")
    return j["id"]


def crea_input(p, can, ids, prova):
    if p["tipo"] == "carosello":
        risorse = []
        for i, s in zip(ids, p["slide"]):
            alt = " ".join(filter(None, [s.get("titolo") or s.get("libro", "").replace("-", " "), s.get("testo")]))
            risorse.append({"image": {"id": i, "metadata": {"altText": alt[:1000]}}})
    else:
        # copertina: fotogramma della prima scena, col testo già visibile
        risorse = [{"video": {"id": ids[0], "metadata": {"thumbnailOffset": 1500}}}]
    dati = {"channelId": can, "text": p["caption"], "assets": risorse, "schedulingType": "automatic",
            "mode": "addToQueue" if prova else "shareNow",
            "metadata": {"instagram": {"type": "post" if p["tipo"] == "carosello" else "reel",
                                       "shouldShareToFeed": True, "isAiGenerated": bool(p.get("ia"))}}}
    if prova:
        dati["saveToDraft"] = True
    return dati


def esito(pid):
    """Aspetta che Buffer confermi l'uscita su Instagram."""
    for _ in range(40):
        s = api(Q_STATO, id=pid)["post"]
        if s["status"] == "sent":
            return s.get("externalLink")
        if s["status"] == "error":
            sys.exit(f"Instagram ha rifiutato il post: {(s.get('error') or {}).get('message', 'motivo non indicato')}")
        time.sleep(ATTESA)
    print("::warning::Buffer non ha ancora confermato l'uscita: controlla su Instagram")


def registra(fatti, p, pid, link=None):
    fatti[p["data"]] = {"id": pid, "tipo": p["tipo"], **({"link": link} if link else {})}
    REGISTRO.write_text(json.dumps(fatti, indent=2), encoding="utf-8")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", default=datetime.now(ZoneInfo("Europe/Rome")).date().isoformat())
    a.add_argument("--prova", action="store_true", help="crea solo una bozza in Buffer")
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
    org, can = canale()
    if not a.prova:
        # se un'esecuzione precedente ha pubblicato ma non ha salvato il registro, evita il doppione
        for e in api(Q_RECENTI, org=org, canale=can)["posts"]["edges"]:
            if e["node"]["text"].strip() == p["caption"].strip():
                registra(fatti, p, e["node"]["id"], e["node"].get("externalLink"))
                return print(f"{a.data} è già su Buffer ({e['node']['status']}): aggiorno solo il registro")
    ids = [carica(org, x) for x in file]
    r = api(Q_CREA, input=crea_input(p, can, ids, a.prova))["createPost"]
    if not r.get("post"):
        sys.exit(f"Buffer ha rifiutato il post: {r.get('message')}")
    pid = r["post"]["id"]
    if a.prova:
        return print(f"Prova riuscita: bozza {p['tipo']} creata in Buffer per @{UTENTE}, {len(ids)} file. Su Instagram non è uscito nulla.")
    registra(fatti, p, pid, esito(pid))
    print(f"Pubblicato: {p['tipo']} {a.data}, id {pid}")


if __name__ == "__main__":
    main()
