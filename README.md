<img src="logo.svg" alt="" width="96">

# EXD-SOUNDS

Des samples de voix générés par IA, à réutiliser librement dans de la musique.

Chaque titre est fourni en entier, découpé par phrase et découpé par mot, en WAV et en MP3.

## Utiliser dans Strudel

```js
samples('github:alternative-rvb/EXD-SOUNDS')

s("pt_menos_papo_mais_acao_v1_phrases").n("<0 1 2 3>")
```

Les noms des banques sont dans [strudel.json](strudel.json): `langue_titre_complet`, `langue_titre_phrases` et `langue_titre_mots`.

## Titres

| Langue | Titre | Phrases | Mots |
| --- | --- | --- | --- |
| Créole réunionnais | [de-pye-ater](rcf/de-pye-ater) | 30 | 149 |
| Créole réunionnais | [de-pye-ater-v2](rcf/de-pye-ater-v2) | 16 | 80 |
| Portugais du Brésil | [menos-papo-mais-acao-v1](pt/menos-papo-mais-acao-v1) | 8 | 42 |
| Portugais du Brésil | [menos-papo-mais-acao-v2](pt/menos-papo-mais-acao-v2) | 12 | 66 |
| Portugais du Brésil | [sonho-na-mochila](pt/sonho-na-mochila) | 16 | 84 |

## Ajouter un titre ou une langue

Un dossier par langue (`pt/`, `fr/`), puis un dossier par titre. Lancer les étapes de `.claude/skills/decouper-samples/SKILL.md` avec le code de la langue: le dossier se crée, et le lecteur l'affiche après `decouper.py index`.

## Lecteur

Téléchargez le dépôt et ouvrez `lecteur.html` dans un navigateur: un clic sur un nom joue le son, avec son spectre et ses paroles. La page est générée par `decouper.py index` depuis `outils/lecteur.html`. La vue Buzzer joue les phrases ou les mots sur des pads, au clic ou au clavier, avec recherche, favoris, boucle et vitesse. Pour rogner un son, lancer `decouper.py servir` et ouvrir l'adresse affichée: sous chaque phrase ou mot, deux poignées choisissent la partie à garder et « Enregistrer » écrase le son, « Enregistrer sous » en crée un dans `extraits/`. Le bouton dossier ouvre n'importe quel dossier de sons et de vidéos (sous-titres lus depuis un fichier `.srt` ou `.vtt` du même nom).

## À savoir

- Les voix et les chants sont générés par une IA.
- Le découpage est automatique: certains mots, surtout très courts, peuvent être coupés de travers.

## Licence

[CC0 1.0](LICENSE): usage libre, y compris commercial, sans obligation de citer.

CC0 abandonne les droits que l'auteur de ce dépôt pourrait avoir. Elle ne remplace pas les conditions du service d'IA utilisé, et ne garantit pas qu'un son généré ne ressemble à aucune oeuvre existante.
