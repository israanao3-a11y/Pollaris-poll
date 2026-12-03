# Guide Utilisateur — POLARIS

## 1. Découvrir & Explorer
- Accédez à la page d'accueil (`/`) pour consulter les statistiques publiques et tester le curseur bipolaire interactif.
- Ouvrez **Explorer** (`/explore`) pour rechercher un sondage par mot-clé, filtrer par catégorie ou statut (*Publiés* / *Clôturés*) et trier par nouveauté ou popularité. Les sondages issus du jeu de démonstration affichent un badge **Démo**.

## 2. Créer un Compte & Se Connecter
- Cliquez sur **S'inscrire** (`/register`) avec un nom d'utilisateur (min. 3 caractères), une adresse email valide et un mot de passe (min. 8 caractères).
- Ou connectez-vous (`/login`) avec l'un des comptes de démonstration (`claire.dubois@polaris.demo` / `DemoPassword123!`).

## 3. Créer un Sondage (Studio en 5 étapes)
Depuis **Créer un sondage** (`/create`) :
1. **Informations de base** : titre, description, catégorie.
2. **Paramètres** : visibilité (`public` / `private`), anonymat, mode aveugle (*blind*), réponse unique, dates.
3. **Questions** : choisissez le type (*Bipolaire*, *QCM*, *Oui/Non*, *Classement*, *Libre*), personnalisez les libellés gauche/droite et l'échelle sur l'éditeur, et ajoutez autant de questions que nécessaire.
4. **Récapitulatif avancé** : vérifiez ou ajustez l'ordre des questions.
5. **Aperçu & Publication** : enregistrez en brouillon ou publiez immédiatement.

## 4. Participer à un Sondage
- Sur `/surveys/<id>/vote`, déplacez le curseur bipolaire (souris, tactile ou flèches du clavier), ajoutez éventuellement une explication (« *Pourquoi ce choix ?* »), relisez votre récapitulatif puis cliquez sur **Soumettre mon vote**.
- Pour les sondages anonymes, un jeton unique est stocké localement dans votre navigateur afin d'éviter les doubles votes tout en préservant votre anonymat.

## 5. Analyser les Résultats & Exporter le Passeport PDF
- **Résultats** (`/surveys/<id>/results`) : onglets *Aperçu* (histogramme, jauge de consensus, statistiques clés), *Statistiques* (tous types de questions), *Consensus* (polarisation) et *Évolution* (comparaison entre vagues datées + création de nouvelle vague).
- **Bataille d'opinions** (`/surveys/<id>/battle`) : compare les deux pôles et leurs arguments.
- **Passeport de décision** (`/surveys/<id>/decision-passport`) : synthèse complète téléchargeable au format **PDF** via **Télécharger le rapport PDF**.
