# Lab Setup: Ubuntu (target) + Kali (attacker) + DVWA

Two-VM setup for a live attack demo: Ubuntu Server runs the KLAGE-lite stack (this
project's backend/dashboard) plus DVWA as the attack target, with CICFlowMeter capturing
its own traffic in real time; Kali Linux launches the actual attacks against it.

Two topology options, pick based on your actual setup:

- **A — both VMs on one physical machine**: use a Host-only network (Part 1A). Fully
  isolated from your real LAN/Wi-Fi; nothing here reaches any other device.
- **B — each VM on its own physical laptop**: Host-only doesn't span machines, so use a
  Bridged adapter instead (Part 1B) - both VMs get a real IP on whatever LAN/Wi-Fi the two
  laptops share, which is what lets them reach each other at all. This does mean DVWA
  (a deliberately vulnerable app) and the attack traffic are reachable by anything else on
  that same network - fine on a home Wi-Fi you control, worth avoiding on a shared/public
  one (dorm, school, office) with other people's devices on it.

Only attack machines you own and control, either way.

## Part 0 — What you need

- A hypervisor: **VirtualBox** (free, used below) or VMware Workstation Player. Steps are
  equivalent in either; VirtualBox's menu names are used here.
- **Ubuntu Server 22.04 LTS** ISO (ubuntu.com/download/server) — no GUI needed, everything
  here runs via Docker/CLI.
- **Kali Linux VirtualBox image** (pre-built `.ova`, from kali.org/get-kali) — skip
  installing Kali from scratch, the pre-built VM already has every tool used below.
- Host machine: 8GB+ RAM free to run both VMs comfortably (Ubuntu ~4GB, Kali ~2GB, plus
  your own host OS).

## Part 1 — Lab network

### 1A — Both VMs on one physical machine

Each VM gets **two** virtual NICs:

| Adapter | Purpose |
|---|---|
| Adapter 1: **NAT** | Internet access for `apt`/`docker pull`/Kali tool updates. Not reachable from other devices on your LAN. |
| Adapter 2: **Host-only Network** (e.g. `vboxnet0`) | The isolated lab segment both VMs share — this is what Kali attacks and what CICFlowMeter captures on. |

In VirtualBox: **File → Host Network Manager → Create** to make a Host-only network
(default `192.168.56.0/24`) once, then for each VM: **Settings → Network → Adapter 2 →
Enable → Attached to: Host-only Adapter → vboxnet0**.

Host-only mode also puts a virtual adapter on the Windows host itself (visible as
"VirtualBox Host-Only Network" under Network Connections), so MobaXterm/your browser on
Windows can reach `<ubuntu-lab-ip>` (e.g. `192.168.56.10x`) directly — no port forwarding,
no Bridge needed, for this single-machine case.

### 1B — Each VM on its own laptop

Host-only networks don't span physical machines, so this needs a **Bridged Adapter**
instead - it puts the VM directly on the LAN/Wi-Fi your two laptops actually share, which
is the only way they can reach each other in this topology.

Per VM (both Ubuntu and Kali): **Settings → Network → Adapter 1 → Attached to: Bridged
Adapter → [pick your laptop's active Wi-Fi/Ethernet card]**. That's the only adapter
needed here (skip the NAT/Adapter-2 split from 1A) - the bridged NIC handles both internet
access and lab traffic.

Each VM now gets a normal DHCP address on that LAN (find it with `ip a` once booted, on
the same subnet as your laptops, e.g. `192.168.1.x`) - use that as `<ubuntu-lab-ip>` in the
rest of this guide, from MobaXterm/your browser exactly as in 1A.

Since both VMs (and DVWA, and the attack traffic) are now reachable by anything else on
that LAN: fine on a home Wi-Fi you control, avoid doing this on a shared/public network
(dorm, school, office) where other people's devices sit on the same segment. If you're
stuck on such a network, a private mesh VPN between just the two VMs (Tailscale or
ZeroTier, free for personal use) gets you cross-laptop connectivity without exposing
anything to the wider LAN - ask if you want that route instead.

## Part 2 — Ubuntu VM (target + monitor)

1. Install Ubuntu Server (minimal install is fine; enable OpenSSH server during install so
   you can work over SSH from your host instead of the VM console).
2. Find the lab-network IP:
   ```bash
   ip a
   ```
   With setup 1A, adapter 2 (host-only) shows an address like `192.168.56.10x`; with setup
   1B (bridged), the single adapter shows a normal LAN address like `192.168.1.x`. Either
   way, that's `<ubuntu-lab-ip>` referenced below. Consider setting it static (via netplan,
   or a DHCP reservation on your router for 1B) so it doesn't change between reboots.
3. Install Docker:
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER   # log out/in after this
   sudo apt install -y docker-compose-plugin
   ```
4. Deploy DVWA (Damn Vulnerable Web Application) as the attack target:
   ```bash
   docker run -d --name dvwa -p 8080:80 vulnerables/web-dvwa
   ```
   Then from a browser: `http://<ubuntu-lab-ip>:8080/setup.php` → **Create / Reset
   Database**. Log in with `admin` / `password`. Go to **DVWA Security** (left menu) and
   set it to **low** — makes SQLi/XSS reliably exploitable for the demo without fighting
   WAF-style mitigations.
5. Copy this project's source onto the VM (per your existing plan — `git clone`/`scp`/etc.),
   then follow **[DOCKER.md](DOCKER.md)** to bring up the backend + dashboard:
   ```bash
   cp .env.example .env   # fill in GROQ_API_KEY
   docker compose up --build -d
   ```
6. For the actual capture demo, use DOCKER.md's **Real packet capture mode** section: run
   the backend standalone with `--network host` and `CAPTURE_INTERFACE=<lab-nic-name>`
   (find the name with `ip a` — the host-only adapter in 1A, or the single bridged adapter
   in 1B; typically `enp0s8`/`eth1` for 1A, `enp0s3`/`eth0` for 1B). Run
   `python -m capture.cicflowmeter_bridge --inspect-columns <lab-nic-name>` first to
   verify the column mapping on this actual machine, as DOCKER.md flags.

## Part 3 — Kali VM (attacker)

1. Import the pre-built `.ova`: **File → Import Appliance** in VirtualBox, select the
   downloaded Kali file.
2. Set its networking to match whichever of Ubuntu's you used: 1A (same host-only
   network, `vboxnet0`, plus a NAT adapter) or 1B (a single Bridged Adapter on the same
   Wi-Fi/Ethernet card).
