# Universal Makefile for zpaqfranz
# Build 1.11 2026-12-29
# By Franco Corbelli (MIT License)
# Tested (kind of) on Linux, macOS, FreeBSD, OpenBSD, NetBSD, Solaris, illumos,
# sparc64, ppc, mips, ARM, aarch64, Apple Silicon, RISC-V, etc.
# 1.7: Oracle Linux / CentOS / RHEL 7 (gcc 4.8.5, glibc 2.17): -std=c++11 when the
#      compiler is older than C++11 by default, -ldl on Linux always (not only with SFTP)
# 1.8: the architecture and the byte order are the ones of the compiler (-dumpmachine, __BYTE_ORDER__),
#      not of uname: CROSS_COMPILE gets the flags of the target (no x86 HWSHA2 for aarch64), -DBIG on every
#      big endian (s390x, sparc too), never on a little endian one (ppc64le and mipsel had it: wrong hashes).
# 1.9: short names for the options: MOUNT=yes SFTP=no FEDORA=yes... (the ones of before, ENABLE_ZPAQMOUNT, ENABLE_SFTP,
#      BUILD_FEDORA, USE_OPENSSL..., are good too). Other options = compiled again, without make clean.
#      make install installs the program as it was built (make static, then make install: the static one)
# 1.10: -DANCIENT only for the PowerPC Macs, not for every big endian PowerPC (a POWER of today is not ancient).
#      make check says -jitarm (the JIT for AArch64, Linux and macOS: it is always compiled there, the switch turns it on)
# 1.11: -DUSE_OPENSSL, -DUSE_LIBSODIUM and -DBUILD_FEDORA by hand, in CPPFLAGS or CXXFLAGS, are the same as OPENSSL=yes,
#      LIBSODIUM=yes and FEDORA=yes. Before, the libraries were not given to the linker: undefined reference to...

# NOTE: This Makefile requires GNU make
# On FreeBSD/OpenBSD/NetBSD/DragonFly/Solaris use 'gmake' instead of 'make'
# On macOS this is fine (Apple ships GNU make)

# Usage:
#
# make                     Compile zpaqfranz (auto-NOJIT on non-x86; AArch64 has -jitarm)
# make install             Install to /usr/local/bin (or PREFIX)
# make install-clean       Compile, install, then remove the local binary
# make static              Static build without SFTP and mount (for NAS, containers, rescue)
# make nointel             Force build without JIT (even on Intel)
# make debug               Debug build (no optimization)
# make clean               Remove local binary
# make uninstall           Remove from system
# make check               Show build configuration
# make test                Run all automatic tests
#
# Options (yes or no, in brackets the default; make check shows them):
# make MOUNT=yes           [no]  The mount command (needs FUSE)
# make SFTP=no             [yes] SFTP
# make IPV6=yes            [no]  Do not force IPv4
# make AES=no              [yes] AES and scrypt (-key, password, checkpassword)
# make FRANZEN=no          [yes] Franzen
# make EMAIL=no            [yes] work email, and the TLS of Proxmox
# make UPDATE=no           [yes] update (no: a package manager updates it)
# make OPENSSL=yes         [no]  OpenSSL 3 of the system, linked, no Mbed TLS inside
# make LIBSODIUM=yes       [no]  libsodium of the system, linked, no franzsodium (Monocypher) inside, no -wireguard
# make FEDORA=yes          [no]  The Fedora package, no cryptography of its own (the hashes stay): AES=no UPDATE=no
#                                SFTP=no OPENSSL=yes LIBSODIUM=yes. Wants openssl-devel and libsodium-devel.
#                                With OPENSSL=no: no e-mail and Proxmox TLS. With LIBSODIUM=no: no Franzen
# make CROSS_COMPILE=aarch64-linux-gnu-   Cross-compile for another arch
# make install STRIP=no    [yes] Keep the symbols (for the debuginfo of a package)
# make install DIRLINK=no  [yes] No "dir" link (on Linux dir belongs to coreutils)
#
# For a package:
# make FEDORA=yes MOUNT=yes CXX=g++ CXXFLAGS="$RPM_OPT_FLAGS" LDFLAGS="$RPM_LD_FLAGS"
# make OPENSSL=yes FRANZEN=no      only OpenSSL in place of Mbed TLS, the rest stays (wants openssl-devel)
# make install STRIP=no DIRLINK=no PREFIX=/usr DESTDIR=...
#
# Download:
# make nightly             Nightly (risky)
# make download            Latest official release
# make downloads           Stable from GitHub

