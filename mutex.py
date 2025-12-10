"""
FincAI Codebase Mutex System
Optimized for Claude Opus 4.5 on Replit
Version: 2.0.0

This module provides thread-safe file locking for concurrent AI agent operations.
Prevents race conditions when multiple Claude instances edit the same codebase.
"""

import json
import time
import os
import sys
import fcntl
import hashlib
import argparse
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path
from enum import Enum
from dataclasses import dataclass, asdict


# Configuration
LOCK_FILE = Path(__file__).parent / "lock.json"
DEFAULT_TIMEOUT = 300  # 5 minutes
MAX_HISTORY = 100


class LockStatus(Enum):
    """Enumeration of possible lock states."""
    AVAILABLE = "available"
    LOCKED = "locked"
    STALE = "stale"
    QUEUED = "queued"


class OperationType(Enum):
    """Types of operations that can hold a lock."""
    READ = "read"
    WRITE = "write"
    REFACTOR = "refactor"
    CREATE = "create"
    DELETE = "delete"


@dataclass
class LockRequest:
    """Structured lock request for queue management."""
    agent_id: str
    intent: str
    target_files: List[str]
    operation_type: str
    timestamp: float
    priority: int = 0


@dataclass
class HistoryEntry:
    """Structured history entry for audit trail."""
    agent_id: str
    operation_type: str
    target_files: List[str]
    changes_summary: str
    started_at: str
    completed_at: str
    duration_seconds: float
    checksum: Optional[str] = None


class MutexError(Exception):
    """Base exception for mutex operations."""
    pass


class LockDeniedError(MutexError):
    """Raised when lock acquisition is denied."""
    pass


class LockNotHeldError(MutexError):
    """Raised when attempting to release a lock not held by this agent."""
    pass


