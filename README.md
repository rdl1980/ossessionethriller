# Ossessione Thriller

Sito e pubblicazione automatica su Instagram (@ossessionethriller).

## Come funziona

- `data/libri.json`: catalogo e recensioni. `python scripts/build.py` rigenera il sito.
- `contenuti/AAAA-MM-GG.json`: un contenuto al giorno. `python scripts/render.py` crea immagini e video in `media/`.
- `.github/workflows/pubblica.yml`: ogni giorno alle 18:17 (19:17 con l'ora legale) pubblica il contenuto del giorno, **solo se** `stato` è `approvato`.
- `data/pubblicati.json`: registro di ciò che è uscito, evita i doppioni.

L'orario è indicativo: GitHub può avviare i lavori programmati con ritardo.

## Configurazione, una volta sola

1. **Instagram**: Impostazioni > Tipo di account > passa a un account professionale (Creator o Business).
2. **Buffer**: crea un account su https://buffer.com e collega Instagram con *Connect to Instagram* (non serve Facebook).
3. **Chiave API**: su Buffer, Settings > API. Servono lettura account, lettura e scrittura dei post, `assets:read` e `assets:write`.
4. **GitHub**: nella repo, Settings > Secrets and variables > Actions > New repository secret. Nome `BUFFER_API_KEY`, valore la chiave.
5. **Prova**: Actions > Pubblica su Instagram > Run workflow, data `2027-01-04`, casella prova attiva. Crea una bozza in Buffer, su Instagram non esce nulla.

Le chiavi vanno solo nei Secrets, mai nei file o in chat.
