# Debian High-Interaction SSH Decoy

A Dockerized, Debian-based (`debian:bookworm-slim`) high-interaction SSH decoy engineered to capture full attacker telemetry—including incoming connection metadata, attempted plaintext passwords (both valid and failed logins via PAM), and interactive Bash commands—while streaming all logs in real time to `docker logs -f`.

This project also includes a benign Python simulation script (`simulate_attack.py`) aligned with **MITRE ATT&CK** tactics and techniques to validate detection and logging end-to-end.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [How It Works (End-to-End Flow)](#how-it-works-end-to-end-flow)
3. [Project Structure](#project-structure)
4. [Internal Operations by Component](#internal-operations-by-component)
5. [Configuration (`docker-compose.yml`)](#configuration-docker-composeyml)
6. [Quick Start & Deployment](#quick-start--deployment)
7. [Log Types & Sample Output](#log-types--sample-output)
8. [MITRE ATT&CK Simulation (`simulate_attack.py`)](#mitre-attck-simulation-simulate_attackpy)
9. [Troubleshooting](#troubleshooting)
10. [Security & Isolation Notes](#security--isolation-notes)

---

## Project Overview

Traditional low-interaction honeypots emulate SSH responses in Python, which experienced attackers can often fingerprint. This decoy runs a **real OpenSSH daemon (`sshd`) and a real Debian Bash shell** inside an isolated Docker container, giving defenders:

* Authentic SSH interaction and command execution inside a contained environment.
* Full credential capture (usernames, source IPs, and attempted passwords) for both successful and failed authentication attempts.
* Real-time command auditing with timestamps and working directories.
* Zero reliance on `systemd` or `rsyslog`, making it lightweight and reliable inside minimal Docker containers.
* Direct stdout streaming so logs integrate cleanly with `docker logs -f` and container log shippers.

---

## How It Works (End-to-End Flow)

```text
Attacker / Simulator
        │
        ▼
Host Port 2222 ──► Container Port 22 (OpenSSH: sshd)
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
  PAM Hook (pam_exec.so)         Direct SSH Daemon Log
  └─► /opt/log_pass.sh           (sshd -E flag)
        │                               │
        └──────────► /var/log/decoy/auth.log
                        │
                        │        Interactive Shell (/bin/bash)
                        │        └─► PROMPT_COMMAND hook
                        │              │
                        │              ▼
                        │        /var/log/decoy/commands.log
                        │              │
                        └──────┬───────┘
                               ▼
                      /opt/logger.py (PID 1)
                               │
                               ▼
                stdout ──► docker logs -f ssh-decoy-node