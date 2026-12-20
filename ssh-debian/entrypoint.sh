#!/bin/bash

# Default values if not provided in docker-compose.yml
DECOY_USER=${DECOY_USER:-admin}
DECOY_PASS=${DECOY_PASS:-admin}

# Create the user if it doesn't exist yet and set the password
if ! id "$DECOY_USER" &>/dev/null; then
    useradd -m -s /bin/bash "$DECOY_USER"
fi
echo "${DECOY_USER}:${DECOY_PASS}" | chpasswd

# Ensure log files exist
touch /var/log/decoy/auth.log /var/log/decoy/commands.log
chmod 666 /var/log/decoy/commands.log

chmod +x /opt/log_pass.sh

# Add the PAM rule to the top of /etc/pam.d/sshd only if it isn't already there
PAM_LINE="auth optional pam_exec.so expose_authtok quiet /opt/log_pass.sh"
if ! grep -qF "$PAM_LINE" /etc/pam.d/sshd; then
    sed -i "1i $PAM_LINE" /etc/pam.d/sshd
fi

sed -i 's/#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config

# Start SSHD writing directly to auth.log (-E flag)
/usr/sbin/sshd -E /var/log/decoy/auth.log

# Run logger in foreground so docker logs -f captures stdout
exec python3 /opt/logger.py