# Politique de Confidentialité et de Protection des Données (CadIA)

*Dernière mise à jour : 17 décembre 2026 (Phase 4).*

> Ce document décrit le comportement technique du logiciel. Il n'est pas un avis juridique :
> il doit être relu par un juriste avant toute diffusion commerciale (R15).

## 1. Parcours des données

| Étape | Données | Destination | Protection |
|---|---|---|---|
| Navigateur → API | Messages, paramètres de poutre, e-mail/mot de passe (inscription) | API CadIA (locale ou cloud UE) | TLS en cloud ; mot de passe haché `scrypt`, jamais stocké en clair |
| API → fournisseur IA (Gemini) | Texte de la demande **après masquage anti-PII** (si activé) et identifiant de projet | Fournisseur IA | Clé API côté serveur uniquement (`.env`) |
| Link → API | Jeton d'appareil, version Cadwork, capacités, résultats d'exécution | API CadIA | Jeton haché en base, révocable, rotation possible |
| Plugin ↔ Link | Commandes signées | Poste local (fichiers/127.0.0.1) | Jeton partagé local |

Aucun fichier `.3d` brut, aucune géométrie complète du modèle Cadwork n'est envoyé au fournisseur IA.

## 2. Données stockées

- **Compte** : e-mail, nom affiché, hachage du mot de passe, préférences, date d'acceptation des conditions.
- **Sessions** : empreinte SHA-256 du jeton (jamais le jeton), expiration (24 h par défaut), révocation.
- **Projets, conversations, plans, exécutions** : isolés par `user_id`.
- **Appareils Link** : identifiant, libellé, versions, empreinte du jeton.
- **Journal d'audit** : action, horodatage, `correlation_id`. Les champs nommés `password`, `secret`, `token`, `api_key` sont exclus.
- **Navigateur** : brouillons de saisie dans `IndexedDB` et jeton de session dans `localStorage`.

## 3. Minimisation : mode « sans données identifiantes »

Activé par défaut pour les comptes (`privacy_no_pii_mode`) ou forcé serveur (`CADIA_FORCE_NO_PII=true`).
Avant tout appel IA, sont masqués : adresses e-mail, chemins de fichiers Windows, champs étiquetés
`Client:`, `Adresse:`, `Chantier:`, `Téléphone:`.

**Limite** : le masquage repose sur des motifs. Un nom propre écrit sans étiquette n'est pas détecté.
Ne saisissez pas de données clients dans les demandes si ce n'est pas nécessaire.

## 4. Vos droits (RGPD)

- **Export** : `GET /api/projects/{id}/export` (JSON versionné `4.0.0`, empreinte SHA-256).
- **Restauration** : `POST /api/projects/import` (empreinte vérifiée ; un plan approuvé redevient « validé »).
- **Suppression d'un projet** : `DELETE /api/projects/{id}?confirm_delete=true`.
- **Effacement du compte** : `DELETE /api/auth/account?confirm_delete=true` (projets, plans, conversations, usage IA, appareils, sessions, journal).
- **Conservation** : conversations et journaux supprimables au-delà de `CADIA_RETENTION_DAYS` (365 par défaut) via `POST /api/retention/purge`. La purge est déclenchée à la demande, **pas automatiquement**.
- **Diagnostic** : `GET /api/diagnostics/export` (sans secret, sans jeton, sans mot de passe).

## 5. Hébergement

En mode local, les données restent sur le poste. En mode cloud, hébergement en UE recommandé.
**Aucun hébergeur n'est choisi à ce jour** et aucun contrat de traitement de données n'est signé avec le
fournisseur IA : à faire avant toute exposition de clients réels (voir `docs/RISKS.md`, R13).

## 6. Propriété intellectuelle

Les modèles et plans générés appartiennent à l'utilisateur. CadIA n'utilise pas les données clients pour
réentraîner des modèles. Les conditions de conservation et d'entraînement du fournisseur IA doivent être
vérifiées dans son contrat.
