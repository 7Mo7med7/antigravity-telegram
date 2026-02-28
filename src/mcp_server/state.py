"""
Approval state management for MCP server.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from src.utils.paths import get_home_dir

logger = logging.getLogger(__name__)

APPROVALS_FILE = get_home_dir() / ".antigravity_approvals.json"

class ApprovalStatus(Enum):
    """Status of an approval request."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


@dataclass
class ApprovalRequest:
    """An approval request waiting for user response."""
    
    id: str = field(default_factory=lambda: str(uuid4()))
    request_type: str = "plan"  # plan, change, commit
    content: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    resolved_at: Optional[str] = None
    user_message: Optional[str] = None
    
    # For async waiting
    _future: Optional[asyncio.Future] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dict for JSON serialization, excluding non-serializable fields."""
        return {
            "id": self.id,
            "request_type": self.request_type,
            "content": self.content,
            "data": self.data,
            "status": self.status.value if hasattr(self.status, "value") else self.status,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "user_message": self.user_message,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ApprovalRequest":
        data_copy = data.copy()
        if "status" in data_copy:
            data_copy["status"] = ApprovalStatus(data_copy["status"])
        return cls(**data_copy)


class ApprovalStateManager:
    """
    Manages the state of approval requests with file persistence.
    """
    
    def __init__(self):
        self._requests: dict[str, ApprovalRequest] = {}
        self._lock = asyncio.Lock()
        
        # Current task state
        self._current_task: Optional[str] = None
        self._task_status: str = "idle"
        self._last_update: datetime = datetime.now()
    
    def _load_all(self) -> dict[str, ApprovalRequest]:
        """Load all requests from file."""
        if not APPROVALS_FILE.exists():
            return {}
        try:
            content = APPROVALS_FILE.read_text(encoding="utf-8")
            if not content.strip():
                return {}
            data = json.loads(content)
            return {item["id"]: ApprovalRequest.from_dict(item) for item in data}
        except Exception as e:
            logger.error(f"Failed to load approvals: {e}")
            return {}

    def _save_all(self, requests: dict[str, ApprovalRequest]):
        """Save all requests to file."""
        try:
            data = [req.to_dict() for req in requests.values()]
            APPROVALS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to save approvals: {e}")

    async def create_approval(
        self,
        request_type: str,
        content: str,
        data: dict[str, Any] | None = None,
    ) -> ApprovalRequest:
        """Create a new approval request and persist it."""
        async with self._lock:
            requests = self._load_all()
            request = ApprovalRequest(
                request_type=request_type,
                content=content,
                data=data or {},
            )
            requests[request.id] = request
            self._save_all(requests)
            
            # Local memory cache for the waiting process
            request._future = asyncio.Future()
            self._requests[request.id] = request
            return request
    
    async def wait_for_approval(
        self,
        request_id: str,
        timeout: float = 300.0,
    ) -> tuple[bool, Optional[str]]:
        """
        Wait for an approval request to be resolved, polling the file.
        """
        start_time = datetime.now()
        
        # First check local memory (if we are the process that created it)
        request = self._requests.get(request_id)
        
        while (datetime.now() - start_time).total_seconds() < timeout:
            # Check file for updates
            async with self._lock:
                all_reqs = self._load_all()
                if request_id in all_reqs:
                    updated_req = all_reqs[request_id]
                    if updated_req.status in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
                        # Resolve local future if it exists
                        if request is not None:
                            fut = request._future
                            if fut is not None and not fut.done():
                                fut.set_result((updated_req.status == ApprovalStatus.APPROVED, updated_req.user_message))
                        
                        return updated_req.status == ApprovalStatus.APPROVED, updated_req.user_message
                    
                    if updated_req.status == ApprovalStatus.CANCELLED:
                        # Resolve local future if it exists
                        if request is not None:
                            fut = request._future
                            if fut is not None and not fut.done():
                                fut.set_result((False, "Cancelled"))
                        return False, "Cancelled"
            
            await asyncio.sleep(1.0) # Poll every second
            
        return False, "Request timed out"
    
    async def resolve_approval(
        self,
        request_id: str,
        approved: bool,
        user_message: Optional[str] = None,
    ) -> bool:
        """
        Resolve an approval request in the persistent file.
        """
        async with self._lock:
            requests = self._load_all()
            if request_id not in requests:
                return False
            
            request = requests[request_id]
            request.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
            request.resolved_at = datetime.now().isoformat()
            request.user_message = user_message
            
            self._save_all(requests)
            
            # Also resolve local cache if present
            if request_id in self._requests:
                local_req = self._requests[request_id]
                fut = local_req._future
                if fut is not None and not fut.done():
                    fut.set_result((approved, user_message))
            
            return True
    
    async def cancel_approval(self, request_id: str) -> bool:
        """Cancel a pending approval request."""
        async with self._lock:
            requests = self._load_all()
            if request_id not in requests:
                return False
            
            request = requests[request_id]
            request.status = ApprovalStatus.CANCELLED
            request.resolved_at = datetime.now().isoformat()
            self._save_all(requests)
            return True
    
    async def cancel_all_pending(self) -> int:
        """Cancel all pending approval requests."""
        count = 0
        async with self._lock:
            requests = self._load_all()
            for request in requests.values():
                if request.status == ApprovalStatus.PENDING:
                    request.status = ApprovalStatus.CANCELLED
                    request.resolved_at = datetime.now().isoformat()
                    count += 1
            self._save_all(requests)
        return count
    
    def get_pending_requests(self) -> list[ApprovalRequest]:
        """Get all pending approval requests from file."""
        all_reqs = self._load_all()
        return [
            r for r in all_reqs.values()
            if r.status == ApprovalStatus.PENDING
        ]
    
    def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        """Get an approval request by ID."""
        all_reqs = self._load_all()
        return all_reqs.get(request_id)
    
    # ===== Task State =====
    
    def set_current_task(self, task_name: str) -> None:
        """Set the current task name."""
        self._current_task = task_name
        self._last_update = datetime.now()
    
    def set_task_status(self, status: str) -> None:
        """Set the current task status."""
        self._task_status = status
        self._last_update = datetime.now()
    
    def get_task_state(self) -> dict[str, Any]:
        """Get the current task state."""
        return {
            "current_task": self._current_task,
            "status": self._task_status,
            "last_update": self._last_update.isoformat(),
            "pending_approvals": len(self.get_pending_requests()),
        }
    
    def clear_task(self) -> None:
        """Clear the current task state."""
        self._current_task = None
        self._task_status = "idle"
        self._last_update = datetime.now()


# Global state manager
_state_manager: Optional[ApprovalStateManager] = None


def get_state_manager() -> ApprovalStateManager:
    """Get the global state manager instance."""
    global _state_manager
    if _state_manager is None:
        _state_manager = ApprovalStateManager()
    return _state_manager


def set_state_manager(manager: ApprovalStateManager) -> None:
    """Set the global state manager instance."""
    global _state_manager
    _state_manager = manager
