.PHONY: srpm

MAKEFILE_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ROOT_DIR := $(abspath $(MAKEFILE_DIR)/..)
NAME := seedaegis
VERSION := $(shell sed -n 's/^version = "\(.*\)"/\1/p' "$(ROOT_DIR)/pyproject.toml" | head -n1)
WORKDIR := $(shell mktemp -d)
TARBALL := $(NAME)-$(VERSION).tar.gz

srpm:
	mkdir -p "$(outdir)" "$(WORKDIR)/$(NAME)-$(VERSION)"
	git -C "$(ROOT_DIR)" archive --format=tar --prefix="$(NAME)-$(VERSION)/" HEAD | tar -xf - -C "$(WORKDIR)"
	tar -czf "$(WORKDIR)/$(TARBALL)" -C "$(WORKDIR)" "$(NAME)-$(VERSION)"
	rpmbuild -bs \
		--define "_sourcedir $(WORKDIR)" \
		--define "_srcrpmdir $(outdir)" \
		"$(ROOT_DIR)/packaging/rpm/$(NAME).spec"
	rm -rf "$(WORKDIR)"
