# Politique de Confidentialité et de Protection des Données (CadIA)

*Dernière mise à jour : Décembre 2026*

## 1. Introduction
CadIA respecte la vie privée de ses utilisateurs et s'engage à protéger les données personnelles et professionnelles traitées dans le cadre de l'utilisation du logiciel (mode local et mode cloud).

## 2. Données collectées
- **Compte utilisateur** : Identifiant, adresse e-mail et jeton d'authentification pour la gestion des accès multi-utilisateurs (Phase 4).
- **Projets et Plans** : Les descriptions de projets, les paramètres de poutres et les structures de données générées par CadIA Engine.
- **Journaux et Conversations** : Les historiques de conversation avec l'assistant IA et les journaux d'exécution (nécessaires au diagnostic et à la réconciliation).

## 3. Conservation des données
- **Isolation** : Toutes les données de projets et les historiques sont strictement isolés par `user_id`. Un utilisateur n'a pas accès aux données d'un autre utilisateur.
- **Durée de conservation** : Les conversations et journaux sont conservés pour une durée maximale de 12 mois, sauf demande explicite de suppression par l'utilisateur.
- **Stockage et Localisation** : En mode cloud, les données sont hébergées de préférence au sein de l'Union Européenne (UE) sur des serveurs sécurisés. En mode local, les données résident exclusivement sur le poste de l'utilisateur.

## 4. Propriété intellectuelle
Les modèles 3D et les plans générés appartiennent intégralement à l'utilisateur. CadIA n'utilise pas les données propriétaires des clients pour réentraîner des modèles publics sans consentement exprès.

## 5. Sécurité
Les communications entre le client (Studio / Link) et le serveur (API) sont chiffrées via TLS. Les jetons d'authentification sont sécurisés et révocables.
