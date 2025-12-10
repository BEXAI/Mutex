#!/usr/bin/env python3
"""
FincAI Mutex System Test Suite
Run this to verify the mutex system is working correctly.

Usage:
    python test_mutex.py
"""

import sys
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from mutex import CodebaseMutex, OperationType, LockStatus


def test_basic_lock_cycle():
    """Test basic acquire and release."""
    print("\n" + "="*60)
    print("TEST 1: Basic Lock Cycle")
    print("="*60)
    
    mutex = CodebaseMutex("Test_Agent_01")
    
    # Acquire
    result = mutex.acquire(
        target_files=["test_file.py"],
        operation_type=OperationType.WRITE,
        intent="Testing basic lock functionality"
    )
    assert result, "Failed to acquire lock"
    print("✓ Lock acquired successfully")
    
    # Check status
    status = mutex.status()
    assert status["status"] == LockStatus.LOCKED.value
    assert status["holder"] == "Test_Agent_01"
    assert status["you_hold_lock"] is True
    print("✓ Status verified correctly")
    
    # Release
    result = mutex.release("Test completed successfully")
    assert result, "Failed to release lock"
    print("✓ Lock released successfully")
    
    # Verify released
    status = mutex.status()
    assert status["status"] == LockStatus.AVAILABLE.value
    print("✓ Status shows available after release")
    
    print("\n✅ TEST 1 PASSED\n")
    return True


def test_lock_denial():
    """Test that second agent is denied when lock is held."""
    print("\n" + "="*60)
    print("TEST 2: Lock Denial for Second Agent")
    print("="*60)
    
    mutex1 = CodebaseMutex("Agent_Alpha")
    mutex2 = CodebaseMutex("Agent_Beta")
    
    # Agent Alpha acquires
    result1 = mutex1.acquire(
        target_files=["shared_file.py"],
        operation_type=OperationType.WRITE,
        intent="Agent Alpha working"
    )
    assert result1, "Agent Alpha failed to acquire"
    print("✓ Agent Alpha acquired lock")
    
    # Agent Beta tries and should fail
    result2 = mutex2.acquire(
        target_files=["shared_file.py"],
        operation_type=OperationType.WRITE,
        intent="Agent Beta wants lock"
    )
    assert not result2, "Agent Beta should have been denied"
    print("✓ Agent Beta correctly denied")
    
    # Check Beta's status view
    status = mutex2.status()
    assert status["holder"] == "Agent_Alpha"
    assert status["you_hold_lock"] is False
    print("✓ Beta sees Alpha as holder")
    
    # Alpha releases
    mutex1.release("Alpha done")
    print("✓ Alpha released lock")
    
    # Now Beta should succeed
    result3 = mutex2.acquire(
        target_files=["shared_file.py"],
        operation_type=OperationType.WRITE,
        intent="Agent Beta retry"
    )
    assert result3, "Agent Beta should succeed after Alpha released"
    print("✓ Beta acquired lock after Alpha released")
    
    mutex2.release("Beta done")
    print("✓ Beta released lock")
    
    print("\n✅ TEST 2 PASSED\n")
    return True


def test_history_logging():
    """Test that history is recorded correctly."""
    print("\n" + "="*60)
    print("TEST 3: History Logging")
    print("="*60)
    
    mutex = CodebaseMutex("History_Test_Agent")
    
    # Perform a few operations
    for i in range(3):
        mutex.acquire(
            target_files=[f"file_{i}.py"],
            operation_type=OperationType.WRITE,
            intent=f"Operation {i}"
        )
        time.sleep(0.1)  # Small delay
        mutex.release(f"Completed operation {i}")
    
    # Check history
    history = mutex.get_history(limit=3)
    assert len(history) >= 3, f"Expected 3+ history entries, got {len(history)}"
    print(f"✓ History contains {len(history)} entries")
    
    # Verify latest entry
    latest = history[-1]
    assert latest["agent_id"] == "History_Test_Agent"
    assert latest["status"] == "completed"
    assert "duration_seconds" in latest
    print("✓ Latest entry has correct structure")
    
    print("\n✅ TEST 3 PASSED\n")
    return True


def test_reentrant_lock():
    """Test that same agent can 're-acquire' their own lock."""
    print("\n" + "="*60)
    print("TEST 4: Reentrant Lock (Same Agent)")
    print("="*60)
    
    mutex = CodebaseMutex("Reentrant_Agent")
    
    # First acquire
    result1 = mutex.acquire(
        target_files=["main.py"],
        operation_type=OperationType.WRITE,
        intent="First acquire"
    )
    assert result1, "First acquire failed"
    print("✓ First acquire succeeded")
    
    # Second acquire by same agent should succeed
    result2 = mutex.acquire(
        target_files=["main.py"],
        operation_type=OperationType.WRITE,
        intent="Second acquire same agent"
    )
    assert result2, "Reentrant acquire should succeed"
    print("✓ Reentrant acquire succeeded")
    
    mutex.release("Done with reentrant test")
    print("✓ Released lock")
    
    print("\n✅ TEST 4 PASSED\n")
    return True


def test_force_release():
    """Test force release functionality."""
    print("\n" + "="*60)
    print("TEST 5: Force Release")
    print("="*60)
    
    mutex1 = CodebaseMutex("Locked_Agent")
    mutex2 = CodebaseMutex("Admin_Agent")
    
    # Agent 1 acquires
    mutex1.acquire(
        target_files=["critical.py"],
        operation_type=OperationType.WRITE,
        intent="This will be force released"
    )
    print("✓ Locked_Agent acquired lock")
    
    # Agent 2 force releases
    result = mutex2.force_release()
    assert result, "Force release failed"
    print("✓ Admin_Agent force released the lock")
    
    # Verify lock is available
    status = mutex1.status()
    assert status["status"] == LockStatus.AVAILABLE.value
    print("✓ Lock is now available")
    
    # Check history shows force release
    history = mutex2.get_history(limit=1)
    latest = history[-1]
    assert latest["status"] == "force_released"
    print("✓ History shows force_released status")
    
    print("\n✅ TEST 5 PASSED\n")
    return True


def run_all_tests():
    """Run all tests and report results."""
    print("\n")
    print("╔══════════════════════════════════════════════════════════╗")
    print("║     FINCAI MUTEX SYSTEM - TEST SUITE                     ║")
    print("║     Optimized for Claude Opus 4.5                        ║")
    print("╚══════════════════════════════════════════════════════════╝")
    
    tests = [
        ("Basic Lock Cycle", test_basic_lock_cycle),
        ("Lock Denial", test_lock_denial),
        ("History Logging", test_history_logging),
        ("Reentrant Lock", test_reentrant_lock),
        ("Force Release", test_force_release),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except AssertionError as e:
            print(f"\n❌ TEST FAILED: {name}")
            print(f"   Error: {e}")
            failed += 1
        except Exception as e:
            print(f"\n❌ TEST ERROR: {name}")
            print(f"   Exception: {e}")
            failed += 1
    
    print("\n" + "="*60)
    print("TEST RESULTS")
    print("="*60)
    print(f"  Passed: {passed}/{len(tests)}")
    print(f"  Failed: {failed}/{len(tests)}")
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED - Mutex system is ready for use!\n")
        return True
    else:
        print("\n⚠️  Some tests failed - Review errors above\n")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
