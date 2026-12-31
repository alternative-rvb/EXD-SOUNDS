---
name: decouper-samples
description: Découper une voix générée par IA en audio complet, phrases et mots (WAV et MP3) pour EXD-SOUNDS et Strudel. À utiliser dès qu'on ajoute un titre, qu'on isole une voix d'une musique ou qu'on corrige une coupe.
---

# Découper des samples

## Ce qu'il faut recevoir

- Le MP4 avec ses sous-titres, pour les paroles.
- La voix déjà isolée de la musique, en WAV de préférence (MP3 à défaut). Sans elle, l'isoler avec la commande `voix`.

## Installation, une fois

```bash
python3 -m venv ~/.venvs/exd-sounds
~/.venvs/exd-sounds/bin/pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
~/.venvs/exd-sounds/bin/pip install faster-whisper demucs
# faster-whisper ne sert qu a relire les coupes; caler telecharge son modele (1,2 Go) au premier usage
```

Il faut aussi `ffmpeg`. Ne pas installer dans un dossier synchronisé ni dans `/tmp`.

## Étapes

À la racine du dépôt, avec `P=~/.venvs/exd-sounds/bin/python`, `S=sources/<fichier>` et `T=<titre>`.

1. Mettre les fichiers reçus dans `sources/`, renommés d'après le titre (`mon-titre.mp4`).
2. `$P outils/decouper.py paroles $S.mp4 pt $T`, puis **relire `pt/$T/paroles.txt`** en le comparant à ce qui est chanté: les sous-titres oublient souvent les refrains répétés.
3. S'il y a de la musique: `$P outils/decouper.py voix $S.mp4 sources/$T-voix.wav`, et utiliser ce fichier ensuite.
4. `$P outils/decouper.py caler <audio> pt $T`
5. `$P outils/decouper.py couper pt/$T <audio>`
6. `$P outils/decouper.py index`
7. Ajouter le titre au tableau du `README.md`.

## Corriger une coupe

À l'oreille: lancer `$P outils/decouper.py servir`, ouvrir http://localhost:8766/lecteur.html, choisir une phrase ou un mot, glisser les poignées puis « Enregistrer » (écrase) ou « Enregistrer sous » (nouveau son dans `extraits/`). Les fichiers et `decoupage.json` sont écrits tout de suite. Sans le serveur (page ouverte par double-clic), « Exporter les corrections » donne un fichier à passer à `$P outils/decouper.py corriger <corrections.json>`. Relancer `caler` sur le titre efface ces corrections.

À la main: dans `pt/$T/decoupage.json`, les mots marqués `douteux` sont à vérifier en premier. Changer `debut` ou `fin` (en secondes), puis relancer `couper pt/$T` sans audio, et `index`.

## Limites

Sur un flot continu, les coupes par mot sont moins nettes que les phrases. Une voix isolée d'une musique garde souvent des restes: les signaler et faire écouter.
