# EXD-SOUNDS

Dépôt public de samples de voix générés par IA, libres (CC0 1.0), lus par Strudel.

## Structure

- `<langue>/<titre>/`: `paroles.txt` (une phrase par ligne), `decoupage.json` (temps de chaque mot), puis `complet/`, `phrases/`, `mots/`, chacun en WAV et MP3.
- `outils/decouper.py`: tout le découpage.
- `strudel.json`: généré par `decouper.py index`, ne pas l'éditer à la main.
- `sources/`: vidéos et audios d'origine, ignorés par Git.

## Règles

- Pour ajouter ou corriger un titre, suivre le skill `decouper-samples`.
- Langue en code court (`pt`, `fr`), titre en minuscules avec des tirets.
- Voix seule: aucun sample contenant de la musique.
- Ne publier que ce qui est généré par IA avec un service qui autorise la redistribution. Pas d'imitation d'une personne réelle ni de paroles d'un tiers.
- Dépôt public: jamais de chemin personnel, de secret ni de donnée personnelle.
- Ne pas commiter ni pousser sans accord explicite.
- Dire ce qui n'a pas été écouté: le script contrôle le texte, pas le son.
