PY ?= python3

.PHONY: help test lint vm-build vm-router vm-web01 vm-db01 vm-workstation vm-kali clean

help:
	@echo "OwnRange lab"
	@echo "  make test          run the tests (stdlib unittest, no dependencies)"
	@echo "  make lint          byte-compile the lab app"
	@echo "  make vm-build      build all five VM images"
	@echo "  make vm-web01      boot the web target"
	@echo "  make vm-kali       boot the attacker"
	@echo "  make clean         remove caches and generated databases"

test:
	$(PY) -m unittest discover -s tests -t . -v

lint:
	$(PY) -m compileall -q lab/vulnapp/app.py

vm-build:
	nix build .#vm-router .#vm-web01 .#vm-db01 .#vm-workstation .#vm-kali

vm-router:
	nix run .#vm-router

vm-web01:
	nix run .#vm-web01

vm-db01:
	nix run .#vm-db01

vm-workstation:
	nix run .#vm-workstation

vm-kali:
	nix run .#vm-kali

clean:
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -f lab/vulnapp/vulnapp.sqlite3