# OS / Architecture detection
UNAME_S := $(shell uname -s)
UNAME_M := $(shell uname -m)

# Compiler: prefer clang++, fallback g++
# GNU make gives CXX a built-in default (g++, or c++ on the BSDs), so "CXX ?= clang++" never
# assigns: only a CXX that nobody set explicitly (environment, command line, this file) is replaced
ifeq ($(origin CXX),default)
  # 1.8: with CROSS_COMPILE g++ (the cross toolchains are aarch64-linux-gnu-g++ and so on, a clang++ with
  # that prefix almost never exists)
  ifeq ($(CROSS_COMPILE),)
    CXX := clang++
  else
    CXX := g++
  endif
endif
ifeq ($(shell command -v $(CXX) >/dev/null 2>&1 || echo "no"),no)
  CXX = g++
endif

# On Solaris, clang++ is often absent; fall back to g++ then CC (Solaris Studio)
ifeq ($(UNAME_S),SunOS)
  ifeq ($(shell command -v $(CXX) >/dev/null 2>&1 || echo "no"),no)
    ifeq ($(shell command -v g++ >/dev/null 2>&1 || echo "no"),no)
      CXX = CC
    else
      CXX = g++
    endif
  endif
endif

# Cross-compilation support (e.g. make CROSS_COMPILE=aarch64-linux-gnu-)
CROSS_COMPILE ?=
CXX := $(CROSS_COMPILE)$(CXX)

# Default tools
RM      ?= rm -f
MKDIR   ?= mkdir -p
LN      ?= ln -sf
STRIP   ?= $(CROSS_COMPILE)strip

# Program details
MAKEFILE_BUILD := 1.11
PROG    := zpaqfranz
ALTNAME := dir
SOURCE  := zpaqfranz.cpp

# Download URLs
SOURCE_URL_NIGHTLY  := http://www.francocorbelli.it/zpaqfranz.cpp
SOURCE_URL_DOWNLOAD := http://www.francocorbelli.it/zpaqfranz/win64/zpaqfranz.cpp
SOURCE_URL_GITHUB   := https://raw.githubusercontent.com/fcorbelli/zpaqfranz/main/zpaqfranz.cpp

# User-overridable flags (safe to pass from command line or packaging systems)
CXXFLAGS ?= -O3
CPPFLAGS ?=

# The options: short name, the name of before 1.9 (still good, from the environment too), default.
# The short ones only from the command line: EMAIL, for example, is often in the environment, with an address
SINO = $(if $(filter yes YES on 1,$(2)),yes,$(if $(filter no NO off 0,$(2)),no,$(error $(1)=$(2): it can be yes or no)))
CHIESTE :=
define OPZIONE
CHIESTE += $$(if $$(findstring command,$$(origin $(1))),$(1),$$(if $$(filter-out undefined default,$$(origin $(2))),$(1)))
override $(2) := $$(call SINO,$(1),$$(strip $$(or $$(if $$(findstring command,$$(origin $(1))),$$($(1))),$$($(2)),$(3))))
endef
# A -D by hand, in CPPFLAGS or CXXFLAGS (nothing: it is not there)
A_MANO = $(filter -D$(1) -D$(1)=%,$(CPPFLAGS) $(CXXFLAGS))
$(eval $(call OPZIONE,FEDORA,BUILD_FEDORA,no))
ifneq (,$(call A_MANO,BUILD_FEDORA))
  override BUILD_FEDORA := yes
endif
$(eval $(call OPZIONE,MOUNT,ENABLE_ZPAQMOUNT,no))
$(eval $(call OPZIONE,SFTP,ENABLE_SFTP,yes))
$(eval $(call OPZIONE,IPV6,ENABLE_IPV6,no))
$(eval $(call OPZIONE,AES,ENABLE_AES,yes))
$(eval $(call OPZIONE,FRANZEN,ENABLE_FRANZEN,yes))
$(eval $(call OPZIONE,EMAIL,ENABLE_EMAIL,yes))
$(eval $(call OPZIONE,UPDATE,ENABLE_UPDATE,yes))
# The libraries of the system, linked, in place of what is inside (Mbed TLS, franzsodium). Without: they are loaded at
# run time, only with -openssl and -libsodium
$(eval $(call OPZIONE,OPENSSL,USE_OPENSSL,$(BUILD_FEDORA)))
$(eval $(call OPZIONE,LIBSODIUM,USE_LIBSODIUM,$(BUILD_FEDORA)))
ifneq (,$(call A_MANO,USE_OPENSSL))
  override USE_OPENSSL := yes
