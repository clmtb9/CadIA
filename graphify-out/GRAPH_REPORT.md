# Graph Report - D:\Data\VS CODE\CadIA  (2026-12-13)

## Corpus Check
- Corpus is ~38,573 words - fits in a single context window. You may not need a graph.

## Summary
- 337 nodes · 385 edges · 56 communities (26 shown, 30 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 13 edges (avg confidence: 0.52)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Project Principles And Transport|Project Principles And Transport]]
- [[_COMMUNITY_API Authentication And Chat|API Authentication And Chat]]
- [[_COMMUNITY_Core Architecture And Approval|Core Architecture And Approval]]
- [[_COMMUNITY_Real Cadwork Adapter|Real Cadwork Adapter]]
- [[_COMMUNITY_Fake Cadwork Simulation|Fake Cadwork Simulation]]
- [[_COMMUNITY_Studio Web Manifest|Studio Web Manifest]]
- [[_COMMUNITY_CadIA Link Execution|CadIA Link Execution]]
- [[_COMMUNITY_P0-08 Queue Integration Tests|P0-08 Queue Integration Tests]]
- [[_COMMUNITY_P0-08 Process Queue Probe|P0-08 Process Queue Probe]]
- [[_COMMUNITY_Privacy And Product Decisions|Privacy And Product Decisions]]
- [[_COMMUNITY_Phase 1 Contracts And Simulation|Phase 1 Contracts And Simulation]]
- [[_COMMUNITY_Cadwork Plugin Command Handler|Cadwork Plugin Command Handler]]
- [[_COMMUNITY_P0-01 Runtime Probe|P0-01 Runtime Probe]]
- [[_COMMUNITY_P0-01 Nested Runtime Probe|P0-01 Nested Runtime Probe]]
- [[_COMMUNITY_P0-02 Reload Marker Probe|P0-02 Reload Marker Probe]]
- [[_COMMUNITY_P0-02 Nested Marker Probe|P0-02 Nested Marker Probe]]
- [[_COMMUNITY_P0-03 Controller Inspection|P0-03 Controller Inspection]]
- [[_COMMUNITY_P0-03 Nested Controller Inspection|P0-03 Nested Controller Inspection]]
- [[_COMMUNITY_P0-04 Authorized Beam Creation|P0-04 Authorized Beam Creation]]
- [[_COMMUNITY_P0-04 Nested Beam Creation|P0-04 Nested Beam Creation]]
- [[_COMMUNITY_P0-05 User Attribute Probe|P0-05 User Attribute Probe]]
- [[_COMMUNITY_P0-05 Nested Attribute Probe|P0-05 Nested Attribute Probe]]
- [[_COMMUNITY_P0-06 Create Delete Lifecycle|P0-06 Create Delete Lifecycle]]
- [[_COMMUNITY_P0-06 Nested Lifecycle Probe|P0-06 Nested Lifecycle Probe]]
- [[_COMMUNITY_P0-07 GUID Persistence Probe|P0-07 GUID Persistence Probe]]
- [[_COMMUNITY_P0-07 Nested GUID Probe|P0-07 Nested GUID Probe]]
- [[_COMMUNITY_P0-09 Invalid Input Probe|P0-09 Invalid Input Probe]]
- [[_COMMUNITY_P0-09 Nested Input Probe|P0-09 Nested Input Probe]]
- [[_COMMUNITY_P0-10 Performance Benchmark|P0-10 Performance Benchmark]]
- [[_COMMUNITY_P0-10 Nested Benchmark|P0-10 Nested Benchmark]]
- [[_COMMUNITY_P0-11 API Name Inspection|P0-11 API Name Inspection]]
- [[_COMMUNITY_P0-11 Nested API Inspection|P0-11 Nested API Inspection]]
- [[_COMMUNITY_P0-12 Cadwork Checklist|P0-12 Cadwork Checklist]]
- [[_COMMUNITY_P0-12 Nested Checklist|P0-12 Nested Checklist]]
- [[_COMMUNITY_Execution Cancellation And Recovery|Execution Cancellation And Recovery]]
- [[_COMMUNITY_Phase 7 Desktop Web Client|Phase 7 Desktop Web Client]]
- [[_COMMUNITY_Suspended 2D Export Diagnostic|Suspended 2D Export Diagnostic]]
- [[_COMMUNITY_AI Provider Data Minimization|AI Provider Data Minimization]]
- [[_COMMUNITY_Beam Lifecycle Compatibility Test|Beam Lifecycle Compatibility Test]]
- [[_COMMUNITY_Environment Probe Compatibility Test|Environment Probe Compatibility Test]]
- [[_COMMUNITY_Geometry Unit Conventions|Geometry Unit Conventions]]
- [[_COMMUNITY_Migration Freeze Policy|Migration Freeze Policy]]
- [[_COMMUNITY_Advanced Modeling Phase|Advanced Modeling Phase]]
- [[_COMMUNITY_Assemblies And Machining Phase|Assemblies And Machining Phase]]

