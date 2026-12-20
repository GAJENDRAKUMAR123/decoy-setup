#!/bin/bash
read -r PASSWORD
echo "$(date '+%Y-%m-%d %H:%M:%S') [CREDS] user=${PAM_USER} rhost=${PAM_RHOST} pass=${PASSWORD}" >> /var/log/decoy/auth.log
exit 0