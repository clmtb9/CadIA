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

function Preview({ plan }: { plan: ProposedPlan | null }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!host.current) return;
    const hostElement = host.current;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#111827");

    const camera = new THREE.PerspectiveCamera(45, hostElement.clientWidth / hostElement.clientHeight, 1, 20000);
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
      const material = new THREE.MeshStandardMaterial({ color: "#38bdf8", transparent: true, opacity: 0.92 });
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
  const [quota, setQuota] = useState<{ requests: { remaining: number }; estimated_budget_usd: { remaining: number } } | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversationMessages, setConversationMessages] = useState<ConversationMessage[]>([]);

  async function send() {
    setBusy(true);
    setReply(null);
    setStreamText("");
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
      const id = await ensureProject();
      const beam = {
        ...reply.proposed_plan,
        width,
        height,
        p2: { x: length, y: 0, z: 0 },
      };
      const response = await fetch("/api/plans", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: id, beam }),
      });
      if (!response.ok) throw new Error("Validation du plan impossible");
      const plan = await response.json();
      setPlanId(plan.id);
      setPlanStatus(plan.plan_status);
    }

    async function modifyPlan() {
      if (!planId || !reply?.proposed_plan) return;
      const beam = {
        ...reply.proposed_plan,
        width,
        height,
        p2: { x: length, y: 0, z: 0 },
      };
      const response = await fetch(`/api/plans/${planId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(beam),
      });
      if (!response.ok) throw new Error("Modification du plan impossible");
      const plan = await response.json();
      setPlanStatus(plan.plan_status);
    }

    async function approvePlan() {
      if (!planId) return;
      const response = await fetch(`/api/plans/${planId}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved_by: "Utilisateur local", signature: "SIMULATION_LOCAL" }),
      });
      if (!response.ok) throw new Error("Approbation locale impossible");
      const plan = await response.json();
      setPlanStatus(plan.plan_status);
    }

    async function executePlan() {
      if (!planId) return;
      const response = await fetch(`/api/plans/${planId}/execute`, { method: "POST" });
      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.detail?.message ?? "Exécution locale refusée");
      }
      setPlanStatus("executed");
    }

  return (
    <main>
      <aside>
        <div className="brand"><strong>CadIA</strong><span>Studio</span></div>
        <div className="mode">SIMULATION</div>
        {quota && (
          <div className="quota">
            Appels restants : {quota.requests.remaining} · Budget estimé restant : {quota.estimated_budget_usd.remaining.toFixed(4)} $
          </div>
        )}
        <label htmlFor="message">Demande</label>
        <textarea id="message" value={message} onChange={(event) => setMessage(event.target.value)} />
        <button onClick={send} disabled={busy}>{busy ? "Analyse…" : "Proposer un plan"}</button>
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
        {reply && (
          <section className="reply" aria-live="polite">
            <p>{reply.message}</p>
            {reply.hypotheses.length > 0 && (
              <><h3>Hypothèses</h3><ul>{reply.hypotheses.map((item) => <li key={item}>{item}</li>)}</ul></>
            )}
            <div className={`status ${reply.plan_status}`}>{reply.plan_status}</div>
            {reply.proposed_plan && (
              <>
                <div className="parameters">
                  <label>Largeur mm<input type="number" value={width} onChange={(event) => setWidth(Number(event.target.value))} /></label>
                  <label>Hauteur mm<input type="number" value={height} onChange={(event) => setHeight(Number(event.target.value))} /></label>
                  <label>Longueur mm<input type="number" value={length} onChange={(event) => setLength(Number(event.target.value))} /></label>
                </div>
                <button onClick={createPlan}>Créer le plan local</button>
                {planId && <button onClick={modifyPlan}>Revalider la modification</button>}
                {planId && <button onClick={approvePlan}>Approuver en simulation</button>}
                {planId && planStatus === "approved" && (
                  <button onClick={executePlan}>Exécuter en simulation</button>
                )}
                <dl>
                  <dt>Statut plan</dt><dd>{planStatus}</dd>
                  <dt>Début</dt><dd>{reply.proposed_plan.p1.x}, {reply.proposed_plan.p1.y}, {reply.proposed_plan.p1.z}</dd>
                  <dt>Fin</dt><dd>{length}, {reply.proposed_plan.p2.y}, {reply.proposed_plan.p2.z}</dd>
                </dl>
              </>
            )}
          </section>
        )}
      </aside>
      <section className="canvas">
        <Preview plan={reply?.proposed_plan ?? null} />
        <div className="canvas-label">Aperçu 3D simplifié — {reply ? "plan connu" : "aucun plan"}</div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
