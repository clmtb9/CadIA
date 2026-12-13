// Généré par python -m contracts.generate. Ne pas modifier manuellement.
export type Approval = { "approved_by" : string; "approved_at" : string; "expires_at" : string; "signature" : string; };
export type BeamCreateContract = { "schema_version"?: "1.0.0"; "width" : number; "height" : number; "p1" : Point3DModel; "p2" : Point3DModel; "p3" : Point3DModel; "material"?: string | null; "color_rgb"?: Array<number>; };
export type Message = { "protocol_version"?: "1.0.0"; "message_id" : string; "correlation_id" : string; "type" : "plan" | "operation_result"; "sent_at" : string; "payload" : Plan | OperationResult; };
export type Operation = { "operation_id" : string; "operation"?: "create_beam"; "idempotency_key" : string; "unit"?: "mm"; "parameters" : BeamCreateContract; "execution_status"?: "proposed" | "succeeded" | "failed" | "result_unknown"; };
export type OperationResult = { "operation_id" : string; "status" : "succeeded" | "failed" | "result_unknown"; "execution_mode"?: "SIMULATION"; "cadwork_ids"?: Array<number>; "error_code"?: string | null; "error_detail"?: string | null; "duration_ms"?: number | null; };
export type Plan = { "schema_version"?: "1.0.0"; "plan_id" : string; "plan_hash"?: string | null; "project_id" : string; "base_snapshot_hash"?: string | null; "hypotheses"?: Array<string>; "operations" : Array<Operation>; "status"?: "draft" | "validated" | "approved" | "executed" | "failed"; "approval"?: Approval | null; };
export type Point3DModel = { "x"?: number; "y"?: number; "z"?: number; };
export type ContractSchemas = { "message" : Message; "plan" : Plan; "result" : OperationResult; };
