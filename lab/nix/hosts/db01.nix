# db01 (10.13.37.20): mariadb listening on the network with a passwordless
# root, redis without auth, and an rsync daemon that writes as root.
{ config, pkgs, pkgsVuln, ... }:

{
  imports = [ ../base.nix ../versions.nix ];

  lab = {
    role = "db01";
    ip = "10.13.37.20";
    mac = "52:54:00:13:37:20";
    sshPort = 2224;
    extraForwards = [
      { from = "host"; host.port = 13306; guest.port = 3306; }
      { from = "host"; host.port = 16379; guest.port = 6379; }
      { from = "host"; host.port = 1873; guest.port = 873; }
    ];
  };

  services.mysql = {
    enable = true;
    package = config.lab.versions.mariadb;
    settings.mysqld."bind-address" = "0.0.0.0";
    initialScript = pkgs.writeText "ownrange-init.sql" ''
      CREATE DATABASE IF NOT EXISTS crm;
      CREATE TABLE IF NOT EXISTS crm.users (
        id INT PRIMARY KEY AUTO_INCREMENT,
        username VARCHAR(64),
        password_hash VARCHAR(128),
        email VARCHAR(128)
      );
      INSERT INTO crm.users (username, password_hash, email) VALUES
        ('admin',  '$2y$10$lablablablablablablablablablablablablablablablablabla', 'admin@range.local'),
        ('sales',  '$2y$10$lablablablablablablablablablablablablablablablablabla', 'sales@range.local'),
        ('intern', '$2y$10$lablablablablablablablablablablablablablablablablabla', 'intern@range.local');
      CREATE USER IF NOT EXISTS 'root'@'%' IDENTIFIED BY 'root';
      GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' WITH GRANT OPTION;
      CREATE USER IF NOT EXISTS 'crm'@'%' IDENTIFIED BY 'crm';
      GRANT ALL PRIVILEGES ON crm.* TO 'crm'@'%';
      FLUSH PRIVILEGES;
    '';
  };

  environment.etc."ownrange/redis.conf".text = ''
    bind 0.0.0.0
    protected-mode no
    port 6379
    daemonize no
  '';

  systemd.services.redis-lab = {
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      ExecStart = "${config.lab.versions.redis}/bin/redis-server /etc/ownrange/redis.conf";
      Restart = "always";
    };
  };

  environment.etc."ownrange/rsyncd.conf".text = ''
    port = 873
    use chroot = no
    [share]
      path = /srv/share
      read only = no
      uid = root
      gid = root
  '';

  systemd.services.rsyncd-lab = {
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      ExecStart = "${pkgs.rsync}/bin/rsync --daemon --no-detach --config=/etc/ownrange/rsyncd.conf";
      Restart = "always";
    };
  };

  system.activationScripts.db01share = {
    text = ''
      mkdir -p /srv/share
      chmod 777 /srv/share
    '';
  };

  users.users.dbadmin = {
    isNormalUser = true;
    initialPassword = "dbadmin";
  };

  environment.systemPackages = [ config.lab.versions.mariadb config.lab.versions.redis ];

  security.sudo.extraRules = [
    {
      users = [ "dbadmin" ];
      commands = [
        { command = "/run/current-system/sw/bin/mysql"; options = [ "NOPASSWD" ]; }
      ];
    }
  ];
}
