export interface Payment {
  id: string;
  amount: number;
  currency: string;
  status: string;
  recovery_status: string;
  customer_email: string;
  failure_reason: string;
  created_at: string;
  updated_at: string;
}

export interface DashboardMetrics {
  total_payments: number;
  failed_payments: number;
  revenue_at_risk: number;
  recovered_amount: number;
  recovery_rate: number;
  escalated_count: number;
  stopped_count: number;
  audit_events_count: number;
}

export interface AuditEvent {
  id: string;
  payment_id: string;
  action: string;
  details: string;
  created_at: string;
}

export interface Escalation {
  id: string;
  payment_id: string;
  status: string;
  reason: string;
  created_at: string;
}

export interface Insight {
  id: string;
  title: string;
  description: string;
  impact: string;
  created_at: string;
}
