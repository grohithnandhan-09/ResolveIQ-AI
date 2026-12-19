"""Pydantic request and response schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth ---
class UserRegister(BaseModel):
    """Public registration always creates a customer account."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class AdminUserCreate(BaseModel):
    """Admin-only user provisioning supporting explicit roles."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["admin", "agent", "customer"] = "agent"


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    customer_id: Optional[str] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserRoleUpdate(BaseModel):
    role: Optional[Literal["admin", "agent", "customer"]] = None
    is_active: Optional[bool] = None


# --- Customers ---
class SimulatedOrder(BaseModel):
    order_id: str
    item: str
    status: str
    carrier: str = "Simulated Express Logistics"
    estimated_delivery: str = ""
    amount: str = ""
    notes: str = ""


class CustomerCreate(BaseModel):
    customer_id: Optional[str] = Field(None, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = ""
    company: str = ""
    plan_tier: str = "Pro"
    preferred_channel: str = ""
    technical_env: str = ""
    simulated_orders: List[SimulatedOrder] = Field(default_factory=list)


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    plan_tier: Optional[str] = None
    preferred_channel: Optional[str] = None
    technical_env: Optional[str] = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: str
    name: str
    email: str
    phone: str
    company: str
    plan_tier: str
    preferred_channel: str
    technical_env: str
    simulated_orders: List[Dict[str, Any]]
    hindsight_bank_id: str
    is_demo_seeded: bool
    created_at: datetime
    updated_at: datetime


# --- Chat & Conversations ---
class PublicChatMessage(BaseModel):
    sender: Literal["customer", "ai"]
    content: str = Field(..., min_length=1, max_length=4000)


class PublicChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: List[PublicChatMessage] = Field(default_factory=list, max_length=20)


class PublicChatResponse(BaseModel):
    reply: str
    llm_status: str
    llm_error: Optional[str] = None
    model_used: str = ""
    response_time_ms: int = 0
    memory_mode: str = "guest_stateless"


class ChatRequest(BaseModel):
    customer_id: Optional[str] = Field(None, min_length=2, max_length=50)
    conversation_uid: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=4000)
    use_memory: bool = True
    memory_budget: Optional[Literal["low", "mid", "high"]] = None


class RetrievedMemoryOut(BaseModel):
    id: str = ""
    text: str
    type: Optional[str] = None
    context: Optional[str] = None
    mentioned_at: Optional[str] = None
    occurred_start: Optional[str] = None
    scores: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    sender: str
    content: str
    retrieved_memories: List[Dict[str, Any]] = Field(default_factory=list)
    memory_explanation: str = ""
    hindsight_status: str = "not_checked"
    retained_to_hindsight: bool = False
    response_time_ms: int = 0
    model_used: str = ""
    tool_calls_used: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_uid: str
    customer_id: str
    title: str
    status: str
    escalated_to_human: bool
    escalation_reason: str
    is_demo_seeded: bool
    created_at: datetime
    updated_at: datetime
    messages: List[MessageOut] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_uid: str
    customer_id: str
    customer_message: MessageOut
    ai_message: MessageOut
    hindsight_recall_status: str
    hindsight_retain_status: str
    hindsight_error: Optional[str] = None
    llm_status: str
    llm_error: Optional[str] = None
    retrieved_memories: List[RetrievedMemoryOut] = Field(default_factory=list)
    smart_context_summary: Optional[str] = None
    escalated_to_human: bool = False


class EscalateRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


# --- Hindsight Memory Operations ---
class MemoryRetainRequest(BaseModel):
    customer_id: str
    content: str = Field(..., min_length=2, max_length=4000)
    category: str = "manual_note"
    context: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class MemoryRecallRequest(BaseModel):
    customer_id: str
    query: str = Field(..., min_length=1, max_length=1000)
    budget: Literal["low", "mid", "high"] = "mid"
    types: Optional[List[str]] = None


class MemoryUpdateRequest(BaseModel):
    text: Optional[str] = Field(None, min_length=2, max_length=4000)
    context: Optional[str] = None
    state: Optional[Literal["valid", "invalidated"]] = None
    reason: Optional[str] = None


class MemoryActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: str
    bank_id: str
    operation: str
    status: str
    summary: str
    category: str
    items_affected: int
    payload_preview: Dict[str, Any]
    error_detail: str
    is_demo_seeded: bool
    created_at: datetime


# --- Tickets ---
class TicketCreate(BaseModel):
    customer_id: str
    issue_category: str = Field(..., min_length=2, max_length=80)
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    subject: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=4000)
    assigned_agent: str = "Unassigned"


class TicketUpdate(BaseModel):
    status: Optional[Literal["Open", "In Progress", "Waiting for Customer", "Resolved"]] = None
    priority: Optional[Literal["Low", "Medium", "High", "Urgent"]] = None
    assigned_agent: Optional[str] = None
    resolution_notes: Optional[str] = None


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    customer_id: str
    customer_name: str
    issue_category: str
    priority: str
    status: str
    subject: str
    description: str
    assigned_agent: str
    resolution_notes: str
    is_demo_seeded: bool
    created_at: datetime
    updated_at: datetime


# --- Feedback ---
class FeedbackCreate(BaseModel):
    customer_id: str
    conversation_id: Optional[int] = None
    message_id: Optional[int] = None
    feedback_type: Literal["helpful", "not_helpful", "issue_resolved", "issue_not_resolved"]
    comment: str = ""


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: str
    conversation_id: Optional[int]
    message_id: Optional[int]
    feedback_type: str
    comment: str
    retained_in_hindsight: bool
    hindsight_status: str
    is_demo_seeded: bool
    created_at: datetime


# --- Demo / Comparison ---
class CompareMemoryRequest(BaseModel):
    customer_id: str = "CUST1001"
    message: str = Field(..., min_length=1, max_length=2000)


class DemoStepRequest(BaseModel):
    step_number: int = Field(..., ge=1, le=5)
    customer_id: str = "CUST1001"


# --- Admin Settings ---
class AdminConfigUpdate(BaseModel):
    groq_model: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0.0, le=1.5)
    memory_budget: Optional[Literal["low", "mid", "high"]] = None
    auto_retain_enabled: Optional[bool] = None
    system_persona: Optional[str] = None
    groq_api_key: Optional[str] = None
    hindsight_api_key: Optional[str] = None
    hindsight_base_url: Optional[str] = None