3. Boot Kali (default login `kali`/`kali`), confirm it can reach Ubuntu:
   ```bash
   ping <ubuntu-lab-ip>
   ```
4. Everything needed is already installed: `nmap`, `hydra`, `sqlmap`, `nikto`,
   `slowhttptest`, `hping3`, etc.

## Part 4 — Attack scenarios mapped to this project's categories

Run these one at a time against `<ubuntu-lab-ip>` (and `:8080` for the DVWA-specific ones)
while watching the dashboard's **Capture** feed.

| CICIDS2017 category | Kali command |
|---|---|
| **Port_Scan** | `nmap -sS <ubuntu-lab-ip>` |
| **BruteForce** | `hydra -l admin -P /usr/share/wordlists/rockyou.txt <ubuntu-lab-ip> ssh` (or target DVWA's login form with `hydra -l admin -P wordlist.txt <ubuntu-lab-ip> http-post-form "..."`) |
| **Web_Attack (SQLi)** | `sqlmap -u "http://<ubuntu-lab-ip>:8080/vulnerabilities/sqli/?id=1&Submit=Submit" --cookie="PHPSESSID=...;security=low" --batch` |
| **Web_Attack (XSS)** | Manually submit `<script>alert(1)</script>` into DVWA's Reflected/Stored XSS pages, or drive it with Burp Suite (also preinstalled) |
| **DoS** | `slowhttptest -c 1000 -H -i 10 -r 200 -t GET -u http://<ubuntu-lab-ip>:8080/ -x 24 -p 3` — keep it short (a minute or two); this is a real resource-exhaustion attack, even against your own lab VM |

Skip DDoS/Malware/botnet scenarios for a live demo — they need multiple attacker sources
or real malware samples respectively, out of scope for a safe single-VM lab.

## Part 5 — Running the demo

1. Start the backend in capture mode (Part 2, step 6) and the dashboard.
2. Open the dashboard, switch **Live Traffic Feed** to **Capture**.
3. From Kali, run one scenario from the table above.
4. Watch it appear in the feed, click the row, then use **Generate on demand** for the
   LIME/SHAP explanation and the LLM report — this is the actual pipeline (notebooks
   06-09) running against real captured traffic, not a replay.
