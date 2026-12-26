export interface Payment {
  id: string;
  merchant_id?: string;
  lifecycle_state?: string;
  customer_id?: string;
  customer_name?: string;
  amount: number;
  currency: string;
  payment_method?: string;
  status: string;
  recovery_status: string;
  recovery_action?: string | null;
  recovery_reason?: string | null;
  customer_email: string;
  failure_reason?: string | null;
  failure_category?: string | null;
  attempt_count?: number;
  created_at: string | null;
  updated_at?: string | null;
}

export interface MlFactor {
  feature: string;
  contribution: number;
  direction: string;
}

export interface MlExplanation {
  recommended_action?: string;
  policy_decision?: string;
  guardrail_triggered?: string | null;
  recovery_probability?: number;
  confidence?: string;
  reason_codes?: string[];
  top_factors?: MlFactor[];
  alternative_actions?: string[];
  model_type?: string;
}

export interface AuditEvent {
  id: string;
  timestamp: string | null;
  action: string;
  reason: string;
  tool_called: string;
  result: string;
  amount: number;
  policy_check: string;
  status: string;
  prev_hash?: string | null;
  event_hash?: string | null;
}

export interface Escalation {
  id: string;
  customer_name?: string;
  amount: number;
  payment_method?: string;
  failure_category?: string | null;
  escalation_reason?: string | null;
  escalation_priority?: string | null;
  escalation_status?: string | null;
  ai_recommendation?: string | null;
  ai_confidence?: number | null;
  created_at: string | null;
  attempt_count?: number;
}

export interface Insight {
  title: string;
  description: string;
  type: string;
  metric: string;
}

export interface DemoSettings {
  demo_mode: boolean;
  retry_limit: number;
  message_limit: number;
  autonomous_amount_limit: number;
  retry_success_probability: number;
  payment_link_success_probability: number;
  reminder_success_probability: number;
}