endif
ifneq (,$(call A_MANO,USE_LIBSODIUM))
  override USE_LIBSODIUM := yes
endif
# The ones given by hand, for make install (DIRLINK, below, does not change the program)
CHIESTE_PROG := $(strip $(CHIESTE))

# FEDORA=yes: no AES, no update, and no SFTP (the source itself does #undef SFTP there: make check tells the truth)
ifeq ($(BUILD_FEDORA),yes)
  override ENABLE_AES     := no
  override ENABLE_UPDATE  := no
  override ENABLE_SFTP    := no
  # In this profile disabling a library also disables the corresponding feature.
  ifneq ($(USE_OPENSSL),yes)
    override ENABLE_EMAIL := no
  endif
  ifneq ($(USE_LIBSODIUM),yes)
    override ENABLE_FRANZEN := no
  endif
  ifneq (,$(filter -DOPEN -DOPEN=%,$(CPPFLAGS) $(CXXFLAGS)))
    override ENABLE_EMAIL := no
    override ENABLE_FRANZEN := no
  endif
endif
ifneq (,$(filter -DNOEMAIL -DNOEMAIL=%,$(CPPFLAGS) $(CXXFLAGS)))
  override ENABLE_EMAIL := no
endif
ifneq (,$(filter -DNOFRANZEN -DNOFRANZEN=%,$(CPPFLAGS) $(CXXFLAGS)))
  override ENABLE_FRANZEN := no
endif
ifeq ($(ENABLE_EMAIL),no)
  override USE_OPENSSL    := no
endif
ifeq ($(ENABLE_FRANZEN),no)
  override USE_LIBSODIUM  := no
endif

OPZIONI := FEDORA=$(BUILD_FEDORA) MOUNT=$(ENABLE_ZPAQMOUNT) SFTP=$(ENABLE_SFTP) IPV6=$(ENABLE_IPV6) AES=$(ENABLE_AES) \
	FRANZEN=$(ENABLE_FRANZEN) EMAIL=$(ENABLE_EMAIL) UPDATE=$(ENABLE_UPDATE) OPENSSL=$(USE_OPENSSL) LIBSODIUM=$(USE_LIBSODIUM)

# make install: strip the binary (no: the symbols stay, a package makes its debuginfo from them), and a
# symbolic link "dir" (zpaqfranz named dir acts like the dir of Windows). no for a package: on Linux /usr/bin/dir
# belongs to coreutils. STRIP is the strip program too: yes and no are the option
ifneq (,$(filter yes no,$(STRIP)))
  override ENABLE_STRIP := $(STRIP)
  override STRIP := $(CROSS_COMPILE)strip
endif
$(eval $(call OPZIONE,DIRLINK,ENABLE_DIRLINK,yes))
ENABLE_STRIP ?= yes

# The mount command (MOUNT=yes) is off by default: it needs FUSE (libfuse3; on OpenBSD the FUSE of the base system)
PKG_CONFIG ?= pkg-config

# Project-required flags (always present; user flags are appended)
# The source needs C++11: Apple clang (up to 15) still defaults to C++98
ZPAQ_STD :=
ifeq ($(UNAME_S),Darwin)
  ZPAQ_STD := -std=c++11
endif
# gcc 4.8 and 5 (Oracle Linux, CentOS, RHEL 7: 4.8.5) build C++98 by default too: asked to the compiler itself
# (__cplusplus), so the ones that are C++11 or later already are left as they are
ifeq ($(ZPAQ_STD),)
  CXX_STD_DEFAULT := $(shell echo | $(CXX) -dM -E -x c++ - 2>/dev/null | sed -n 's/^\#define __cplusplus \([0-9]*\).*/\1/p')
  ifneq ($(CXX_STD_DEFAULT),)
    ifeq ($(shell [ $(CXX_STD_DEFAULT) -lt 201103 ] && echo old),old)
      ZPAQ_STD := -std=c++11
    endif
  endif
endif
ZPAQ_CXXFLAGS := -Wall -pthread $(ZPAQ_STD) $(CXXFLAGS)
ZPAQ_CPPFLAGS := $(CPPFLAGS)

ifeq ($(ENABLE_SFTP),yes)
  ZPAQ_CPPFLAGS += -DSFTP
endif
ifeq ($(BUILD_FEDORA),yes)
  ZPAQ_CPPFLAGS += -DBUILD_FEDORA
