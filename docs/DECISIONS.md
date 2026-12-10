# Registre des décisions de conception

| Date | Décision | Alternatives | Justification |
|---|---|---|---|
| 2026-12-10 | Vérification du nom CadIA | Recherche d'antériorités | Nom validé pour la Phase 4 et diffusion publique (voir annexe C) |
| 2026-12-10 | Interface en Tauri 2 dès la Phase 2 (le cahier le prévoit en P7) | Web local seul, PWA | Choix de l'utilisateur. L'interface reste du React/TS standard parlant uniquement à l'API HTTP, sans logique métier en Rust |
| 2026-12-10 | Fournisseur IA externe derrière une interface interchangeable | Modèle local | Choix de l'utilisateur. Qualité de compréhension du français ; faux fournisseur déterministe pour les tests ; voir PRIVACY.md |
| 2026-12-10 | Plugin sans dépendance externe | Utiliser Pydantic dans le plugin | L'environnement Python embarqué dans Cadwork est inconnu et restreint |
