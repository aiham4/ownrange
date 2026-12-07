# OwnRange lab

Vulnerable NixOS VMs for the 2IC80 project, plus a Kali VM to attack them from. Everything is in
one flake; the tests check that the lab does what it is supposed to.

```
flake.nix          the five machines
lab/nix/base.nix   ssh, users, lab NIC, qemu args
lab/nix/hosts/     router, web01, db01, workstation, kali
lab/vulnapp/       the web app served by web01 (and used by the tests)
tests/             checks against the app and the VM configs
```

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

No dependencies: the app is started in-process on a random port. The suite covers the app's seeded
weaknesses (SQLi, XSS, path traversal, command injection, default admin login, IDOR, `alg=none`
JWT, loose cookies/headers) and checks that the VM addresses, MACs and ports match the README.

## VMs

Needs flakes and `/dev/kvm`.

```bash
nix run .#vm-kali       # attacker, 10.13.37.50
nix run .#vm-web01      # target,   10.13.37.10
```

The VMs share a qemu multicast segment on `10.13.37.0/24`, so they can reach each other directly;
the host only sees the forwarded ports. `make vm-build` builds all five.

| VM | IP | Login | Forwarded | Set up to be attacked via |
| --- | --- | --- | --- | --- |
| `kali` | 10.13.37.50 | `root:root` | 2226 | nmap, sqlmap, hydra, metasploit, impacket, scapy, tcpdump |
| `router` | 10.13.37.1 | `netops:netops` | 2222 | open bind9 zone transfer, snmp `public` |
| `web01` | 10.13.37.10 | `deploy:deploy` | 2223, 8080 | nginx → vulnerable app, writable health script run by a root unit |
| `db01` | 10.13.37.20 | `dbadmin:dbadmin` | 2224, 13306, 16379, 1873 | mysql `root:root`, redis without auth, rsync as root |
| `workstation` | 10.13.37.30 | `intern:intern` | 2225 | SUID bash, `sudo vim`, writable root timer, NFS `no_root_squash` |

## Testing different versions

The point of the range is to run the same attacks against **different versions of the same
software** and compare what changes: an old nginx, an old OpenSSH, an old database. Every target
daemon is pinned in [`lab/nix/versions.nix`](lab/nix/versions.nix), and the packages come from the
`nixpkgs-vuln` input (`nixos-21.11`); the VM base itself stays on 26.11.

| Software | Version | VM | Why this one |
| --- | --- | --- | --- |
| OpenSSH | 8.8p1 | all four targets | predates the regreSSHion fix (9.8p1) |
| nginx | 1.20.2 | `web01` | old stable branch |
| MariaDB | 10.6.8 | `db01` | old 10.6 point release |
| Redis | 6.2.7 | `db01` | old 6.2 point release |
| BIND | 9.16.27 | `router` | old 9.16 point release |

To test another version, change one line in `versions.nix` (or move the `nixpkgs-vuln` input, which
moves all five together) and re-run the tests and the attack you are comparing. The tests in
`tests/` check that the pins and this table still agree.

`kali` is NixOS with the Kali toolset; nixpkgs does not ship a Kali image. All lab accounts are
throwaway. Keep the VMs on the host-only multicast network.
