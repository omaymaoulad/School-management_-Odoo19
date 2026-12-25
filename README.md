# School Management – Odoo 19

## 📌 Présentation du projet

**School Management** est un module personnalisé développé avec **Odoo 19** pour faciliter la gestion administrative et pédagogique d'un établissement scolaire.

L'objectif est de centraliser les informations et les activités de l'établissement dans une seule plateforme, avec des espaces personnalisés selon le rôle de chaque utilisateur.

## 🎯 Objectifs

- Centraliser la gestion scolaire.
- Faciliter le suivi des étudiants.
- Gérer les examens et les notes.
- Assurer le suivi des absences.
- Automatiser les alertes en cas d'absences répétées.
- Fournir des tableaux de bord adaptés à chaque acteur.

## 👥 Acteurs du système

Le système comporte quatre acteurs principaux :

| Acteur | Responsabilités |
|---|---|
| Administration | Gestion globale de l'établissement et suivi pédagogique |
| Enseignant | Gestion des examens, notes et absences |
| Étudiant | Consultation des notes, examens et absences |
| Secrétariat général | Gestion et suivi administratif des étudiants |

Chaque utilisateur accède à un espace adapté à ses permissions et responsabilités.

## ⚙️ Fonctionnalités principales

### 1. Gestion des étudiants
- Gestion des informations personnelles.
- Suivi du parcours scolaire.
- Gestion des inscriptions.

### 2. Gestion des enseignants
- Gestion des informations des enseignants.
- Affectation aux modules.
- Suivi des activités pédagogiques.

### 3. Gestion des examens et des notes
- Planification des examens.
- Saisie et consultation des notes.
- Suivi des résultats des étudiants.

### 4. Gestion des absences
- Enregistrement des absences par module.
- Suivi du nombre d'absences.
- Génération d'une alerte lorsqu'un étudiant dépasse 3 absences dans un même module.
- Possibilité de justifier les absences.

### 5. Tableaux de bord personnalisés
Chaque acteur dispose d'un tableau de bord présentant les informations pertinentes selon son rôle.

## 🛠️ Technologies utilisées

- **ERP :** Odoo 19
- **Langage :** Python
- **Frontend :** XML, QWeb
- **Base de données :** PostgreSQL
- **Framework :** Odoo ORM
- **Versioning :** Git / GitHub

## 📁 Structure du module

```text
school_management/
│
├── __init__.py
├── __manifest__.py
│
├── models/
│   ├── __init__.py
│   └── ...
│
├── views/
│   └── ...
│
├── security/
│   ├── groups.xml
│   └── ir.model.access.csv
│
├── data/
│   └── ...
│
├── demo/
│   └── ...
│
└── static/
    └── description/
        └── icon.png
```

## 🚀 Installation

### Prérequis

- Python 3
- PostgreSQL
- Odoo 19

### Étapes d'installation

1. Cloner le dépôt :

```bash
git clone URL_DU_DEPOT
```

2. Placer le module dans le dossier des addons personnalisés.

3. Vérifier la configuration `addons_path` dans `odoo.conf`.

4. Redémarrer le serveur Odoo.

5. Activer le mode développeur et mettre à jour la liste des applications.

6. Rechercher **School Management** et installer le module.

## 🔐 Gestion des accès

Le système utilise les groupes de sécurité et les droits d'accès d'Odoo pour contrôler les fonctionnalités accessibles à chaque acteur.

## 📌 État du projet

Projet en cours de développement. Les fonctionnalités sont ajoutées progressivement.

## 👩‍💻 Auteur

**Omayma Oulad Moussa**

Étudiante en 5ème année – Génie Informatique  
ENSA Al Hoceima

---

*School Management – Simplifier et moderniser la gestion scolaire avec Odoo 19.*