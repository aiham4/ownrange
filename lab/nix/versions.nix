# The daemons the targets run, and the version of each. This is the file to
# edit when we want to run the same attacks against a different version: change
# one line here, or move the `nixpkgs-vuln` input in flake.nix.
{ lib, config, pkgsVuln, ... }:

{
  options.lab.versions = lib.mkOption {
    type = lib.types.attrsOf lib.types.package;
    default = { };
  };

  config = {
    lab.versions = {
      openssh = pkgsVuln.openssh; # 8.8p1
      nginx = pkgsVuln.nginx; # 1.20.2
      mariadb = pkgsVuln.mariadb; # 10.6.8
      redis = pkgsVuln.redis; # 6.2.7
      bind = pkgsVuln.bind; # 9.16.27
    };

    services.openssh.package = lib.mkForce config.lab.versions.openssh;
    services.openssh.settings.UsePAM = false;
    services.openssh.settings.KexAlgorithms = [
      "sntrup761x25519-sha512@openssh.com"
      "curve25519-sha256"
      "curve25519-sha256@libssh.org"
      "diffie-hellman-group-exchange-sha256"
    ];
    services.openssh.hostKeys = [
      { type = "rsa"; bits = 4096; path = "/etc/ssh/ssh_host_rsa_key"; }
      { type = "ed25519"; path = "/etc/ssh/ssh_host_ed25519_key"; }
    ];
    systemd.services.sshd.serviceConfig.Type = lib.mkForce "simple";
    system.checks = lib.mkForce [ ];
  };
}
