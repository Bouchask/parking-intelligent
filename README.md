# Parking intelligent

## Préparer une copie du dépôt

Les images et vidéos de démonstration, les poids et la base locale sont exclus de Git. Avant le premier lancement, placer la vue aérienne de calibration dans `public/reference.jpg`. Cette image est indispensable au démarrage. Pour une autre vue, adapter les coordonnées dans `vision.py` et les tests. Sur macOS, compiler le lecteur avec `swiftc read.swift -o read-sign`.

## Lancement local

Depuis ce dossier, exécuter `./start.sh` puis ouvrir http://127.0.0.1:3000. Les dépendances sont déjà présentes sur ce Mac. Pour une nouvelle installation, utiliser `python3 -m pip install -r requirements.txt` et `npm ci`, puis fournir les poids. Usage local uniquement.

Le script régénère les résultats avant le démarrage. Déposer les poids officiels Ultralytics YOLO11 OBB DOTA sous le nom `yolo11s-obb.pt` à la racine puis relancer. Sans ce fichier, le programme utilise le modèle local yolov8n.pt. Au démarrage, start.sh tente de télécharger les poids YOLO11s OBB depuis GitHub si absents. Vérification sur la photo de référence avec `python3 test_scan.py`.

La photo vient du dossier local smart-parking-detection/data/images/parking_top_angle.jpg. Six rangées sont calibrées (71 places, lignes 1 à 6 de gauche à droite dans l’ordre D, E, A, B, C, F). F11 est la place ajoutée au-dessus de F01 pour conserver les réservations existantes. Pour une autre caméra, remplacer public/reference.jpg, redéfinir rows et exit_point dans vision.py sur une grille de 750 × 450 et adapter le SVG, les compteurs et les tests. Importer uniquement des vues du même site. POST /api/scan accepte le champ image en multipart (8 Mo maximum).

Les seuils de recouvrement, de texture HOG pondérée par le contraste et de luminosité sont empiriques. Ils peuvent confondre ombres, marquages et véhicules. La validation porte sur la photo de calibrage. Dans Nouvelle entrée, fournir une photo rapprochée d’un seul véhicule. Vision macOS et des gabarits OpenCV recherchent des inscriptions. Le modèle DOTA ne différencie pas les services. Toujours vérifier le type et la disponibilité avant de confirmer. Les distances en pixels ne modélisent ni les obstacles ni les voies de circulation. Pour recompiler le lecteur macOS, exécuter `swiftc read.swift -o read-sign`.

## Réservations et sorties

Utiliser l’interface Next.js de ./start.sh. Le fichier index.html est une ancienne démonstration statique. La base SQLite est initialisée automatiquement au premier accès. PARK_DB permet de changer son chemin. La table visits conserve les photos de réservation et de sortie, les matricules, les dates Unix en secondes et les montants en centimes de DH. Ces données restent sur disque sans purge automatique. Limiter l’accès au poste local. Les 100 derniers dossiers clôturés sont affichés.

1. Dans Réserver, charger un JPEG, PNG ou WebP rapproché de la plaque. Vérifier le matricule et le type. La lecture Vision et le secours OpenCV (une ligne horizontale, caractères latins et chiffres foncés sur fond clair) peuvent se tromper. La saisie corrigée fait foi.
2. Choisir le tarif horaire (5 DH par défaut), confirmer l’attribution et imprimer le devis indicatif pour une heure. Le bleu indique une place en attente. Les anciennes attributions sans matricule restent libérables manuellement.
3. Confirmer l’entrée dès l’occupation. Une nouvelle analyse aérienne détectant la place occupée confirme également l’entrée à l’heure de l’analyse sans vérifier l’identité. Sans confirmation, le délai expire à 20 minutes. Le serveur applique les expirations à chaque accès, y compris lors du rafraîchissement toutes les 5 secondes. Aucune caméra en continu.
4. Dans Sortie, importer une nouvelle photo et contrôler le véhicule proposé avant de confirmer. La sortie libère la place. Le reçu est réimprimable via le montant dans l’historique. Tarif enregistré × secondes entre entrée et sortie / 3600, arrondi au centime le plus proche. Aucun encaissement automatique.

Tests sur base temporaire avec python3 test_scan.py et compilation avec npm run build.

En sortie, la lecture rapide ignore YOLO. Le délai affiché comprend l’envoi de la photo et la réponse du serveur. Si une seule ancienne réservation avec un matricule numérique incomplet correspond après relecture de sa photo, vérifier puis valider la correction avant la sortie.

Impression thermique des devis et reçus sur rouleau de 58 mm (contenu de 48 mm). Choisir le papier continu dans le pilote, échelle 100 %, marges nulles, en-têtes et pieds de page désactivés.
