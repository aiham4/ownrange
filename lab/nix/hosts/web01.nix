# web01 (10.13.37.10): nginx in front of the vulnerable app, a backup dir with
# fake credentials, and a root systemd unit whose script is world-writable.
# deploy may restart that unit through sudo, so web RCE -> root.
{ config, pkgs, pkgsVuln, lib, ... }:

let
  appSrc = ../../lab/vulnapp;
in
{
  imports = [ ../base.nix ../versions.nix ];

  lab = {
    role = "web01";
    ip = "10.13.37.10";
    mac = "52:54:00:13:37:10";
    sshPort = 2223;
    extraForwards = [
      { from = "host"; host.port = 8080; guest.port = 80; }
    ];
  };

  users.users.deploy = {
    isNormalUser = true;
    initialPassword = "deploy";
  };

  system.activationScripts.ownrangeweb = {
    deps = [ "users" ];
    text = ''
      mkdir -p /srv/ownrange /var/www/backup
      cp -r ${appSrc}/. /srv/ownrange/
      rm -f /srv/ownrange/vulnapp.sqlite3
      chown -R deploy:users /srv/ownrange

      printf 'DB_HOST=db01.range.local\nDB_USER=crm\nDB_PASS=Summer2026!\n' > /var/www/backup/.env

      printf '#!/bin/sh\necho "health check ok"\n' > /srv/ownrange/healthcheck.sh
      chmod 777 /srv/ownrange/healthcheck.sh
    '';
  };

  services.nginx = {
    enable = true;
    package = config.lab.versions.nginx;
    virtualHosts.default = {
      default = true;
      locations."/" = { proxyPass = "http://127.0.0.1:8000"; };
      locations."/backup/".alias = "/var/www/backup/";
      locations."/backup/".extraConfig = "autoindex on;";
    };
  };

  systemd.services.ownrange-web = {
    wantedBy = [ "multi-user.target" ];
    after = [ "network.target" ];
    serviceConfig = {
      User = "deploy";
      WorkingDirectory = "/srv/ownrange";
      ExecStart = "${pkgs.python3}/bin/python3 /srv/ownrange/app.py --host 127.0.0.1 --port 8000 --db /srv/ownrange/vulnapp.sqlite3";
      Restart = "always";
    };
  };

  # root unit that calls a world-writable script: the privesc step
  systemd.services.ownrange-health = {
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "/srv/ownrange/healthcheck.sh";
    };
  };

  security.sudo.extraRules = [
    {
      users = [ "deploy" ];
      commands = [
        {
          command = "/run/current-system/sw/bin/systemctl restart ownrange-health";
          options = [ "NOPASSWD" ];
        }
      ];
    }
  ];
}
