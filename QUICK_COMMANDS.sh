#!/bin/bash
# FincAI Mutex Quick Commands
# Copy/paste these directly into your Replit terminal
# Replace AGENT_ID with your unique identifier

# ============================================================
# SETUP (Run once when starting a new session)
# ============================================================

# Navigate to the mutex directory
cd ~/fincai_mutex

# Verify mutex.py is working
python mutex.py --agent YOUR_AGENT_ID --status


# ============================================================
# DAILY WORKFLOW COMMANDS
# ============================================================

# CHECK STATUS - Always run this first!
python mutex.py --agent YOUR_AGENT_ID --status

# ACQUIRE LOCK - Before making any file changes
python mutex.py --agent YOUR_AGENT_ID --acquire \
  --files "main.py" \
  --operation write \
  --intent "Describe your planned changes here"

# ACQUIRE LOCK (Multiple files)
python mutex.py --agent YOUR_AGENT_ID --acquire \
  --files "api/routes.py,services/trading.py,models/order.py" \
  --operation refactor \
  --intent "Refactoring order processing pipeline"

# RELEASE LOCK - Immediately after finishing edits
python mutex.py --agent YOUR_AGENT_ID --release \
  --changes "Summary of actual changes made"

# VIEW HISTORY - See recent lock activity
python mutex.py --agent YOUR_AGENT_ID --history


# ============================================================
# EMERGENCY COMMANDS (Use sparingly!)
# ============================================================

# FORCE RELEASE - Break any stuck lock
python mutex.py --agent YOUR_AGENT_ID --force-release

# WAIT FOR LOCK - Auto-retry for 60 seconds if busy
python mutex.py --agent YOUR_AGENT_ID --acquire \
  --files "main.py" \
  --operation write \
  --intent "Your intent" \
  --wait 60


# ============================================================
# OPERATION TYPES REFERENCE
# ============================================================
# --operation read      → Analyzing code only
# --operation write     → Modifying existing files
# --operation create    → Creating new files  
# --operation delete    → Removing files
# --operation refactor  → Large restructuring


# ============================================================
# EXAMPLE: Complete Edit Cycle
# ============================================================

# Step 1: Check if codebase is available
python mutex.py --agent Opus_Alpha --status

# Step 2: Acquire lock for your target files
python mutex.py --agent Opus_Alpha --acquire \
  --files "src/trading_engine.py" \
  --operation write \
  --intent "Adding stop-loss functionality"

# Step 3: Make your edits (only after seeing LOCK ACQUIRED)
# ... edit files here ...

# Step 4: Release lock with change summary
python mutex.py --agent Opus_Alpha --release \
  --changes "Implemented stop_loss() method with 5% default threshold"

# Step 5: Verify release was successful
python mutex.py --agent Opus_Alpha --status