else
  ifeq ($(ENABLE_AES),no)
    ZPAQ_CPPFLAGS += -DNOAES
  endif
  ifeq ($(ENABLE_UPDATE),no)
    ZPAQ_CPPFLAGS += -DNOUPDATE
  endif
  ifeq ($(USE_OPENSSL),yes)
    ZPAQ_CPPFLAGS += -DUSE_OPENSSL
  endif
  ifeq ($(USE_LIBSODIUM),yes)
    ZPAQ_CPPFLAGS += -DUSE_LIBSODIUM
  endif
endif
ifeq ($(ENABLE_FRANZEN),no)
  ifeq (,$(filter -DNOFRANZEN -DNOFRANZEN=%,$(CPPFLAGS) $(CXXFLAGS)))
    ZPAQ_CPPFLAGS += -DNOFRANZEN
  endif
endif
ifeq ($(ENABLE_EMAIL),no)
  ifeq (,$(filter -DNOEMAIL -DNOEMAIL=%,$(CPPFLAGS) $(CXXFLAGS)))
    ZPAQ_CPPFLAGS += -DNOEMAIL
  endif
endif
ifeq ($(ENABLE_IPV6),yes)
  ZPAQ_CPPFLAGS += -DIPV6
endif

# Intel-specific flags (added only on x86)
INTEL_FLAGS := -DHWSHA2

# Libraries
LDLIBS ?= -lm
# Command-line LDLIBS must not suppress the libraries required by enabled features.
ZPAQ_LDLIBS := $(LDLIBS)

# -ldl is needed for SFTP on Linux and Solaris only.
# macOS has dlopen in libSystem; *BSD and DragonFly have it in libc.
ifneq (,$(findstring -DSFTP,$(ZPAQ_CPPFLAGS)))
  NEEDS_DL := yes
  ifeq ($(UNAME_S),Darwin)
    NEEDS_DL := no
  endif
  ifneq (,$(findstring BSD,$(UNAME_S)))
    NEEDS_DL := no
  endif
  ifeq ($(UNAME_S),DragonFly)
    NEEDS_DL := no
  endif
  ifeq ($(NEEDS_DL),yes)
    ZPAQ_LDLIBS += -ldl
  endif
endif
# dlopen() is used without SFTP too (libsodium for -franzen, libcurl for download): before glibc 2.34
# (Oracle Linux, CentOS, RHEL 7: 2.17) it is in libdl, else the link fails. Later it is an empty stub: harmless
ifneq (,$(filter Linux SunOS,$(UNAME_S)))
  ifeq (,$(findstring -ldl,$(ZPAQ_LDLIBS)))
    ZPAQ_LDLIBS += -ldl
  endif
endif

# FUSE for the mount command, only with MOUNT=yes.
# FUSE 3 everywhere (pkg-config fuse3), except OpenBSD: FUSE 2 of the base system (-lfuse).
# Without a fuse3.pc: macOS (macFUSE, FUSE-T) and the BSDs keep it in /usr/local,
# Linux in /usr/include/fuse3 (found by the source itself). Elsewhere give it by hand:
# make MOUNT=yes FUSE_CFLAGS=-I/path/include/fuse3 FUSE_LIBS="-L/path/lib -lfuse3"
ifeq ($(ENABLE_ZPAQMOUNT),yes)
  ZPAQ_CPPFLAGS += -DZPAQMOUNT
  ifeq ($(UNAME_S),OpenBSD)
    FUSE_LIBS ?= -lfuse
  else
    FUSE_CFLAGS ?= $(shell $(PKG_CONFIG) --cflags fuse3 2>/dev/null)
    FUSE_LIBS   ?= $(shell $(PKG_CONFIG) --libs fuse3 2>/dev/null)
    ifeq ($(strip $(FUSE_LIBS)),)
      ifeq ($(UNAME_S),Darwin)
        FUSE_CFLAGS := -I/usr/local/include/fuse3
        FUSE_LIBS   := -L/usr/local/lib -Wl,-rpath,/usr/local/lib -lfuse3
      else ifneq (,$(findstring BSD,$(UNAME_S)))
        FUSE_CFLAGS := -I/usr/local/include/fuse3
        FUSE_LIBS   := -L/usr/local/lib -lfuse3
      else
        FUSE_LIBS   := -lfuse3
      endif
    endif
  endif
  ZPAQ_CPPFLAGS += $(FUSE_CFLAGS)
  ZPAQ_LDLIBS += $(FUSE_LIBS)
endif

# The libraries of the system, linked
ifeq ($(USE_OPENSSL),yes)
  ZPAQ_LDLIBS += -lssl -lcrypto
endif
ifeq ($(USE_LIBSODIUM),yes)
  ZPAQ_LDLIBS += -lsodium
endif

