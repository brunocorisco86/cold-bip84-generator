.PHONY: srpm

MAKEFILE_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ROOT_DIR := $(abspath $(MAKEFILE_DIR)/..)
NAME := seedaegis
VERSION := $(shell sed -n 's/^version = "\(.*\)"/\1/p' "$(ROOT_DIR)/pyproject.toml" | head -n1)
WORKDIR := $(shell mktemp -d)
TARBALL := $(NAME)-$(VERSION).tar.gz

srpm:
	mkdir -p "$(outdir)"
	tar -czf "$(WORKDIR)/$(TARBALL)" \
		--exclude='.git' \
		--exclude='.venv' \
		--exclude='build' \
		--exclude='dist' \
		--exclude='exports' \
		--exclude='__pycache__' \
		--transform="s,^\.,$(NAME)-$(VERSION)," \
		-C "$(ROOT_DIR)" .
	rpmbuild -bs \
		--define "_sourcedir $(WORKDIR)" \
		--define "_srcrpmdir $(outdir)" \
		"$(ROOT_DIR)/packaging/rpm/$(NAME).spec"
	rm -rf "$(WORKDIR)"
