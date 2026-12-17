"""SQLAlchemy ORM models for ResolveIQ AI."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(30), default="agent", nullable=False)  # admin | agent | customer
    customer_id = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    email = Column(String(180), nullable=False)
    phone = Column(String(50), default="", nullable=False)
    company = Column(String(150), default="", nullable=False)
    plan_tier = Column(String(50), default="Pro", nullable=False)
    preferred_channel = Column(String(50), default="", nullable=False)
    technical_env = Column(String(255), default="", nullable=False)
    simulated_orders = Column(JSON, default=list, nullable=False)
    hindsight_bank_id = Column(String(120), nullable=False)
    is_demo_seeded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    conversations = relationship("Conversation", back_populates="customer", cascade="all, delete-orphan")
    tickets = relationship("Ticket", back_populates="customer", cascade="all, delete-orphan")
    feedbacks = relationship("Feedback", back_populates="customer", cascade="all, delete-orphan")
    memory_logs = relationship("MemoryActivityLog", back_populates="customer", cascade="all, delete-orphan")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    conversation_uid = Column(String(64), unique=True, index=True, nullable=False)
    customer_id = Column(String(50), ForeignKey("customers.customer_id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), default="Support Conversation", nullable=False)
    status = Column(String(40), default="active", nullable=False)  # active | resolved | escalated
    escalated_to_human = Column(Boolean, default=False, nullable=False)
    escalation_reason = Column(Text, default="", nullable=False)
    is_demo_seeded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    sender = Column(String(30), nullable=False)  # customer | ai | agent | system
    content = Column(Text, nullable=False)
    retrieved_memories = Column(JSON, default=list, nullable=False)
    memory_explanation = Column(Text, default="", nullable=False)
    hindsight_status = Column(String(40), default="not_checked", nullable=False)
    retained_to_hindsight = Column(Boolean, default=False, nullable=False)
    response_time_ms = Column(Integer, default=0, nullable=False)
    model_used = Column(String(100), default="", nullable=False)
    tool_calls_used = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = relationship("Conversation", back_populates="messages")


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(String(50), ForeignKey("customers.customer_id", ondelete="CASCADE"), index=True, nullable=False)
    customer_name = Column(String(150), nullable=False)
    issue_category = Column(String(80), nullable=False)
    priority = Column(String(30), default="Medium", nullable=False)  # Low | Medium | High | Urgent
    status = Column(String(40), default="Open", nullable=False)  # Open | In Progress | Waiting for Customer | Resolved
    subject = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    assigned_agent = Column(String(120), default="Unassigned", nullable=False)
    resolution_notes = Column(Text, default="", nullable=False)
    is_demo_seeded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="tickets")


class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id = Column(Integer, nullable=True)
    message_id = Column(Integer, nullable=True)
    feedback_type = Column(String(40), nullable=False)  # helpful | not_helpful | issue_resolved | issue_not_resolved
    comment = Column(Text, default="", nullable=False)
    retained_in_hindsight = Column(Boolean, default=False, nullable=False)
    hindsight_status = Column(String(40), default="not_configured", nullable=False)
    is_demo_seeded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="feedbacks")


class MemoryActivityLog(Base):
    """Audit log of real Hindsight operations (retain, recall, reflect, update, delete)."""

    __tablename__ = "memory_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id", ondelete="CASCADE"), index=True, nullable=False)
    bank_id = Column(String(120), nullable=False)
    operation = Column(String(40), nullable=False)  # retain | recall | reflect | update | delete | clear_bank | create_bank
    status = Column(String(40), nullable=False)  # success | failed | not_configured
    summary = Column(Text, nullable=False)
    category = Column(String(60), default="interaction", nullable=False)
    items_affected = Column(Integer, default=0, nullable=False)
    payload_preview = Column(JSON, default=dict, nullable=False)
    error_detail = Column(Text, default="", nullable=False)
    is_demo_seeded = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="memory_logs")


class SystemSetting(Base):
    """Persisted non-secret AI & system configuration manageable from Admin Panel."""

    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, index=True, nullable=False)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
