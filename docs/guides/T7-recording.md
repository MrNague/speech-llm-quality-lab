# T7 : enregistrer les 30 questions avec deux voix

Il faut 60 prises : 30 questions, lues par deux personnes. Compter environ 20 minutes par voix.
Tout reste dans `data/local/questions/`, que Git ignore.

## 1. Installer le son, une seule fois

```powershell
python -m pip install sounddevice==0.5.3
```

Sous Windows, placer le projet dans un dossier au chemin court, par exemple `C:\quality-lab`. Dans un
dossier très profond, la bibliothèque audio ne se charge pas.

## 2. Enregistrer

Chaque personne choisit un nom court, sans son vrai nom : `voix1`, `voix2`.

```powershell
python -m quality_lab record --speaker voix1
```

Le programme demande d'abord l'accord de la personne. Ensuite, pour chaque question : Entrée, lire la
phrase à voix naturelle, Entrée. Il fait réécouter la prise, puis propose de la garder ou de la refaire.
`q` arrête. La même commande reprend plus tard à la première question manquante.

Une prise trop courte, trop longue, presque silencieuse ou saturée est refusée tout de suite.

Pour remplacer une seule prise :

```powershell
python -m quality_lab record --speaker voix1 --redo Q-001
```

L'ancienne prise va dans `archive/`.

## 3. Vérifier l'autre voix

Chacun écoute les prises de l'autre et note ce qui a été réellement dit.

```powershell
python -m quality_lab review --reviewer voix2
```

Garder les hésitations (« euh ») et les mots oubliés : la référence est ce que l'on entend, pas ce qui
était prévu. Une nouvelle prise demande une nouvelle écoute.

Pour corriger une vérification : ajouter `--redo Q-001`.

## 4. Contrôler et transcrire

```powershell
python -m quality_lab validate --config configs/questions.json
python -m quality_lab run --config configs/questions.json
```

Une seule fois avant `run` : installer `requirements-asr.lock`, puis télécharger Whisper (environ 480 Mo) avec
`python scripts/download_asr_model.py --size small`. Compter environ 22 secondes par prise. Ce réglage ne transcrit que les questions `dev`.
Les questions `test` attendent l'expérience finale.

## Supprimer une voix

Effacer les fichiers de la personne dans `audio/` et `archive/`, son entrée dans `speakers.json` et ses
lignes dans `reviews.json`, puis relancer `review`. Effacer aussi les runs qui contiennent
ses transcriptions, dans `%LOCALAPPDATA%\QualityLab\runs`.

## Limite connue

« 12 mois » et « douze mois » comptent encore comme des mots différents dans le WER. À traiter avec T6,
avant toute mesure finale.
