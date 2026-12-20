#!/bin/bash

DECOY_USER=${DECOY_USER:-user}
DECOY_PASS=${DECOY_PASS:-user}

# Create the user with /bin/bash and set password
if ! id "$DECOY_USER" &>/dev/null; then
    adduser -D -s /bin/bash "$DECOY_USER"
fi
echo "${DECOY_USER}:${DECOY_PASS}" | chpasswd

# Ensure log files exist and are writable
touch /var/log/decoy/auth.log /var/log/decoy/commands.log
chmod 666 /var/log/decoy/commands.log

# Inject PAM hook BEFORE sshd starts
chmod +x /opt/log_pass.sh
PAM_LINE="auth optional pam_exec.so expose_authtok quiet /opt/log_pass.sh"
if [ -f /etc/pam.d/sshd ] && ! grep -qF "/opt/log_pass.sh" /etc/pam.d/sshd; then
    sed -i "1i $PAM_LINE" /etc/pam.d/sshd
fi

# Start PAM-enabled SSHD writing directly to auth.log
/usr/sbin/sshd.pam -E /var/log/decoy/auth.log

# Stream logs to stdout for docker logs -f
exec python3 /opt/logger.py