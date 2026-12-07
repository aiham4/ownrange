{
  description = "OwnRange lab - vulnerable NixOS VMs and a Kali attacker VM for 2IC80";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    # deliberately old packages for the targets
    nixpkgs-vuln.url = "github:NixOS/nixpkgs/nixos-21.11";
  };

  outputs = { self, nixpkgs, nixpkgs-vuln }:
    let
      system = "x86_64-linux";
      lib = nixpkgs.lib;
      pkgs = nixpkgs.legacyPackages.${system};

      hosts = [ "router" "web01" "db01" "workstation" "kali" ];

      mkHost = name: lib.nixosSystem {
        inherit system;
        specialArgs = { pkgsVuln = nixpkgs-vuln.legacyPackages.${system}; };
        modules = [ (./lab/nix/hosts + "/${name}.nix") ];
      };

      vm = name: self.nixosConfigurations.${name}.config.system.build.vm;

      # the run script is named after the hostname, but globbing keeps this
      # working if that ever changes between nixpkgs releases
      runner = name: pkgs.writeShellScript "run-${name}" ''
        exec "$(ls ${(vm name)}/bin/run-*-vm | head -n1)" "$@"
      '';
    in
    {
      nixosConfigurations = lib.genAttrs hosts mkHost;

      packages.${system} = lib.listToAttrs (map (name: {
        name = "vm-${name}";
        value = vm name;
      }) hosts);

      apps.${system} = lib.listToAttrs (map (name: {
        name = "vm-${name}";
        value = {
          type = "app";
          program = "${runner name}";
        };
      }) hosts);
    };
}
