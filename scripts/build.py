"""Genera il sito da data/libri.json. Uso: python scripts/build.py
I libri senza "voto" e "data" entrano nel catalogo come «Non ancora votato», in fondo, e mai in home."""
import json, re
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
MESI = "GEN FEB MAR APR MAG GIU LUG AGO SET OTT NOV DIC".split()
GENERI = {"Legal": "Legal & Spy", "Giallo": "Giallo & Mistero"}

e = lambda s: escape(str(s), quote=True)
url = lambda p: quote(p, safe="/")
genere = lambda b: e(GENERI.get(b["genere"], b["genere"]))
pagina = lambda b: f"recensione-{b['slug']}.html"


def data_it(iso):
    a, m, g = iso.split("-")
    return f"{int(g)} {MESI[int(m) - 1]} {a}"


def titolo(b):
    t = e(b["titolo"])
    return f'<a href="{pagina(b)}">{t}</a>' if b.get("recensione") else t


def voto(b):
    return f"<strong>{b['voto']}</strong>/5" if "voto" in b else "Non ancora votato"


def card(b):
    return f'''      <article class="ot-rev-card ot-card" data-genre="{e(b['genere'])}" data-score="{b.get('voto', '')}" data-title="{e(b['titolo'])}" data-date="{b.get('data', '')}">
        <img class="ot-rev-cover" src="{url(b['cover'])}" alt="Copertina di {e(b['titolo'])}" loading="lazy">
        <div>
          <div class="ot-rev-genre">{genere(b)}</div>
          <h2 class="ot-rev-title">{titolo(b)}</h2>
          <div class="ot-rev-author">{e(b['autore'])}</div>
          <p style="font-size: 14px; line-height: 1.55; color: var(--text-muted); margin: 0 0 12px;">{e(b['sintesi'])}</p>
          <div class="ot-score">{voto(b)}</div>
        </div>
      </article>'''


def card_home(b):
    return f'''        <article class="ot-card">
          <img src="{url(b['cover'])}" alt="Copertina di {e(b['titolo'])}" style="width: 100%; aspect-ratio: 3/2; object-fit: contain; background: #000; border-bottom: 1px solid var(--border-card);">
          <div style="padding: 20px;">
            <div class="ot-rev-genre">{genere(b)}</div>
            <h3 class="ot-rev-title">{titolo(b)}</h3>
            <div class="ot-rev-author">{e(b['autore'])}</div>
            <p style="font-size: 14.5px; line-height: 1.55; color: var(--text-muted); margin: 0 0 16px;">{e(b['sintesi'])}</p>
            <div style="display: flex; justify-content: space-between; border-top: 1px solid var(--border-card); padding-top: 12px; font-family: var(--font-mono); font-size: 12px; color: var(--text-faint);">
              <span class="ot-score"><strong>{b['voto']}</strong>/5</span>
              <span>{data_it(b['data']).lower()}</span>
            </div>
          </div>
        </article>'''


def correlato(b):
    return f'''      <article class="ot-rev-card ot-card">
        <img class="ot-rev-cover" src="{url(b['cover'])}" alt="Copertina di {e(b['titolo'])}" style="width: 70px; height: 104px;">
        <div>
          <div class="ot-rev-genre">{genere(b)}</div>
          <h3 class="ot-rev-title" style="font-size: 18px;">{titolo(b)}</h3>
          <div class="ot-rev-author">{e(b['autore'])}</div>
        </div>
      </article>'''


def blocco(x):
    (tipo, t), = x.items()
    t = e(t)
    return {
        "h": f'<h2 style="font-family: var(--font-heading); font-weight: 600; font-size: 26px; color: var(--text); text-transform: uppercase; margin: 0 0 14px;">{t}</h2>',
        "p": f'<p style="font-size: 18px; line-height: 1.78; color: #c2bcb6; margin: 0 0 22px;">{t}</p>',
        "q": f'<blockquote class="ot-blockquote"><p>«{t}»</p></blockquote>',
        "c": f'<div style="padding: 20px 24px; background: #140a0b; border: 1px solid #2a1a1b;"><div class="ot-label" style="margin-bottom: 8px;">Consigliato a</div><p style="font-size: 16px; line-height: 1.6; color: #c2bcb6; margin: 0;">{t}</p></div>',
    }[tipo]


def barra(nome, v):
    return f'''          <div>
            <div style="display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 11px; color: var(--text-muted); text-transform: uppercase; letter-spacing: .1em; margin-bottom: 5px;"><span>{e(nome)}</span><span style="color: var(--text-dim);">{v}/5</span></div>
            <div class="ot-rating-bar-track"><div class="ot-rating-bar-fill" style="width: {v * 20:g}%;"></div></div>
          </div>'''


def riga(k, v):
    return f'        <div class="ot-scheda-row"><span class="key">{e(k)}</span><span class="val">{e(v)}</span></div>'


def inserisci(file, nome, html):
    p = ROOT / file
    s = p.read_text(encoding="utf-8")
    a, b = f"<!-- GEN:{nome} -->", f"<!-- /GEN:{nome} -->"
    if a not in s or b not in s:
        raise SystemExit(f"{file}: mancano i marcatori GEN:{nome}")
    p.write_text(s[: s.index(a) + len(a)] + "\n" + html + "\n        " + s[s.index(b):], encoding="utf-8", newline="\n")


def main():
    libri = json.loads((ROOT / "data/libri.json").read_text(encoding="utf-8"))
    libri.sort(key=lambda b: b.get("data", ""), reverse=True)
    per_slug = {b["slug"]: b for b in libri}
    for b in libri:
        if not (ROOT / b["cover"]).exists():
            raise SystemExit(f"Copertina mancante: {b['cover']}")
    inserisci("recensioni.html", "catalogo", "\n\n".join(map(card, libri)))
    inserisci("index.html", "ultime", "\n\n".join(map(card_home, [b for b in libri if "voto" in b][:3])))
    modello = (ROOT / "templates/recensione.html").read_text(encoding="utf-8")
    n = 0
    for b in libri:
        r = b.get("recensione")
        if not r:
            continue
        if "voto" not in b or "data" not in b:
            raise SystemExit(f"{b['slug']}: la recensione completa richiede voto e data")
        valori = {
            "titolo": e(b["titolo"]), "autore": e(b["autore"]), "genere": genere(b),
            "occhiello": e(r["occhiello"]), "data_it": data_it(b["data"]), "voto": b["voto"],
            "cover": url(b["cover"]),
            "voti": "\n".join(barra(k, v) for k, v in r["voti"].items()),
            "corpo": "\n      ".join(map(blocco, r["corpo"])),
            "scheda": "\n".join([riga("Autore", b["autore"])] + [riga(k, v) for k, v in r["scheda"].items()]),
            "correlati": "\n\n".join(correlato(per_slug[s]) for s in r["correlati"]),
        }
        html = re.sub(r"\{\{(\w+)\}\}", lambda m: str(valori[m[1]]), modello)
        (ROOT / pagina(b)).write_text(html, encoding="utf-8", newline="\n")
        n += 1
    print(f"Sito generato: {len(libri)} libri, {n} recensioni complete")


if __name__ == "__main__":
    main()
