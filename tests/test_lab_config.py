"""Keep the VM configs and the README in sync."""

import ipaddress
import pathlib
import re
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NIX = ROOT / "lab" / "nix"
FLAKE = ROOT / "flake.nix"
README = ROOT / "README.md"

EXPECTED = {
    "router": ("10.13.37.1", 2222),
    "web01": ("10.13.37.10", 2223),
    "db01": ("10.13.37.20", 2224),
    "workstation": ("10.13.37.30", 2225),
    "kali": ("10.13.37.50", 2226),
}


def field(text, name):
    match = re.search(r'\b%s\s*=\s*"([^"]+)"' % name, text)
    return match.group(1) if match else ""


class NixVmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flake = FLAKE.read_text(encoding="utf-8")
        cls.hosts = {
            path.stem: path.read_text(encoding="utf-8")
            for path in sorted((NIX / "hosts").glob("*.nix"))
        }

    def test_hosts_and_addresses(self):
        self.assertEqual(set(self.hosts), set(EXPECTED))
        for name, (address, port) in EXPECTED.items():
            text = self.hosts[name]
            self.assertEqual(field(text, "role"), name)
            self.assertEqual(field(text, "ip"), address)
            self.assertEqual(int(re.search(r"sshPort\s*=\s*(\d+)", text).group(1)), port)

    def test_macs_are_unique(self):
        macs = [field(text, "mac") for text in self.hosts.values()]
        self.assertEqual(len(macs), len(set(macs)))
        for mac in macs:
            self.assertRegex(mac, r"^52:54:00:13:37:[0-9a-f]{2}$")

    def test_every_address_is_on_the_lab_network(self):
        for address, _ in EXPECTED.values():
            self.assertIn(ipaddress.ip_address(address), ipaddress.ip_network("10.13.37.0/24"))

    def test_flake_declares_all_machines(self):
        block = re.search(r"hosts\s*=\s*\[([^\]]*)\]", self.flake).group(1)
        self.assertEqual(set(re.findall(r'"([\w-]+)"', block)), set(EXPECTED))

    def test_versions_are_defined_in_one_place(self):
        self.assertIn("nixpkgs-vuln", self.flake)
        self.assertIn("nixos-21.11", self.flake)
        versions = (NIX / "versions.nix").read_text(encoding="utf-8")
        for package in ("openssh", "nginx", "mariadb", "redis", "bind"):
            self.assertIn("pkgsVuln." + package, versions)
        for name in ("router", "web01", "db01", "workstation"):
            self.assertIn("../versions.nix", self.hosts[name])

    def test_readme_lists_the_versions(self):
        readme = README.read_text(encoding="utf-8")
        for version in ("8.8p1", "1.20.2", "10.6.8", "6.2.7", "9.16.27"):
            self.assertIn(version, readme)
        self.assertIn("different versions", readme.lower())

    def test_kali_has_the_attack_tools(self):
        kali = self.hosts["kali"]
        for package in ("nmap", "sqlmap", "metasploit", "hydra", "scapy"):
            self.assertIn(package, kali)

    def test_nix_files_parse(self):
        parser = shutil.which("nix-instantiate")
        if not parser:
            self.skipTest("nix-instantiate not installed")
        for path in [FLAKE] + sorted((NIX / "hosts").glob("*.nix")) + [NIX / "base.nix"]:
            result = subprocess.run([parser, "--parse", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


class ReadmeTests(unittest.TestCase):
    def test_documents_logins_and_addresses(self):
        readme = README.read_text(encoding="utf-8")
        for name, (address, _) in EXPECTED.items():
            self.assertIn(name, readme)
            self.assertIn(address, readme)
        for login in ("deploy:deploy", "dbadmin:dbadmin", "intern:intern", "netops:netops"):
            self.assertIn(login, readme)

    def test_mentions_the_test_command(self):
        self.assertIn("unittest discover", README.read_text(encoding="utf-8"))

    def test_no_docker_left(self):
        self.assertFalse((ROOT / "lab" / "docker-compose.yml").exists())
        self.assertNotIn("docker", README.read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
