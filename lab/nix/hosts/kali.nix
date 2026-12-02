# kali (10.13.37.50): the machine we attack from.
#
# There is no Kali image in nixpkgs, so this is NixOS with the usual Kali
# toolset: nmap/masscan for discovery, sqlmap/hydra/john for credentials,
# metasploit and impacket for the rest, scapy for the layer-2 work.
{ pkgs, ... }:

{
  imports = [ ../base.nix ];

  lab = {
    role = "kali";
    ip = "10.13.37.50";
    mac = "52:54:00:13:37:50";
    sshPort = 2226;
    memory = 2048;
  };

  environment.systemPackages = with pkgs; [
    nmap
    masscan
    sqlmap
    hydra
    john
    hashcat
    nikto
    gobuster
    ffuf
    metasploit
    python3
    python3Packages.scapy
    python3Packages.impacket
    tcpdump
    wireshark-cli
    netcat-gnu
    dnsutils
    openssh
    git
    curl
    jq
  ];
}
