# Alpine Linux High-Interaction SSH Decoy

A lightweight, Dockerized Alpine Linux (`alpine:3.20`) high-interaction SSH decoy engineered to capture full attacker telemetry—including incoming connection metadata, attempted plaintext passwords (both valid and failed logins via PAM), and interactive Bash commands—while streaming all logs in real time to `docker logs -f`.

Designed to run alongside `ssh-debian` (`2222`) and `ssh-rocky` (`2223`) inside the central `decoy-setup` repository, it reuses the same `logger.py`, `log_pass.sh`, and benign **MITRE ATT&CK**-aligned simulation script (`simulate_attack.py`).

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [How It Works (End-to-End Flow)](#how-it-works-end-to-end-flow)
3. [Project Structure](#project-structure)
4. [Key Differences vs. `ssh-debian` & `ssh-rocky`](#key-differences-vs-ssh-debian--ssh-rocky)
5. [Configuration (`docker-compose.yml`)](#configuration-docker-composeyml)
6. [Quick Start & Deployment](#quick-start--deployment)
7. [Log Types & Sample Output](#log-types--sample-output)
8. [Verification with `nmap`](#verification-with-nmap)
9. [MITRE ATT&CK Simulation (`simulate_attack.py`)](#mitre-attck-simulation-simulate_attackpy)
10. [Troubleshooting](#troubleshooting)
11. [Security & Isolation Notes](#security--isolation-notes)

---

## Project Overview

Alpine Linux is widely used in lightweight cloud containers and IoT environments, making it a realistic decoy target. This module runs a **real PAM-enabled OpenSSH daemon (`sshd.pam`) and a real Bash shell** inside an ultra-small container image (~15–30 MB), providing:

* Fast build times and minimal disk/memory footprint.
* Authentic Alpine Linux SSH fingerprint and shell environment.
* Full credential capture (usernames, source IPs, and attempted passwords) for both valid and failed logins.
* Real-time command auditing with timestamps and working directories.
* Direct `stdout` streaming for `docker logs -f` with zero dependency on `systemd` or `rsyslog`.

---

## How It Works (End-to-End Flow)

```text
Attacker / Simulator
        │
        ▼
Host Port 2224 ──► Container Port 22 (OpenSSH: sshd.pam)
                        │
        ┌───────────────┴───────────────┐
        ▼                               ▼
  PAM Hook (pam_exec.so)         Direct SSH Daemon Log
  └─► /opt/log_pass.sh           (sshd.pam -E flag)
        │                               │
        └──────────► /var/log/decoy/auth.log
                        │
                        │        Interactive Shell (/bin/bash)
                        │        └─► PROMPT_COMMAND hook (/etc/bash/bashrc)
                        │              │
                        │              ▼
                        │        /var/log/decoy/commands.log
                        │              │
                        └──────┬───────┘
                               ▼
                      /opt/logger.py (PID 1)
                               │
                               ▼
                stdout ──► docker logs -f ssh-alpine-node