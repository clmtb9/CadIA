# Règles de l'agent de développement CadIA

Ce fichier résume les règles non négociables tirées de `CadIA_prompt_agent.md` et du cahier des charges.

1. **L'IA propose, le moteur métier valide, l'utilisateur approuve, Cadwork exécute.**
2. **Ne jamais inventer une fonction de l'API Python de Cadwork (CwAPI3D).** Toute fonction doit être consignée dans `docs/CADWORK_API.md`.
3. **Le LLM ne produit jamais de code exécuté** et ne calcule pas la géométrie (les générateurs déterministes d'Engine s'en chargent).
4. **Approbation liée à un `plan_hash`** avec expiration.
5. **Cadwork est la source de vérité.** Relecture avant planification, empreinte avant exécution.
6. **Une phase à la fois** (commençons par la phase 0).