## God Nodes (most connected - your core abstractions)
1. `BeamCreateContract` - 23 edges
2. `CadIAEngine` - 15 edges
3. `Préparation Phase 0 Cadwork 2025` - 15 edges
4. `Point3DModel` - 14 edges
5. `Phase 0 prototype Cadwork` - 14 edges
6. `FakeCadwork` - 13 edges
7. `RealCadwork` - 9 edges
8. `Inventaire CwAPI3D` - 9 edges
9. `ChatRequest` - 7 edges
10. `ChatResponse` - 7 edges

## Surprising Connections (you probably didn't know these)
- `ChatRequest` --uses--> `FakeCadwork`  [INFERRED]
  cadia_api/main.py → fake_cadwork/adapter.py
- `ChatResponse` --uses--> `FakeCadwork`  [INFERRED]
  cadia_api/main.py → fake_cadwork/adapter.py
- `ChatRequest` --uses--> `CadIAEngine`  [INFERRED]
  cadia_api/main.py → cadia_engine/engine.py
- `ChatRequest` --uses--> `BeamCreateContract`  [INFERRED]
  cadia_api/main.py → contracts/beam.py
- `ChatRequest` --uses--> `Point3DModel`  [INFERRED]
  cadia_api/main.py → contracts/beam.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Chaîne de proposition validation approbation exécution** — cadia_2026_cahier_des_charges_v2_cadia_core, cadia_2026_cahier_des_charges_v2_cadia_engine, cadia_2026_cahier_des_charges_v2_cadia_studio, cadia_2026_cahier_des_charges_v2_cadia_link, cadia_2026_cahier_des_charges_v2_cadia_plugin, cadia_2026_cahier_des_charges_v2_cadwork_2025 [EXTRACTED 1.00]
- **Options concurrentes de transport PluginTransport** — cadia_2026_cahier_des_charges_v2_plugintransport, cadia_2026_cahier_des_charges_v2_transport_socket_local, cadia_2026_cahier_des_charges_v2_transport_par_file_de_fichiers, cadia_2026_cahier_des_charges_v2_d_clenchement_manuel [EXTRACTED 1.00]
- **Marquage relecture réconciliation et annulation** — cadia_2026_cahier_des_charges_v2_marqueur_cadia_plan_op_ration, cadia_2026_cahier_des_charges_v2_r_conciliation_des_r_sultats_inconnus, cadia_2026_cahier_des_charges_v2_annulation_par_marqueur, cadia_2026_cahier_des_charges_v2_empreinte_du_mod_le_cadwork [EXTRACTED 1.00]

## Communities (56 total, 30 thin omitted)

### Community 1 - "Project Principles And Transport"
Cohesion: 0.07
Nodes (41): Intégration continue, Règles de développement CadIA, Décision go no go Phase 0, Déclenchement manuel, PluginTransport, Transport par file de fichiers, Transport socket local, Mission agent CadIA (+33 more)