# Install directories
PREFIX ?= /usr/local
BINDIR ?= $(PREFIX)/bin

# OS-specific adjustments
ifeq ($(UNAME_S),SunOS)
  ZPAQ_CPPFLAGS += -DSOLARIS
  # kstat_open() & C. (RAM and disk information): without it the link fails
  ZPAQ_LDLIBS += -lkstat
endif

# The architecture the compiler builds for (-dumpmachine: x86_64-pc-linux-gnu, aarch64-linux-gnu,
# powerpc64le-redhat-linux, arm64-apple-darwin...): with CROSS_COMPILE it is the target, not this machine.
# A compiler that does not tell (Solaris Studio CC): uname -m
TARGET_MACHINE := $(shell $(CXX) -dumpmachine 2>/dev/null)
TARGET_M := $(firstword $(subst -, ,$(TARGET_MACHINE)))
ifeq ($(TARGET_M),)
  TARGET_M := $(UNAME_M)
endif

# Byte order, from the compiler too (gcc and clang define __BYTE_ORDER__). -DBIG decides the byte order of
# SHA-1 (the deduplication), SHA-2, SHA-3, xxHash, CRC-32C: wrong = wrong hashes. Big endian: s390x, sparc,
# ppc and ppc64, mips; NOT ppc64le, mipsel, aarch64, riscv64. A compiler that does not tell: the names
CXX_BYTE_ORDER := $(shell echo | $(CXX) -dM -E -x c++ - 2>/dev/null | grep ' __BYTE_ORDER__ ')
ifneq (,$(findstring __ORDER_BIG_ENDIAN__,$(CXX_BYTE_ORDER)))
  IS_BIG := yes
else ifneq (,$(findstring __ORDER_LITTLE_ENDIAN__,$(CXX_BYTE_ORDER)))
  IS_BIG := no
else ifneq (,$(filter s390 s390x sparc sparc64 sparcv9 ppc ppc64 powerpc powerpc64 mips mips64 hppa parisc parisc64 m68k,$(TARGET_M)))
  IS_BIG := yes
else
  IS_BIG := no
endif

# Architecture-specific adjustments
ifeq ($(IS_BIG),yes)
  ZPAQ_CPPFLAGS += -DBIG
  # the Macs G3, G4, G5 (powerpc-apple-darwin...): ANCIENT too (less RAM, old compilers). 1.10: only them: a big endian
  # POWER with Linux, AIX or a BSD can be a machine of today. An old one: make CPPFLAGS=-DANCIENT
  ifneq (,$(filter ppc ppc64 powerpc powerpc64,$(TARGET_M)))
    ifneq (,$(findstring darwin,$(TARGET_MACHINE))$(if $(TARGET_MACHINE),,$(filter Darwin,$(UNAME_S))))
      ZPAQ_CPPFLAGS += -DANCIENT
    endif
  endif
endif
ifneq (,$(findstring sparc,$(TARGET_M)))
  ZPAQ_CPPFLAGS += -DALIGNMALLOC
endif

# Auto-NOJIT: enable JIT + HWSHA2 only on x86/amd64.
# Everything else (ARM, aarch64, Apple Silicon, RISC-V, ppc, sparc, mips, ...)
# gets -DNOJIT automatically. Just "make" anywhere and it works.
# BTW newer zpaqfranz "automagically" enable JIT. This is for older releases
# 1.10: -DNOJIT is about the JIT for x86. The one for AArch64 (-jitarm, Linux and macOS) is compiled by itself where it
# can run (FRANZJITARM in the source), with -DNOJIT too: nothing to give here, and it works only with its switch
ifneq ($(filter x86_64 amd64 i386 i486 i586 i686 i86pc,$(TARGET_M)),)
  ZPAQ_CPPFLAGS += $(INTEL_FLAGS)
else
  ZPAQ_CPPFLAGS += -DNOJIT
endif
# What the compiler builds with: __aarch64__ (not big endian), Linux or macOS
HAS_JITARM := $(if $(filter aarch64 arm64,$(TARGET_M)),$(if $(findstring linux,$(TARGET_MACHINE))$(findstring darwin,$(TARGET_MACHINE))$(if $(TARGET_MACHINE),,$(filter Linux Darwin,$(UNAME_S))),$(if $(filter no,$(IS_BIG)),yes)))

# Phony targets
.PHONY: all build install uninstall clean check help debug \
        nointel install-nointel install-clean static \
        nightly download downloads \
        _do_download \
        test test-nointel

# Default target
all: build

# Build
build: $(PROG)

