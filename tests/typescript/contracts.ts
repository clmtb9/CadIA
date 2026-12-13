import type {
  BeamCreateContract,
  ContractSchemas,
  Message,
  OperationResult,
  Plan,
} from "../../contracts/generated/protocol";

const beam: BeamCreateContract = {
  width: 100,
  height: 200,
  p1: {},
  p2: { x: 1000 },
  p3: { z: 1 },
  color_id: 5,
};

const plan: Plan = {
  plan_id: "p",
  project_id: "project",
  operations: [{ operation_id: "op", idempotency_key: "p:op", parameters: beam }],
};

const result: OperationResult = {
  operation_id: "op",
  status: "failed",
  execution_mode: "SIMULATION",
  error_code: "E_VALIDATION_FAILED",
};

const message: Message = {
  message_id: "m",
  correlation_id: "c",
  type: "plan",
  sent_at: "2026-12-13T20:00:00Z",
  payload: plan,
};

const protocol: ContractSchemas = { message, plan, result };
void protocol;

// @ts-expect-error Une poutre version 1 n'est pas compatible.
const oldVersion: BeamCreateContract = { ...beam, schema_version: "1.0.0" };
// @ts-expect-error Le RGB historique n'est pas une propriété du contrat.
const oldColor: BeamCreateContract = { ...beam, color_rgb: [255, 0, 0] };
// @ts-expect-error L'identifiant de couleur doit être numérique.
const invalidColor: BeamCreateContract = { ...beam, color_id: "5" };
// @ts-expect-error Un plan doit contenir ses opérations.
const incompletePlan: Plan = { plan_id: "p", project_id: "project" };
// @ts-expect-error Le mode d'exécution ne peut pas annoncer du Cadwork réel.
const realExecution: OperationResult = { ...result, execution_mode: "CADWORK" };
void [oldVersion, oldColor, invalidColor, incompletePlan, realExecution];
