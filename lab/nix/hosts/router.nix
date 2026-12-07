# router (10.13.37.1): bind9 with an open zone transfer and snmp with the
# community string "public". Whatever is in the zone can be enumerated by
# anyone on the segment.
{ config, pkgs, pkgsVuln, ... }:

{
  imports = [ ../base.nix ../versions.nix ];

  lab = {
    role = "router";
    ip = "10.13.37.1";
    mac = "52:54:00:13:37:01";
    sshPort = 2222;
    memory = 512;
  };

  services.bind = {
    enable = true;
    package = config.lab.versions.bind;
    zones."range.local" = {
      master = true;
      slaves = [ "any" ]; # lab: on purpose
      allowQuery = [ "any" ];
      file = pkgs.writeText "db.range.local" ''
        $TTL 300
        @   IN SOA router.range.local. admin.range.local. (
                2026120301 3600 600 604800 300 )
            IN NS  router.range.local.
        router      IN A 10.13.37.1
        web01       IN A 10.13.37.10
        db01        IN A 10.13.37.20
        workstation IN A 10.13.37.30
        attacker    IN A 10.13.37.50
        vpn         IN A 10.13.37.99
      '';
    };
  };

  services.snmpd = {
    enable = true;
    configText = "rocommunity public 10.13.37.0/24";
  };

  users.users.netops = {
    isNormalUser = true;
    initialPassword = "netops";
  };
}