# The options and the command of the last build are in zpaqfranz.build-config: others = compile again (its date does not
# change when they are the same). But make install alone, with a program up to date, installs that one, as it was built:
# compiled again only if options are given (MOUNT=yes...) and they are not the ones of the build
CONFIG := $(PROG).build-config
CONFIG_DEP := $(CONFIG)
ifneq (,$(filter install install-clean,$(MAKECMDGOALS)))
ifeq (,$(filter-out install install-clean check help,$(MAKECMDGOALS)))
ifneq (,$(wildcard $(PROG)))
ifeq (,$(shell find $(SOURCE) $(wildcard $(CONFIG)) -newer $(PROG) 2>/dev/null))
  ifeq ($(CHIESTE_PROG),)
    CONFIG_DEP :=
  else ifeq ($(strip $(OPZIONI)),$(shell sed -n 1p $(CONFIG) 2>/dev/null))
    CONFIG_DEP :=
  endif
endif
endif
endif
endif

# static, nointel and install-nointel are "clean, then build": in this order with make -j too (one file to compile)
.NOTPARALLEL:
.PHONY: FORCE
FORCE:
build_command = $(CXX) $(ZPAQ_CPPFLAGS) $(ZPAQ_CXXFLAGS) $(LDFLAGS) $(SOURCE) $(ZPAQ_LDLIBS) -o $(PROG)
$(CONFIG): FORCE
	@printf '%s\n' '$(strip $(OPZIONI))' '$(subst ','"'"',$(build_command))' > $@.tmp; \
	if [ -f $@ ] && [ "`cat $@`" = "`cat $@.tmp`" ]; then $(RM) $@.tmp; else mv -f $@.tmp $@; fi

$(PROG): $(SOURCE) $(CONFIG_DEP)
	$(build_command)

# Debug
debug: ZPAQ_CXXFLAGS = -g -O0 -Wall -Wextra -pthread $(ZPAQ_STD)
debug: $(PROG)
	@echo "Debug build completed"

# Force NOJIT even on Intel
nointel: ZPAQ_CPPFLAGS := $(filter-out $(INTEL_FLAGS),$(ZPAQ_CPPFLAGS)) -DNOJIT
nointel: clean build
	@echo "Built without JIT (forced)"

# Static build: no SFTP (dlopen is incompatible with -static),
# no mount (libfuse3 is a shared library only: no libfuse3.a to link).
# -ldl stays: -franzen and download still call dlopen (they fall back without it), and before
# glibc 2.34 (Oracle Linux, CentOS, RHEL 7) the static link fails without libdl.a (an empty stub later)
static: ZPAQ_CPPFLAGS := $(filter-out -DSFTP -DZPAQMOUNT $(FUSE_CFLAGS),$(ZPAQ_CPPFLAGS))
static: ZPAQ_LDLIBS := $(filter-out $(FUSE_LIBS),$(ZPAQ_LDLIBS))
static: LDFLAGS += -static
static: clean build
	@echo "Static build completed (no SFTP, no mount)"

# Install (cp + chmod for maximum portability, including old Solaris)
install: build
	@if [ -f $(CONFIG) ]; then echo "Installing $(PROG), built with:"; sed -n 2p $(CONFIG); fi
	$(MKDIR) $(DESTDIR)$(BINDIR)
	-$(RM) $(DESTDIR)$(BINDIR)/$(PROG) 2>/dev/null
	cp $(PROG) $(DESTDIR)$(BINDIR)/$(PROG)
	chmod 0755 $(DESTDIR)$(BINDIR)/$(PROG)
	@if [ "$(ENABLE_STRIP)" = "yes" ]; then \
		echo "$(STRIP) $(DESTDIR)$(BINDIR)/$(PROG)"; \
		$(STRIP) $(DESTDIR)$(BINDIR)/$(PROG) 2>/dev/null || true; \
	else \
		echo "Not stripped (STRIP=no)"; \
	fi
	@if [ "$(ENABLE_DIRLINK)" != "yes" ]; then \
		echo "No $(ALTNAME) link (DIRLINK=no)"; \
	elif [ ! -e $(DESTDIR)$(BINDIR)/$(ALTNAME) ] && [ ! -L $(DESTDIR)$(BINDIR)/$(ALTNAME) ]; then \
		echo "Creating symbolic link $(DESTDIR)$(BINDIR)/$(ALTNAME)"; \
		$(LN) $(PROG) $(DESTDIR)$(BINDIR)/$(ALTNAME); \
	else \
		echo "$(ALTNAME) already exists, skipping"; \
	fi

