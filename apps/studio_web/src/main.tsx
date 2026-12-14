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

  async function send() {
    setBusy(true);
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      if (!response.ok) throw new Error(`Erreur API ${response.status}`);
      setReply(await response.json());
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

  return (
    <main>
      <aside>
        <div className="brand"><strong>CadIA</strong><span>Studio</span></div>
        <div className="mode">SIMULATION</div>
        <label htmlFor="message">Demande</label>
        <textarea id="message" value={message} onChange={(event) => setMessage(event.target.value)} />
        <button onClick={send} disabled={busy}>{busy ? "Analyse…" : "Proposer un plan"}</button>
        {reply && (
          <section className="reply" aria-live="polite">
            <p>{reply.message}</p>
            {reply.hypotheses.length > 0 && (
              <><h3>Hypothèses</h3><ul>{reply.hypotheses.map((item) => <li key={item}>{item}</li>)}</ul></>
            )}
            <div className={`status ${reply.plan_status}`}>{reply.plan_status}</div>
            {reply.proposed_plan && (
              <dl>
                <dt>Section</dt><dd>{reply.proposed_plan.width} × {reply.proposed_plan.height} mm</dd>
                <dt>Début</dt><dd>{reply.proposed_plan.p1.x}, {reply.proposed_plan.p1.y}, {reply.proposed_plan.p1.z}</dd>
                <dt>Fin</dt><dd>{reply.proposed_plan.p2.x}, {reply.proposed_plan.p2.y}, {reply.proposed_plan.p2.z}</dd>
              </dl>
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
