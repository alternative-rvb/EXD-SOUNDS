#!/usr/bin/env python3
"""Decoupe une voix en audio complet, phrases et mots, en WAV et MP3.

    decouper.py voix <audio> <sortie.wav>          # si le son contient de la musique: isole la voix
    decouper.py paroles <video.mp4> <langue> <titre> # paroles.txt tire des sous-titres, a relire
    decouper.py caler <audio> <langue> <titre>        # ecrit <langue>/<titre>/decoupage.json
    decouper.py couper <langue>/<titre> [<audio>]     # coupe d'apres decoupage.json
    decouper.py corriger <corrections.json>           # applique les coupes ajustees dans lecteur.html
    decouper.py servir                                # lecteur sur http://localhost:8766, avec rognage
    decouper.py index                                 # regenere lecteur.html et strudel.json

Les paroles exactes sont lues dans <langue>/<titre>/paroles.txt (une phrase par ligne).
"""
import base64, json, re, subprocess, sys, unicodedata
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
R = 44100
# NOTE: adresse publique des fichiers, lue par strudel.cc
BASE = "https://raw.githubusercontent.com/alternative-rvb/EXD-SOUNDS/main/"


def lire(audio, canaux=2, frequence=R):
    brut = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-vn", "-ac", str(canaux), "-ar", str(frequence), "-f", "f32le", "-"],
                          check=True, capture_output=True).stdout
    return np.frombuffer(brut, np.float32).reshape(-1, canaux)


def ecrire(son, chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    for ext, codec in (("wav", ["-c:a", "pcm_s16le"]), ("mp3", ["-c:a", "libmp3lame", "-b:a", "192k"])):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(R), "-ac", "2", "-i", "-", *codec, f"{chemin}.{ext}"],
                       input=np.ascontiguousarray(son).tobytes(), check=True)


def voix(audio, sortie):
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model

    modele = get_model("htdemucs")
    son = torch.from_numpy(lire(audio).T.copy())
    moyenne, ecart = son.mean(), son.std() + 1e-8
    pistes = apply_model(modele, ((son - moyenne) / ecart)[None], split=True, overlap=0.25)[0]
    chant = (pistes[modele.sources.index("vocals")] * ecart + moyenne).clamp(-1, 1).T.numpy()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(R), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", str(sortie)],
                   input=np.ascontiguousarray(chant).tobytes(), check=True)
    print("voix ecrite dans", sortie)


def paroles(video, langue, titre):
    srt = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:s:0", "-f", "srt", "-"],
                         check=True, capture_output=True, text=True).stdout
    lignes = []
    for bloc in srt.strip().split("\n\n"):
        vues = [re.sub(r"♪|\[[0-9.:]+\]|<[^>]*>", "", l).strip().rstrip(",.") for l in bloc.splitlines()[2:]]
        vues = [l for l in vues if l]
        # NOTE: les sous-titres defilent: on n'ajoute que les lignes pas encore recopiees
        deja = next((n for n in range(len(vues), 0, -1) if lignes[-n:] == vues[:n]), 0)
        lignes += vues[deja:]
    dossier = RACINE / langue / titre
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "paroles.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(len(lignes), "lignes dans", dossier / "paroles.txt", "- a relire avant caler")


def simple(texte):
    sans = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", sans).strip("-")


def fin_du_son(energie, t, limite, seuil):
    """Premier instant apres t suivi de 80 ms de silence, sans depasser limite."""
    i, calme = int(t * 100), 0
    while i < min(int(limite * 100), len(energie)):
        calme = calme + 1 if energie[i] < seuil else 0
        if calme == 8:
            return min(limite, (i - 7) / 100 + 0.02)
        i += 1
    return limite