install-clean: install clean
	@echo "Installed and local binary cleaned"

install-nointel: ZPAQ_CPPFLAGS := $(filter-out $(INTEL_FLAGS),$(ZPAQ_CPPFLAGS)) -DNOJIT
install-nointel: clean build install
	@echo "Installed without JIT (forced)"

uninstall:
	$(RM) $(DESTDIR)$(BINDIR)/$(PROG)
	@if [ -L $(DESTDIR)$(BINDIR)/$(ALTNAME) ]; then \
		echo "Removing symbolic link $(DESTDIR)$(BINDIR)/$(ALTNAME)"; \
		$(RM) $(DESTDIR)$(BINDIR)/$(ALTNAME); \
	else \
		echo "$(ALTNAME) not found, skipping"; \
	fi

# Download helper
_do_download:
	@echo "------------------------------------------------------------"
	@echo "Source : $(SOURCE)"
	@echo "URL    : $(FETCH_URL)"
	@echo "------------------------------------------------------------"
	@$(RM) $(PROG) $(SOURCE)
	@if command -v wget >/dev/null 2>&1; then \
		echo "Downloader : wget"; \
		wget --no-check-certificate -L --progress=bar:force:noscroll "$(FETCH_URL)" -O "$(SOURCE)" 2>/dev/null \
		|| wget --no-check-certificate -L -q "$(FETCH_URL)" -O "$(SOURCE)"; \
		_RC=$$?; \
		if [ $$_RC -ne 0 ] || [ ! -s "$(SOURCE)" ]; then \
			echo "Error: wget failed or empty file."; \
			$(RM) "$(SOURCE)"; exit 1; \
		fi; \
		echo "Download OK (wget)."; \
	elif command -v curl >/dev/null 2>&1; then \
		echo "Downloader : curl"; \
		curl -k -L --fail --progress-bar "$(FETCH_URL)" -o "$(SOURCE)" 2>/dev/null \
		|| curl -k -L --fail -s "$(FETCH_URL)" -o "$(SOURCE)"; \
		_RC=$$?; \
		if [ $$_RC -ne 0 ] || [ ! -s "$(SOURCE)" ]; then \
			echo "Error: curl failed or empty file."; \
			$(RM) "$(SOURCE)"; exit 1; \
		fi; \
		echo "Download OK (curl)."; \
	elif command -v fetch >/dev/null 2>&1; then \
		echo "Downloader : fetch (BSD)"; \
		fetch -o "$(SOURCE)" "$(FETCH_URL)"; \
		_RC=$$?; \
		if [ $$_RC -ne 0 ] || [ ! -s "$(SOURCE)" ]; then \
			echo "Error: fetch failed or empty file."; \
			$(RM) "$(SOURCE)"; exit 1; \
		fi; \
		echo "Download OK (fetch)."; \
	else \
		echo "Error: no download tool (wget/curl/fetch)."; \
		exit 1; \
	fi

# Download targets: pass FETCH_URL as a make variable to the sub-make
nightly:
	$(MAKE) --no-print-directory _do_download FETCH_URL="$(SOURCE_URL_NIGHTLY)"

download:
	$(MAKE) --no-print-directory _do_download FETCH_URL="$(SOURCE_URL_DOWNLOAD)"

downloads:
	$(MAKE) --no-print-directory _do_download FETCH_URL="$(SOURCE_URL_GITHUB)"

# Test
test: build
	@if [ -x "./$(PROG)" ]; then ./$(PROG) autotest -all; else echo "Run 'make' first"; exit 1; fi

test-nointel: nointel
	@if [ -x "./$(PROG)" ]; then ./$(PROG) autotest -all; else echo "Run 'make nointel' first"; exit 1; fi

clean:
	$(RM) $(PROG) $(CONFIG) $(CONFIG).tmp

