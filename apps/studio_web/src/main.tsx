import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import * as THREE from "three";
import "./styles.css";

type ProposedPlan = {
  width: number;
  height: number;
  p1: { x: number; y: number; z: number };
  p2: { x: number; y: number; z: number };
  p3: { x: number; y: number; z: number };
};

type ChatResponse = {
  intent: string;
  proposed_plan: ProposedPlan | null;
  message: string;
  plan_status: string;
  hypotheses: string[];
};

type ConversationMessage = {
  role: "user" | "assistant";
  content: string;
};

type BridgeStatus = {
  connected: boolean;
  status: string;
  execution_mode: "CADWORK" | "SIMULATION";
  cadwork_version: string | null;
  document_name?: string | null;
};

function Preview({ plan }: { plan: ProposedPlan | null }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!host.current) return;
    const hostElement = host.current;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#111827");

    const camera = new THREE.PerspectiveCamera(
      45,
      hostElement.clientWidth / hostElement.clientHeight,
      1,
      40000
    );
    camera.position.set(10000, 6000, 10000);

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(hostElement.clientWidth, hostElement.clientHeight);
    hostElement.replaceChildren(renderer.domElement);

    const grid = new THREE.GridHelper(20000, 20, "#64748b", "#334155");
    scene.add(grid);
    scene.add(new THREE.AxesHelper(1000));

    if (plan) {
      const start = new THREE.Vector3(plan.p1.x, plan.p1.z, plan.p1.y);
      const end = new THREE.Vector3(plan.p2.x, plan.p2.z, plan.p2.y);
      const length = start.distanceTo(end);
      const geometry = new THREE.BoxGeometry(plan.width, plan.height, length);
      const material = new THREE.MeshStandardMaterial({
        color: "#38bdf8",
        transparent: true,
        opacity: 0.92,
      });
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.copy(start.clone().add(end).multiplyScalar(0.5));
      mesh.rotation.y = Math.atan2(end.x - start.x, end.z - start.z);
      scene.add(mesh);

      const maxSize = Math.max(length, plan.width, plan.height, 1000);
      camera.position.set(maxSize * 1.2, maxSize * 0.7, maxSize * 1.2);
    }

    scene.add(new THREE.HemisphereLight("#ffffff", "#334155", 2));
    camera.lookAt(0, 0, 0);
    const render = () => renderer.render(scene, camera);
    render();

    const resize = () => {
      camera.aspect = hostElement.clientWidth / hostElement.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(hostElement.clientWidth, hostElement.clientHeight);
      render();
    };
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      renderer.dispose();
    };
  }, [plan]);

  return <div className="preview" ref={host} />;
}

const DEFAULT_BEAM: ProposedPlan = {
  width: 200,
  height: 400,
  p1: { x: 0, y: 0, z: 0 },
  p2: { x: 8000, y: 0, z: 0 },
  p3: { x: 0, y: 200, z: 0 },
};

