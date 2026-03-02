from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TicketStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    DONE = "done"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TicketType(str, Enum):
    STORY = "story"
    TASK = "task"
    BUG = "bug"
    EPIC = "epic"


class Ticket(BaseModel):
    ticketId: str
    title: str
    description: Optional[str] = None
    ticketType: TicketType = TicketType.TASK
    status: TicketStatus = TicketStatus.TODO
    priority: TicketPriority = TicketPriority.MEDIUM
    assignee: Optional[str] = None
    storyPoints: Optional[int] = None
    labels: List[str] = Field(default_factory=list)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)


class TicketsData(BaseModel):
    """Container for all tickets in a project"""
    projectId: str
    tickets: List[Ticket] = Field(default_factory=list)
    lastUpdated: datetime = Field(default_factory=datetime.utcnow)


class TicketCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    ticketType: TicketType = TicketType.TASK
    priority: TicketPriority = TicketPriority.MEDIUM
    assignee: Optional[str] = None
    storyPoints: Optional[int] = None
    labels: List[str] = Field(default_factory=list)


class TicketUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    assignee: Optional[str] = None
    storyPoints: Optional[int] = None
    labels: Optional[List[str]] = None


class KanbanColumn(BaseModel):
    status: TicketStatus
    tickets: List[Ticket]


class KanbanBoard(BaseModel):
    columns: List[KanbanColumn]
    totalTickets: int