# Check (with JIT and SFTP status)
check:
	@echo "Makefile     : build $(MAKEFILE_BUILD)"
	@echo "OS           : $(UNAME_S)"
	@echo "Architecture : $(UNAME_M)"
	@echo "Target       : $(TARGET_M) ($(if $(TARGET_MACHINE),$(TARGET_MACHINE),uname -m))"
	@echo "Byte order   : $(if $(filter yes,$(IS_BIG)),big endian (-DBIG),little endian)"
	@echo "Compiler     : $(CXX)"
	@$(CXX) --version 2>&1 | head -n 5 || $(CXX) -v 2>&1 | head -n 5 || echo "(version not available)"
	@echo "ZPAQ_CPPFLAGS: $(ZPAQ_CPPFLAGS)"
	@echo "ZPAQ_CXXFLAGS: $(ZPAQ_CXXFLAGS)"
	@echo "LDLIBS       : $(ZPAQ_LDLIBS)"
	@echo "JIT enabled  : $(if $(findstring -DNOJIT,$(ZPAQ_CPPFLAGS)),$(if $(HAS_JITARM),only with the switch -jitarm (AArch64),no (non-x86 or forced)),yes (x86))"
	@echo "Options      :"
	@for o in $(OPZIONI); do echo "  $$o"; done
	@if [ "$(ENABLE_ZPAQMOUNT)" = "yes" ]; then echo "FUSE_CFLAGS  : $(FUSE_CFLAGS)"; echo "FUSE_LIBS    : $(FUSE_LIBS)"; fi
	@echo "make install : STRIP=$(ENABLE_STRIP) DIRLINK=$(ENABLE_DIRLINK)"
	@echo "BINDIR       : $(BINDIR)"
	@echo ""
	@echo "Download URLs:"
	@echo "  nightly    : $(SOURCE_URL_NIGHTLY)"
	@echo "  download   : $(SOURCE_URL_DOWNLOAD)"
	@echo "  downloads  : $(SOURCE_URL_GITHUB)"

# Help
help:
	@echo ""
	@echo "zpaqfranz -- Universal Makefile (Build $(MAKEFILE_BUILD))"
	@echo ""
	@echo "Build:"
	@echo "  make                   Compile zpaqfranz (JIT on x86; on AArch64 with the switch -jitarm)"
	@echo "  make static            Static build, no SFTP, no mount (NAS, containers, rescue)"
	@echo "  make nointel           Force without JIT (even on Intel)"
	@echo "  make debug             Debug build (no optimization)"
	@echo ""
	@echo "Options (yes or no, [default]), for example: make MOUNT=yes SFTP=no"
	@echo "  MOUNT      [no]        The mount command (needs FUSE: libfuse3, OpenBSD its own)"
	@echo "  SFTP       [yes]       SFTP"
	@echo "  IPV6       [no]        Do not force IPv4"
	@echo "  AES        [yes]       AES (-key, password)"
	@echo "  FRANZEN    [yes]       Franzen"
	@echo "  EMAIL      [yes]       work email, and the TLS of Proxmox"
	@echo "  UPDATE     [yes]       update"
	@echo "  OPENSSL    [no]        OpenSSL of the system, linked, no Mbed TLS inside"
	@echo "  LIBSODIUM  [no]        libsodium of the system, linked, no franzsodium inside, no -wireguard"
	@echo "  FEDORA     [no]        AES=no UPDATE=no SFTP=no OPENSSL=yes LIBSODIUM=yes"
	@echo "                         (then OPENSSL=no: no TLS; LIBSODIUM=no: no Franzen)"
	@echo "  STRIP      [yes]       make install: no keeps the symbols (debuginfo)"
	@echo "  DIRLINK    [yes]       make install: no 'dir' symbolic link (Linux: dir is in coreutils)"
	@echo "  The names of before (ENABLE_ZPAQMOUNT, ENABLE_SFTP, BUILD_FEDORA...) are good too, and so are"
	@echo "  -DUSE_OPENSSL, -DUSE_LIBSODIUM and -DBUILD_FEDORA in CPPFLAGS"
	@echo ""
	@echo "  CROSS_COMPILE=prefix-  Cross-compile (e.g. aarch64-linux-gnu-)"
	@echo "  FUSE_CFLAGS=... FUSE_LIBS=...  FUSE by hand, where pkg-config has no fuse3"
	@echo ""
	@echo "Install / Uninstall:"
	@echo "  make install           Install in $(BINDIR), as it was built"
	@echo "  make install-clean     Compile + install + clean local"
	@echo "  make install-nointel   Install without JIT"
	@echo "  make uninstall         Remove zpaqfranz (and 'dir' symlink) from system"
	@echo ""
	@echo "Download source (three choices, pick one):"
	@echo "  make nightly           Nightly (latest, risky!)"
	@echo "  make download          Latest official release from my site"
	@echo "  make downloads         Stable from GitHub with https"
	@echo ""
	@echo "Test:"
	@echo "  make test              Full tests"
	@echo "  make test-nointel      Tests on no-JIT build"
	@echo ""
	@echo "Utility:"
	@echo "  make check             Show configuration (options, compiler, libraries)"
	@echo "  make clean             Delete local binary"
	@echo "  make help              This message"
	@echo ""
	@echo "Note for BSD/Solaris: use 'gmake' instead of 'make'"
