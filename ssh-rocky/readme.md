# Rocky Linux High-Interaction SSH Decoy

A Dockerized, Rocky Linux 9 (`rockylinux:9-minimal`) high-interaction SSH decoy engineered to capture full attacker telemetry—including incoming connection metadata, attempted plaintext passwords (both valid and failed logins via PAM), and interactive Bash commands—while streaming all logs in real time to `docker logs -f`.

Designed to run alongside the Debian SSH decoy (`ssh-debian`) inside the central `decoy-setup` repository, it reuses the same telemetry logger, PAM credential hook, and benign **MITRE ATT&CK**-aligned simulation script (`simulate_attack.py`).

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [How It Works (End-to-End Flow)](#how-it-works-end-to-end-flow)
3. [Project Structure](#project-structure)
4. [Key Differences vs. `ssh-debian`](#key-differences-vs-ssh-debian)
5. [Configuration (`docker-compose.yml`)](#configuration-docker-composeyml)
6. [Quick Start & Deployment](#quick-start--deployment)
7. [Log Types & Sample Output](#log-types--sample-output)
8. [Verification with `nmap`](#verification-with-nmap)
9. [MITRE ATT&CK Simulation (`simulate_attack.py`)](#mitre-attck-simulation-simulate_attackpy)
10. [Troubleshooting](#troubleshooting)
11. [Security & Isolation Notes](#security--isolation-notes)

---

## Project Overview

Unlike low-interaction honeypots that emulate SSH responses, this decoy runs a **real OpenSSH daemon (`sshd`) and a real Rocky Linux 9 Bash shell** inside an isolated Docker container. It provides:

* Authentic RHEL/Rocky Linux SSH banner and shell interaction (`OpenSSH 8.7`).
* Full credential capture (usernames, source IPs, and attempted passwords) for both valid and failed logins.
* Real-time command auditing with timestamps and working directories.
* Zero dependency on `systemd` or `rsyslog`.
* Direct `stdout` streaming for `docker logs -f` and container log shippers.

---

## How It Works (End-to-End Flow)

```text
Attacker / Simulator
        │
        ▼
Host Port 2223 ──► Container Port 22 (OpenSSH: sshd)
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
  PAM Hook (pam_exec.so)         Direct SSH Daemon Log
  └─► /opt/log_pass.sh           (sshd -E flag)
        │                               │
        └──────────► /var/log/decoy/auth.log
                        │
                        │        Interactive Shell (/bin/bash)
                        │        └─► PROMPT_COMMAND hook (/etc/bashrc)
                        │              │
                        │              ▼
                        │        /var/log/decoy/commands.log
                        │              │
                        └──────┬───────┘
                               ▼
                      /opt/logger.py (PID 1)
                               │
                               ▼
                stdout ──► docker logs -f ssh-rocky-node