class CodebaseMutex:
    """
    Thread-safe mutex controller for FincAI codebase operations.
    
    Designed for Claude Opus 4.5 agents operating concurrently on Replit.
    Uses OS-level file locking (fcntl) combined with JSON state management.
    
    Usage:
        mutex = CodebaseMutex("Agent_Opus_01")
        if mutex.acquire(["main.py"], OperationType.WRITE, "Implementing feature X"):
            try:
                # Perform file operations here
                pass
            finally:
                mutex.release("Added feature X with error handling")
    """
    
    def __init__(self, agent_id: str, lock_file: Path = LOCK_FILE):
        self.agent_id = agent_id
        self.lock_file = Path(lock_file)
        self._lock_acquired_at: Optional[float] = None
        self._ensure_lock_file_exists()
    
    def _ensure_lock_file_exists(self) -> None:
        """Initialize lock file if it doesn't exist."""
        if not self.lock_file.exists():
            initial_state = {
                "locked": False,
                "holder_id": None,
                "locked_at": None,
                "lock_expires_at": None,
                "target_files": [],
                "operation_type": None,
                "intent": None,
                "queue": [],
                "history": [],
                "config": {
                    "lock_timeout_seconds": DEFAULT_TIMEOUT,
                    "max_history_entries": MAX_HISTORY,
                    "auto_cleanup_enabled": True
                }
            }
            self.lock_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.lock_file, 'w') as f:
                json.dump(initial_state, f, indent=2)
    
    def _load_state(self, file_handle) -> Dict[str, Any]:
        """Safely load JSON state from file handle."""
        file_handle.seek(0)
        try:
            state = json.load(file_handle)
            # Ensure all required keys exist
            defaults = {
                "locked": False,
                "holder_id": None,
                "locked_at": None,
                "lock_expires_at": None,
                "target_files": [],
                "operation_type": None,
                "intent": None,
                "queue": [],
                "history": [],
                "config": {
                    "lock_timeout_seconds": DEFAULT_TIMEOUT,
                    "max_history_entries": MAX_HISTORY,
                    "auto_cleanup_enabled": True
                }
            }
            for key, value in defaults.items():
                if key not in state:
                    state[key] = value
            return state
        except json.JSONDecodeError:
            return defaults
    
    def _save_state(self, file_handle, state: Dict[str, Any]) -> None:
        """Safely write JSON state to file handle."""
        file_handle.seek(0)
        file_handle.truncate()
        json.dump(state, file_handle, indent=2)
        file_handle.flush()
        os.fsync(file_handle.fileno())
    
    def _is_lock_stale(self, state: Dict[str, Any]) -> bool:
        """Check if current lock has exceeded timeout."""
        if not state["locked"] or state["locked_at"] is None:
            return False
        timeout = state.get("config", {}).get("lock_timeout_seconds", DEFAULT_TIMEOUT)
        return time.time() - state["locked_at"] > timeout
    
    def _cleanup_history(self, state: Dict[str, Any]) -> None:
        """Trim history to max entries."""
        max_entries = state.get("config", {}).get("max_history_entries", MAX_HISTORY)
        if len(state["history"]) > max_entries:
            state["history"] = state["history"][-max_entries:]
    
    def _generate_checksum(self, files: List[str]) -> str:
        """Generate checksum of target files for integrity verification."""
        hasher = hashlib.sha256()
        for filepath in sorted(files):
            try:
                if Path(filepath).exists():
                    with open(filepath, 'rb') as f:
                        hasher.update(f.read())
            except Exception:
                pass
        return hasher.hexdigest()[:16]
    
    def status(self) -> Dict[str, Any]:
        """Get current lock status without modifying state."""
        with open(self.lock_file, "r") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            try:
                state = self._load_state(f)
                
                if not state["locked"]:
                    lock_status = LockStatus.AVAILABLE.value
                elif self._is_lock_stale(state):
                    lock_status = LockStatus.STALE.value
                else:
                    lock_status = LockStatus.LOCKED.value
                
                return {
                    "status": lock_status,
                    "holder": state["holder_id"],
                    "locked_at": state["locked_at"],
                    "expires_at": state["lock_expires_at"],
                    "target_files": state["target_files"],
                    "operation": state["operation_type"],
                    "intent": state.get("intent"),
                    "queue_length": len(state["queue"]),
                    "is_stale": self._is_lock_stale(state),
                    "you_hold_lock": state["holder_id"] == self.agent_id
                }
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
    
    def acquire(
        self,
        target_files: List[str],
        operation_type: OperationType = OperationType.WRITE,
        intent: str = "",
        force_break_stale: bool = True,
        wait_timeout: float = 0
    ) -> bool:
        """
        Attempt to acquire the codebase lock.
        
        Args:
            target_files: List of file paths this operation will modify
            operation_type: Type of operation (read, write, refactor, etc.)
            intent: Human-readable description of planned changes
            force_break_stale: Automatically break locks that have timed out
            wait_timeout: Seconds to wait for lock (0 = no wait)
        
        Returns:
            True if lock acquired, False otherwise
        """
        start_time = time.time()
        
        while True:
            with open(self.lock_file, "r+") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                try:
                    state = self._load_state(f)
                    timeout_seconds = state.get("config", {}).get(
                        "lock_timeout_seconds", DEFAULT_TIMEOUT
                    )
                    
                    # Check if we already hold the lock
                    if state["locked"] and state["holder_id"] == self.agent_id:
                        print(f"✅ Lock already held by {self.agent_id}")
                        return True
                    
                    # Check for stale lock
                    if state["locked"] and self._is_lock_stale(state):
                        if force_break_stale:
                            print(f"⚠️  Breaking stale lock from {state['holder_id']}")
                            print(f"    Lock was held for {time.time() - state['locked_at']:.1f}s")
                            # Log the broken lock
                            state["history"].append({
                                "agent_id": state["holder_id"],
                                "operation_type": state["operation_type"],
                                "target_files": state["target_files"],
                                "changes_summary": "LOCK BROKEN - Agent timed out",
                                "started_at": datetime.fromtimestamp(
                                    state["locked_at"], tz=timezone.utc
                                ).isoformat(),
                                "completed_at": datetime.now(timezone.utc).isoformat(),
                                "duration_seconds": time.time() - state["locked_at"],
                                "status": "broken"
                            })
                            state["locked"] = False
                        else:
                            print(f"⚠️  Stale lock detected but force_break_stale=False")
                            return False
                    
                    # Check if currently locked by another agent
                    if state["locked"]:
                        holder = state["holder_id"]
                        remaining = state["lock_expires_at"] - time.time()
                        print(f"❌ Lock DENIED - Held by: {holder}")
                        print(f"   Operation: {state['operation_type']}")
                        print(f"   Files: {', '.join(state['target_files'][:3])}")
                        print(f"   Expires in: {remaining:.1f}s")
                        
                        # Check if we should wait
                        if wait_timeout > 0 and (time.time() - start_time) < wait_timeout:
                            fcntl.flock(f, fcntl.LOCK_UN)
                            time.sleep(min(5, wait_timeout - (time.time() - start_time)))
                            continue
                        return False
                    
                    # Acquire the lock
                    current_time = time.time()
                    state["locked"] = True
                    state["holder_id"] = self.agent_id
                    state["locked_at"] = current_time
                    state["lock_expires_at"] = current_time + timeout_seconds
                    state["target_files"] = target_files
                    state["operation_type"] = operation_type.value
                    state["intent"] = intent
                    
                    self._lock_acquired_at = current_time
                    self._save_state(f, state)
                    
                    print(f"")
                    print(f"╔══════════════════════════════════════════════════════╗")
                    print(f"║  ✅ LOCK ACQUIRED                                     ║")
                    print(f"╠══════════════════════════════════════════════════════╣")
                    print(f"║  Agent:     {self.agent_id:<40} ║")
                    print(f"║  Operation: {operation_type.value:<40} ║")
                    print(f"║  Files:     {', '.join(target_files[:2]):<40} ║")
                    print(f"║  Expires:   {timeout_seconds}s from now{' ':<27} ║")
                    print(f"╚══════════════════════════════════════════════════════╝")
                    print(f"")
                    
                    return True
                    
                finally:
                    fcntl.flock(f, fcntl.LOCK_UN)
            
            # If we get here without returning, we're not waiting
            break
        
        return False
    
    def release(self, changes_summary: str = "") -> bool:
        """
        Release the lock and log the operation to history.
        
        Args:
            changes_summary: Description of changes made during the lock
        
        Returns:
            True if lock released successfully
        """
        with open(self.lock_file, "r+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                state = self._load_state(f)
                
                # Verify we hold the lock
                if state["holder_id"] != self.agent_id:
                    if state["locked"]:
                        print(f"⚠️  Cannot release: Lock held by {state['holder_id']}")
                    else:
                        print(f"⚠️  Cannot release: No lock is currently held")
                    return False
                
                # Calculate duration
                duration = 0
                if self._lock_acquired_at:
                    duration = time.time() - self._lock_acquired_at
                elif state["locked_at"]:
                    duration = time.time() - state["locked_at"]
                
                # Create history entry
                history_entry = {
                    "agent_id": self.agent_id,
                    "operation_type": state["operation_type"],
                    "target_files": state["target_files"],
                    "intent": state.get("intent", ""),
                    "changes_summary": changes_summary,
                    "started_at": datetime.fromtimestamp(
                        state["locked_at"], tz=timezone.utc
                    ).isoformat() if state["locked_at"] else None,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "duration_seconds": round(duration, 2),
                    "status": "completed",
                    "checksum": self._generate_checksum(state["target_files"])
                }
                state["history"].append(history_entry)
                
                # Cleanup old history
                self._cleanup_history(state)
                
                # Reset lock state
                state["locked"] = False
                state["holder_id"] = None
                state["locked_at"] = None
                state["lock_expires_at"] = None
                state["target_files"] = []
                state["operation_type"] = None
                state["intent"] = None
                
                self._save_state(f, state)
                self._lock_acquired_at = None
                
                print(f"")
                print(f"╔══════════════════════════════════════════════════════╗")
                print(f"║  🔓 LOCK RELEASED                                     ║")
                print(f"╠══════════════════════════════════════════════════════╣")
                print(f"║  Agent:    {self.agent_id:<41} ║")
                print(f"║  Duration: {duration:.1f}s{' ':<41} ║")
                print(f"║  Changes:  {changes_summary[:38]:<41} ║")
                print(f"╚══════════════════════════════════════════════════════╝")
                print(f"")
                
                return True
                
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
    
    def force_release(self) -> bool:
        """Force release any lock (admin function). Use with caution."""
        with open(self.lock_file, "r+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                state = self._load_state(f)
                
                if not state["locked"]:
                    print("ℹ️  No lock to release")
                    return True
                
                # Log the forced release
                state["history"].append({
                    "agent_id": state["holder_id"],
                    "operation_type": state["operation_type"],
                    "target_files": state["target_files"],
                    "changes_summary": f"FORCE RELEASED by {self.agent_id}",
                    "started_at": datetime.fromtimestamp(
                        state["locked_at"], tz=timezone.utc
                    ).isoformat() if state["locked_at"] else None,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "duration_seconds": time.time() - state["locked_at"] if state["locked_at"] else 0,
                    "status": "force_released"
                })
                
                old_holder = state["holder_id"]
                
                # Reset lock
                state["locked"] = False
                state["holder_id"] = None
                state["locked_at"] = None
                state["lock_expires_at"] = None
                state["target_files"] = []
                state["operation_type"] = None
                state["intent"] = None
                
                self._save_state(f, state)
                print(f"⚠️  Force released lock from {old_holder}")
                return True
                
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
    
    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve recent lock history."""
        with open(self.lock_file, "r") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            try:
                state = self._load_state(f)
                return state["history"][-limit:]
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)


def print_status(mutex: CodebaseMutex) -> None:
    """Pretty print current lock status."""
    status = mutex.status()
    
    print(f"\n{'='*60}")
    print(f"  FINCAI MUTEX STATUS")
    print(f"{'='*60}")
    print(f"  Status:      {status['status'].upper()}")
    print(f"  Holder:      {status['holder'] or 'None'}")
    print(f"  Operation:   {status['operation'] or 'None'}")
    print(f"  Intent:      {status['intent'] or 'None'}")
    print(f"  Files:       {', '.join(status['target_files']) or 'None'}")
    print(f"  Queue:       {status['queue_length']} waiting")
    print(f"  You Hold:    {'Yes ✓' if status['you_hold_lock'] else 'No'}")
    if status['is_stale']:
        print(f"  ⚠️  WARNING: Lock is STALE and can be broken")
    print(f"{'='*60}\n")


def print_history(mutex: CodebaseMutex, limit: int = 5) -> None:
    """Pretty print lock history."""
    history = mutex.get_history(limit)
    
    print(f"\n{'='*60}")
    print(f"  RECENT LOCK HISTORY (Last {limit})")
    print(f"{'='*60}")
    
    if not history:
        print("  No history entries found.")
    else:
        for i, entry in enumerate(reversed(history), 1):
            status_icon = "✓" if entry.get("status") == "completed" else "⚠"
            print(f"\n  [{i}] {status_icon} {entry.get('agent_id', 'Unknown')}")
            print(f"      Op: {entry.get('operation_type', 'N/A')}")
            print(f"      Files: {', '.join(entry.get('target_files', [])[:2])}")
            print(f"      Duration: {entry.get('duration_seconds', 0):.1f}s")
            print(f"      Changes: {entry.get('changes_summary', 'N/A')[:50]}")
    
    print(f"\n{'='*60}\n")


def main():
    """CLI interface for the mutex system."""
    parser = argparse.ArgumentParser(
        description="FincAI Codebase Mutex System - Optimized for Claude Opus 4.5",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python mutex.py --agent Agent_01 --status
  python mutex.py --agent Agent_01 --acquire --files main.py,utils.py --intent "Refactoring error handling"
  python mutex.py --agent Agent_01 --release --changes "Added validation to main.py"
  python mutex.py --agent Agent_01 --force-release
  python mutex.py --agent Agent_01 --history
        """
    )
    
    parser.add_argument(
        "--agent", "-a",
        required=True,
        help="Unique agent identifier (e.g., Agent_Opus_01)"
    )
    
    parser.add_argument(
        "--status", "-s",
        action="store_true",
        help="Check current lock status"
    )
    
    parser.add_argument(
        "--acquire", "-A",
        action="store_true",
        help="Attempt to acquire the lock"
    )
    
    parser.add_argument(
        "--release", "-R",
        action="store_true",
        help="Release the lock"
    )
    
    parser.add_argument(
        "--force-release", "-F",
        action="store_true",
        help="Force release any lock (admin)"
    )
    
    parser.add_argument(
        "--history", "-H",
        action="store_true",
        help="Show lock history"
    )
    
    parser.add_argument(
        "--files", "-f",
        help="Comma-separated list of target files (for acquire)"
    )
    
    parser.add_argument(
        "--intent", "-i",
        default="",
        help="Description of planned changes (for acquire)"
    )
    
    parser.add_argument(
        "--changes", "-c",
        default="",
        help="Summary of changes made (for release)"
    )
    
    parser.add_argument(
        "--operation", "-o",
        choices=["read", "write", "refactor", "create", "delete"],
        default="write",
        help="Type of operation (default: write)"
    )
    
    parser.add_argument(
        "--wait", "-w",
        type=float,
        default=0,
        help="Seconds to wait for lock if busy (default: 0)"
    )
    
    args = parser.parse_args()
    mutex = CodebaseMutex(args.agent)
    
    if args.status:
        print_status(mutex)
    
    elif args.history:
        print_history(mutex)
    
    elif args.acquire:
        if not args.files:
            print("❌ Error: --files is required for --acquire")
            sys.exit(1)
        
        files = [f.strip() for f in args.files.split(",")]
        op_type = OperationType(args.operation)
        
        success = mutex.acquire(
            target_files=files,
            operation_type=op_type,
            intent=args.intent,
            wait_timeout=args.wait
        )
        sys.exit(0 if success else 1)
    
    elif args.release:
        success = mutex.release(args.changes)
        sys.exit(0 if success else 1)
    
    elif args.force_release:
        success = mutex.force_release()
        sys.exit(0 if success else 1)
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
