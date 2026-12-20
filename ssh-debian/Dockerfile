FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

# Install SSH, Python, and basic utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    openssh-server \
    python3 \
    sudo \
    curl \
    net-tools \
    && rm -rf /var/lib/apt/lists/*

# Create log directory with open permissions so decoy user can append command logs
RUN mkdir -p /var/run/sshd /var/log/decoy && chmod 777 /var/log/decoy
RUN touch /var/log/decoy/auth.log /var/log/decoy/commands.log && \
    chmod 666 /var/log/decoy/commands.log

# Configure SSH to allow password login and log verbosely
RUN sed -i 's/#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config && \
    sed -i 's/#LogLevel INFO/LogLevel VERBOSE/' /etc/ssh/sshd_config

# Write interactive bash commands directly to commands.log (no rsyslog needed)
RUN echo 'export PROMPT_COMMAND='\''echo "$(date "+%Y-%m-%d %H:%M:%S") [USER:$(whoami)] [PWD:$(pwd)] $(history 1 | sed "s/^[ ]*[0-9]*[ ]*//")" >> /var/log/decoy/commands.log'\''' >> /etc/bash.bashrc

COPY logger.py /opt/logger.py
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh /opt/logger.py

EXPOSE 22
CMD ["/entrypoint.sh"]