function App() {
  const [message, setMessage] = useState("Crée une poutre de 8 mètres, section 200 × 400");
  const [reply, setReply] = useState<ChatResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [planId, setPlanId] = useState<string | null>(null);
  const [planStatus, setPlanStatus] = useState("draft");
  const [width, setWidth] = useState(200);
  const [height, setHeight] = useState(400);
  const [length, setLength] = useState(8000);
  const [streamText, setStreamText] = useState("");
  const [quota, setQuota] = useState<{
    requests: { remaining: number };
    estimated_budget_usd: { remaining: number };
  } | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversationMessages, setConversationMessages] = useState<ConversationMessage[]>([]);
  const [bridge, setBridge] = useState<BridgeStatus>({
    connected: false,
    status: "offline",
    execution_mode: "SIMULATION",
    cadwork_version: null,
  });
  const [executionTarget, setExecutionTarget] = useState<"SIMULATION" | "CADWORK" | null>(null);
  const [executionId, setExecutionId] = useState<string | null>(null);
  const [cadworkIds, setCadworkIds] = useState<number[]>([]);
  const [cadworkMarker, setCadworkMarker] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [partialRollbackIds, setPartialRollbackIds] = useState<number[]>([]);

  useEffect(() => {
    let active = true;
    const checkBridge = async () => {
      try {
        const res = await fetch("/api/cadwork/bridge/status");
        if (res.ok && active) {
          setBridge((await res.json()) as BridgeStatus);
        }
      } catch {
        // Garde l'état SIMULATION si l'API locale est momentanément hors ligne
      }
    };
    void checkBridge();
    const timer = window.setInterval(() => void checkBridge(), 2500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  function activeBeam(): ProposedPlan {
    const base = reply?.proposed_plan ?? DEFAULT_BEAM;
    return {
      ...base,
      width,
      height,
      p2: { x: base.p1.x + length, y: base.p1.y, z: base.p1.z },
    };
  }

  function openManualForm() {
    setActionError(null);
    setReply({
      intent: "create_beam",
      proposed_plan: DEFAULT_BEAM,
      message: "Formulaire manuel actif (utilisable même sans fournisseur IA).",
      plan_status: "validated",
      hypotheses: ["Saisie manuelle directe en millimètres"],
    });
    setPlanStatus("validated");
  }

  async function send() {
    setBusy(true);
    setReply(null);
    setStreamText("");
    setActionError(null);
    try {
      const id = await ensureProject();
      const conversation = await ensureConversation(id);
      setConversationMessages((messages) => [...messages, { role: "user", content: message }]);
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, project_id: id, conversation_id: conversation }),
      });
      if (!response.ok) throw new Error(`Erreur API ${response.status}`);
      if (!response.body) throw new Error("Réponse streaming indisponible");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let receivedText = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split("\n\n");
        buffer = blocks.pop() ?? "";
        for (const block of blocks) {
          const lines = block.split("\n");
          const event = lines.find((line) => line.startsWith("event: "))?.slice(7) ?? "message";
          const dataLine = lines.find((line) => line.startsWith("data: "));
          if (!dataLine) continue;
          const data = JSON.parse(dataLine.slice(6));
          if (event === "delta") {
            receivedText += data.text as string;
            setStreamText(receivedText);
          } else if (event === "final") {
            const chatReply = data as ChatResponse;
            setReply(chatReply);
            setConversationMessages((messages) => [
              ...messages,
              { role: "assistant", content: chatReply.message },
            ]);
            setStreamText("");
            if (chatReply.proposed_plan) {
              setWidth(chatReply.proposed_plan.width);
              setHeight(chatReply.proposed_plan.height);
              setLength(chatReply.proposed_plan.p2.x - chatReply.proposed_plan.p1.x);
              setPlanStatus(chatReply.plan_status);
            }
          } else if (event === "error") {
            throw new Error(data.message as string);
          }
        }
      }
      const quotaResponse = await fetch("/api/quota");
      if (quotaResponse.ok) setQuota(await quotaResponse.json());
    } catch (error) {
      setReply({
        intent: "ai_unavailable",
        proposed_plan: null,
        message: error instanceof Error ? error.message : "Erreur inconnue",
        plan_status: "needs_clarification",
        hypotheses: [],
      });
    } finally {
      setBusy(false);
    }
  }

  async function ensureProject() {
    if (projectId) return projectId;
    const response = await fetch("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "Projet local", units: "mm" }),
    });
    if (!response.ok) throw new Error("Création du projet impossible");
    const project = await response.json();
    setProjectId(project.id);
    return project.id as string;
  }

  async function ensureConversation(projectIdValue: string) {
    if (conversationId) return conversationId;
    const response = await fetch(`/api/projects/${projectIdValue}/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Conversation Studio" }),
    });
    if (!response.ok) throw new Error("Création de la conversation impossible");
    const conversation = await response.json();
    setConversationId(conversation.id);
    const historyResponse = await fetch(
      `/api/projects/${projectIdValue}/conversations/${conversation.id}/messages`
    );
    if (historyResponse.ok) {
      const history = await historyResponse.json();
      setConversationMessages(history.messages as ConversationMessage[]);
    }
    return conversation.id as string;
  }

  async function createPlan() {
    if (!reply?.proposed_plan) return;
    setActionError(null);
    setPartialRollbackIds([]);
    setConfirmDelete(false);
    setCadworkIds([]);
    setCadworkMarker(null);
    setExecutionId(null);
    try {
      const id = await ensureProject();
      const beam = activeBeam();
      let baseSnapshotHash: string | undefined;
      let expectedDocument: string | undefined;
      if (bridge.connected) {
        const snapRes = await fetch("/api/cadwork/bridge/snapshot");
        if (snapRes.ok) {
          const snapData = await snapRes.json();
          baseSnapshotHash = snapData.snapshot_hash as string;
          if (typeof snapData.document_name === "string" && snapData.document_name) {
            expectedDocument = snapData.document_name;
          }
        }
      }
      const response = await fetch("/api/plans", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: id,
          beam,
          base_snapshot_hash: baseSnapshotHash,
          expected_document: expectedDocument,
        }),
      });
      if (!response.ok) throw new Error("Validation du plan impossible");
      const plan = await response.json();
      setPlanId(plan.id);
      setPlanStatus(plan.plan_status);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur de création du plan");
    }
  }

  async function modifyPlan() {
    if (!planId || !reply?.proposed_plan) return;
    setActionError(null);
    try {
      const beam = activeBeam();
      const response = await fetch(`/api/plans/${planId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(beam),
      });
      if (!response.ok) throw new Error("Modification du plan impossible");
      const plan = await response.json();
      setPlanStatus(plan.plan_status);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur de modification");
    }
  }

  async function approvePlan() {
    if (!planId) return;
    setActionError(null);
    try {
      const response = await fetch(`/api/plans/${planId}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved_by: "Utilisateur local", signature: "LOCAL_HMAC" }),
      });
      if (!response.ok) throw new Error("Approbation locale impossible");
      const plan = await response.json();
      setPlanStatus(plan.plan_status);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur d'approbation");
    }
  }

  async function executePlan() {
    if (!planId) return;
    setActionError(null);
    try {
      const response = await fetch(`/api/plans/${planId}/execute`, { method: "POST" });
      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.detail?.message ?? "Exécution locale refusée");
      }
      const data = await response.json();
      setExecutionTarget("SIMULATION");
      if (typeof data.element_id === "number") setCadworkIds([data.element_id]);
      setPlanStatus("executed");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur d'exécution simulée");
    }
  }

  async function executePlanInCadwork() {
    if (!planId) return;
    setActionError(null);
    setPartialRollbackIds([]);
    try {
      const response = await fetch(`/api/plans/${planId}/execute-cadwork`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ marker_attribute: 2 }),
      });
      const data = await response.json();
      if (!response.ok) {
        const code = data.detail?.error_code ? `[${data.detail.error_code}] ` : "";
        throw new Error(`${code}${data.detail?.message ?? "Exécution Cadwork refusée"}`);
      }
      setExecutionTarget("CADWORK");
      setExecutionId(data.execution_id ?? null);
      if (data.status === "result_unknown") {
        setPlanStatus("result_unknown");
        setActionError(
          `[${data.error_code ?? "E_RESULT_UNKNOWN"}] ${data.message ?? "Résultat incertain : lancez une réconciliation."}`
        );
        return;
      }
      setCadworkIds((data.cadwork_ids as number[]) ?? []);
      setCadworkMarker((data.marker as string) ?? null);
      setPlanStatus("executed");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur d'exécution Cadwork");
    }
  }

  async function reconcileInCadwork() {
    if (!executionId) return;
    setActionError(null);
    try {
      const response = await fetch(`/api/executions/${executionId}/reconcile-cadwork`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm_readback: true, marker_attribute: 2 }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail?.message ?? "Réconciliation impossible");
      }
      if (data.status === "succeeded") {
        setCadworkIds((data.cadwork_ids as number[]) ?? []);
        setPlanStatus("executed");
      } else if (data.status === "failed") {
        setPlanStatus("failed");
        setActionError(`[${data.error_code}] ${data.message}`);
      } else {
        setPlanStatus("result_unknown");
        setActionError(`[${data.error_code}] ${data.message}`);
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur de réconciliation");
    }
  }

  async function rollbackInCadwork(forceModified = false) {
    if (!planId) return;
    setActionError(null);
    try {
      const endpoint =
        executionTarget === "CADWORK"
          ? `/api/plans/${planId}/rollback-cadwork`
          : `/api/plans/${planId}/rollback`;
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          confirm_delete: confirmDelete,
          force_modified: forceModified,
          marker_attribute: 2,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        if (data.detail?.error_code === "E_ROLLBACK_PARTIAL") {
          setPartialRollbackIds((data.detail.modified_element_ids as number[]) ?? []);
        }
        const code = data.detail?.error_code ? `[${data.detail.error_code}] ` : "";
        throw new Error(`${code}${data.detail?.message ?? "Annulation refusée"}`);
      }
      setPartialRollbackIds([]);
      setConfirmDelete(false);
      setPlanStatus("rolled_back");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Erreur d'annulation");
    }
  }

  const displayedBeam = reply?.proposed_plan ? activeBeam() : null;

  return (
    <main>
      <aside>
        <div className="brand">
          <strong>CadIA</strong>
          <span>Studio</span>
        </div>
        <div className="badges">
          <div className="mode">{bridge.connected ? "CADWORK 2025 CONNECTÉ" : "SIMULATION"}</div>
          {bridge.connected && bridge.document_name && (
            <div className="mode-sub">Fichier : {bridge.document_name}</div>
          )}
        </div>
        <p className="disclaimer">
          Contrôle géométrique uniquement — ne constitue pas une validation mécanique ou structurelle.
        </p>
        {quota && (
          <div className="quota">
            Appels restants : {quota.requests.remaining} · Budget estimé restant :{" "}
            {quota.estimated_budget_usd.remaining.toFixed(4)} $
          </div>
        )}
        <label htmlFor="message">Demande</label>
        <textarea
          id="message"
          value={message}
          onChange={(event) => setMessage(event.target.value)}
        />
        <button onClick={send} disabled={busy}>
          {busy ? "Analyse…" : "Proposer un plan"}
        </button>
        <button className="secondary" onClick={openManualForm} type="button">
          Formulaire manuel (sans IA)
        </button>
        {conversationMessages.length > 0 && (
          <section className="history" aria-label="Historique de la conversation">
            {conversationMessages.map((item, index) => (
              <p key={`${item.role}-${index}`} className={item.role}>
                <strong>{item.role === "user" ? "Vous" : "CadIA"} :</strong> {item.content}
              </p>
            ))}
          </section>
        )}
        {streamText && (
          <section className="streaming" aria-live="polite">
            <h3>Réponse progressive</h3>
            <pre>{streamText}</pre>
          </section>
        )}
        {actionError && (
          <div className="error-box" role="alert">
            {actionError}
          </div>
        )}
        {reply && (
          <section className="reply" aria-live="polite">
            <p>{reply.message}</p>
            {reply.hypotheses.length > 0 && (
              <>
                <h3>Hypothèses</h3>
                <ul>
                  {reply.hypotheses.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </>
            )}
            <div className={`status ${reply.plan_status}`}>{reply.plan_status}</div>
            {reply.proposed_plan && (
              <>
                <div className="parameters">
                  <label>
                    Largeur mm
                    <input
                      type="number"
                      value={width}
                      onChange={(event) => setWidth(Number(event.target.value))}
                    />
                  </label>
                  <label>
                    Hauteur mm
                    <input
                      type="number"
                      value={height}
                      onChange={(event) => setHeight(Number(event.target.value))}
                    />
                  </label>
                  <label>
                    Longueur mm
                    <input
                      type="number"
                      value={length}
                      onChange={(event) => setLength(Number(event.target.value))}
                    />
                  </label>
                </div>
                <button onClick={createPlan}>Créer le plan local</button>
                {planId && <button onClick={modifyPlan}>Revalider la modification</button>}
                {planId && (
                  <button onClick={approvePlan}>
                    {bridge.connected ? "Approuver le plan" : "Approuver en simulation"}
                  </button>
                )}
                {planId && planStatus === "approved" && (
                  <>
                    {bridge.connected && (
                      <button className="cadwork-btn" onClick={executePlanInCadwork}>
                        Exécuter dans Cadwork 2025
                      </button>
                    )}
                    <button onClick={executePlan}>Exécuter en simulation</button>
                  </>
                )}
                {executionId && planStatus === "result_unknown" && (
                  <button className="cadwork-btn" onClick={reconcileInCadwork}>
                    Réconcilier avec Cadwork
                  </button>
                )}
                {planId && planStatus === "executed" && executionTarget === "CADWORK" && (
                  <div className="rollback-box">
                    <label className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={confirmDelete}
                        onChange={(event) => setConfirmDelete(event.target.checked)}
                      />
                      Confirmer la suppression de la pièce marquée
                    </label>
                    <button
                      className="danger-btn"
                      disabled={!confirmDelete}
                      onClick={() => void rollbackInCadwork(false)}
                    >
                      Annuler le plan dans Cadwork
                    </button>
                    {partialRollbackIds.length > 0 && (
                      <button
                        className="danger-btn"
                        onClick={() => void rollbackInCadwork(true)}
                      >
                        Forcer la suppression ({partialRollbackIds.join(", ")})
                      </button>
                    )}
                  </div>
                )}
                <dl>
                  <dt>Statut plan</dt>
                  <dd>{planStatus}</dd>
                  <dt>Début</dt>
                  <dd>
                    {reply.proposed_plan.p1.x}, {reply.proposed_plan.p1.y},{" "}
                    {reply.proposed_plan.p1.z}
                  </dd>
                  <dt>Fin</dt>
                  <dd>
                    {reply.proposed_plan.p1.x + length}, {reply.proposed_plan.p1.y},{" "}
                    {reply.proposed_plan.p1.z}
                  </dd>
                  {cadworkIds.length > 0 && (
                    <>
                      <dt>ID Cadwork</dt>
                      <dd>{cadworkIds.join(", ")}</dd>
                    </>
                  )}
                  {cadworkMarker && (
                    <>
                      <dt>Marqueur</dt>
                      <dd>{cadworkMarker}</dd>
                    </>
                  )}
                </dl>
              </>
            )}
          </section>
        )}
      </aside>
      <section className="canvas">
        <Preview plan={displayedBeam} />
        <div className="canvas-label">
          Aperçu 3D simplifié — {displayedBeam ? "plan connu" : "aucun plan"}
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
