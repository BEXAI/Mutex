# Mutex - AI Agent Coordination System

A thread-safe file locking system designed for coordinating multiple AI agents (e.g., Claude instances) working concurrently on the same codebase.

## Overview

When multiple AI agents operate on shared files simultaneously, race conditions and conflicts can occur. Mutex provides a robust locking mechanism using OS-level file locks (`fcntl`) combined with JSON state management to prevent these issues.

## Features

- **Thread-safe locking** - Uses OS-level `fcntl` locks for atomic operations
- **Automatic stale lock detection** - Breaks locks held longer than timeout (default: 5 minutes)
- **Operation history** - Full audit trail of all lock operations
- **Queue management** - Support for lock request queuing
- **Checksum verification** - File integrity tracking
- **CLI & Python API** - Use via command line or import as a module

## Quick Start

### CLI Usage

```bash
# Check lock status
python mutex.py --agent Agent_01 --status

# Acquire a lock
python mutex.py --agent Agent_01 --acquire \
  --files "main.py,utils.py" \
  --operation write \
  --intent "Adding input validation"

# Release the lock
python mutex.py --agent Agent_01 --release \
  --changes "Added validate_input() function"

# View history
python mutex.py --agent Agent_01 --history

# Force release (emergency)
python mutex.py --agent Agent_01 --force-release
```

### Python API

```python
from mutex import CodebaseMutex, OperationType

mutex = CodebaseMutex("Agent_Opus_01")

if mutex.acquire(
    target_files=["api/trading.py"],
    operation_type=OperationType.WRITE,
    intent="Adding input validation"
):
    try:
        # Your file modifications here
        with open("api/trading.py", "a") as f:
            f.write("# New validation code\n")
    finally:
        # ALWAYS release, even on error
        mutex.release("Added validation function")
```

## Operation Types

| Type | When to Use |
|------|-------------|
| `read` | Analyzing code without changes |
| `write` | Modifying existing files |
| `create` | Creating new files |
| `delete` | Removing files |
| `refactor` | Large-scale restructuring |

## Lock States

- **AVAILABLE** - No lock held, ready to acquire
- **LOCKED** - Lock held by an agent
- **STALE** - Lock exceeded timeout, can be auto-broken

## Configuration

Edit `lock.json` config section to customize:

```json
{
  "config": {
    "lock_timeout_seconds": 300,
    "max_history_entries": 100,
    "auto_cleanup_enabled": true
  }
}
```

## Best Practices

1. **Minimize lock duration** - Plan changes before acquiring
2. **Always release locks** - Use try/finally pattern
3. **Be descriptive** - Write clear intents and change summaries
4. **Specify exact files** - Don't acquire blanket locks

## Requirements

- Python 3.8+
- No external dependencies (uses standard library only)

## Testing

```bash
python test_mutex.py
```

## License

MIT License

## Author

Built for coordinating concurrent AI agent operations.
