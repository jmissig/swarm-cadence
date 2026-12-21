SWIFT ?= swift
CONFIG_EXAMPLE ?= config/swarm-cadence.config.example.json
APP_SUPPORT_DIR ?= $(if $(SWARM_CADENCE_APP_SUPPORT_DIR),$(SWARM_CADENCE_APP_SUPPORT_DIR),$(shell $(SWIFT) -e 'import Foundation; print(FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("swarm-cadence", isDirectory: true).path)'))
PREFIX ?= $(HOME)
BINDIR ?= $(PREFIX)/bin
PRODUCT ?= swarm-cadence
SKILL_NAME := swarm-cadence
SKILL_DIR := skills/$(SKILL_NAME)
SKILL_TARGET ?= openclaw
OPENCLAW_HOME ?= $(HOME)/.openclaw
CODEX_HOME ?= $(HOME)/.codex
CLAUDE_CONFIG_DIR ?= $(HOME)/.claude

ifeq ($(SKILL_TARGET),openclaw)
SKILLS_DIR ?= $(OPENCLAW_HOME)/skills
else ifeq ($(SKILL_TARGET),codex)
SKILLS_DIR ?= $(CODEX_HOME)/skills
else ifeq ($(SKILL_TARGET),claude)
SKILLS_DIR ?= $(CLAUDE_CONFIG_DIR)/skills
else
$(error Unsupported SKILL_TARGET '$(SKILL_TARGET)'; expected openclaw, codex, or claude)
endif

SKILL_DEST := $(SKILLS_DIR)/$(SKILL_NAME)
VERSION_FILE := VERSION
VERSION_SYNC_FILE := Sources/SwarmCadenceCore/SwarmCadenceVersion.swift
VERSION := $(shell tr -d '\n' < $(VERSION_FILE))

.PHONY: build release test test-skill clean show-defaults install install-skill install-config-example sync-version

sync-version:
	@test -f "$(VERSION_FILE)" || (echo "Missing $(VERSION_FILE)" && exit 1)
	python3 -c 'from pathlib import Path; import re; version = Path("$(VERSION_FILE)").read_text().strip() or "0.0.0"; path = Path("$(VERSION_SYNC_FILE)"); text = path.read_text(); text, count = re.subn(r"// VERSION-SYNC-START\n.*?\n    // VERSION-SYNC-END", "// VERSION-SYNC-START\n    public static let current = \"%s\"\n    // VERSION-SYNC-END" % version, text, count=1, flags=re.S); assert count == 1, "version marker not found"; path.write_text(text)'

build: sync-version
	$(SWIFT) build

release: sync-version
	$(SWIFT) build -c release

test: sync-version
	$(SWIFT) test

test-skill: build
	python3 -B Tests/Skill/test_skill.py "$$($(SWIFT) build --show-bin-path)/$(PRODUCT)"

clean:
	$(SWIFT) package clean

show-defaults:
	@test -n '$(APP_SUPPORT_DIR)' || (echo "Unable to resolve application support directory" >&2; exit 1)
	@printf 'config:      %s\n' '$(APP_SUPPORT_DIR)/config.json'
	@printf 'raw dir:     %s\n' '$(APP_SUPPORT_DIR)/accounts/<account>/raw/v2/checkins'
	@printf 'sqlite db:   %s\n' '$(APP_SUPPORT_DIR)/accounts/<account>/swarm-cadence.sqlite'

install: release
	install -d '$(BINDIR)'
	install -m 0755 '.build/release/$(PRODUCT)' '$(BINDIR)/$(PRODUCT)'
	@printf 'installed %s\n' '$(BINDIR)/$(PRODUCT)'

install-config-example:
	@test -n '$(APP_SUPPORT_DIR)' || (echo "Unable to resolve application support directory" >&2; exit 1)
	install -d '$(APP_SUPPORT_DIR)'
	@if [ -e '$(APP_SUPPORT_DIR)/config.json' ]; then \
		echo 'refusing to overwrite $(APP_SUPPORT_DIR)/config.json'; \
		exit 1; \
	fi
	install -m 0600 '$(CONFIG_EXAMPLE)' '$(APP_SUPPORT_DIR)/config.json'


install-skill:
	@test -f "$(SKILL_DIR)/SKILL.md" || (echo "Missing $(SKILL_DIR)/SKILL.md" && exit 1)
	@test -f "$(VERSION_FILE)" || (echo "Missing $(VERSION_FILE)" && exit 1)
	@if [ -z "$(ACCOUNTS)" ]; then \
		echo 'Usage: make install-skill ACCOUNTS="single-account"'; \
		echo '   or: make install-skill ACCOUNTS="account1 account2"'; \
		exit 1; \
	fi
	python3 scripts/install_skill.py --validate-accounts "$(ACCOUNTS)"
	@if [ "$(SKILL_DEST)" -ef "$(SKILL_DIR)" ]; then echo "Refusing to replace the source skill"; exit 1; fi
	mkdir -p "$(SKILLS_DIR)"
	rm -rf "$(SKILL_DEST)"
	cp -R "$(SKILL_DIR)" "$(SKILL_DEST)"
	python3 scripts/install_skill.py \
		--source-root "$(CURDIR)" \
		--dest "$(SKILL_DEST)" \
		--version-file "$(VERSION_FILE)" \
		--skill-name "$(SKILL_NAME)" \
		--accounts "$(ACCOUNTS)"
	@echo "Installed skill $(SKILL_NAME) for $(SKILL_TARGET) to $(SKILL_DEST)"
