#!/bin/bash

DECOY_USER=${DECOY_USER:-admin}
DECOY_PASS=${DECOY_PASS:-admin}

# Create the user if it doesn't exist and set password
if ! id "$DECOY_USER" &>/dev/null; then
    useradd -m -s /bin/bash "$DECOY_USER"
fi
echo "${DECOY_USER}:${DECOY_PASS}" | chpasswd

# Ensure log files exist and are writable
touch /var/log/decoy/auth.log /var/log/decoy/commands.log
chmod 666 /var/log/decoy/commands.log

# Ensure PAM script is executable and injected BEFORE sshd starts
chmod +x /opt/log_pass.sh
PAM_LINE="auth optional pam_exec.so expose_authtok quiet /opt/log_pass.sh"
if ! grep -qF "/opt/log_pass.sh" /etc/pam.d/sshd; then
    sed -i "2i $PAM_LINE" /etc/pam.d/sshd
fi

# Start SSHD writing directly to auth.log
/usr/sbin/sshd -E /var/log/decoy/auth.log

# Stream logs to stdout for docker logs -f
exec python3 /opt/logger.py