# workstation (10.13.37.30): four local privesc paths in one box.
{ config, pkgs, pkgsVuln, ... }:

{
  imports = [ ../base.nix ../versions.nix ];

  lab = {
    role = "workstation";
    ip = "10.13.37.30";
    mac = "52:54:00:13:37:30";
    sshPort = 2225;
  };

  users.users.intern = {
    isNormalUser = true;
    initialPassword = "intern";
  };

  # 1. suid bash under a friendly name + 2. a root script the lab rewrites
  system.activationScripts.workstation = {
    deps = [ "users" ];
    text = ''
      mkdir -p /usr/local/bin /opt /srv/share
      install -m 4755 ${pkgs.bash}/bin/bash /usr/local/bin/backup-tool
      printf '#!/bin/sh\nrm -rf /tmp/old-*\n' > /opt/cleanup.sh
      chmod 777 /opt/cleanup.sh
      chmod 777 /srv/share
    '';
  };

  # 3. passwordless sudo for an editor
  security.sudo.extraRules = [
    {
      users = [ "intern" ];
      commands = [
        { command = "/run/current-system/sw/bin/vim"; options = [ "NOPASSWD" ]; }
      ];
    }
  ];

  # 4. nfs export that trusts root
  services.nfs.server = {
    enable = true;
    exports = "/srv/share 10.13.37.0/24(rw,sync,no_root_squash,no_subtree_check)";
  };
  services.rpcbind.enable = true;

  # root timer that runs the world-writable script every minute
  systemd.services.cleanup-lab = {
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "/opt/cleanup.sh";
    };
  };

  systemd.timers.cleanup-lab = {
    wantedBy = [ "timers.target" ];
    timerConfig.OnCalendar = "*:0/1";
  };
}
