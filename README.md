# Decoy Setup

A centralized, containerized collection of low- and high-interaction security decoys and honeypots built with Docker and Docker Compose. It includes multiple protocol decoys along with supporting backend and agent services for telemetry collection and monitoring.

## Repository Structure & Components

| Component | Description | Documentation |
| :--- | :--- | :--- |
| **[`printer-honeypot-v3`](./printer-honeypot-v3/)** | A Debian 12-based containerized printer honeypot supporting SMB2/3, HTTP/S, JetDirect/PJL, LPD, SNMP, and CUPS for controlled security testing. | [View README](./printer-honeypot-v3/README.md) |
| **[`ssh-centos`](./ssh-centos/)** | CentOS Stream 9 (`quay.io/centos/centos:stream9-minimal`) high-interaction SSH decoy, interactive Bash command logging, and a MITRE ATT&CK simulation script | [View README](./ssh-centos/readme.md) |
| **[`ssh-alpine`](./ssh-alpine/)** | alpine 3.20 (`alpine:3.20`) high-interaction SSH decoy, interactive Bash command logging, and a MITRE ATT&CK simulation script | [View README](./ssh-alpine/readme.md) |
| **[`ssh-rocky`](./ssh-rocky/)** | Rocky Linux 9 (`rockylinux:9-minimal`) high-interaction SSH decoy, interactive Bash command logging, and a MITRE ATT&CK simulation script | [View README](./ssh-rocky/readme.md) |
| **[`ssh-debian`](./ssh-debian/)** | Debian (`bookworm-slim`) high-interaction SSH decoy with PAM credential capture, interactive Bash command logging, and a MITRE ATT&CK simulation script | [View README](./ssh-debian/readme.md) |
| **[`adb-low-interaction`](./adb-low-interaction/)** | Low-interaction Android Debug Bridge (ADB) decoy | [View README](./adb-low-interaction/README.md) |
| **[`nginx-decoy`](./nginx-decoy/)** | Nginx-based HTTP login decoy with credential and request capture | [View README](./nginx-decoy/README.md) |
| **[`tomcat-honeypot`](./tomcat-honeypot/)** | Tomcat-style HTTP/HTTPS honeypot with parsed and raw telemetry | [View README](./tomcat-honeypot/README.md) |
| **[`http`](./http/)** | HTTP decoy service with request logging (`logger_http.sh`) | — |
| **[`rsync-decoy`](./rsync-decoy/)** | Rsync protocol decoy service | — |
| **[`backend`](./backend/)** | Backend service for decoy log/event handling (`app.log`) | — |
| **[`agent`](./agent/)** | Agent component with Python dependencies (`requirements.txt`) | — |
| `docker-compose.yml` | Root Compose configuration for orchestrating services | — |
| `.env` | Environment variables for the root stack | — |

## Tech Stack

* **Languages:** Python, HTML, Shell, Dockerfile
* **Containerization:** Docker & Docker Compose (BuildKit recommended)

## Quick Start

### 1. Clone the Repository
```bash
git clone [https://github.com/GAJENDRAKUMAR123/decoy-setup.git](https://github.com/GAJENDRAKUMAR123/decoy-setup.git)
cd decoy-setup
```

### 2. Image - dockerhub
```
all images are stored in dockerhub - private repo [ devgajendra/images:<tag-name> ]
```
