export type UserRole = 'admin' | 'agent' | 'customer';

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  customer_id?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface SimulatedOrder {
  order_id: string;
  item: string;
  status: string;
  carrier: string;
  estimated_delivery: string;
  amount: string;
  notes: string;
}

export interface Customer {
  id: number;
  customer_id: string;
  name: string;
  email: string;
  phone: string;
  company: string;
  plan_tier: string;
  preferred_channel: string;
  technical_env: string;
  simulated_orders: SimulatedOrder[];
  hindsight_bank_id: string;
  is_demo_seeded: boolean;
  created_at: string;
  updated_at: string;
}

export interface RetrievedMemory {
  id: string;
  text: string;
  type?: string | null;
  context?: string | null;
  mentioned_at?: string | null;
  occurred_start?: string | null;
  scores?: Record<string, unknown> | null;
  tags?: string[] | null;
  metadata?: Record<string, unknown> | null;
}

export interface Message {
  id: number;
  conversation_id: number;
  sender: 'customer' | 'ai' | 'agent' | 'system';
  content: string;
  retrieved_memories: RetrievedMemory[];
  memory_explanation: string;
  hindsight_status: string;
  retained_to_hindsight: boolean;
  response_time_ms: number;
  model_used: string;
  tool_calls_used: Array<{ name: string; arguments: string; result: unknown }>;
  created_at: string;
}

export interface Conversation {
  id: number;
  conversation_uid: string;
  customer_id: string;
  title: string;
  status: string;
  escalated_to_human: boolean;
  escalation_reason: string;
  is_demo_seeded: boolean;
  created_at: string;
  updated_at: string;
  messages: Message[];
}

export interface ChatResponse {
  conversation_uid: string;
  customer_id: string;
  customer_message: Message;
  ai_message: Message;
  hindsight_recall_status: string;
  hindsight_retain_status: string;
  hindsight_error?: string | null;
  llm_status: string;
  llm_error?: string | null;
  retrieved_memories: RetrievedMemory[];
  smart_context_summary?: string | null;
  escalated_to_human: boolean;
}

export interface Ticket {
  id: number;
  ticket_id: string;
  customer_id: string;
  customer_name: string;
  issue_category: string;
  priority: 'Low' | 'Medium' | 'High' | 'Urgent';
  status: 'Open' | 'In Progress' | 'Waiting for Customer' | 'Resolved';
  subject: string;
  description: string;
  assigned_agent: string;
  resolution_notes: string;
  is_demo_seeded: boolean;
  created_at: string;
  updated_at: string;
}

export interface MemoryActivityLog {
  id: number;
  customer_id: string;
  bank_id: string;
  operation: string;
  status: string;
  summary: string;
  category: string;
  items_affected: number;
  payload_preview: Record<string, unknown>;
  error_detail: string;
  is_demo_seeded: boolean;
  created_at: string;
}

export interface Feedback {
  id: number;
  customer_id: string;
  conversation_id?: number | null;
  message_id?: number | null;
  feedback_type: 'helpful' | 'not_helpful' | 'issue_resolved' | 'issue_not_resolved';
  comment: string;
  retained_in_hindsight: boolean;
  hindsight_status: string;
  is_demo_seeded: boolean;
  created_at: string;
}