### Community 2 - "API Authentication And Chat"
Cohesion: 0.13
Nodes (21): BaseModel, get_current_user_id(), chat_endpoint(), ChatRequest, ChatResponse, execute_plan(), validate_plan(), CadIAEngine (+13 more)

### Community 3 - "Core Architecture And Approval"
Cohesion: 0.12
Nodes (18): API FastAPI, Approbation signée liée au plan hash, CadIA Core, CadIA Engine, CadIA Link, CadIA Plugin, CadIA Studio, Cadwork 2025 (+10 more)

### Community 4 - "Real Cadwork Adapter"
Cohesion: 0.24
Nodes (3): Any, Même interface que FakeCadwork, branchée sur CwAPI3D., RealCadwork

### Community 5 - "Fake Cadwork Simulation"
Cohesion: 0.24
Nodes (4): FakeCadwork, Any, SIMULATION only: this adapter does not create or inspect real Cadwork elements., Executes a validated plan result from CadIAEngine on FakeCadwork.

### Community 6 - "Studio Web Manifest"
Cohesion: 0.22
Nodes (8): background_color, description, display, icons, name, short_name, start_url, theme_color

### Community 7 - "CadIA Link Execution"
Cohesion: 0.25
Nodes (5): CadIALink, Any, Vérifie l'état de l'API locale., Transmet un plan approuvé à l'API pour exécution réelle., Agent local pour communiquer avec l'API CadIA et piloter Cadwork.

### Community 8 - "P0-08 Queue Integration Tests"
Cohesion: 0.39
Nodes (7): _external_client(), main(), P0-08: test local loopback and a temporary file queue; no external network acces, _receive_exact(), _test_external_process(), _test_thread(), _thread_worker()

### Community 9 - "P0-08 Process Queue Probe"
Cohesion: 0.39
Nodes (7): _external_client(), main(), P0-08: test local loopback and a temporary file queue; no external network acces, _receive_exact(), _test_external_process(), _test_thread(), _thread_worker()

### Community 10 - "Privacy And Product Decisions"
Cohesion: 0.40
Nodes (5): Registre des décisions, Phase 4 comptes cloud PWA, Conservation des journaux douze mois, Isolation des données par user_id, Politique de confidentialité

### Community 12 - "Phase 1 Contracts And Simulation"
Cohesion: 0.50
Nodes (4): SIMULATION FakeCadwork, Contrats Pydantic versionnés, FakeCadwork, Phase 1 contrats Engine FakeCadwork

### Community 13 - "Cadwork Plugin Command Handler"
Cohesion: 0.67
Nodes (3): log_message(), process_command(), Traite une commande reçue de CadIA Link / API.

### Community 36 - "Execution Cancellation And Recovery"
Cohesion: 1.00
Nodes (3): Annulation par marqueur, Marqueur cadia plan opération, Réconciliation des résultats inconnus

### Community 37 - "Phase 7 Desktop Web Client"
Cohesion: 0.67
Nodes (3): Studio Web React TypeScript Vite, Tauri 2 Phase 7, Phase 7 industrialisation

## Knowledge Gaps
- **34 isolated node(s):** `name`, `short_name`, `start_url`, `display`, `background_color` (+29 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **30 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Plan agent CadIA` connect `Project Principles And Transport` to `Core Architecture And Approval`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Why does `Cahier des charges CadIA v2` connect `Core Architecture And Approval` to `Project Principles And Transport`?**
  _High betweenness centrality (0.013) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `BeamCreateContract` (e.g. with `ChatRequest` and `ChatResponse`) actually correct?**
  _`BeamCreateContract` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Are the 3 inferred relationships involving `CadIAEngine` (e.g. with `ChatRequest` and `ChatResponse`) actually correct?**
  _`CadIAEngine` has 3 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `Point3DModel` (e.g. with `ChatRequest` and `ChatResponse`) actually correct?**
  _`Point3DModel` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `name`, `short_name`, `start_url` to the rest of the system?**
  _83 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Phase 0 Inspection Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.046511627906976744 - nodes in this community are weakly interconnected._