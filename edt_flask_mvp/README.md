# Emploi du Temps UMI — MVP Web (Flask)

## 1) Prérequis
- Windows 10/11
- Python 3.10+ (recommandé 3.12)
- Connexion Internet pour `pip install`

## 2) Installation (une seule fois)
Ouvrez **Invite de commandes** dans le dossier du projet puis :
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 3) Lancer l'application
```
python app.py
```
Puis ouvrez votre navigateur sur: http://127.0.0.1:5000

> Pour qu'un coordinateur distant teste sur votre réseau local, donnez-lui l'URL
> avec votre IP locale, par ex. `http://192.168.1.23:5000`
> (Votre PC doit rester allumé; vérifiez votre pare-feu si nécessaire).

## 4) Étapes d'utilisation
1. Allez sur **Accueil** → bouton **Charger / Remplacer les fichiers** pour importer vos Excel.
2. Ouvrez **Séances** pour visualiser les cours détectés.
3. Ouvrez **Conflits** pour voir : conflit salle, prof, capacité.
4. **Exporter → Rapport Conflits (Excel)** pour télécharger un fichier récap.

## 5) Données d'exemple
Le dossier `data/` contient des fichiers d'exemple :  
- `structure_filieres_EXEMPLE.xlsx`  
- `salles_EXEMPLE.xlsx`  
- `enseignants_EXEMPLE.xlsx`  
- `creneaux_EXEMPLE.xlsx`  
- `sessions_EXEMPLE.xlsx`

Vous pouvez démarrer sans rien changer, puis remplacer par vos fichiers.

## 6) Limitations MVP
- Les règles avancées (permutations, indispos détaillées) ne sont pas encore activées.
- Persistance simple : les pages relisent les fichiers `data/` à chaque affichage.
- Pas d'authentification (ajoutable plus tard : Admin / Coordinateur).
