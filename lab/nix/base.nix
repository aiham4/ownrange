# Shared settings for every lab VM.
#
# The VMs get two NICs: the default qemu user NIC (NAT, only used for package
# downloads during boot) and a second virtio NIC attached to a qemu multicast
# hub, which is the actual 10.13.37.0/24 lab segment. `virtualisation.forwardPorts`
# publishes SSH (and a few services) on the host loopback so the toolkit can be
# run from the host as well.
{ config, lib, pkgs, ... }:

let
  lab = config.lab;
in
{
  options.lab = {
    role = lib.mkOption { type = lib.types.str; };
    ip = lib.mkOption { type = lib.types.str; };
    mac = lib.mkOption { type = lib.types.str; };
    sshPort = lib.mkOption { type = lib.types.port; };
    memory = lib.mkOption { type = lib.types.int; default = 1024; };
    extraForwards = lib.mkOption {
      type = lib.types.listOf lib.types.attrs;
      default = [ ];
    };
  };

  config = {
    system.stateVersion = "26.11";
    networking.hostName = lab.role;
    networking.usePredictableInterfaceNames = false;
    networking.firewall.enable = false;

    # second NIC = the lab segment
    networking.interfaces.eth1.ipv4.addresses = [
      { address = lab.ip; prefixLength = 24; }
    ];

    virtualisation.vmVariant.virtualisation = {
      graphics = false;
      memorySize = lab.memory;
      cores = 1;
      diskSize = 4096;
      forwardPorts = [
        { from = "host"; host.port = lab.sshPort; guest.port = 22; }
      ] ++ lab.extraForwards;
      qemu.networkingOptions = [
        "-netdev" "socket,id=labnet,mcast=230.0.0.1:1234,localaddr=127.0.0.1"
        "-device" "virtio-net-pci,netdev=labnet,mac=${lab.mac}"
      ];
    };

    # intentionally weak ssh, same everywhere: root login + password auth
    services.openssh = {
      enable = true;
      settings = {
        PermitRootLogin = "yes";
        PasswordAuthentication = true;
      };
    };

    users.mutableUsers = true;
    users.users.root.initialPassword = "root";

    environment.systemPackages = with pkgs; [ curl vim less ];
  };
}
