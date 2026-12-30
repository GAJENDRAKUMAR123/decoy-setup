# Printer Honeypot V3

A containerized synthetic network-printer honeypot based on Debian 12
(Bookworm). It exposes SMB2/3, HTTP/HTTPS, JetDirect/PJL, LPD, SNMP, and CUPS
discovery services for controlled laboratory observation.

> [!WARNING]
> Deploy only on an isolated lab VLAN with outbound traffic denied. Do not expose
> guest SMB or printer ports to production users or the public internet. Captured
> files are unclassified and must not be executed or opened on a normal workstation.

## Quick start

```bash
docker compose up -d --build
docker compose logs -f
```

The default Compose listeners are bound to `127.0.0.1`.

| Service | Port |
|---|---|
| HTTP | 80/TCP |
| HTTPS | 443/TCP |
| CUPS/IPP | 6631/TCP host, 631/TCP container |
| LPD | 515/TCP |
| JetDirect/PJL | 9100/TCP |
| SNMP | 161/UDP |
| SMB | 445/TCP |

Open `http://127.0.0.1/` or read status from
`http://127.0.0.1/api/status`.

## SMB test

Install `smbclient`, then:

```bash
smbclient -L //127.0.0.1 -U 'guest%' -m SMB3

printf 'harmless printer test\n' > sample.txt
smbclient //127.0.0.1/PRINT -U 'guest%' -m SMB3 -c 'put sample.txt'

sleep 5
cat logs/malware.jsonl
ls -l logs/binaries
```

Or run the included synthetic test:

```bash
./test.sh 127.0.0.1 445 PRINT
```

`SCAN` and `DOCUMENTS` are read-only synthetic shares. `PRINT` is guest-writable
and backed by a 32 MiB no-exec tmpfs.

## Protocol discovery

The optional scan script uses `nmap`:

```bash
./scan.sh 127.0.0.1
```

Only scan addresses you own or are authorized to test.

## Evidence collection

Logs are written below `logs/`; captured print jobs and stable uploaded files are
written below `logs/print_jobs/` and `logs/binaries/`.

The passive collector:

- Polls stable top-level files every two seconds
- Accepts regular files up to 8 MiB
- Stores at most 100 unique captures
- Never executes captured content
- Can miss short-lived, nested, or actively modified files
- Has incomplete SMB source-IP correlation

Restarting the container clears temporary PRINT-share files, while evidence in
the `logs/` volume persists. Configure host disk quotas and log rotation for
long-running deployments.

## Known limitations

- Synthetic printer interface only
- IPP/CUPS discovery, not a full print backend
- Limited SNMP printer MIB subset
- No reliable SMB source-IP correlation
- Native Samba logs require separate retention and rotation
- No mDNS, WS-Discovery, YARA, MIME detection, HTTP upload, or full audit correlation

## Publishing checklist

Before pushing to GitHub:

- Remove or ignore live logs and captured binaries
- Review source files for private hostnames or addresses
- Do not commit real malware samples or credentials
- Use `git status` to review all changes