def caler(audio, langue, titre):
    """Place chaque mot des paroles sur la voix (alignement force, modele MMS)."""
    import torch
    from torchaudio.pipelines import MMS_FA

    dossier = RACINE / langue / titre
    lignes = [l.strip() for l in (dossier / "paroles.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    mots = [{"ligne": i, "mot": m.strip(".,;:!?\"'«»()")} for i, l in enumerate(lignes) for m in l.split()]
    mots = [m for m in mots if simple(m["mot"])]
    # NOTE: "*" entre les lignes absorbe ce qui n'est pas dans les paroles (intro, "oh oh")
    jetons = []
    for k, m in enumerate(mots):
        if not k or m["ligne"] != mots[k - 1]["ligne"]:
            jetons.append("*")
        jetons.append(simple(m["mot"]).replace("-", ""))
    jetons.append("*")
    son = lire(audio, 1, 16000)[:, 0].copy()
    modele, dico = MMS_FA.get_model(with_star=True), MMS_FA.get_dict(star="*")
    with torch.inference_mode():
        emission, _ = modele(torch.from_numpy(son)[None])
    chemins = MMS_FA.get_aligner()(emission[0], [[dico[c] for c in j] for j in jetons])
    pas = len(son) / emission.shape[1] / 16000
    places = [(c[0].start * pas, c[-1].end * pas, float(np.mean([s.score for s in c]))) for c, j in zip(chemins, jetons) if j != "*"]
    energie = [np.sqrt(np.square(son[i:i + 160]).mean()) for i in range(0, len(son) - 159, 160)]
    seuil = 0.08 * np.percentile(energie, 95)
    avant = 0.0
    for k, (m, (debut, fin, score)) in enumerate(zip(mots, places)):
        limite = places[k + 1][0] - 0.02 if k + 1 < len(places) else len(son) / 16000
        m["debut"] = round(max(avant, debut - 0.02), 3)
        avant = fin_du_son(energie, fin, max(fin, limite), seuil)
        m["fin"] = round(float(avant), 3)
        if score < 0.3:
            m["douteux"] = True
    (dossier / "decoupage.json").write_text(json.dumps({"lignes": lignes, "mots": mots, "source": Path(audio).name}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(titre, len(mots), "mots,", sum("douteux" in m for m in mots), "a verifier")


def extrait(son, debut, fin):
    morceau = son[int(debut * R):int(fin * R)].copy()
    for n, sens in ((int(0.005 * R), 1), (int(0.015 * R), -1)):
        n = min(n, len(morceau) // 2)
        if n:
            rampe = np.linspace(0, 1, n, dtype=np.float32)[:, None]
            if sens == 1:
                morceau[:n] *= rampe
            else:
                morceau[-n:] *= rampe[::-1]
    return morceau


def bornes_phrase(d, i):
    """Coupe d'une phrase: celle reglee a la main, sinon du premier au dernier mot."""
    mots = [m for m in d["mots"] if m["ligne"] == i]
    return d.get("phrases", {}).get(str(i)) or [mots[0]["debut"], mots[-1]["fin"]]


def couper(titre, audio=None):
    dossier = RACINE / titre
    d = json.loads((dossier / "decoupage.json").read_text(encoding="utf-8"))
    complet = dossier / "complet" / f"{dossier.name}.wav"
    son = lire(audio or complet)
    if audio:
        ecrire(son, complet.with_suffix(""))
    for sorte in ("phrases", "mots"):
        for vieux in (dossier / sorte).glob("*.*"):
            vieux.unlink()
    for i, ligne in enumerate(d["lignes"]):
        if any(m["ligne"] == i for m in d["mots"]):
            ecrire(extrait(son, *bornes_phrase(d, i)), dossier / "phrases" / f"{i + 1:02d}_{simple(ligne)[:40]}")
    for k, m in enumerate(d["mots"]):
        ecrire(extrait(son, m["debut"], m["fin"]), dossier / "mots" / f"{k + 1:03d}_{simple(m['mot'])}")
    for nom, coupe in d.get("extraits", {}).items():
        ecrire(extrait(son, *coupe), dossier / "extraits" / nom)
    print(dossier.name, "coupe")


def titre_de(fichier):
    chemin = Path(fichier)
    dossier = (RACINE / chemin.parts[-4] / chemin.parts[-3]).resolve()
    assert dossier.parent.parent == RACINE and chemin.parts[-2] in ("complet", "phrases", "mots", "extraits"), fichier
    return dossier


def appliquer(c, titres):
    """Reporte une coupe {fichier, debut, fin} dans le decoupage de son titre, pour ce son seul."""
    chemin = Path(c["fichier"])
    dossier, sorte = titre_de(chemin), chemin.parts[-2]
    assert sorte != "complet", "l'audio complet ne s'ecrase pas"
    d = titres.setdefault(f"{dossier.parent.name}/{dossier.name}", json.loads((dossier / "decoupage.json").read_text(encoding="utf-8")))
    debut, fin = round(float(c["debut"]), 3), round(float(c["fin"]), 3)
    assert 0 <= debut and fin - debut >= 0.02, "coupe vide"
    if sorte == "extraits":
        d.setdefault("extraits", {})[chemin.stem] = [debut, fin]
        return dossier, d, dossier / sorte / chemin.stem, [debut, fin]
    n = int(chemin.name.split("_")[0]) - 1
    if sorte == "mots":
        d["mots"][n].update(debut=debut, fin=fin)
    else:
        d.setdefault("phrases", {})[str(n)] = [debut, fin]
    wav = next((dossier / sorte).glob(f"{n + 1:0{2 if sorte == 'phrases' else 3}d}_*.wav"))
    return dossier, d, wav.with_suffix(""), [debut, fin]


def enregistrer(dossier, d):
    (dossier / "decoupage.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def corriger(fichier):
    """Applique les coupes exportees par le lecteur, puis recoupe les titres touches."""
    titres = {}
    for c in json.loads(Path(fichier).read_text(encoding="utf-8")):
        appliquer(c, titres)
    for titre, d in titres.items():
        enregistrer(RACINE / titre, d)
        couper(titre)
    index()


def rogner(c):
    """Reecrit le son touche, ou en cree un dans extraits/ si un nom est donne."""
    if "nom" in c:
        nom = simple(c["nom"])[:60]
        assert nom, "nom vide"
        base = titre_de(c["fichier"]) / "extraits" / nom
        if base.with_suffix(".wav").exists():
            raise FileExistsError(nom)
        c = {**c, "fichier": base.with_suffix(".mp3").as_posix()}
    dossier, d, base, coupe = appliquer(c, {})
    morceau = extrait(lire(dossier / "complet" / f"{dossier.name}.wav"), *coupe)
    assert len(morceau) > R // 100, "coupe hors du son"
    ecrire(morceau, base)
    enregistrer(dossier, d)
    wav = base.with_suffix(".wav")
    return {wav.with_suffix(".mp3").relative_to(RACINE).as_posix(): {"coupe": coupe, **spectre(wav)}}


def servir(port="8766"):
    """Sert le lecteur sur cet ordinateur seulement, pour rogner les sons depuis la page."""
    import io, threading
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    verrou, perime = threading.Lock(), threading.Event()
    hotes = {f"localhost:{port}", f"127.0.0.1:{port}"}

    class Lecteur(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Accept-Ranges", "bytes")
            super().end_headers()

        def send_head(self):
            # NOTE: un autre nom d'hote qui pointe ici est refuse
            if self.headers.get("Host") not in hotes:
                return self.send_error(403)
            # NOTE: sans les requetes partielles, le navigateur ne peut pas se placer dans un son
            plage = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            chemin = Path(self.translate_path(self.path))
            if not plage or not chemin.is_file():
                return super().send_head()
            data = chemin.read_bytes()
            debut, fin = int(plage[1]), min(int(plage[2] or len(data) - 1), len(data) - 1)
            if debut > fin:
                return self.send_error(416)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(str(chemin)))
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{len(data)}")
            self.send_header("Content-Length", str(fin - debut + 1))
            self.end_headers()
            return io.BytesIO(data[debut:fin + 1])

        def do_POST(self):
            # NOTE: le type JSON empeche un autre site d'envoyer une coupe
            if self.path != "/rogner" or self.headers.get("Host") not in hotes or self.headers.get("Content-Type") != "application/json":
                return self.send_error(403)
            try:
                with verrou:
                    neuf = rogner(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            except FileExistsError:
                return self.send_error(409)
            except Exception as erreur:
                print("coupe refusee:", erreur)
                return self.send_error(400)
            perime.set()
            corps = json.dumps(neuf).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

    def regenerer():
        while True:
            perime.wait()
            with verrou:
                perime.clear()
                page()

    serveur = ThreadingHTTPServer(("127.0.0.1", int(port)), partial(Lecteur, directory=str(RACINE)))
    threading.Thread(target=regenerer, daemon=True).start()
    print(f"Lecteur sur http://localhost:{port}/lecteur.html (Ctrl+C pour arreter)", flush=True)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        with verrou:
            if perime.is_set():
                page()


def enveloppe(wav):
    """Crete toutes les 10 ms, pour dessiner la zone autour d'une coupe."""
    son = np.abs(lire(wav, 1, 8000)[:, 0])
    son = son[:len(son) // 80 * 80].reshape(-1, 80).max(1)
    return base64.b64encode((son / (son.max() + 1e-9) * 255).astype(np.uint8).tobytes()).decode()


def spectre(wav):
    """Duree, spectre (48 bandes) et forme d'onde d'un WAV, en base64 pour la page."""
    son = lire(wav, 1, 24000)[:, 0]
    duree = len(son) / 24000
    colonnes = int(min(900, max(60, duree * 80)))
    fenetre = np.hanning(1024)
    bords = np.geomspace(4, 512, 49).astype(int)
    large = np.pad(son, 512)
    image, onde = [], []
    for k in range(colonnes):
        i = int(k * len(son) / colonnes)
        amplitude = np.abs(np.fft.rfft(large[i:i + 1024] * fenetre))
        image.append([amplitude[a:max(a + 1, b)].max() for a, b in zip(bords, bords[1:])])
        onde.append(np.abs(son[i:int((k + 1) * len(son) / colonnes) + 1]).max())
    niveaux = 20 * np.log10(np.array(image) + 1e-9)
    image = np.clip((niveaux - niveaux.max() + 65) / 65, 0, 1)
    onde = np.array(onde) / (max(onde) + 1e-9)
    code = lambda v: base64.b64encode((v * 255).astype(np.uint8).tobytes()).decode()
    return {"duree": round(duree, 3), "spectre": code(image), "onde": code(onde)}


def soustitres(video):
    srt = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:s:0", "-f", "srt", "-"],
                         capture_output=True, text=True).stdout
    cues = []
    for bloc in srt.strip().split("\n\n"):
        lignes = bloc.splitlines()
        if len(lignes) < 3:
            continue
        temps = [int(h) * 3600 + int(m) * 60 + float(s.replace(",", ".")) for h, m, s in re.findall(r"(\d+):(\d+):([\d,]+)", lignes[1])]
        texte = "\n".join(re.sub(r"\[[0-9.:]+\]|<[^>]*>", "", l).strip() for l in lignes[2:])
        cues.append([*temps, texte])
    return cues


def page():
    """Ecrit lecteur.html (depuis outils/lecteur.html) et la liste locale des videos."""
    titres = []
    for dossier in sorted(p.parent for p in RACINE.glob("*/*/decoupage.json")):
        d = json.loads((dossier / "decoupage.json").read_text(encoding="utf-8"))
        cle = f"{dossier.parent.name}_{dossier.name}".replace("-", "_")
        phrases = [(i, l, [m for m in d["mots"] if m["ligne"] == i]) for i, l in enumerate(d["lignes"])]
        phrases = [(i, l, m) for i, l, m in phrases if m]
        sons, banques = {}, {}
        for sorte in ("complet", "phrases", "mots", "extraits"):
            fichiers = sorted((dossier / sorte).glob("*.wav"))
            if not fichiers:
                continue
            textes = [l for _, l, _ in phrases] if sorte == "phrases" else [m["mot"] for m in d["mots"]]
            sons[sorte] = []
            for n, wav in enumerate(fichiers):
                nom = dossier.name if sorte == "complet" else wav.stem if sorte == "extraits" else textes[n]
                s = {"num": "" if sorte == "complet" else n + 1, "nom": nom, "texte": "" if sorte == "complet" else nom,
                     "fichier": wav.with_suffix(".mp3").relative_to(RACINE).as_posix(), **spectre(wav)}
                if sorte == "extraits":
                    s["ligne"] = n
                    if wav.stem in d.get("extraits", {}):
                        s["coupe"] = d["extraits"][wav.stem]
                elif sorte != "complet":
                    # NOTE: numero de phrase, donne la couleur des pads du buzzer
                    s["ligne"] = phrases[n][0] if sorte == "phrases" else d["mots"][n]["ligne"]
                    s["coupe"] = bornes_phrase(d, phrases[n][0]) if sorte == "phrases" else [d["mots"][n]["debut"], d["mots"][n]["fin"]]
                else:
                    s["coupe"] = [0, s["duree"]]
                    s["reperes"] = [[*bornes_phrase(d, i), l] for i, l, _ in phrases]
                sons[sorte].append(s)
            # NOTE: n compte a partir de 0 dans Strudel
            banques[sorte] = [f"{cle}_{sorte}", 0]
        for sorte, liste in sons.items():
            for n, s in enumerate(liste):
                s["banque"] = [banques[sorte][0], n]
        titres.append({"id": dossier.name, "nom": dossier.name, "langue": dossier.parent.name, "sons": sons, "banques": {},
                       "enveloppe": enveloppe(dossier / "complet" / f"{dossier.name}.wav")})
    gabarit = (RACINE / "outils" / "lecteur.html").read_text(encoding="utf-8")
    donnees = json.dumps(titres, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (RACINE / "lecteur.html").write_text(gabarit.replace("/*DONNEES*/[]", donnees), encoding="utf-8")
    videos = [{"nom": v.stem, "fichier": v.relative_to(RACINE).as_posix(), "soustitres": soustitres(v)}
              for v in sorted((RACINE / "sources").glob("*.mp4"))]
    if (RACINE / "sources").is_dir():
        (RACINE / "sources" / "videos.js").write_text("window.VIDEOS = " + json.dumps(videos, ensure_ascii=False) + ";\n", encoding="utf-8")


def index():
    page()
    carte = {"_base": BASE}
    for dossier in sorted(p.parent for p in RACINE.glob("*/*/decoupage.json")):
        for sorte in ("complet", "phrases", "mots", "extraits"):
            fichiers = sorted((dossier / sorte).glob("*.mp3"))
            if fichiers:
                cle = f"{dossier.parent.name}_{dossier.name}_{sorte}".replace("-", "_")
                carte[cle] = [f.relative_to(RACINE).as_posix() for f in fichiers]
    (RACINE / "strudel.json").write_text(json.dumps(carte, indent=1) + "\n", encoding="utf-8")
    print(len(carte) - 1, "banques dans strudel.json")


if __name__ == "__main__":
    {"paroles": paroles, "voix": voix, "caler": caler, "couper": couper, "corriger": corriger, "servir": servir, "index": index}[sys.argv[1]](*sys.argv[2:])
