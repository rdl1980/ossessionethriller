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
2. **App Meta**: su https://developers.facebook.com/apps crea un'app di tipo Business e aggiungi il prodotto Instagram.
3. **Token**: Instagram > API setup with Instagram business login > aggiungi l'account e premi *Generate token*. Servono i permessi `instagram_business_basic` e `instagram_business_content_publish`. Il token dura 60 giorni.
4. **GitHub**: nella repo, Settings > Secrets and variables > Actions > New repository secret. Nome `IG_TOKEN`, valore il token.
5. **Rinnovo automatico**: crea un token GitHub *fine-grained* limitato a questa repo, permesso *Secrets: read and write*, e salvalo come secret `GH_PAT`. Senza, il token Instagram va rigenerato a mano entro 60 giorni.
6. **Prova**: Actions > Pubblica su Instagram > Run workflow, data `2027-01-04`, casella prova attiva. Non pubblica nulla.

I token vanno solo nei Secrets, mai nei file o in chat.
