import time
import paramiko

TARGET_HOST = "127.0.0.1"
TARGET_PORT = 2223  # Match the host port in docker-compose.yml

# Must match your docker-compose.yml environment variables
VALID_USER = "user"
VALID_PASS = "user"

# Simulated MITRE ATT&CK benign command sequence
MITRE_ACTIONS = [
    ("TA0007 - Discovery", "T1033 - System Owner/User Discovery", "whoami && id"),
    ("TA0007 - Discovery", "T1082 - System Information Discovery", "uname -a && cat /etc/os-release | head -n 2"),
    ("TA0007 - Discovery", "T1016 - System Network Configuration Discovery", "ip addr || ifconfig"),
    ("TA0007 - Discovery", "T1057 - Process Discovery", "ps aux | head -n 10"),
    ("TA0007 - Discovery", "T1083 - File and Directory Discovery", "ls -la /home && ls -la /tmp"),
    ("TA0009 - Collection", "T1005 - Data from Local System", "cat /etc/passwd | head -n 5"),
    ("TA0005 - Defense Evasion", "T1070.004 - File Deletion (Benign Test)", "touch /tmp/sim_test.txt && rm -f /tmp/sim_test.txt"),
]

def simulate_failed_logins():
    print("\n[*] Phase 1: TA0006 (Credential Access) - T1110 (Brute Force Simulation)")
    fake_creds = [
        ("root", "toor"),
        ("admin", "admin123"),
        (VALID_USER, "wrongpass99"),
    ]
    for user, pwd in fake_creds:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            print(f"    -> Trying {user}:{pwd}")
            client.connect(TARGET_HOST, port=TARGET_PORT, username=user, password=pwd, timeout=5)
            client.close()
        except paramiko.AuthenticationException:
            print("    -> Auth failed as expected (should appear in decoy logs).")
        except Exception as e:
            print(f"    -> Connection error: {e}")
        time.sleep(1)

def simulate_post_compromise():
    print(f"\n[*] Phase 2: TA0001 (Initial Access) - Valid Login ({VALID_USER}:{VALID_PASS})")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(TARGET_HOST, port=TARGET_PORT, username=VALID_USER, password=VALID_PASS, timeout=5)
        shell = client.invoke_shell()
        time.sleep(1)

        # Clear initial banner output
        if shell.recv_ready():
            shell.recv(4096)

        for tactic, technique, cmd in MITRE_ACTIONS:
            print(f"    -> [{tactic}] {technique}: {cmd}")
            shell.send(cmd + "\n")
            time.sleep(1.5)
            if shell.recv_ready():
                shell.recv(4096)

        shell.send("exit\n")
        time.sleep(0.5)
        client.close()
        print("\n[+] Simulation completed cleanly.")
    except Exception as e:
        print(f"[-] Post-compromise simulation failed: {e}")

if __name__ == "__main__":
    simulate_failed_logins()
    simulate_post_compromise()