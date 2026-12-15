################################################################################
# O3DE (Open 3D Engine) RPM spec — Fedora 44 / rpm 4.20+
#
# Build the stable release (profile binaries only). From 26.10 on the
# stable channel uses the same option set as stabilization (qt6, swap_hook and
# the system swaps, see the Makefile's BCONDS_stable), so use the Makefile:
#     make rpm          # or: make srpm, then rebuild the SRPM
#
# Build with the debug subpackage too (opt-in, ~2x build time):
#     rpmbuild -bb --with debug \
#         --define "_sourcedir $PWD/sources" \
#         --define "_specdir   $PWD" \
#         o3de.spec
#
# Build for the community-tester channel (stabilization/<release> branch
# — what o3de-stabilization on COPR ships):
#     ./sources/make-snapshot-tarball.sh stabilization/26100
#     # paste the printed snapshot_commit / snapshot_date / snapshot_sha256
#     rpmbuild -bb --with snapshot --with stabilization ...
# Build a one-off from upstream's bleeding-edge `development` branch
# (uploaded to o3de-development, weekly cadence via the
# snapshot-development workflow, or ad-hoc via `make copr-development`):
#     ./sources/make-snapshot-tarball.sh development
#     rpmbuild -bb --with snapshot ...                # no `--with stabilization`
#     # into the macros below, copy the tarball to $PWD/sources, then:
#     rpmbuild -bb --with snapshot \
#         --define "_sourcedir $PWD/sources" \
#         --define "_specdir   $PWD" \
#         o3de.spec
#
# Build with selected O3DE 3rdParty packages bundled:
#     rpmbuild -bb --with thirdparty_physx --with thirdparty_openexr ...
#
# See README.md for the full pattern.
################################################################################

# ── Build-mode toggles ───────────────────────────────────────────────────────
%bcond_with snapshot
# Stabilization marks a snapshot as coming from upstream's stabilization/<X>
# branch (the pre-release branch that becomes the next tagged release).
# Set on the o3de-stabilization COPR project's chroots via --rpmbuild-with;
# the spec uses it only for the GUI channel marker (see _o3de_channel
# below) so testers can tell stabilization-channel builds apart from
# one-off development-branch builds (which use plain --with snapshot
# without --with stabilization, and ship to o3de-development).
%bcond_with stabilization
# Experimental marks a snapshot as in-flight migration work shipping via the
# o3de-experimental COPR (NOT the stab tester channel or the stable channel).
# Set on o3de-experimental chroots via --rpmbuild-with; the spec uses it only
# for the GUI channel marker (see _o3de_channel below). This was previously
# inferred from "any system_* swap is active" but that inference broke when
# system swaps graduated from experimental to standard in the stab + stable
# channels too: it would force the -experimental marker on builds that were
# actually shipping to o3de-stabilization or hellaenergy/o3de.
%bcond_with experimental
# `--with debug` additionally builds the debug-config engine binaries and
# ships them as the `o3de-debug` subpackage. End-user game development
# only needs the profile config (the default), so building debug is opt-in
# to avoid roughly doubling build time and disk usage. Install both with
# `dnf install o3de o3de-debug` if you need to step through engine code.
%bcond_with debug

# Per-3rdParty-package toggles. Add more as you add Source10x lines below.
%bcond_with thirdparty_physx
%bcond_with thirdparty_openexr

# Stage 1 system-library swaps. Each `system_<lib>` toggle replaces an
# upstream-bundled 3rdParty package with its system equivalent (provided
# by Fedora's own repos, or by hellaenergy/o3de-dependencies on COPR for
# packages not yet in Fedora). All default-off; enable per-build via
# `--with system_<lib>` on the rpmbuild command line PLUS a matching
# `--rpmbuild-with system_<lib>` on the COPR project's chroots (the
# binary-build phase doesn't inherit `--with` from the SRPM build —
# see CONTRIBUTING.md / FEDORA_ROADMAP.md for the gotcha and the
# Makefile's `make copr-init` target for the chroot-config commands).
%bcond_with system_assimp
%bcond_with system_cityhash
%bcond_with system_dxc
%bcond_with system_expat
%bcond_with system_freetype
%bcond_with system_googlebenchmark
%bcond_with system_libsamplerate
%bcond_with system_lua
%bcond_with system_lz4
%bcond_with system_mcpp
%bcond_with system_mikkelsen
%bcond_with system_openexr
%bcond_with system_png
%bcond_with system_poly2tri
%bcond_with system_rapidjson
%bcond_with system_rapidxml
%bcond_with system_spirvcross
%bcond_with system_sqlite
%bcond_with system_tiff
%bcond_with system_vulkan_validation_layers
%bcond_with system_xxhash
%bcond_with system_zlib
# System Qt6 swap (Stage 1): replace the bundled qt-6.10.2 CDN package with
# Fedora's qt6-qtbase-devel et al. Build alongside --with qt6 (it is a Qt6
# engine; the qt6 bcond carries the bundled-PySide6 %%install handling, which
# stays -- PySide6 is not swapped in this first pass). The bundled-Qt download
# is gated off by Patch0014's LY_USE_SYSTEM_QT hook; the shim
# (FindQt6-system.cmake) is copied to cmake/3rdParty/FindQt.cmake at %%prep so
# the engine's find_package(Qt ... MODULE) resolves the system Qt6.
#
# NOT SHIPPED as of 2026-08-17: the shipped channels reverted to bundled Qt6
# (swap_hook activates Patch0014 for the 17 swaps in its place). The bundled
# PySide6 links upstream Qt's major-scoped libQt6Core.so.6(Qt_6_PRIVATE_API);
# Fedora's Qt6 only provides the minor-scoped Qt_6.11_PRIVATE_API, so a
# system-Qt6 build is uninstallable on clean Fedora (it resolves only where a
# sibling bundled-Qt6 o3de package happens to supply the old symbol) and would
# disable QtForPython/DCCsi. All of this machinery is kept intact + default-off
# for Option B (rebuild PySide6 against system Qt6; see upstream-drafts/), which
# is the path back to a genuinely bundled-Qt-free Fedora RPM.
%bcond_with system_qt6

# Snapshot-against-o3de/development builds must skip the carry-patches whose
# upstream equivalents have already landed in development. Each such patch is
# gated below on o3de_base_2610 (defined after the snapshot auto-detect), which
# this flag turns on, so its declaration (and %%autosetup application) drops
# out. Default OFF so one-off snapshot builds against older refs still apply
# every patch.
# As of 2026-08-11 the stabilization channel repointed from stabilization/26050
# to stabilization/26100, which was cut from development tip and therefore
# already carries these merges -- so `make srpm-stabilization` now sets
# `--with development_snapshot` too (the channel marker stays -stabilization via
# the priority order below). This is the documented "retires when the channel
# rebases onto the 26.10 base" retirement. A tagged-release build of 2610.0 or
# later is on the same base and gets the same gating from stable_tag alone, so
# the stable and testing channels do NOT set this flag (it would also turn
# their channel marker into -development). Other ref-based snapshot builds
# (e.g., qt6) still apply every patch unless their own audit says otherwise.
# See project_branch_alignment_before_retirement.md for the gotcha pattern that
# motivated this gate.
%bcond_with development_snapshot

# Qt6 forward-test gate. The o3de/o3de:qt6 branch swaps the custom Qt 5.15
# bundle for vanilla Qt6 + PySide6, and its 3rdParty brings build deps and
# binary quirks the Qt5 bundle does not. This bcond fences those off so the
# Qt5 channels (stable / testing / stabilization / experimental) are
# untouched: it pulls the bundled-Qt6 link dep (dbus-devel) and runs an
# %%install rpath cleanup on the PySide6 binaries. Set on the
# o3de-development chroots (--rpmbuild-with qt6) since Qt6 merged into
# upstream development 2026-06-15 (previously a dedicated
# o3de-development-qt6 forward-test project, retired 2026-07-08).
# 26.10-track; qt6 is NOT backported to 26.05.
# See project_o3de_bundles_custom_qt.md.
%bcond_with qt6

# Native-Wayland Vulkan surface support (EXPERIMENTAL). O3DE's Linux build
# defaults to XCB-only (PAL_TRAIT_LINUX_WINDOW_MANAGER_XCB=ON,
# PAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND=OFF in cmake/Platform/Linux/PAL_linux.cmake).
# Under a Qt6 native-Wayland session the Editor then builds an XCB VkSurfaceKHR
# for a wl_surface window, and the Vulkan driver faults at
# vkGetPhysicalDeviceSurfaceFormatsKHR (o3de/o3de#19835; seen on NVIDIA and AMD,
# not vendor specific). This bcond compiles in
# the engine's existing Wayland surface path (vkCreateWaylandSurfaceKHR) via
# -DPAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND=ON and pulls its build deps. Default
# OFF; validation gate for #19835, only meaningful alongside %bcond_with qt6.
%bcond_with wayland

# Editor UI fixes for native Wayland and XWayland (EXPERIMENTAL, local carry).
# Applies Patch0022, sixteen not-yet-upstream commits squashed into one diff:
# window move and tile snapping, floating panel move and dock, viewport and
# camera fixes, and the Vulkan surface fixes that let the Particle Editor and
# the standalone Atom tools run on Wayland. The diff is cut against
# o3de/o3de development 74006f539d (rebased 2026-10-19 from 0af429a2ea, the
# merge of #20204), so this is only valid on a development snapshot at or
# after that commit, and it replaces
# Patch0021 there (that fix is already in the base). Most of it also matters
# to an XCB-only build running through XWayland, so it does not require
# --with wayland, but it is meant to be used with it. Default OFF; exercised
# on the o3de-experimental chroots only.
%bcond_with wayland_ui

# Prototype gate for the central system-swap download hook (Patch0014).
# When set, Patch0014 wraps ly_download_associated_package() in a
# per-package LY_USE_SYSTEM_<NAME> opt-out, and Patch0006 (the per-line
# BuiltInPackages gating it replaces) is skipped. Patch0009 and
# Patch0013 are deliberately KEPT: 0009 is a gem-local gate that
# coexists, and 0013 carries non-download hunks (VULKAN_VALIDATION_LAYER
# unset + VK_LAYER_PATH SetEnv) the hook does not cover. Default OFF so
# every shipping channel is unchanged; exercised on the o3de-experimental
# chroots as the validation build for the upstream hook proposal
# discussed with nick-l-o3de 2026-06-03. See the Patch0014 header and
# project_system_swap_shim_two_mechanisms.md.
%bcond_with swap_hook

# Prototype gate for shipping the Monolithic (release, static) engine
# permutation ALONGSIDE the default profile (shared) build, so that a
# release game export (Project Manager "Export Launcher" default, or
# `export-project --config release`) finds the monolithic libraries in the
# installed SDK instead of failing with "No monolithic artifacts are
# detected in the engine installation." Producing it is a SECOND full
# cmake configure+build+install pass (LY_MONOLITHIC_GAME=ON, release
# config, into build-mono/); that pass builds game-runtime targets only
# (LY_MONOLITHIC_GAME disables host/GUI tools + tests) and installs the
# MONOLITHIC / MONOLITHIC_RELEASE components into the same tree. Materially
# larger package + longer build, so default OFF; exercised on the
# o3de-experimental chroots. See FOLLOW_UPS.md "GAP: RPM ships profile-only".
%bcond_with monolithic

# ── Version pinning ──────────────────────────────────────────────────────────
%global stable_tag      2610.0
# Compute with: sha256sum o3de-<tag>-lfs.tar.gz  (2605.0+ naming convention;
# earlier releases used o3de_<tag>_lfs.tar.gz with underscores)
%global stable_sha256   0b58b858c9922ad740413a038cb5edb28f6e4d1863df1c0bee8f6f49d18e8127

# 2610.0 tarball: upstream tagged 2610.0 on 2026-11-20 (b6122815, tree
# identical to stabilization/26100 a8185e4f) and published
# o3de-2610.0-lfs.tar.gz (GitHub asset digest = the sha256 above; LFS
# objects checked against the tag). 2610.0-134 on hellaenergy/o3de was
# built from the stabilization pin 5cfafc20 instead (stable_from_commit).
#
# Stable build from a pinned commit instead of the upstream release tarball,
# for a release called before upstream tags: define
#   %%global stable_from_commit <commit>
#   %%global stable_from_sha256 <sha256 of sources/o3de-<stable_tag>-<commit>.tar.gz>
# here, with the snapshot tarball copied to o3de-<stable_tag>-<commit>.tar.gz
# (a name the snapshot auto-detect below does not match, so COPR's SRPM
# rebuild stays in stable mode). Leave both undefined otherwise: the Makefile's
# release-stable reads them with awk, so an empty %%{nil} value would count as
# set. See POST_RELEASE.md "Shipping before upstream tags".

# CMake's project(VERSION) and O3DE's cmake/Version.cmake split the
# version string by '.' and require MAJOR.MINOR.PATCH (3 components).
# stable_tag is YYMM.PATCH (2 components) — derive a 3-component form:
#   2605.0  →  26.05.0
#   2510.2  →  25.10.2
%global engine_cmake_version %(awk -F. '{ printf "%%d.%%02d.%%d", int($1/100), $1%%100, $2 }' <<< "%{stable_tag}")

# Versioned package layout (postgresql-style major-keyed naming + upstream-
# aligned install path). Lets multiple O3DE major releases coexist on one
# system: o3de2605 (26.05 line) at /opt/O3DE/26.05.0/, o3de2610 (26.10 line)
# at /opt/O3DE/26.10.0/, etc. Different majors = different engine lines = not
# auto-upgradable. The /opt/O3DE/<v>/ path matches upstream's .deb (Debian)
# and .msi (Windows) install layout exactly — cross-platform consistency.
#   stable_tag           2605.0  (or 2610.0, 2705.0, …)
#   o3de_major_tag       2605
#   o3de_pkgname         o3de2605
#   o3de_install_prefix  /opt/O3DE/26.05.0
%global o3de_major_tag      %(awk -F. '{ print $1 }' <<< "%{stable_tag}")
%global o3de_pkgname        o3de%{o3de_major_tag}
%global o3de_install_prefix /opt/O3DE/%{engine_cmake_version}

# Snapshot pin -- populated by sources/make-snapshot-tarball.sh.
# Pinned to stabilization/26100 tip for end-to-end build test.
#
# The %%{?!foo:%%global foo BAR} idiom makes each pin conditional:
# rpmbuild's --define on the command line takes precedence, the spec's
# defaults only apply if no --define was passed. Lets parameterized
# targets like `make srpm-snapshot-ref REF=qt6` override the snapshot
# pin via --define snapshot_commit=... without editing the spec.
# Pinned to stabilization/26100 tip (a8185e4f, 2026-11-18; #20306 VS2026 fixes on top of 5cfafc20), regenerated via
# `cd sources && ./make-snapshot-tarball.sh stabilization/26100`.
%{?!snapshot_commit:%global snapshot_commit a8185e4ff6cfed2997ef124cf05f6bc22c9a2df3}
%{?!snapshot_date:%global snapshot_date 20261118}
%{?!snapshot_sha256:%global snapshot_sha256 b629f3fbd33d17cd928ca9382dbb954fa227e658d86ca7778e2814036c7c12ed}
%global shortcommit %(c=%{snapshot_commit}; echo ${c:0:7})

# Channel-identifying suffix for the version strings the GUI displays.
# Without this, every build (stable / snapshot / experimental) shows
# "26.05.0" / "Version 2605.0" — a tester can't tell from the GUI which
# RPM they have. We compute one suffix here and apply it to BOTH
# DISPLAY_VERSION_STRING (PM titlebar via Patch0005) and BUILD_VERSION
# (Editor splash) so the two surfaces stay consistent.
#
# Channel marker, chosen in priority order:
#   experimental   --with experimental         (o3de-experimental chroots)
#   stabilization  --with stabilization        (o3de-stabilization chroots)
#   development    --with development_snapshot (o3de-development chroots --
#                  the default destination for snapshots from upstream's
#                  development branch; carry-patches already merged
#                  upstream are gated off when this bcond is set)
#   snapshot       --with snapshot only        (rare arbitrary-ref one-off
#                  builds going to a dedicated COPR project, e.g.
#                  hellaenergy/o3de-qt6 if a qt6 testing channel is set up)
#   (none)         no channel bcond set; tagged release going to hellaenergy/o3de
#                  and hellaenergy/o3de-testing
# Marker reflects the destination project's channel, not the feature set.
# Early Stage 1 work used to infer -experimental from "any system_<X>
# bcond is on" but that broke when system swaps graduated into stab + stable
# channels too (it would force -experimental on builds shipping to
# o3de-stabilization and to hellaenergy/o3de).
%global _o3de_channel %{nil}
%if %{with experimental}
%global _o3de_channel -experimental
%else
%if %{with stabilization}
%global _o3de_channel -stabilization
%else
%if %{with development_snapshot}
%global _o3de_channel -development
%else
%if %{with snapshot}
%global _o3de_channel -snapshot
%endif
%endif
%endif
%endif

# Commit marker (only meaningful in snapshot mode — stable mode pulls
# from a tagged release tarball, no per-build commit identification).
%if %{with snapshot}
%global _o3de_commit_marker .%{shortcommit}
%else
%global _o3de_commit_marker %{nil}
%endif

# Final display values:
#   _o3de_display_version  → PM titlebar      (e.g. "26.05.0-snapshot.246b46f")
#   _o3de_build_version    → Editor splash    (e.g. "2605.0-snapshot.246b46f")
# Both use the same channel + commit suffixes so testers see a coherent
# story; the numeric prefix differs because that's the established
# convention each surface uses (dotted vs compact 4-digit).
%global _o3de_display_version %{engine_cmake_version}%{_o3de_channel}%{_o3de_commit_marker}
%global _o3de_build_version   %{stable_tag}%{_o3de_channel}%{_o3de_commit_marker}

# Auto-detect snapshot mode when only the snapshot tarball is in _sourcedir.
# COPR's pipeline rebuilds the SRPM with `rpmbuild -bs` after upload, which
# evaluates the spec WITHOUT preserving the `--with snapshot` flag passed to
# our local SRPM build, and would otherwise look for the (non-shipped) stable
# tarball and fail. Skip the override if the user passed `--without snapshot`
# explicitly (they want stable mode even if the tarball happens to be there).
# Stable-mode SRPMs ship o3de_<tag>_lfs.tar.gz; snapshot-mode SRPMs ship
# o3de-<commit>.tar.gz; never both — so the file check is unambiguous.
%if %(test -f %{_sourcedir}/o3de-%{snapshot_commit}.tar.gz && echo 1 || echo 0)
%{!?_without_snapshot:%{!?with_snapshot:%global with_snapshot 1}}
%endif

%if %{with snapshot}
%global o3de_source_dir o3de-%{snapshot_commit}
%global o3de_source_sha %{snapshot_sha256}
%else
%if "%{?stable_from_commit}" != ""
%global o3de_source_dir o3de-%{stable_from_commit}
%global o3de_source_sha %{stable_from_sha256}
%else
%global o3de_source_dir o3de
%global o3de_source_sha %{stable_sha256}
%endif
%endif

# Engine base of the source tree. The TIMEBOMB carry-patches (see the patch
# list) are only needed on the 26.05 base. The 26.10 base (stabilization/26100,
# the 2610.x release tarballs cut from it, and development) already has their
# upstream merges, so applying them there fails %%prep. A snapshot is on the
# 26.10 base when development_snapshot is set (o3de-development,
# o3de-experimental and o3de-stabilization all set it); a tagged-release build
# is when stable_tag is 2610 or later, which covers hellaenergy/o3de and
# o3de-testing without a channel bcond. Defined after the auto-detect above
# because COPR's binary build gets snapshot mode from it, not from a bcond.
%if %{with development_snapshot} || (%{without snapshot} && %{o3de_major_tag} >= 2610)
%global o3de_base_2610 1
%else
%global o3de_base_2610 0
%endif

# ── RPM build behavior ───────────────────────────────────────────────────────
# debug_package is suppressed because rpmbuild's debug-symbol extraction
# trips on O3DE's binary layout. A real -debuginfo subpackage is on the
# Fedora-inclusion roadmap (see FEDORA_ROADMAP.md, stage 5).
%global debug_package %{nil}
%global _build_id_links none
%global __jar_repack 0

# Source payload uncompressed: the SRPM mostly carries the already-gzipped
# upstream o3de tarball, so re-compressing wastes CPU for ~zero size gain.
%global _source_payload w0.ufdio
# Binary payload: keep Fedora's default zstd-19. Earlier revisions of this
# spec set w0.ufdio here ("uncompressed, faster on slow disks") but that
# made the binary RPM ~3-4x bigger than necessary — the static .a archives
# and unstripped .so binaries that dominate the payload compress extremely
# well. Trade ~5 minutes of rpmbuild CPU for ~5 GB less for every install.

# DXC is structurally a fork of Clang/LLVM, so its bundled libdxcompiler.so
# links against its own internal libclang-12.so.1 (and transitively libtinfo)
# under Builders/DirectXShaderCompiler/lib/. RPATH resolves them; they never
# need to come from the system. Without this, auto-Requires demands
# libclang-12 (Fedora 44 ships clang 22) and a libtinfo with a versioned
# symbol that doesn't match the system's — `dnf install` fails with
# "nothing provides".
#
# This goes away when Stage 5 of FEDORA_ROADMAP.md ships a license-clean
# DXC rebuilt against system clang. Don't add new entries to this regex
# without checking — most Requires we'd want to drop are real.
%if %{with qt6}
# qt6/dev-branch builds carry FOUR dangling auto-Requires (full 192-cap
# audit against F44 repos, 2026-06-05), all the same upstream disease:
# 3p binaries built on Ubuntu hosts linking host-library sonames Fedora
# never shipped.
# - libQt6Qml.so.6: lupdate (LinguistTools) links it but the qt deploy
#   ships no Qml libraries; lupdate is the only Qml linker in the
#   payload (full NEEDED scan 2026-06-04).
# - libjpeg.so.8 + libtiff.so.5: NO LONGER excluded (2026-10-19). The qt
#   package's imageformat plugins (libqjpeg/libqtiff) link the build host's
#   sonames, which Fedora never shipped. They used to be filtered out here on
#   the reasoning that Qt skips unloadable plugins gracefully, but losing
#   JPEG/TIFF is not harmless: every .jpg texture fails in the Asset
#   Processor and the Project Manager background is missing
#   (o3de/o3de#20213). The plugins are now rebuilt against Fedora's
#   libjpeg-turbo/libtiff (Source72-74), and %%check fails if either old
#   soname is still linked, so the filter is no longer needed.
# - libclang-1X (dev-era DXC moved 12 -> 15): the newer DXC rev links
#   host libclang-15 and, unlike the 26.05 package, does NOT bundle it
#   under Builders/DirectXShaderCompiler/lib/ (only libdxcompiler.so
#   ships). The dxc binary is runtime-broken on Fedora either way;
#   excluding the Require unblocks install, and enabling the
#   system_dxc overlay on the channel is the actual fix for shader
#   bakes. Pattern is 1[0-9] to survive the next DXC clang bump.
%global __requires_exclude ^libclang-1[0-9]\\.so.*|^libtinfo\\.so\\.6.*|^libQt6Qml\\.so\\.6.*
%else
# libclang-1[0-9]: the dev-era DXC moved its internal clang from 12 to
# 15; the version-tolerant pattern keeps the next Sunday dev-channel
# cron installable when its snapshot picks up the new DXC pin.
%global __requires_exclude ^libclang-1[0-9]\\.so.*|^libtinfo\\.so\\.6.*
%endif

# Libraries under the install prefix are private to the engine: binaries
# find them through RPATH, and no other package may depend on them. Before
# 2610.0-143 rpm advertised every one as a system soname (354 provides on
# 2610.0-140), including the bundled Qt, PySide, shiboken, libpython3.10,
# libGLX and libOpenGL. dnf then used the engine to satisfy unrelated
# packages: on 2026-12-14 a fedora:44 container installing cmake pulled
# in the whole o3de2610 for cmake-gui's Qt, and on a Fedora 45 workstation
# dnf counted about 170 installed Qt, KDE and libglvnd packages as needing
# o3de2610. Stop advertising them.
%global __provides_exclude_from ^%{o3de_install_prefix}/.*$
# Without those provides, every require on a library the package ships
# itself must go too, or nothing could satisfy it: engine modules
# (libAzCore.so, libEditorLib.so, ...), and the bundled Qt, whose
# Qt_6_PRIVATE_API symbol version Fedora's Qt does not export. Fedora
# would otherwise also be asked for libpython3.10, libGLX and libOpenGL,
# which the engine loads from its own directory. The set changes between
# snapshots, so %%install writes it as a regex (every SONAME under the
# prefix) and this %%define, unlike %%global, is only expanded when rpm
# generates dependencies, after %%install. Toy-tested 2026-12-15 on rpm
# 4.19 (CS10), 6.0 (F44) and 6.1 (F45).
%global o3de_base_requires_exclude %{__requires_exclude}
%define o3de_private_sonames %{_builddir}/%{o3de_source_dir}/o3de-private-sonames.regex
%define __requires_exclude %{o3de_base_requires_exclude}|%(cat %{o3de_private_sonames} 2>/dev/null || echo '^$')

Name:           %{o3de_pkgname}
%if %{with snapshot}
%if %{with stabilization}
# Stabilization (and experimental, which rides the same stabilization
# source) is the PRE-release branch of the current tag, so its snapshots
# use the tilde (~) pre-release delimiter: 2605.0~<date>git<sha> compares
# LESS than the bare release tag and auto-upgrades to 2605.0-1 once the
# stable release lands. Using `^` here inverted the comparison and blocked
# snapshot-to-stable upgrades (caught 2026-05-28 when dnf refused to
# upgrade from 2605.0^...8e75050 to 2605.0-1).
Version:        %{stable_tag}~%{snapshot_date}git%{shortcommit}
%else
# Development (and qt6 / arbitrary-ref) snapshots are POST-release: they
# track o3de/development after the current tag shipped, heading to the
# next release. They use the caret (^) post-release delimiter so
# 2605.0^<date>git<sha> sorts ABOVE 2605.0-1 and successive dev snapshots
# order monotonically by date. Using ~ here (the pre-release marker, from
# the 2026-05-28 stabilization fix applied too broadly) made every dev
# build sort below the bare tag, so a single legacy ^ build (20260521)
# outranked every newer ~ build in o3de-development and pinned dev users
# to a stale snapshot they could never upgrade past. Caught 2026-07-07;
# see FOLLOW_UPS.md ("Packaging correctness").
Version:        %{stable_tag}^%{snapshot_date}git%{shortcommit}
%endif
%else
Version:        %{stable_tag}
%endif
Release:        143%{?dist}
Summary:        Open 3D Engine — real-time, multi-platform 3D engine

License:        Apache-2.0 OR MIT
URL:            https://o3de.org

%if %{with snapshot}
Source0:        o3de-%{snapshot_commit}.tar.gz
%else
%if "%{?stable_from_commit}" != ""
Source0:        o3de-%{stable_tag}-%{stable_from_commit}.tar.gz
%else
Source0:        https://github.com/o3de/o3de/releases/download/%{stable_tag}/o3de-%{stable_tag}-lfs.tar.gz
%endif
%endif

# Auxiliary sources kept alongside the spec.
Source10:       o3de-launcher.sh
Source11:       o3de.desktop
Source12:       make-snapshot-tarball.sh
Source13:       %{o3de_pkgname}.cdx.json
Source14:       o3de.metainfo.xml
# Standalone Editor entry. Currently NoDisplay=true (commit e112bf6,
# 2026-05-26, "desktop: hide Editor/ME/MC entries"): cold-launching
# Editor outside a project context turned out to have known issues
# vs the Windows installer's all-visible layout. The desktop file
# still ships so WM_CLASS / dock-icon attachment works when Editor
# is launched from inside Project Manager (Edit Project button).
Source15:       o3de-editor.desktop
# Thin wrapper exposing the engine's scripts/o3de.sh CLI on $PATH as
# %%{o3de_pkgname}-cli (versioned binary name; multiple installed majors
# get distinct PATH entries).
Source16:       o3de-cli
# Standalone Material Editor + Material Canvas menu entries. Added
# 2026-05-24 to match Windows where these tools have their own Start menu
# entries.
Source17:       o3de-material-editor.desktop
Source18:       o3de-material-canvas.desktop

# App icons in hicolor sizes. Per-tool series, each extracted from the
# corresponding upstream Windows .ico file (icotool -x). Matches the
# Windows installer's per-app icon assignment so Linux and Windows menus
# look identical:
#   o3de            -> ProjectManager-Icon.ico   (Code/Tools/ProjectManager/Resources/)
#   o3de-editor     -> o3de_editor.ico           (Code/Editor/res/)
#   o3de-material-editor -> MaterialEditor.ico   (Gems/Atom/Tools/MaterialEditor/Code/Source/Platform/Windows/)
#   o3de-material-canvas -> MaterialCanvas.ico   (Gems/Atom/Tools/MaterialCanvas/Code/Source/Platform/Windows/)
#                          (single-resolution upstream; resized to hicolor sizes via imagemagick)
Source20:       o3de-16x16.png
Source21:       o3de-32x32.png
Source22:       o3de-48x48.png
Source23:       o3de-64x64.png
Source24:       o3de-128x128.png
Source25:       o3de-256x256.png
Source50:       o3de-editor-16x16.png
Source51:       o3de-editor-32x32.png
Source52:       o3de-editor-48x48.png
Source53:       o3de-editor-64x64.png
Source54:       o3de-editor-128x128.png
Source55:       o3de-editor-256x256.png
Source56:       o3de-material-editor-16x16.png
Source57:       o3de-material-editor-32x32.png
Source58:       o3de-material-editor-48x48.png
Source59:       o3de-material-editor-64x64.png
Source60:       o3de-material-editor-128x128.png
Source61:       o3de-material-editor-256x256.png
Source62:       o3de-material-canvas-16x16.png
Source63:       o3de-material-canvas-32x32.png
Source64:       o3de-material-canvas-48x48.png
Source65:       o3de-material-canvas-64x64.png
Source66:       o3de-material-canvas-128x128.png
Source67:       o3de-material-canvas-256x256.png

# Changelog body lives in a separate source file (see end of spec for
# %include). Keeps the spec body lean while preserving full changelog
# history in the SRPM. Common Fedora pattern for active downstream
# packaging where Release: bumps are frequent.
Source99:       o3de.changelog

# Patches against the upstream tree (apply with -p1).
#
# TIMEBOMB retirement model (post-26.05.0 release, shipped 2026-05-27):
# seven carry-patches (0001/0002/0004/0005/0007/0008/0012) have upstream
# equivalents that merged to `development` only. Retirement is PER-CHANNEL
# and fires when a channel's engine ref rebases onto the 26.10 base -- i.e.
# stabilization/26100 when it opens, then the 26.10 release tarball -- both
# of which branch from development and so already contain the fix. NOTE:
# stabilization/26050 shipped AS 26.05.0 and is frozen; it will NOT backport
# these dev-only merges, so it is NOT the retirement trigger. Until a channel
# moves to the 26.10 base it keeps the patch (the 26.05.0 tarball lacks all
# seven). The gate is o3de_base_2610 (see its definition): on for
# development_snapshot builds (development, experimental, stabilization) and
# for tagged-release builds once stable_tag is 2610.0 or later, so the stable
# and testing channels retire the seven with the 26.10.0 tarball and a spec at
# stable_tag 2605.x still applies them. References below to "NOT in
# stabilization/26050" are factual provenance, not a wait-on-26050 trigger.
#
# Patch0001 -- merged upstream as o3de/o3de#19748 (in development, NOT in
# stabilization/26050). Active for the 26.05-line channels; gated off on the
# 26.10 base (o3de_base_2610) so it doesn't fail-to-apply against a tree
# that already contains the change. See TIMEBOMB retirement model above.
%if !%{o3de_base_2610}
Patch0001:      0001-clang21-warning-suppressions.patch
%endif
# Patch0002 -- merged upstream as o3de/o3de#19751 (development only).
%if !%{o3de_base_2610}
Patch0002:      0002-manifest-py-engine-path-detection.patch
%endif
Patch0003:      0003-get-python-sh-rpm-venv-fixes.patch
# Patch0004 -- superseded upstream by o3de/o3de#19752 ("LYPython: install from
# sdist when engine is installed (read-only)", merged into development
# 2026-06-09, same cmake/LYPython.cmake read-only-installed-engine fix; #19752's
# no-sdist fallback is our non-editable pip path). Confirmed: applying 0004
# against development tip reports "previously applied" (2026-06-09), so it would
# fail %prep on the development channel. The 26.05-line channels keep it (see
# TIMEBOMB retirement model above); the development channel gates it off.
%if !%{o3de_base_2610}
Patch0004:      0004-lypython-non-editable-pip-for-installed-engine.patch
%endif
# Patch0005 -- merged upstream as o3de/o3de#19750 (development only).
%if !%{o3de_base_2610}
Patch0005:      0005-windowdecorationwrapper-propagate-initial-title.patch
%endif

# Migrate every remaining legacy libtiff typedef use (uint8/uint16/uint32)
# to the standard C99 (`*_t`) names across O3DE's two <tiffio.h> consumers:
#   - Gems/Atom/Asset/ImageProcessingAtom/.../TIFFLoader.cpp (modern Atom)
#   - Code/Editor/Util/ImageTIF.cpp (legacy Editor)
# libtiff 4.5+ marks the legacy typedef as __attribute__((deprecated));
# combined with O3DE's -Werror, every stale use becomes a hard build
# failure. Mechanical type rename; behavior unchanged. Applies
# unconditionally so the source tree stays consistent whether libtiff
# resolves from the upstream CDN bundle or from system tiff-devel.
#
# TIMEBOMB: upstream MERGED PR o3de/o3de#19734 (commit dda736e0,
# 2026-05-08) into `development` but NOT into `stabilization/26050`.
# The 26.05.0 release tarball still has the legacy typedefs. Retires
# per the TIMEBOMB retirement model above -- when a channel rebases onto
# the 26.10 base (stabilization/26100, then the 26.10 tarball), which
# carries #19734 via development. stabilization/26050 shipped and will not
# backport it. Earlier-2026-05-12 retirement attempt was reverted after
# grepping stabilization/26050 still showed 9+33 legacy typedef hits in
# the two target files. See project_branch_alignment_before_retirement.md
# memory note for the gotcha pattern.
%if !%{o3de_base_2610}
Patch0007:      0007-libtiff-c99-typedefs.patch
%endif

# Stage 1 system-library swap patches — each gates one upstream
# ly_associate_package(...) line on a new LY_USE_SYSTEM_<X> cmake var,
# and pairs with a corresponding system Find<X>.cmake (Source30+ below).
#
# Patch0006 conflicts against o3de/development since 2026-03-10 because PR
# o3de/o3de#19365 ("Assimp as FetchPackage") removed the
# `assimp-5.4.3-rev3-linux` ly_associate_package line, which is one of the
# anchored lines Patch0006 expected. Stabilization/26050 still has the
# line, so the patch applies on the 26.05 base only. Gated off on the 26.10
# base (o3de_base_2610), where every channel sets swap_hook and Patch0014
# gates the swaps instead.
%if !%{o3de_base_2610} && %{without swap_hook}
Patch0006:      0006-builtinpackages-gate-mikkelsen-on-system.patch
%endif

# Drop AzCore's redundant `#include <Lua/lobject.h>` in ScriptContext.cpp.
# The only thing it pulls in is the `LUAI_MAXALIGN` macro, which is
# already public Lua API -- defined in `luaconf.h` and used in `lauxlib.h`'s
# `luaL_Buffer`. AzCore already includes <Lua/lualib.h> and <Lua/lauxlib.h>
# in the same extern "C" block, both of which transitively include
# luaconf.h, so LUAI_MAXALIGN is in scope without lobject.h. This is the
# single blocker for system_lua activation on Fedora (Fedora's lua-devel
# only ships the public API headers -- lua.h, lualib.h, lauxlib.h,
# luaconf.h -- never lobject.h, lstate.h, etc.). Behavior-preserving.
# Applies unconditionally -- bundled-Lua builds also benefit (one fewer
# brittle internal-header dependency).
#
# TIMEBOMB: upstream MERGED PR o3de/o3de#19733 (commit 3e715c61,
# 2026-05-08) into `development` but NOT into `stabilization/26050`.
# Same retirement-gating story as Patch0007 -- retires per the TIMEBOMB
# retirement model above when a channel rebases onto the 26.10 base. See
# project_branch_alignment_before_retirement.md memory note.
%if !%{o3de_base_2610}
Patch0008:      0008-azcore-drop-lua-lobject-include.patch
%endif

# Gate poly2tri's bundled fetcher in the PhysX Gem PAL files (PhysX4 + PhysX5,
# Linux x86_64) on `LY_USE_SYSTEM_POLY2TRI`. Pairs with Findpoly2tri-system.cmake
# (Source40). poly2tri's bundle anchor lives in PhysX-Gem-internal PAL files
# rather than the standard `cmake/3rdParty/Platform/Linux/BuiltInPackages…`,
# so this gate ships as its own patch instead of extending Patch0006.
# Engine consumes only the public p2t:: namespace API
# (Gems/PhysX/Core/Code/Editor/PolygonPrismMeshUtils.h triangulates 2D
# polygons for polygon-prism shape colliders); no internal-symbol coupling.
# Fedora's poly2tri-devel ships from Mason Green's BSD-3-Clause original tree —
# license-clean and independent of the bundled fork's attribution issue.
# Applies unconditionally; bundled-poly2tri builds also benefit from a
# uniform LY_USE_SYSTEM_<X> gate convention.
#
# TIMEBOMB: this patch has hunks against BOTH PhysX4 AND PhysX5 PAL_linux.cmake.
# o3de/o3de PR #19726 (PhysX 4 retirement) has now landed in o3de/development
# (verified 2026-05-21: Gems/PhysX/Core/PhysX4/ tree gone). The PhysX4 hunk
# fails-to-apply on dev tip. The 26.05 base still has PhysX4, so the
# patch applies cleanly on the 26.05-line channels. Gated off on the 26.10
# base (o3de_base_2610). Eventual proper fix when a channel rebases onto
# the 26.10 base (stabilization/26100 cut, which inherits the PhysX4
# retirement from development): drop the PhysX4 hunk from this patch and
# regenerate with only PhysX5. See FOLLOW_UPS.md forward-obligation note.
%if !%{o3de_base_2610}
Patch0009:      0009-physx-pal-gate-poly2tri-on-system.patch
%endif

# Lua 5.5 compat patches (0010 + 0011). Gated on system_lua because Lua
# 5.5 is only ever reached via the system swap (the bundled package is
# Lua-5.4.4-rev1, and F44's system Lua is 5.4.8 -- only rawhide's system
# Lua is 5.5). All-bundled builds (development, qt6, stable-without-swap)
# build against 5.4.4 where the 2-arg lua_newstate / LUA_NUMTAGS exist
# natively, so these shims are inert there AND need not apply -- which
# also stops them breaking %%prep when an all-bundled branch (e.g. qt6)
# reworks one of the patched files. See project_lua_5_5_newstate_break.md.
# Not on development or experimental: o3de/o3de#20313 (2026-11-19) made that
# source Lua 5.5-only, so 0010 rejects and 0011 is not needed. Patch0030
# covers Lua 5.4 there.
%if %{with system_lua} && (%{with stabilization} || %{without snapshot})

# Lua 5.5 added a required third parameter to `lua_newstate` (a hash-seed
# randomization parameter). Engine's ScriptContext.cpp:4359 still calls
# the 5.4 two-arg form, which fails compilation on any distro shipping
# Lua 5.5+. Patch wraps the call in a `#if LUA_VERSION_NUM >= 505` guard
# that passes seed=0 on Lua 5.5+ and falls through to the original
# two-arg form on Lua 5.4. Behavior-preserving
# on Lua 5.4 (the #if branch evaluates false) so bundled-Lua builds are
# unaffected. Caught on COPR build 10436540 (o3de-experimental 14-pack
# fedora-rawhide chroot, 2026-05-08); Fedora 44 still ships Lua 5.4.8
# so the issue is rawhide-only at present, but every distro on rawhide's
# Lua 5.5 trajectory (Fedora 45+, Debian unstable, Alpine edge, Arch)
# will hit it.
Patch0010:      0010-azcore-script-lua-5-5-newstate-signature-compat.patch

# Sibling Lua 5.5 compat fix to Patch0010, but in a different file
# (Code/Tools/LuaIDE/Source/LUA/WatchesPanel.cpp). Lua 5.5 dropped the
# LUA_NUMTAGS public macro that 5.4 retained as a deprecation-alias for
# LUA_NUMTYPES; this patch restores the alias on 5.5+ via a one-line
# `#define LUA_NUMTAGS LUA_NUMTYPES` near the lua.h include so the two
# existing call sites compile unchanged. Behavior-preserving on Lua 5.4
# (the #if branch evaluates false and the upstream alias is in scope).
# Caught on COPR build 10437498 (o3de-experimental, fedora-rawhide
# chroot, 2026-05-08); Patch0010 alone wasn't sufficient because the
# LuaIDE compile happens later in the build than ScriptContext.cpp.
# Memory: project_lua_5_5_newstate_break.md.
Patch0011:      0011-luaide-watchespanel-lua-5-5-numtags-compat.patch
%endif

# Patch0012 v2 -- AssetBuilder child-side parent-death watchdog.
#
# Original v1 attempt (2605.0-50) enabled the engine's existing
# m_tetherLifetime mechanism, which uses prctl(PR_SET_PDEATHSIG, SIGTERM)
# on Linux. Built clean but on runtime test every spawned AssetBuilder
# received SIGTERM within ~21 ms of fork: the kernel binds PDEATHSIG to
# the THREAD that called fork(), not the parent PROCESS, and
# BuilderManager forks builders from short-lived TaskWorker threads.
# Documented in detail in project_prctl_pdeathsig_thread_gotcha.md.
#
# v2 (this patch) takes a child-side approach: AssetBuilder's main()
# starts a detached watchdog thread that polls getppid() every 2
# seconds; when the parent PID changes (reparented to PID 1 / systemd-
# user because AP died), the builder _exit(0)'s cleanly. Independent of
# the launching thread's lifetime; ~12 LOC of watchdog + ~5 LOC of
# call-in; POSIX (Linux/Mac) implementation only (Windows port can
# follow).
#
# Original v1 patch file 0012-assetprocessor-tether-resident-builders.patch
# is retained in sources/ as a reference for the failed approach.
# Memory: project_assetbuilder_orphan_lifecycle_bug.md +
# project_prctl_pdeathsig_thread_gotcha.md.
#
# Merged upstream as o3de/o3de#19747 (in development, NOT in stabilization/26050).
%if !%{o3de_base_2610}
Patch0012:      0012-v2-assetbuilder-parent-watchdog.patch
%endif

# Patch0013 -- Stage 1 system_vulkan_validation_layers swap.
# Gates the bundled vulkan-validationlayers ly_associate_package line
# on a new LY_USE_SYSTEM_VULKAN_VALIDATION_LAYERS cmake variable AND
# fixes a companion VK_LAYER_PATH-overwrite bug in
# Gems/Atom/RHI/Vulkan/.../Instance.cpp so that distro-packager-set
# VK_LAYER_PATH (pointing at system loader paths like
# /usr/share/vulkan/explicit_layer.d) is respected. The two changes
# travel together because the cmake gate alone leaves engine code
# clobbering the system VK_LAYER_PATH. Validation layers are
# runtime-only (no headers, no compile-time linkage); Fedora's
# vulkan-validation-layers ships
# /usr/lib64/libVkLayer_khronos_validation.so +
# /usr/share/vulkan/explicit_layer.d/VkLayer_khronos_validation.json.
# Pitched upstream for the convention to land cleanly.
#
# Patch0013's third hunk (against BuiltInPackages_linux_x86_64.cmake)
# hits the same context-drift as Patch0006: o3de/o3de#19365 ("Assimp
# as FetchPackage") shifted line numbers and changed surrounding
# context. Stabilization/26050 still has the original layout, so all
# three hunks apply cleanly there. Gated off on the 26.10 base
# (o3de_base_2610) for the same reason as Patch0006.
%if !%{o3de_base_2610} && %{without swap_hook}
Patch0013:      0013-vulkan-validationlayers-gate-on-system.patch
%endif

# Patch0015 -- swap_hook variant of Patch0013: the two runtime hunks
# (PAL_linux.cmake dependency removal + Instance.cpp VK_LAYER_PATH
# SetEnv flip) WITHOUT the BuiltInPackages associate-gate hunk. That
# hunk's context assumed Patch0006 had already rewritten the file, and
# under the lazy model it is unnecessary anyway: ly_associate_package
# only registers, and with the reference removed the resolver never
# fires for it. See the patch header.
# Applies at fuzz 0 on the 26.10 base too (stabilization/26100 701b503c and
# development 2462b90, 2026-10-21). It is not one of the upstream-merged
# carry-patches; gating it off with them left every 26.10 channel shipping
# the bundled libVkLayer_khronos_validation.so 1.2.198 next to its
# Requires: vulkan-validation-layers.
%if %{with swap_hook}
Patch0015:      0015-vulkan-validationlayers-system-runtime-hunks.patch
%endif

# Patch0014 -- the central system-swap download hook (prototype). One
# guard inside ly_download_associated_package() replaces Patch0006's
# per-line gating; the trailing find_package at every call site then
# resolves our Find<X>.cmake shims. See the patch header for the call
# site sweep and the Imath multi-target note. Applied only with the
# swap_hook bcond (o3de-experimental validation builds). Also applied under
# system_qt6: the Qt6 swap relies on this hook to skip the bundled-Qt download
# (LY_USE_SYSTEM_QT) since Qt is not gated by the per-line Patch0006.
%if %{with swap_hook} || %{with system_qt6}
Patch0014:      0014-3rdpartypackages-system-swap-download-hook.patch
%endif

# Patch0016 -- define TIFF_DISABLE_DEPRECATED before <tiffio.h> in the
# three consumer TUs. Modern libtiff (4.5+) still emits its legacy
# non-prefixed typedefs by default and the int64/uint64 pair collides
# with CryCommon/BaseTypes.h (long long vs long on LP64), the conflict
# that parked system_tiff at -17 (2026-05-03). The guard removes the
# tiff side of the collision; CryCommon stays untouched, which
# sidesteps the Cry_ValidNumber.h ordering trap that killed the
# Option A narrow-guard at -27. Safe because every tiffio.h consumer
# is already on the C99 names (Patch0007 / upstream o3de/o3de#19734
# migrated two; FrameCaptureSystemComponent.cpp was born clean,
# verified on pin 8e75050 and dev tip 2026-06-04). Generated against
# the pin with Patch0007 applied (ordering dependency, applies after
# 0007). Gated on system_tiff.
# Merged upstream as o3de/o3de#19825 (development, 2026-06-06, 32df480a),
# so the 26.10 base already defines the macro in all three TUs and this
# patch rejects there (all three hunks FAILED against 701b503c,
# 2026-10-21). Gated off on the 26.10 base (o3de_base_2610) like the
# other upstream-merged carry-patches.
%if %{with system_tiff} && !%{o3de_base_2610}
Patch0016:      0016-tiff-disable-deprecated-typedefs.patch
%endif

# Patch0017 -- under the system_qt6 swap, skip the LmbrCentral lrelease
# rpath-patch (RPathChange $ORIGIN/../lib -> $ORIGIN). The deployed lrelease
# is Fedora's qt6-qttools binary, which has no rpath and finds Qt via
# /usr/lib64, so the rewrite is unnecessary and fatally fails file(RPATH_CHANGE)
# (no OLD_RPATH to match). lrelease is still deployed via lrelease_files.
# Caught on the first system_qt6 build (COPR 10856557). system_qt6-only.
%if %{with system_qt6}
Patch0017:      0017-lmbrcentral-lrelease-skip-rpath-under-system-qt.patch
%endif

# Patch0018 -- drop a pessimizing std::move on QDir::entryInfoList()'s
# temporary in Editor/FileChangeMonitor.cpp that Fedora's clang rejects under
# -Werror,-Wpessimizing-move (o3de's Ubuntu CI clang does not flag it). NOT
# Qt-version-specific -- it blocks ANY 26100/dev-tip-sourced Fedora build
# (bundled or system Qt6), so it is gated on development_snapshot (the dev-tip
# marker), which also unbreaks the 26100 stabilization channel and the next
# o3de-development refresh. Upstream-worthy (clang-strictness family, cf.
# Patch0001/#19748). Caught on system_qt6 build COPR 10856906.
# Restricted to the stabilization channel 2026-10-06: o3de/o3de#20085 (the
# Qt 6.11.2 bump) removed the same std::move on development, so the hunk no
# longer applies there and failed %%prep on four weekly o3de-development builds
# (COPR 10981338 through 11073408). stabilization/26100 still has the std::move,
# and so do the 2610.x release tarballs cut from it, so tagged-release builds
# of the 26.10 line (hellaenergy/o3de, o3de-testing) apply it too. The
# o3de_major_tag check keeps it off later lines, which branch from a
# development that already has #20085.
# Retire entirely if #20085 is ever cherry-picked to stabilization.
%if %{o3de_major_tag} == 2610 && ((%{with development_snapshot} && %{with stabilization}) || %{without snapshot})
Patch0018:      0018-editor-filechangemonitor-drop-pessimizing-move.patch
%endif

# Patch0019 -- companion to Patch0017. Skips the SECOND lrelease rpath-change,
# the %%install-time ly_copy in Install_linux.cmake (Patch0017 covered the
# POST_BUILD one). Same reason: system lrelease has no rpath, so
# file(RPATH_CHANGE $ORIGIN) fatally errors at %%install and $ORIGIN would
# misdirect the loader off /usr/lib64. Caught on COPR 10858337 at %%install
# after profile + monolithic both linked green against system Qt 6.11.1.
%if %{with system_qt6}
Patch0019:      0019-install-linux-lycopy-skip-lrelease-rpath-system-qt.patch
%endif

# Patch0020 -- rawhide's clang (a major version ahead of Fedora 44/45 + CS10)
# promotes several warnings to errors that o3de's -Werror makes fatal, while the
# stable Fedora / CS10 clang do not emit them. Two seen so far: -Wunused-template
# (unused has_max_size_test / has_get_max_size_test in AzCore allocator_traits.h)
# and -Wunused-but-set-global (g_splashScreenState in CryEdit.cpp). Extends the
# same -Wno-error= block upstream merged as #19748 (Patch0001 family). Ungated
# 2026-10-01 (dropped the development_snapshot guard) so it also covers the
# non-dev-snapshot channels that build a pre-#19748 source: it anchors on the
# deprecated-volatile / character-conversion lines, byte-identical whether
# supplied by the in-tree #19748 block (dev-tip refs) or by Patch0001 (applied
# first by numeric order on non-dev-snapshot builds; verified fuzz=0 on the
# 26050 source). A 26.10.0 RELEASE build is non-dev-snapshot but its source
# already HAS #19748; o3de_base_2610 gates Patch0001 and the rest of the
# TIMEBOMB set off there, so 0020 meets the in-tree block as it does on the
# stabilization channel. Iterated over
# rawhide builds COPR 10979851 / 10984620 (2026-09-12); green on all four chroots
# in 11045355. Upstream-worthy (extension of #19748).
Patch0020:      0020-clang-demote-newer-werror-promotions.patch

# 0021: the engine's Wayland Vulkan surface path does not compile since
# o3de/o3de#17169 (2026-07-13) removed the AssertSuccess() helper: the XCB
# branch of WSISurface_Linux.cpp was converted to VK_RESULT_ASSERT, the call
# inside the PAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND block was missed, and
# upstream's default builds never compile that block. One-line fix, same macro
# as the XCB branch. Only relevant to (and only applied under) --with wayland;
# every shipping channel builds XCB-only and is unaffected. Caught on COPR
# 11095016 (o3de-experimental, 2026-10-08). Still broken on the
# stabilization/26100 and development tips of 2026-10-08; retire when the
# upstream fix reaches the ref we build.
%if %{with wayland} && %{without wayland_ui}
Patch0021:      0021-vulkan-wayland-surface-use-vk-result-assert.patch
%endif

# Editor UI fixes for native Wayland and XWayland, see the wayland_ui bcond.
# One squashed diff of the local `wayland-clean` branch (16 commits), rebased
# 2026-10-19 onto o3de/o3de development 74006f539d as branch
# wayland-clean-on-74006f5 (one include conflict with #20175). The base
# already contains the Patch0021
# fix (o3de/o3de#20204), which is why 0021 is skipped when this is on. Retire
# piece by piece as the changes are proposed and merged upstream.
%if %{with wayland_ui}
Patch0022:      0022-wayland-xwayland-editor-ui-fixes.patch
%endif

# Patch0023 -- expat 2.9.0 (Fedora rawhide, 2026-10) deprecates
# XML_GetCurrentLineNumber() in favor of XML_GetCurrentLineNumber64(), and
# CrySystem's xml.cpp calls it three times under -Werror: rawhide failed
# %%build on stabilization 2610.0-120 (COPR 11182169). The patch picks the
# 64-bit call when the expat headers are 2.9 or newer and keeps the old call
# otherwise (bundled expat, CS10's 2.7.3). Applies at fuzz 0 on
# stabilization/26100 (701b503c). Upstream-worthy.
#
# Patch0025 -- development counterpart. o3de/o3de#20170 (development
# 2026-11-02) moved expat 2.9.0 in-tree and calls XML_GetCurrentLineNumber64()
# unconditionally, so Patch0023 no longer applies there, and the call does not
# exist before expat 2.9 (CS10 has 2.7.3: "implicit declaration", checked
# 2026-11-03). Patch0025 maps it to the old call for expat < 2.9. Applies at
# fuzz 0 on development cc96e3856e. Upstream-worthy (any system expat < 2.9).
# Gated like Patch0024: the development and experimental channels build the
# development tip.
%if %{with stabilization} || %{without snapshot}
Patch0023:      0023-crysystem-expat-2-9-line-number-64.patch
%else
Patch0025:      0025-crysystem-expat-pre-2-9-line-number-64.patch
%endif

# Patch0024 -- Maestro fills file-scope AZStd tables (the node parameter
# lists and the post-FX descriptions) that nothing empties. In a monolithic
# build the exit handlers free them after the SystemAllocator, so an
# exported release game aborts on quit with "pure virtual method called"
# (o3de-development 2610.0-126, 2026-10-22). The patch releases them in
# ~CMovieSystem(), which runs while the allocators are still alive. Releasing
# them early is harmless in shared-module builds. Applies at fuzz 0 on
# stabilization/26100 (bb8f04e2) and 2605.0.
# Merged upstream as o3de/o3de#20232 (development 106242cbde, 2026-10-26), so
# development already carries the change and the hunk no longer applies there.
# Applied only on the stabilization channel and tagged-release builds; the
# development and experimental channels build the development tip.
# Retire entirely once #20232 reaches stabilization/26100 or a release tag.
%if %{with stabilization} || %{without snapshot}
Patch0024:      0024-maestro-release-node-tables-before-allocator-teardown.patch
%endif

# Patch0026 -- SimdMathCommon_sse.inl calls _mm_fmadd_ps() when __FMA__ is
# defined, but MathTypes_Linux.h includes only the SSE headers; the FMA
# intrinsics come from <immintrin.h>. CentOS Stream 10's clang 23.1.3
# package (2026-10-28) adds -march=x86-64-v3 to its /etc/clang config
# (22.1.8's had none), so __FMA__ is set even with -msse4.1 and AzCore
# math fails to compile ("use of undeclared identifier
# '_mm_fmadd_ps'"): seen in a project build against the dev 135 SDK on CS10
# (2026-11-20); COPR CS10 build roots moved from clang 22.1.8 to 23.1.3 the
# same week. The installed header is what projects compile against, so the
# fix also reaches user project builds. The engine's own EL10 build is kept
# at the x86-64 baseline in %%build (O3DE_EXTRA_C(XX)_FLAGS). Applies
# at fuzz 0 on
# stabilization/26100 (a8185e4f) and development (f9cf6109); every channel.
# Upstream-worthy.
Patch0026:      0026-azcore-include-immintrin-for-fma.patch

# Patch0027 -- the Editor wraps its main window in WindowDecorationWrapper
# with O3DE's own title bar on every platform but macOS. On Linux that makes
# Qt ask the X11 window manager for no decorations (_MOTIF_WM_HINTS
# decorations 0), so there is no resize border. O3DE's own Linux resize
# handling is 4-pixel title bar strips (the 12-pixel border handler is
# Windows-only); under XWayland only the status bar's size grip resized the
# window (development 241c78b806, 2026-10-15). On GNOME under XWayland the
# main window could not be resized from its edges (2610.0-135, 2026-11-20),
# and title bar drags never reach the window manager (no tile-snap,
# o3de/o3de#19820). Same behaviour expected from upstream's .deb (same
# source, XCB build, xcb forced by CryEdit.cpp). The patch takes the macOS
# branch (OptionDisabled) on Linux too: the window manager draws the title
# bar and border. Edge resize and tiling checked hands-on on a 2610.0-135
# install with the patched libEditorLib.so (2026-11-20). Applies at fuzz 0
# on 2610.0 (a8185e4f/b6122815); same block on development (83b321db).
# A fix for the shipped 26.10.0, so it applies in stable mode (o3de-testing
# soak, then hellaenergy/o3de, 2610.0-139) and on the stabilization
# channel (since 138); development and experimental skip it until
# upstream o3de/o3de#20325 lands.
%if %{with stabilization} || %{without snapshot}
Patch0027:      0027-editor-native-window-decorations-on-linux.patch
%endif

# Patch0028 -- Lua 5.5 runtime compat. Patch0010/0011 only make the engine
# compile against Lua 5.5. On 5.5 LUA_RIDX_LAST is 3 (was 2) while luaL_ref
# still starts at 4, so AzCore's fixed registry slots (LUA_RIDX_LAST + 2..6)
# are one too high: "Table reference should match 5 but is instead 4!" at
# startup, and every Script Canvas graph crashes the Editor in game mode
# (FromNativeContext gets NULL; GetBoundContext+14 from
# ExecutionStateHandler::Execute, F45 2610.0-138, coredump 2026-11-24; the
# same graph runs on F44 with Lua 5.4.8). Also LUA_GCSTEP in bytes and
# size-0 lua_dump writer calls. Mirrors upstream o3de/o3de#20313 (Lua 5.5.1
# on development, 2026-11-19), guarded on LUA_VERSION_NUM >= 505 so Lua 5.4
# builds (F44, CS10, bundled) are unchanged. Reached only through
# system_lua (F45, rawhide). Same 26.10 channels as Patch0027; development
# picks it up from upstream once its pin includes #20313.
%if %{with system_lua} && (%{with stabilization} || %{without snapshot})
Patch0028:      0028-azcore-script-lua-5-5-runtime-compat.patch
%endif

# Patch0029 -- SQLiteConnection::Open asserts the SQLite library equals the
# headers exactly. With system_sqlite the distribution updates the library
# on its own schedule: F45 went from 3.53.4 (138 build) to 3.54.1 on
# 2026-11-18 and the Asset Processor shows a "Startup Errors" dialog. SQLite
# 3 is backward compatible, so require library >= headers. Same 26.10
# channels as Patch0027.
%if %{with system_sqlite} && (%{with stabilization} || %{without snapshot})
Patch0029:      0029-aztoolsframework-sqlite-accept-newer-system-library.patch
%endif

# Patch0030 -- the reverse of 0010 + 0028. Since o3de/o3de#20313 (Lua 5.5.1,
# 2026-11-19) the development source only supports Lua 5.5: three-argument
# lua_newstate with luaL_makeseed, fixed registry slots from
# LUA_RIDX_LAST + 1 (the luaL_ref free list on 5.4), LUA_GCSTEP in bytes.
# With system_lua, F44 and CS10 build against Lua 5.4. Guarded on
# LUA_VERSION_NUM, so Lua 5.5 builds (F45, rawhide) are unchanged.
%if %{with system_lua} && %{with snapshot} && %{without stabilization}
Patch0030:      0030-azcore-script-lua-5-4-compat-for-development.patch
%endif

# Stage 1 system-library find modules. Copied into cmake/3rdParty/
# during %%prep when the matching `--with system_<lib>` is enabled.
# Most Stage 1 swaps don't need a custom find module (cmake ships
# stock ones for ZLIB / Freetype / PNG / TIFF / Lua, so Patch0006's
# else-branch directly calls find_package and aliases the result).
# These two are exceptions:
#   - Findmikkelsen-system.cmake — mikkelsen has no cmake-stock find
#     module; the shim locates system mikktspace and bridges the
#     <mikkelsen/mikktspace.h> include path.
#   - Findexpat-system.cmake — case-bridging. Some bundled find files
#     (notably openimageio-opencolorio's FindOpenColorIO.cmake) call
#     find_package(expat) lowercase, which won't find cmake's stock
#     uppercase FindEXPAT.cmake on a case-sensitive filesystem. The
#     shim is named Findexpat.cmake and delegates to FindEXPAT.
Source30:       Findmikkelsen-system.cmake
Source31:       Findexpat-system.cmake
Source32:       FindZLIB-system.cmake
Source33:       FindFreetype-system.cmake
Source34:       FindPNG-system.cmake
Source35:       FindTIFF-system.cmake
Source36:       FindLua-system.cmake
Source37:       Findlz4-system.cmake
Source38:       FindOpenEXR-system.cmake
Source39:       FindImath-system.cmake
Source40:       Findpoly2tri-system.cmake
Source41:       FindSQLite-system.cmake
Source42:       Findlibsamplerate-system.cmake
Source43:       Findassimp-system.cmake
Source44:       Findmcpp-system.cmake
Source45:       FindGoogleBenchmark-system.cmake
Source46:       FindRapidXML-system.cmake
Source47:       FindRapidJSON-system.cmake
Source48:       Findxxhash-system.cmake
Source49:       Findcityhash-system.cmake
# development only: replaces the in-tree
# Code/3rdParty/{rapidjson,xxhash,cityhash,mikktspace} providers, and from
# 2610.0-132 {zlib,lua,png,freetype,lz4,mcpp,libsamplerate}, which since
# o3de/o3de#20097 win over the Find shims above (see the file header).
# Copied at %%prep only where the provider file exists.
Source77:       fetchcontent-provider-system.cmake
# System Qt6 swap shim (copied to cmake/3rdParty/FindQt.cmake at %%prep).
Source70:       FindQt6-system.cmake
Source71:       sqlite-fetchcontent-system.cmake
# Qt's own jpeg/tiff image-format plugin sources, at the bundled Qt's version.
# The bundled qt package's libqjpeg.so/libqtiff.so link the Ubuntu build
# host's libjpeg.so.8/libtiff.so.5, so on Fedora Qt cannot read JPEG or TIFF
# (.jpg textures fail in the Asset Processor; o3de/o3de#20213). Source74
# rebuilds the two plugins against Fedora's libjpeg-turbo and libtiff. Only
# used by bundled-Qt6 builds; retire with system Qt6 or an upstream Qt package
# built with FEATURE_system_jpeg/FEATURE_system_tiff OFF.
# One tarball pair per bundled Qt version a channel can pin: stabilization/26100
# bundles qt-6.10.2-rev8 (Source72/73). Development bundled qt-6.11.2-rev1
# from o3de/o3de#20085 (Source75/76) until o3de/o3de#20260 (2026-11-16) moved
# it to qt-6.12.0-rev4, whose plugins link no libjpeg/libtiff, so Source74
# skips the rebuild there. Both pairs stay declared because COPR re-runs
# rpmbuild -bs without our bconds; %%build picks the pair that matches the
# unpacked package. Drop the 6.11.2 pair once no dev snapshot pin bundles it.
%if %{with qt6} && %{without system_qt6}
Source72:       https://download.qt.io/official_releases/qt/6.10/6.10.2/submodules/qtbase-everywhere-src-6.10.2.tar.xz
Source73:       https://download.qt.io/official_releases/qt/6.10/6.10.2/submodules/qtimageformats-everywhere-src-6.10.2.tar.xz
Source74:       rebuild-qt-imageformats.sh
Source75:       https://download.qt.io/official_releases/qt/6.11/6.11.2/submodules/qtbase-everywhere-src-6.11.2.tar.xz
Source76:       https://download.qt.io/official_releases/qt/6.11/6.11.2/submodules/qtimageformats-everywhere-src-6.11.2.tar.xz
%endif

# Pre-built O3DE 3rdParty bundles — declare a Source10x and a matching
# bcond above, then add an extract line in %%prep. Templates:
#Source101:      physx-5.1.1-rev1-linux.tar.xz
#Source102:      openexr-3.2.4-rev1-linux.tar.xz

ExclusiveArch:  x86_64 aarch64

# ── Build dependencies ───────────────────────────────────────────────────────
# O3DE bundles its own Qt 5.15-rev9, OpenSSL, zlib, freetype, OpenEXR,
# Python 3.10, etc. from its package CDN — those are NOT system BRs even
# though the engine's auto-Requires picks up the bundled libQt5*.so.5,
# libpython3.10.so.1.0, etc. (resolved internally via Provides:).
BuildRequires:  cmake
BuildRequires:  ninja-build
# Clang is the validated toolchain. Patch0001 specifically targets
# clang 21+ warnings-as-errors, and the engine's bundled FetchContent
# subprojects (libogg's CheckSizes etc.) have been observed to break
# under GCC's stricter Fedora hardening defaults. CC/CXX are forced to
# clang in %%build below to match. gcc-c++ stays in BR because some
# host-build tools (ispc, pre-built shaders) still expect a GCC stub.
BuildRequires:  clang
BuildRequires:  gcc-c++
BuildRequires:  git
BuildRequires:  python3-devel
# `python3 setup.py sdist` (used in %%build to pre-build the three Python
# packages O3DE would otherwise pip-install editable into the read-only
# engine root — see Patch0004) requires setuptools at host build time.
# Local Fedora pulls it transitively via the workstation Python stack;
# COPR mock chroots are minimal and only install explicit BuildRequires.
# pip + wheel are defensive — newer setuptools sometimes invokes them
# via the PEP 517 build path even for `setup.py sdist`.
BuildRequires:  python3-setuptools
BuildRequires:  python3-pip
BuildRequires:  python3-wheel
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib

# Graphics / windowing — system OpenGL + X11/XCB stack the bundled Qt
# links against at runtime.
BuildRequires:  pkgconfig(gl)
BuildRequires:  pkgconfig(glu)
BuildRequires:  pkgconfig(x11)
BuildRequires:  pkgconfig(xcb)
BuildRequires:  libXcursor-devel
BuildRequires:  libXi-devel
BuildRequires:  libXinerama-devel
BuildRequires:  libXrandr-devel
BuildRequires:  xcb-util-devel
BuildRequires:  xcb-util-image-devel
BuildRequires:  xcb-util-keysyms-devel
BuildRequires:  xcb-util-renderutil-devel
BuildRequires:  xcb-util-wm-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  libxkbcommon-x11-devel

# D-Bus: the bundled Qt6's libQt6DBus.so.6 carries versioned references to
# libdbus-1 (@LIBDBUS_1_3) and must resolve them at link time. Fedora's
# minimal mock buildroot does not pull libdbus in by default, so the link
# fails ("undefined reference to dbus_*"); o3de's own Ubuntu CI passes only
# because its base image already has libdbus present. Gated on the qt6
# bcond so the Qt5 channels do not pull it. patchelf is used by the qt6
# %%install rpath cleanup below. Caught on the first qt6 test builds
# (o3de-development-qt6 builds 10541804 + 10549660, 2026-06-02).
%if %{with qt6}
BuildRequires:  dbus-devel
BuildRequires:  patchelf
%endif

# System Qt6 swap build deps. qt6-qtbase-devel covers Core/Gui/Widgets/Network/
# Concurrent/Xml/Test/OpenGL/OpenGLWidgets/DBus + the moc/uic/rcc host tools;
# qt6-qtbase-private-devel the GuiPrivate module; qt6-qtsvg-devel Svg/SvgWidgets;
# qt6-qttools-devel the LinguistTools config + lrelease/lupdate.
%if %{with system_qt6}
BuildRequires:  qt6-qtbase-devel
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qttools-devel
%endif

# Wayland dev stack. Two independent consumers pull it in:
#   1. --with wayland: the engine's native wayland window manager. At
#      configure the engine runs wayland-scanner over wayland-protocols .xml
#      (xdg-shell, xdg-decoration, cursor-shape, tablet-v2,
#      pointer-constraints, relative-pointer) and links wayland-client,
#      wayland-cursor, xkbcommon. See platform_nativeui_linux.cmake's
#      PAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND block.
#   2. --with qt6: qt-6.10.2-rev8 (o3de/3p-package-source#385) makes
#      "WaylandClient" a REQUIRED Qt component in FindQt.cmake, whose config
#      pulls a third-party find_package(Wayland) needing
#      Wayland::Client/Server/Cursor/Egl. So the wayland dev stack is a
#      build-time need for every qt6 build even when the engine's own wayland
#      windowing is off. Caught 2026-07-09: the first rev8 dev build failed
#      cmake configure with 'Failed to find required Qt component
#      "WaylandClient"'; rev6 did not require it.
# wayland-devel supplies the scanner + client/server/cursor/egl libs,
# wayland-protocols-devel the protocol .xml pkgdatadir, libxkbcommon-devel
# the xkbcommon target.
%if %{with wayland} || %{with qt6}
BuildRequires:  wayland-devel
BuildRequires:  wayland-protocols-devel
BuildRequires:  libxkbcommon-devel
%endif

# System libs — validated against auto-Requires from the built binaries.
BuildRequires:  pkgconfig(fontconfig)
BuildRequires:  pkgconfig(libunwind)
BuildRequires:  pkgconfig(libzstd)

# libatomic dev symlink. F44+rawhide ship the `libatomic.so` symlink
# inside the base `libatomic` (or `libatomic-static`) package and the
# linker finds it automatically. CS10 with the gcc-toolset-15 SCL puts
# its SCL-prefixed linker on the build path, and the SCL's linker can't
# resolve `-latomic` from the base CS10 install -- the symlink under
# /opt/rh/gcc-toolset-15/root/usr/lib64/libatomic.so isn't shipped by
# the SCL's runtime package. Pulling the SCL's -libatomic-devel pulls
# in the missing symlink. Gated on %%{?rhel} so we don't add the
# package to Fedora chroots that don't need it (or have it named
# differently).
# Reference: COPR build 10447331 CS10 chroot, first time CS10 got past
# dnf-builddep -- failed at libAzCore.so link step with
# "ld: cannot find -latomic". See
# project_cs10_engine_build_blockers.md, blocker #5.
%if 0%{?rhel}
BuildRequires:  gcc-toolset-15-libatomic-devel
%endif

# Vulkan — engine dlopen()s the loader, but headers/loader-devel are
# needed at configure time for find_package(Vulkan).
BuildRequires:  vulkan-headers
BuildRequires:  vulkan-loader-devel

# Stage 1 system-library swaps — only pulled in when the matching
# bcond is enabled (--with system_<lib>). Most live in Fedora proper
# already (zlib-devel, freetype-devel, libpng-devel, libtiff-devel,
# expat-devel, lua-devel); mikkelsen lives in hellaenergy/o3de-dependencies
# on COPR until it's accepted into Fedora.
%if %{with system_assimp}
BuildRequires:  assimp-devel
%endif
%if %{with system_dxc}
# Stage 2 binary-only dependency: o3de-dxc-spirv from
# hellaenergy/o3de-dependencies COPR (sibling project, auto-enabled
# alongside this one). Ships /usr/bin/dxc, /usr/bin/dxsc,
# /usr/lib64/libdxcompiler.so. The %%install step below symlinks the
# engine's expected runtime paths
# (Builders/DirectXShaderCompiler/{bin/dxc,bin/dxsc,lib/libdxcompiler.so}
# under the install prefix) to the system locations, so the engine's
# asset-build pipeline shells out to the system binary instead of the
# bundled fetch. Dep-package naming (2026-08-14, stable_tag -> 2610.0):
# these o3de2605-<dep> packages carry the SAME 3rdParty versions the 26.10
# engine pins (dxc 1.8.2505.1, mcpp 2.7.2, spirv-cross 1.3.275.0, cityhash
# 1.1), so the o3de2610 engine deliberately SHARES them rather than
# duplicating identical content under an o3de2610- prefix. Per-major dep
# packages (o3de2610-<dep>) become worth building only if a line ever pins
# a different dep version. Memory: project_o3de_3p_versioning_research.md.
BuildRequires:  o3de-dxc-spirv
%endif
%if %{with system_expat}
BuildRequires:  expat-devel
%endif
%if %{with system_freetype}
BuildRequires:  freetype-devel
%endif
%if %{with system_googlebenchmark}
# Stage 1 swap: replace the bundled googlebenchmark-1.7.0-rev1-linux
# tarball fetch with Fedora's google-benchmark-devel (currently 1.9.5 in
# F44). gbench is a build+ship dep of the engine even when our spec sets
# LY_DISABLE_TEST_MODULES=ON: AzTestRunner + AzTest ship unconditionally
# so external gem developers can write benchmarks against them. Per
# project_az_test_runner_architecture.md, this design intent was
# confirmed by Nick_L on PR #19738. Static->shared linkage variance is
# expected; Fedora's package ships only libbenchmark.so (no -static
# subpackage), so AzTestRunner ends up dynamically linked rather than
# having gbench compiled in.
BuildRequires:  google-benchmark-devel
%endif
%if %{with system_libsamplerate}
BuildRequires:  libsamplerate-devel
%endif
%if %{with system_mcpp}
# Stage 2 library-link dependency: o3de-mcpp-az from
# hellaenergy/o3de-dependencies COPR (sibling project, auto-enabled
# alongside this one). Library-link variant of the DXC-class binary-only
# pattern. Ships /usr/lib64/libmcpp.so + /usr/include/mcpp_lib.h via the
# -devel subpackage; the engine #includes <mcpp_lib.h> and links into
# the binary at build time. License-clean rebuild of upstream mcpp 2.7.2
# (BSD-2-Clause, abandonware-class) + o3de/3p-package-source's _az.2
# patch series. Versioned-major naming -- see system_dxc block above.
BuildRequires:  o3de-mcpp-az-devel
%endif
%if %{with system_lua}
BuildRequires:  lua-devel
%endif
%if %{with system_lz4}
BuildRequires:  lz4-devel
%endif
%if %{with system_mikkelsen}
BuildRequires:  mikkelsen-devel
%endif
%if %{with system_openexr}
BuildRequires:  openexr-devel
BuildRequires:  imath-devel
%endif
%if %{with system_png}
BuildRequires:  libpng-devel
%endif
%if %{with system_poly2tri}
BuildRequires:  poly2tri-devel
%endif
%if %{with system_rapidjson}
BuildRequires:  rapidjson-devel
%endif
%if %{with system_rapidxml}
BuildRequires:  rapidxml-devel
%endif
%if %{with system_xxhash}
BuildRequires:  xxhash-devel
%endif
%if %{with system_cityhash}
# Stage 1 swap: replace the bundled cityhash-1.1-multiplatform fetch with
# our license-clean COPR rebuild o3de-cityhash-devel from
# hellaenergy/o3de-dependencies. cityhash is not in Fedora; the rebuild
# tracks upstream google/cityhash at commit f5dc541 (2022-07-19).
BuildRequires:  o3de-cityhash-devel
%endif
%if %{with system_sqlite}
BuildRequires:  sqlite-devel
%endif
%if %{with system_spirvcross}
# Stage 2 binary-only dependency: o3de-spirv-cross from
# hellaenergy/o3de-dependencies COPR (sibling project, auto-enabled
# alongside this one). Ships /usr/bin/spirv-cross. The %%install step
# below symlinks the engine's expected runtime path
# (Builders/SPIRVCross/spirv-cross under the install prefix) to
# /usr/bin/spirv-cross, so the engine's asset-build pipeline shells
# out to the system binary instead of the bundled fetch. Versioned-major
# naming -- see system_dxc block above.
BuildRequires:  o3de-spirv-cross
%endif
%if %{with system_tiff}
BuildRequires:  libtiff-devel
%endif
# Rebuilt Qt jpeg/tiff image-format plugins (Source72-76), bundled-Qt6 builds.
%if %{with qt6} && %{without system_qt6}
BuildRequires:  libjpeg-turbo-devel
%if %{without system_tiff}
BuildRequires:  libtiff-devel
%endif
%endif
%if %{with system_vulkan_validation_layers}
# No BuildRequires -- validation layers are runtime-only (no headers,
# no compile-time linkage). The Patch0013 cmake gate skips the
# bundled package fetcher; the engine never find_packages or
# target_link_libraries against the validation layers (they are
# loader-discovered at runtime). vulkan-validation-layers-devel does
# not exist in Fedora for the same reason.
%endif
%if %{with system_zlib}
BuildRequires:  zlib-devel
%endif

# ── Runtime dependencies ─────────────────────────────────────────────────────
# RPM auto-Requires picks up every actual link target by walking the
# binaries with ldd. Only declare what auto-Requires can't see:
#   - mesa-libGL provides libGL.so.1 / libGLX.so.0 / libOpenGL.so.0 (auto-detected)
#     but we list it explicitly so plain `dnf install o3de` resolves cleanly.
#   - cmake is invoked by /usr/bin/o3de (the launcher wrapper) for engine-id
#     calculation; it's a shell-script dep that auto-Requires won't see.
#   - vulkan-loader provides libvulkan.so.1; the engine dlopen()s it at runtime,
#     so auto-Requires (which scans dynamic linker tables) misses it.
# Everything else (Qt5*, libxcb-*, libxkbcommon, fontconfig, freetype,
# libunwind, libzstd, libatomic, libpython3.10, libpyside2, …) comes
# from auto-Requires walking /opt/o3de/.
Requires:       mesa-libGL
Requires:       vulkan-loader
Requires:       python3
# System Qt6 runtime: qt6-qtbase-gui provides the xcb platform plugin the
# Editor loads at runtime (XCB-forced on the target GPUs); qt6-qtsvg the svg
# icon/imageformat plugins. The remaining Qt runtime libs arrive via the
# auto-Requires on the linked libQt6*.so.6 sonames.
%if %{with system_qt6}
Requires:       qt6-qtbase-gui
Requires:       qt6-qtsvg
%endif
# Bundled Qt6: the package's .so files are installed mode 0644, and rpm's
# ELF dependency generator reads only executable files, so their NEEDED
# entries never become auto-Requires. Checked against dev 2610.0-135
# (2026-11-20): the only one no other binary already pulls in is
# libpcre2-16.so.0 (libQt6Core, also in qt-6.10.2-rev8). Without it,
# installs with weak dependencies off fail to start (seen on rawhide in
# test-installed run 44681463674; F44/F45 got it only through the
# pcre2-devel Recommends).
%if %{with qt6} && %{without system_qt6}
Requires:       pcre2-utf16
%endif
# cmake is Recommends, not Requires: the launcher uses cmake -P to compute
# the engine-path-id (which keys the per-user Python venv). The detection
# chain in sources/o3de-launcher.sh tries (1) system cmake on PATH, (2)
# bundled cmake at <engineRoot>/cmake/runtime/bin/cmake (not currently
# shipped — placeholder for future), (3) graceful degrade with empty
# ENGINE_ID (engine still runs; per-engine venv functionality degrades
# silently). Default install pulls cmake; minimal installs can opt out
# via `dnf install --setopt=install_weak_deps=False`.
Recommends:     cmake

# Project Manager build + tooling the editor shells out to:
#   - ninja-build: the PM 'Build' action (ProjectManager's
#     FindSupportedNinja) and `cmake --build` use the Ninja generator.
#     It was a BuildRequires for the engine build but was missing from
#     the runtime project-build deps, so 'Build' fails on a clean
#     install. Upstream's .deb declares ninja-build for the same reason.
#   - cmake-gui: the PM 'Open CMake GUI' action execs the system
#     cmake-gui binary. On Fedora that is a SEPARATE package from cmake
#     (cmake-gui), so a clean install that has cmake still fails 'Open
#     CMake GUI' with "Failed to start CMake GUI". Community-verified
#     2026-05-29. Upstream's .deb/Snap declare neither cmake-gui nor a
#     Tk runtime, so these tools are broken on a clean Debian/Ubuntu
#     install too (see the upstream-drafts/ note).
#   - xdg-utils: the PM 'Open Project folder' action and the
#     "open build log" / "open export output" links use Qt's
#     QDesktopServices::openUrl, which on Linux shells out to xdg-open
#     (from xdg-utils). Without it those actions silently no-op on a
#     minimal install (no error dialog, just a qDebug). Lower severity
#     than the others but the same missing-tool class.
Recommends:     ninja-build
Recommends:     cmake-gui
Recommends:     xdg-utils

# Gamepad input: AzFramework dlopens libevdev at runtime (LibEVDevWrapper.cpp
# tries libevdev.so, .so.2, .so.1), so the automatic dependency generator never
# sees it. Desktops already have it through libinput; minimal and headless
# installs log "libevdev not found - gamepad support disabled" without it.
Recommends:     libevdev

# ROS 2 Gems (o3de-extras ROS2, ROS2Sensors, ROS2Controllers,
# SimulationInterfaces) build against the packages pulled in by this
# metapackage from the hellaenergy/ros2 COPR (Lyrical). Suggests only: dnf
# does not install it by default, and the ROS 2 COPR is not enabled by the
# O3DE COPRs. The Gems support Lyrical from the 26.10 line on; 26.05 stays on
# Jazzy (hellaenergy/ros2-jazzy), which has no such metapackage. See
# docs/GEMS_WITH_SYSTEM_DEPS.md.
%if %{o3de_major_tag} >= 2610
Suggests:       ros-lyrical-o3de-gem-deps
%endif

# The -devel subpackage ships the static archives (*.a) every project
# build links: libAzGameFramework.a, libAzCore (Object/Static variants),
# libAtomCore.a, libAssetBuilderSDK.a, and the rest of the AzFramework /
# AzNetworking / AssetProcessor.Static surfaces. Any project that runs
# `cmake --build .../GameLauncher` will fail at the ninja link step
# without -devel installed (caught 2026-05-28 by a community report).
# We Recommend rather than Require so the (rare) headless-runtime-only
# use case can still opt out via `--setopt=install_weak_deps=False`.
Recommends:     %{name}-devel = %{version}-%{release}

# Stage 1 system-library runtime side. RPM auto-Requires picks up the
# .so.N dependencies by ldd-walking engine binaries, but listing the
# package names explicitly is clearer for reviewers (and survives if a
# future build statically links and the auto-dep disappears).
%if %{with system_assimp}
Requires:       assimp
%endif
%if %{with system_dxc}
Requires:       o3de-dxc-spirv
%endif
%if %{with system_expat}
Requires:       expat
%endif
%if %{with system_freetype}
Requires:       freetype
%endif
%if %{with system_googlebenchmark}
Requires:       google-benchmark
%endif
%if %{with system_libsamplerate}
Requires:       libsamplerate
%endif
%if %{with system_mcpp}
Requires:       o3de-mcpp-az
%endif
%if %{with system_lua}
Requires:       lua-libs
%endif
%if %{with system_mikkelsen}
Requires:       mikkelsen
%endif
%if %{with system_png}
Requires:       libpng
%endif
%if %{with system_poly2tri}
Requires:       poly2tri
%endif
%if %{with system_sqlite}
Requires:       sqlite-libs
%endif
%if %{with system_spirvcross}
Requires:       o3de-spirv-cross
%endif
%if %{with system_cityhash}
Requires:       o3de-cityhash
%endif
%if %{with system_lz4}
Requires:       lz4-libs
%endif
%if %{with system_openexr}
Requires:       openexr-libs
Requires:       imath
%endif
%if %{with system_tiff}
Requires:       libtiff
%endif
%if %{with system_vulkan_validation_layers}
Requires:       vulkan-validation-layers
%endif
%if %{with system_zlib}
Requires:       zlib
%endif

# Provide the unversioned `o3de` capability so external packages with a
# legacy `Requires: o3de` keep resolving against whichever versioned
# package is installed (o3de2605, o3de2610, …). Each versioned package
# Provides this; dnf's normal capability-resolution picks one. Note: this
# is NOT a meta-package — there is no unversioned `o3de` package to
# `dnf install o3de` against; users must explicitly type `dnf install
# o3de2605` (or whatever major they want).
Provides:       o3de = %{version}-%{release}

# ── Project-build dependencies (weak deps) ───────────────────────────────────
# Surfaced 2026-05-04 by Mike Cromer (O3DE sig-build chair) on a clean
# Fedora 44 install: `dnf install o3de2605` succeeded and Project Manager
# launched, but compiling a user project from source via
# `o3de2605-cli create-project ... && cmake -B build/linux -S .`
# required ~13 additional *-devel packages (the same set we BuildRequires
# for our own engine build, just on the user's side now).
#
# These are Recommends, not Requires, on purpose: a user installing
# o3de2605 just to launch Project Manager and run pre-built games
# doesn't need *-devel headers. dnf installs them by default; users who
# only want runtime can `dnf install --setopt=install_weak_deps=False`.
#
# Note: the %%{name}-devel subpackage (which carries engine static
# archives for native C++ gem development) is a separate concern — it
# does NOT cover these project-build deps. Project-build deps stay as
# Recommends on the main package so they're installed by default for
# typical project authors, regardless of whether they install -devel.
#
# What we're listing — and why each is here:
#   - clang: O3DE projects compile with clang on Linux
#   - mesa-libGL-devel + mesa-libGLU-devel: OpenGL headers
#   - libxcb-devel: XCB (X11 protocol bindings)
#   - xcb-util-*-devel: the XCB util suite Qt's xcb platform plugin
#     pulls in at compile time. We already BuildRequire all five for
#     the engine build; a consumer project that links the same Qt needs
#     the same headers. xcb-util-keysyms-devel was the field-confirmed
#     miss (2026-05-29 alex7900 report: project build failed in a clean
#     Fedora Toolbox until it was installed by hand); the other four are
#     listed alongside it to match the BuildRequires set so the next
#     header isn't a second surprise.
#   - libxkbcommon-devel + libxkbcommon-x11-devel: keyboard layout headers
#   - fontconfig-devel: font config headers
#   - libunwind-devel: stack unwinding headers
#   - libzstd-devel: zstd compression headers
#   - libcurl-devel + pcre2-devel + openssl-devel: O3DE bundles its own
#     copies, but consumer projects often link their own code against
#     these and need system headers (Mike's clean-install findings)
#   - zlib-devel: same — also already a BuildRequires when system_zlib
#     is active, listed here unconditionally for the user-build case
#   - vim-common: provides /usr/bin/xxd, which O3DE's build invokes
#     to embed binary blobs as C arrays
Recommends:     clang
Recommends:     mesa-libGL-devel
Recommends:     mesa-libGLU-devel
Recommends:     libxcb-devel
Recommends:     xcb-util-devel
Recommends:     xcb-util-image-devel
Recommends:     xcb-util-keysyms-devel
Recommends:     xcb-util-renderutil-devel
Recommends:     xcb-util-wm-devel
Recommends:     libxkbcommon-devel
Recommends:     libxkbcommon-x11-devel
Recommends:     fontconfig-devel
Recommends:     libunwind-devel
Recommends:     libzstd-devel
Recommends:     libcurl-devel
Recommends:     pcre2-devel
Recommends:     openssl-devel
Recommends:     zlib-devel
Recommends:     vim-common
# wayland-devel: the bundled qt-6.10.2-rev8 makes WaylandClient a REQUIRED
# Qt component (see the BuildRequires note above), so a project configure
# against this engine fails with 'Failed to find required Qt component
# "WaylandClient"' unless the Wayland client/server/cursor/egl dev files are
# installed. The engine build had it as a BuildRequires but nothing pulled it
# in for consumer projects; field-confirmed 2026-10-19 (Default Project
# configure on a clean Fedora 44 laptop with o3de2610 from stabilization).
# The other system packages the bundled Qt's cmake config asks for (OpenGL,
# xkbcommon) are already in the list above.
%if %{with qt6}
Recommends:     wayland-devel
%endif

# Two of the Project Manager's helper dialogs (Open Export Settings,
# Open Android Project Generator) drive the editor's bundled Python via
# tkinter. (Open CMake GUI is NOT one of them; it execs the system
# cmake-gui binary -- see the cmake-gui Recommends above.)
# That bundled Python's _tkinter is built against Tk 8.6 and is
# DT_NEEDED-linked to libtk8.6.so + libtcl8.6.so. Fedora 44 moved the
# default tk/tcl to 9.x and split the 8.6 runtime into the tk8 / tcl8
# packages, so a clean install no longer has libtk8.6.so and these tools
# fail with "ImportError: libtk8.6.so: cannot open shared object file".
# The bundled Python is fetched per-user by get_python.sh after install,
# so rpm's auto-Requires never scans its _tkinter.so and can't detect
# these; list them explicitly.
#
# Export Settings additionally uses tkinter.tix, which needs the system
# Tix package (tix). tix alone isn't enough: Fedora installs Tix to
# /usr/lib64/tcl/ which the bundled Tcl's auto_path doesn't cover, so the
# launcher also adds that dir to TCLLIBPATH (sources/o3de-launcher.sh).
# Community report 2026-05-29 (adwglds, F44): libtk8.6.so ImportError on
# Android Project Generator; Export Settings stuck on the missing Tix
# package even after installing tix by hand. Both reproduced + verified
# fixed locally against the bundled python 3.10.
# EL10 still ships Tk/Tcl 8.6 as tk/tcl and has no tk8/tcl8 packages; the
# Fedora names there made the documented "dnf install $(rpm -q --recommends
# ...)" command fail with "Unable to find a match: tcl8 tk8" (2026-10-21).
%if 0%{?rhel}
Recommends:     tk
Recommends:     tcl
%else
Recommends:     tk8
Recommends:     tcl8
%endif
Recommends:     tix

# Stage 1 system-library swap activations also expose their *-devel as
# project-build dependencies. When `--with system_<X>` is on, the engine's
# cmake exports point at the system library path, so user projects need
# the matching -devel headers to compile against the engine. Without these,
# user-project cmake configure fails with "find_package(<X>) — Could NOT
# find <X>" or compile-time "fatal error: <header> not found".
#
# Surfaced 2026-05-04 by Mike Cromer for mikkelsen specifically (the
# system-mikkelsen swap was promoted in 10422296; user-project build
# needed mikkelsen-devel that the bundled 3p doesn't satisfy). Same
# logic applies to the other 4 swaps after 10423836 promotes.
%if %{with system_assimp}
Recommends:     assimp-devel
%endif
%if %{with system_expat}
Recommends:     expat-devel
%endif
%if %{with system_freetype}
Recommends:     freetype-devel
%endif
%if %{with system_libsamplerate}
Recommends:     libsamplerate-devel
%endif
%if %{with system_lz4}
Recommends:     lz4-devel
%endif
%if %{with system_mikkelsen}
Recommends:     mikkelsen-devel
%endif
%if %{with system_openexr}
Recommends:     openexr-devel
Recommends:     imath-devel
%endif
%if %{with system_png}
Recommends:     libpng-devel
%endif
%if %{with system_poly2tri}
Recommends:     poly2tri-devel
%endif
%if %{with system_rapidjson}
Recommends:     rapidjson-devel
%endif
%if %{with system_rapidxml}
Recommends:     rapidxml-devel
%endif
%if %{with system_xxhash}
Recommends:     xxhash-devel
%endif
%if %{with system_cityhash}
Recommends:     o3de-cityhash-devel
%endif
%if %{with system_sqlite}
Recommends:     sqlite-devel
%endif
%if %{with system_tiff}
Recommends:     libtiff-devel
%endif
%if %{with system_lua}
Recommends:     lua-devel
%endif
%if %{with system_googlebenchmark}
Recommends:     google-benchmark-devel
%endif
%if %{with system_mcpp}
# Stage 2 library-link swap: end-user cmake-configure of native projects
# needs mcpp_lib.h headers via Findmcpp-system.cmake. The Requires line
# below pulls in libmcpp.so.0 (runtime); this Recommends pulls in the
# headers for project-build use. (dxc + spirvcross are binary shellouts
# -- no header surface for downstream consumers -- so they don't need
# parallel -devel Recommends entries.)
Recommends:     o3de-mcpp-az-devel
%endif

%description
The Open 3D Engine (O3DE) is an Apache-licensed, real-time, multi-platform
3D engine for building AAA games, cinema-quality 3D worlds, and
high-fidelity simulations.

This package ships the profile-config engine binaries, which is what
end-user game development needs. To step through engine code in a
debugger, additionally install %{name}-debug.

%if %{with snapshot}
This build is a development snapshot at commit %{shortcommit} (%{snapshot_date}).
%endif

%package devel
Summary:        Open 3D Engine — static archives for native C++ development
Requires:       %{name}%{?_isa} = %{version}-%{release}
# Project builds against the SDK resolve every system-library swap through
# its Find shim (the SDK records the swap set, see %%install), and a shim
# stops configure when the headers are missing. The main package only
# Recommends these; -devel is what project builds install, so it Requires
# them. Same conditionals as the main package's Recommends, plus zlib-devel
# (Recommended there unconditionally) for the system_zlib shim.
%if %{with system_assimp}
Requires:       assimp-devel
%endif
%if %{with system_expat}
Requires:       expat-devel
%endif
%if %{with system_freetype}
Requires:       freetype-devel
%endif
%if %{with system_libsamplerate}
Requires:       libsamplerate-devel
%endif
%if %{with system_lz4}
Requires:       lz4-devel
%endif
%if %{with system_mikkelsen}
Requires:       mikkelsen-devel
%endif
%if %{with system_openexr}
Requires:       openexr-devel
Requires:       imath-devel
%endif
%if %{with system_png}
Requires:       libpng-devel
%endif
%if %{with system_poly2tri}
Requires:       poly2tri-devel
%endif
%if %{with system_rapidjson}
Requires:       rapidjson-devel
%endif
%if %{with system_rapidxml}
Requires:       rapidxml-devel
%endif
%if %{with system_xxhash}
Requires:       xxhash-devel
%endif
%if %{with system_cityhash}
Requires:       o3de-cityhash-devel
%endif
%if %{with system_sqlite}
Requires:       sqlite-devel
%endif
%if %{with system_tiff}
Requires:       libtiff-devel
%endif
%if %{with system_lua}
Requires:       lua-devel
%endif
%if %{with system_googlebenchmark}
Requires:       google-benchmark-devel
%endif
%if %{with system_mcpp}
Requires:       o3de-mcpp-az-devel
%endif
%if %{with system_zlib}
Requires:       zlib-devel
%endif

%description devel
Static archives (.a) for native C++ development against the Open 3D
Engine. Install this in addition to %{name} when writing native gems
with O3DE-specific APIs that need static linking against engine
internals, or when building the engine's own static-only test
infrastructure.

Building any project (including a new project from Project Manager)
needs this package: every project's game and server launchers link the
static AzGameFramework and Launcher.Static libraries shipped here.
Without it, cmake configure fails with `IMPORTED_LOCATION not found` on
a static-archive path under %{o3de_install_prefix}/lib/. Only running
an already-built project does not need it.

The %{name}-devel package contains:
  - %{o3de_install_prefix}/lib/Linux/profile/Default/*.a — engine static
    archives (~4 GB, 173 files): AzCoreTestCommon, AzGameFramework,
    AzManipulatorTestFramework, AzNetworking, AzTest, RecastNavigation
    helpers, gem builders, etc. Mostly testing/builder targets and
    static-only engine internals.
  - %{o3de_install_prefix}/lib64/ — Recast/Detour bundled static archives
    (~2 MB, from the RecastNavigation gem) plus their pkgconfig files.

Splitting these out roughly halves the on-disk size of %{name} for
runtime-only users, CI test containers, and game distribution servers
where static-link development against the engine isn't needed.

%if %{with debug}
%package debug
Summary:        Open 3D Engine — debug-config binaries
Requires:       %{name}%{?_isa} = %{version}-%{release}

%description debug
Debug-config (-O0 + full debug symbols) binaries for the Open 3D Engine.

These binaries live alongside the profile binaries shipped by the main
%{name} package, under %{o3de_install_prefix}/bin/Linux/debug/. Install
this package when you need to step through engine internals in a
debugger; for plain game development the profile build in %{name} is
sufficient.

Set O3DE_BUILD_CONFIG=debug in the environment, or pass `--build-config
debug` to %{_bindir}/%{name}, to launch the debug engine in place of
profile.
%endif

# ── PREP ─────────────────────────────────────────────────────────────────────
%prep
# Source integrity check before extraction.
echo "%{o3de_source_sha}  %{SOURCE0}" | sha256sum -c -

# Tarball-layout selector (avoid rpm-macro syntax in this comment;
# rpm's parser expands macros inside comments and an earlier draft of
# this block accidentally invoked autosetup via comment text):
#   Snapshot tarballs from make-snapshot-tarball.sh wrap content in
#     a versioned directory (e.g., o3de-<commit>/), so the standard
#     autosetup with -n pointed at that name works.
#   Stable release tarballs starting with 2605.0 ship content directly
#     at the root (no wrapping directory); earlier releases (2510.x
#     and prior) wrapped in o3de/. The -c flag on autosetup creates
#     the named dir and chdirs into it before extraction, which is
#     exactly the shape the 2605.0 tarball expects.
%if %{with snapshot}
%autosetup -n %{o3de_source_dir} -p1
%else
%if "%{?stable_from_commit}" != ""
%autosetup -n %{o3de_source_dir} -p1
%else
%autosetup -c -n %{o3de_source_dir} -p1
%endif
%endif

# Pre-populate LY_3RDPARTY_PATH from bundled 3rdParty source tarballs.
%if %{with thirdparty_physx} || %{with thirdparty_openexr}
mkdir -p %{_builddir}/%{o3de_source_dir}/3rdParty
%endif
%{?with_thirdparty_physx:tar -xf %{SOURCE101} -C %{_builddir}/%{o3de_source_dir}/3rdParty}
%{?with_thirdparty_openexr:tar -xf %{SOURCE102} -C %{_builddir}/%{o3de_source_dir}/3rdParty}

# Stage 1 system-library find modules. Patch0006 already gates the
# upstream ly_associate_package(...) line on LY_USE_SYSTEM_<X>; we
# additionally drop a Find<X>.cmake into cmake/3rdParty/ so that when
# the gate flips, cmake's standard find_package() pathway resolves the
# 3rdParty::<X> target from the system library.
%if %{with system_mikkelsen}
cp %{SOURCE30} cmake/3rdParty/Findmikkelsen.cmake
if [ -f Code/3rdParty/mikktspace/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/mikktspace/CMakeLists.txt
fi
%endif
%if %{with system_qt6}
# Named FindQt.cmake (not FindQt6): the engine calls find_package(Qt ... MODULE).
cp %{SOURCE70} cmake/3rdParty/FindQt.cmake
%endif
%if %{with system_expat}
cp %{SOURCE31} cmake/3rdParty/Findexpat.cmake
# Development builds expat in Code/3rdParty since o3de/o3de#20170
# (2026-11-02), with a Code/3rdParty/Findexpat.cmake that loads it. Same
# treatment as zlib below; stabilization/26100 has neither file.
if [ -f Code/3rdParty/expat/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/expat/CMakeLists.txt
fi
if [ -f Code/3rdParty/Findexpat.cmake ]; then
    cp %{SOURCE31} Code/3rdParty/Findexpat.cmake
fi
%endif
%if %{with system_zlib}
cp %{SOURCE32} cmake/3rdParty/FindZLIB.cmake
# Development builds zlib, freetype and png in Code/3rdParty (o3de/o3de#20167,
# #20169, #20168) and ships Code/3rdParty/Find<X>.cmake modules that load
# those providers. The installer copies them to the SDK's cmake/3rdParty/,
# the path of our system shims, and o3de_find_3rdparty_package prefers them
# in the build, so they get the system shim as well. Conditional on the
# files: stabilization/26100 has neither the providers nor the modules.
if [ -f Code/3rdParty/zlib/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/zlib/CMakeLists.txt
fi
if [ -f Code/3rdParty/FindZLIB.cmake ]; then
    cp %{SOURCE32} Code/3rdParty/FindZLIB.cmake
fi
%endif
%if %{with system_freetype}
cp %{SOURCE33} cmake/3rdParty/FindFreetype.cmake
if [ -f Code/3rdParty/freetype/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/freetype/CMakeLists.txt
fi
if [ -f Code/3rdParty/FindFreetype.cmake ]; then
    cp %{SOURCE33} Code/3rdParty/FindFreetype.cmake
fi
%endif
%if %{with system_png}
cp %{SOURCE34} cmake/3rdParty/FindPNG.cmake
if [ -f Code/3rdParty/png/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/png/CMakeLists.txt
fi
if [ -f Code/3rdParty/FindPNG.cmake ]; then
    cp %{SOURCE34} Code/3rdParty/FindPNG.cmake
fi
%endif
%if %{with system_tiff}
cp %{SOURCE35} cmake/3rdParty/FindTIFF.cmake
%endif
%if %{with system_lua}
cp %{SOURCE36} cmake/3rdParty/FindLua.cmake
if [ -f Code/3rdParty/lua/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/lua/CMakeLists.txt
fi
%endif
%if %{with system_lz4}
cp %{SOURCE37} cmake/3rdParty/Findlz4.cmake
if [ -f Code/3rdParty/lz4/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/lz4/CMakeLists.txt
fi
%endif
%if %{with system_openexr}
cp %{SOURCE38} cmake/3rdParty/FindOpenEXR.cmake
cp %{SOURCE39} cmake/3rdParty/FindImath.cmake
%endif
%if %{with system_poly2tri}
cp %{SOURCE40} cmake/3rdParty/Findpoly2tri.cmake
%endif
%if %{with system_sqlite}
cp %{SOURCE41} cmake/3rdParty/FindSQLite.cmake
# o3de/o3de#20072 (development, 2026-09-05) builds sqlite from the sqlite.org
# amalgamation via o3de_fetch_content (URL only, no git fallback) and links
# 3rdParty::sqlite. Under -DO3DE_FETCHCONTENT_FORCE_GIT=ON (our CS10/CMake 3.31
# workaround, see %%build) that fetch has no path and configure dies; with the
# system swap we must not fetch at all. Replace the subdirectory's CMakeLists
# with a shim that defines 3rdParty::sqlite (+ the SQLite alias) from Fedora's
# sqlite-devel. Conditional on the file: stabilization/26100 predates #20072.
if [ -f Code/3rdParty/sqlite/CMakeLists.txt ]; then
    cp %{SOURCE71} Code/3rdParty/sqlite/CMakeLists.txt
fi
%endif
%if %{with system_libsamplerate}
cp %{SOURCE42} cmake/3rdParty/Findlibsamplerate.cmake
if [ -f Code/3rdParty/libsamplerate/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/libsamplerate/CMakeLists.txt
fi
%endif
%if %{with system_assimp}
cp %{SOURCE43} cmake/3rdParty/Findassimp.cmake
%endif
%if %{with system_mcpp}
cp %{SOURCE44} cmake/3rdParty/Findmcpp.cmake
if [ -f Code/3rdParty/mcpp/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/mcpp/CMakeLists.txt
fi
%endif
%if %{with system_googlebenchmark}
cp %{SOURCE45} cmake/3rdParty/FindGoogleBenchmark.cmake
%endif
%if %{with system_rapidjson}
cp %{SOURCE47} cmake/3rdParty/FindRapidJSON.cmake
if [ -f Code/3rdParty/rapidjson/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/rapidjson/CMakeLists.txt
fi
%endif
%if %{with system_rapidxml}
cp %{SOURCE46} cmake/3rdParty/FindRapidXML.cmake
%endif
%if %{with system_xxhash}
cp %{SOURCE48} cmake/3rdParty/Findxxhash.cmake
if [ -f Code/3rdParty/xxhash/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/xxhash/CMakeLists.txt
fi
%endif
%if %{with system_cityhash}
cp %{SOURCE49} cmake/3rdParty/Findcityhash.cmake
if [ -f Code/3rdParty/cityhash/CMakeLists.txt ]; then
    cp %{SOURCE77} Code/3rdParty/cityhash/CMakeLists.txt
fi
%endif

# Development's zip recipe (o3de/o3de#20287) pins a commit that
# kuba--/zip's rewritten history left off every branch and tag. A normal
# clone does not fetch it, so configure fails under
# O3DE_FETCHCONTENT_FORCE_GIT (found 2026-11-30). 5f680055 is the v0.3.15
# tag with the same git tree (17d3c64a). Only GIT_HASH changes; the URL and
# its hash stay. Does nothing once upstream changes the pin, or on 26.10,
# which has no such recipe.
if [ -f Code/3rdParty/zip/CMakeLists.txt ]; then
    sed -i 's/GIT_HASH "f57d98fbaa774c73de650fde16a9b5f8a92743ea"/GIT_HASH "5f68005531b1505129baa27de2dfbf26c0d4172a"/' \
        Code/3rdParty/zip/CMakeLists.txt
fi

# ── BUILD ────────────────────────────────────────────────────────────────────
%build
mkdir -p build

# O3DE sets its own _FORTIFY_SOURCE / -fstack-protector / -fvisibility etc.
# in cmake/Platform/Common/Configurations_*.cmake. Fedora's CFLAGS bundle
# layers a different set on top and trips the engine's -Werror. LDFLAGS
# pulls in /usr/lib/rpm/redhat/redhat-annobin-cc1 specs which expect a
# GCC plugin that clang doesn't have, breaking cmake compiler-feature
# tests (FindThreads, libogg CheckSizes). Drop all three; O3DE's own
# Configurations_*.cmake supplies the equivalents (RELRO, BIND_NOW,
# stack-protector, _FORTIFY_SOURCE).
unset CFLAGS CXXFLAGS LDFLAGS
# EL10: CentOS Stream 10's clang 23.1.3 package (2026-10-28) adds
# -march=x86-64-v3 to /etc/clang/x86_64-redhat-linux-gnu-clang++.cfg (the
# 22.1.8 config had no -march), so every engine TU gets AVX2/FMA codegen and
# defines __FMA__/__AVX__/__AVX2__/__F16C__. AzCore's Madd() then needs
# <immintrin.h> (Patch0026), and a v3 engine crashes at startup:
# HpAllocator's constructor does a 32-byte vmovdqa into a 16-byte-aligned
# object (stabilization 2610.0-136 on CS10, COPR 11366300, 2026-11-20).
# Build the engine at the x86-64 baseline it had with clang 22.1.8; a later
# -march on the command line overrides the config file's. It must go in
# O3DE_EXTRA_C(XX)_FLAGS: cmake/Platform/Common/Configurations_common.cmake
# replaces CMAKE_C(XX)_FLAGS with those, so CFLAGS/CXXFLAGS from the
# environment are dropped (what 136 did; its CS10 engine was all v3).
# tests/integration-test.sh checks libAzCore for ymm code on EL10. Projects
# built against the SDK still get the config's v3 (Patch0026 covers them).
# Upstream may adopt x86-64-v3 as its baseline (o3de/o3de#19973); revisit then.
%if 0%{?rhel} >= 10
%global _o3de_el10_march -DO3DE_EXTRA_C_FLAGS=-march=x86-64 -DO3DE_EXTRA_CXX_FLAGS=-march=x86-64
%endif

%if %{with debug}
%global _o3de_configs profile;debug
%else
%global _o3de_configs profile
%endif

# FindThreads' compiler feature-tests false-fail when O3DE's bundled qt5
# .prl processing triggers find_package(Threads) re-entry. Force the
# pthread result so configure proceeds.
#
# O3DE_INSTALL_ENGINE_NAME=o3de (NOT %{o3de_pkgname}): the engine.json
# engine_name field is a SEPARATE identity from the RPM package name.
#   - The versioned RPM name (o3de2605) handles dnf's package identity
#     (multi-major install, dnf swap, dnf remove).
#   - engine.json's engine_name is what gem manifests' compatible_engines
#     list matches against. Third-party gems hard-code "o3de" or
#     "o3de-sdk" in their compatible_engines (e.g. WarehouseAssets:
#     ["o3de-sdk>=2.3.0", "o3de>=2.3.0"]). If we set engine_name to
#     "o3de2605", PM rejects every existing third-party gem.
# Setting engine_name=o3de matches upstream's source engine.json, so gems
# work out of the box. Upstream's .deb differs: its installer job passes
# -DO3DE_INSTALL_ENGINE_NAME=o3de-sdk (scripts/build/Platform/Linux/
# build_config.json, 2605.0 and stabilization/26100), and it uses one
# package name for every release, so a new .deb replaces the old one.
# Every o3deNNNN major registers under "o3de" and all of them stay in the
# manifest; a project configures against the newest registered engine its
# project.json accepts (README, "On the manifest").
# O3DE_FETCHCONTENT_FORCE_GIT: upstream o3de/o3de#19622 (merged 2026-07-16)
# switched ~10 3rdParty deps (googletest, assimp, meshoptimizer, Ogg, vorbis,
# miniaudio, v-hacd, RecastNavigation, Manifold, OpenMesh) from git-clone to
# URL-archive FetchContent. The archives are cached named-by-hash with no
# extension, which CMake < 4.0 cannot extract ("Do not know how to extract").
# CS10 ships CMake 3.31.8 and dies at configure (build 10742547); F44/rawhide
# ship CMake 4.x, which sniffs the type by content and succeeds. Upstream's own
# escape hatch (added in the same PR) forces the prior git-clone path for every
# dep at once, matching what built green on all chroots before 2026-07-16.
# Retire when #19622's URL path works on CMake 3.x, or CS10 ships CMake 4.x.
cmake \
    -S . -B build \
    -G "Ninja Multi-Config" \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ \
    -DCMAKE_CONFIGURATION_TYPES="%{_o3de_configs}" \
    -DCMAKE_INSTALL_PREFIX=%{o3de_install_prefix} \
    -DLY_3RDPARTY_PATH=%{_builddir}/%{o3de_source_dir}/3rdParty \
    -DO3DE_INSTALL_ENGINE_NAME=o3de \
    -DO3DE_INSTALL_VERSION_STRING=%{engine_cmake_version} \
    -DO3DE_INSTALL_DISPLAY_VERSION_STRING=%{_o3de_display_version} \
    -DO3DE_INSTALL_BUILD_VERSION='"%{_o3de_build_version}"' \
    -DLY_DISABLE_TEST_MODULES=ON \
    -DLY_STRIP_DEBUG_SYMBOLS=OFF \
    -DO3DE_FETCHCONTENT_FORCE_GIT=ON \
    %{?_o3de_el10_march} \
    -DTHREADS_PREFER_PTHREAD_FLAG=ON \
    -DCMAKE_THREAD_LIBS_INIT=-lpthread \
    -DCMAKE_HAVE_THREADS_LIBRARY=1 \
    -DCMAKE_USE_PTHREADS_INIT=1 \
    -DCMAKE_EXE_LINKER_FLAGS_INIT="-Wl,-z,relro -Wl,-z,now" \
    -DCMAKE_SHARED_LINKER_FLAGS_INIT="-Wl,-z,relro -Wl,-z,now" \
    %{?with_wayland:-DPAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND=ON} \
    %{?with_system_assimp:-DLY_USE_SYSTEM_ASSIMP=ON} \
    %{?with_system_cityhash:-DLY_USE_SYSTEM_CITYHASH=ON} \
    %{?with_system_expat:-DLY_USE_SYSTEM_EXPAT=ON} \
    %{?with_system_freetype:-DLY_USE_SYSTEM_FREETYPE=ON} \
    %{?with_system_googlebenchmark:-DLY_USE_SYSTEM_GOOGLEBENCHMARK=ON} \
    %{?with_system_libsamplerate:-DLY_USE_SYSTEM_LIBSAMPLERATE=ON} \
    %{?with_system_lua:-DLY_USE_SYSTEM_LUA=ON} \
    %{?with_system_lz4:-DLY_USE_SYSTEM_LZ4=ON} \
    %{?with_system_mcpp:-DLY_USE_SYSTEM_MCPP=ON} \
    %{?with_system_mikkelsen:-DLY_USE_SYSTEM_MIKKELSEN=ON} \
    %{?with_system_qt6:-DLY_USE_SYSTEM_QT=ON} \
    %{?with_system_openexr:-DLY_USE_SYSTEM_OPENEXR=ON -DLY_USE_SYSTEM_IMATH=ON} \
    %{?with_system_png:-DLY_USE_SYSTEM_PNG=ON} \
    %{?with_system_poly2tri:-DLY_USE_SYSTEM_POLY2TRI=ON} \
    %{?with_system_rapidjson:-DLY_USE_SYSTEM_RAPIDJSON=ON} \
    %{?with_system_rapidxml:-DLY_USE_SYSTEM_RAPIDXML=ON} \
    %{?with_system_sqlite:-DLY_USE_SYSTEM_SQLITE=ON} \
    %{?with_system_tiff:-DLY_USE_SYSTEM_TIFF=ON} \
    %{?with_system_vulkan_validation_layers:-DLY_USE_SYSTEM_VULKAN_VALIDATION_LAYERS=ON} \
    %{?with_system_xxhash:-DLY_USE_SYSTEM_XXHASH=ON} \
    %{?with_system_zlib:-DLY_USE_SYSTEM_ZLIB=ON}

# googletest is fetched via FetchContent during cmake configure and so
# can't be patched in %%prep. Append our warning suppressions afterwards
# and re-run cmake to regenerate the build files.
gtest_cmake=build/_deps/googletest-src/googletest/CMakeLists.txt
if [ -f "$gtest_cmake" ]; then
    cat >> "$gtest_cmake" <<'EOF'

# clang 21+ compatibility (added by Fedora RPM build).
foreach(_t IN ITEMS gtest gtest_main)
    if(TARGET ${_t})
        target_compile_options(${_t} PRIVATE
            -Wno-error=character-conversion
            -Wno-error=deprecated-volatile)
    endif()
endforeach()
EOF
    cmake -S . -B build
fi

# Cap compile parallelism to avoid OOM. Unity TUs at -O2 can consume
# ~4-6 GB of RAM per concurrent clang process; 16-way parallel on a
# 32 GB RAM box busts memory budget on profile-config compile of
# heavy AZStd-template-laden gems. Heuristic: 1 job per 4 GB of RAM,
# clamped to ncpus. Override on a different host with --define.
%global o3de_build_jobs %(\\
    mem_gb=$(awk '/MemTotal/{printf "%d", $2/1024/1024}' /proc/meminfo); \\
    cpus=%{_smp_build_ncpus}; \\
    by_mem=$((mem_gb / 4)); \\
    [ $by_mem -lt 1 ] && by_mem=1; \\
    [ $by_mem -lt $cpus ] && echo $by_mem || echo $cpus)

cmake --build build --config profile --parallel %{o3de_build_jobs}
%if %{with debug}
cmake --build build --config debug --parallel %{o3de_build_jobs}
%endif

%if %{with monolithic}
# ── MONOLITHIC (release) permutation ─────────────────────────────────────────
# A second, independent configure+build into build-mono/ with
# LY_MONOLITHIC_GAME=ON + release config. This is the game-runtime-only
# permutation (LY_MONOLITHIC_GAME disables host/GUI tools + tests) whose
# static libraries + cmake/Platform/Linux/Monolithic/ConfigurationTypes_*.cmake
# are what `export-project --config release` looks for. Reuses the SAME
# LY_3RDPARTY_PATH so 3rdParty packages are not re-fetched. EXPERIMENT: the
# common flags are duplicated from the profile configure above rather than
# factored out, to keep the proven profile path untouched; DRY it if this
# graduates past o3de-experimental.
cmake \
    -S . -B build-mono \
    -G "Ninja Multi-Config" \
    -DCMAKE_CONFIGURATION_TYPES="release" \
    -DLY_MONOLITHIC_GAME=ON \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ \
    -DCMAKE_INSTALL_PREFIX=%{o3de_install_prefix} \
    -DLY_3RDPARTY_PATH=%{_builddir}/%{o3de_source_dir}/3rdParty \
    -DO3DE_INSTALL_ENGINE_NAME=o3de \
    -DO3DE_INSTALL_VERSION_STRING=%{engine_cmake_version} \
    -DO3DE_INSTALL_DISPLAY_VERSION_STRING=%{_o3de_display_version} \
    -DO3DE_INSTALL_BUILD_VERSION='"%{_o3de_build_version}"' \
    -DLY_DISABLE_TEST_MODULES=ON \
    -DLY_STRIP_DEBUG_SYMBOLS=OFF \
    -DO3DE_FETCHCONTENT_FORCE_GIT=ON \
    %{?_o3de_el10_march} \
    -DTHREADS_PREFER_PTHREAD_FLAG=ON \
    -DCMAKE_THREAD_LIBS_INIT=-lpthread \
    -DCMAKE_HAVE_THREADS_LIBRARY=1 \
    -DCMAKE_USE_PTHREADS_INIT=1 \
    -DCMAKE_EXE_LINKER_FLAGS_INIT="-Wl,-z,relro -Wl,-z,now" \
    -DCMAKE_SHARED_LINKER_FLAGS_INIT="-Wl,-z,relro -Wl,-z,now" \
    %{?with_wayland:-DPAL_TRAIT_LINUX_WINDOW_MANAGER_WAYLAND=ON} \
    %{?with_system_assimp:-DLY_USE_SYSTEM_ASSIMP=ON} \
    %{?with_system_cityhash:-DLY_USE_SYSTEM_CITYHASH=ON} \
    %{?with_system_expat:-DLY_USE_SYSTEM_EXPAT=ON} \
    %{?with_system_freetype:-DLY_USE_SYSTEM_FREETYPE=ON} \
    %{?with_system_googlebenchmark:-DLY_USE_SYSTEM_GOOGLEBENCHMARK=ON} \
    %{?with_system_libsamplerate:-DLY_USE_SYSTEM_LIBSAMPLERATE=ON} \
    %{?with_system_lua:-DLY_USE_SYSTEM_LUA=ON} \
    %{?with_system_lz4:-DLY_USE_SYSTEM_LZ4=ON} \
    %{?with_system_mcpp:-DLY_USE_SYSTEM_MCPP=ON} \
    %{?with_system_mikkelsen:-DLY_USE_SYSTEM_MIKKELSEN=ON} \
    %{?with_system_qt6:-DLY_USE_SYSTEM_QT=ON} \
    %{?with_system_openexr:-DLY_USE_SYSTEM_OPENEXR=ON -DLY_USE_SYSTEM_IMATH=ON} \
    %{?with_system_png:-DLY_USE_SYSTEM_PNG=ON} \
    %{?with_system_poly2tri:-DLY_USE_SYSTEM_POLY2TRI=ON} \
    %{?with_system_rapidjson:-DLY_USE_SYSTEM_RAPIDJSON=ON} \
    %{?with_system_rapidxml:-DLY_USE_SYSTEM_RAPIDXML=ON} \
    %{?with_system_sqlite:-DLY_USE_SYSTEM_SQLITE=ON} \
    %{?with_system_tiff:-DLY_USE_SYSTEM_TIFF=ON} \
    %{?with_system_vulkan_validation_layers:-DLY_USE_SYSTEM_VULKAN_VALIDATION_LAYERS=ON} \
    %{?with_system_xxhash:-DLY_USE_SYSTEM_XXHASH=ON} \
    %{?with_system_zlib:-DLY_USE_SYSTEM_ZLIB=ON}

# Same gtest clang-21 workaround as the profile build, guarded: the
# monolithic permutation disables tests so googletest may not be fetched,
# in which case the [ -f ] guard simply skips this.
gtest_cmake_mono=build-mono/_deps/googletest-src/googletest/CMakeLists.txt
if [ -f "$gtest_cmake_mono" ]; then
    cat >> "$gtest_cmake_mono" <<'EOF'

# clang 21+ compatibility (added by Fedora RPM build).
foreach(_t IN ITEMS gtest gtest_main)
    if(TARGET ${_t})
        target_compile_options(${_t} PRIVATE
            -Wno-error=character-conversion
            -Wno-error=deprecated-volatile)
    endif()
endforeach()
EOF
    cmake -S . -B build-mono
fi

cmake --build build-mono --config release --parallel %{o3de_build_jobs}
%endif

# Build sdists for the Python packages O3DE's LYPython.cmake would
# otherwise try to `pip install -e` from inside the read-only engine
# tree. Patch0004 makes the cmake function prefer dist/<name>-X.Y.Z.tar.gz
# over the source dir when it exists. This avoids pip writing
# .egg-info/ into /opt/o3de/Tools/... at user-project-configure time.
for pkg in scripts/o3de Tools/LyTestTools Tools/RemoteConsole/ly_remote_console; do
    ( cd "$pkg" && %{__python3} setup.py sdist )
done

%if %{with qt6} && %{without system_qt6}
# Rebuild Qt's jpeg/tiff image-format plugins against Fedora's libjpeg-turbo
# and libtiff (see Source72-76). The bundled Qt package was unpacked into
# LY_3RDPARTY_PATH by the configure step above; use the source pair that
# matches its version (the script refuses a mismatch or a missing pair).
o3de_bundled_qt=$(ls -d %{_builddir}/%{o3de_source_dir}/3rdParty/packages/qt-*-linux/qt | head -1)
o3de_bundled_qt_ver=$(sed -n 's/^set(PACKAGE_VERSION "\(.*\)")$/\1/p' "$o3de_bundled_qt/lib/cmake/Qt6/Qt6ConfigVersionImpl.cmake")
bash %{SOURCE74} "$o3de_bundled_qt" \
    %{_sourcedir}/qtbase-everywhere-src-$o3de_bundled_qt_ver.tar.xz \
    %{_sourcedir}/qtimageformats-everywhere-src-$o3de_bundled_qt_ver.tar.xz \
    %{_builddir}/qt-imageformats
%endif

# ── INSTALL ──────────────────────────────────────────────────────────────────
%install
# O3DE's install components split by config:
#   CORE             cmake config files / engine.json (config-independent)
#   DEFAULT          scripts / Tools / python (config-independent)
#   DEFAULT_PROFILE  profile-config binaries (always shipped → main package)
#   DEFAULT_DEBUG    debug-config binaries (opt-in → o3de-debug subpackage)
# Config-independent components are invoked with --config profile (the
# config that's always built) so the install target is guaranteed to exist.
DESTDIR=%{buildroot} cmake --install build --config profile --component CORE
DESTDIR=%{buildroot} cmake --install build --config profile --component DEFAULT
DESTDIR=%{buildroot} cmake --install build --config profile --component DEFAULT_PROFILE
%if %{with debug}
DESTDIR=%{buildroot} cmake --install build --config debug --component DEFAULT_DEBUG
%endif
%if %{with monolithic}
# Monolithic (release) permutation into the same tree. CORE is shared and
# already installed from the profile pass above, so only the
# permutation-specific components (MONOLITHIC = config-independent,
# MONOLITHIC_RELEASE = release binaries/static libs) are added here. These
# land under bin/Linux/release/Monolithic and lib/Linux/release/Monolithic,
# plus cmake/Platform/Linux/Monolithic/ConfigurationTypes_*.cmake, and are
# swept into the main package by the catch-all %%{o3de_install_prefix} in
# %%files (the profile-only .a excludes there do not touch them).
DESTDIR=%{buildroot} cmake --install build-mono --config release --component MONOLITHIC
DESTDIR=%{buildroot} cmake --install build-mono --config release --component MONOLITHIC_RELEASE

# meshoptimizer: upstream installs the static lib for the monolithic
# permutation itself now (lib/Linux/release/ via o3de/o3de#20070 on
# stabilization/26100; lib/Linux/release/Monolithic/ as a vendored engine
# target since o3de/o3de#20097 on development). The 2605.0-108 workaround
# that installed it and replaced the stub Findmeshoptimizer.cmake was
# retired in 2610.0-121.
%endif

# Project builds against the installed SDK must resolve 3rdParty targets the
# way this build did. Patch0014 reads LY_USE_SYSTEM_<NAME> at configure time,
# and the SDK does not record the values this build passed, so a project
# configure downloads the bundled packages for every swap (Lua 5.4.4, zlib,
# lz4, rapidjson 1.1.0, ...) and builds against them next to engine
# libraries compiled with the system copies. A profile GameLauncher then
# exports the bundled Lua, libAzCore.so binds to it instead of liblua-5.5.so,
# and the launcher crashes at startup in luaL_openselectedlibs; a monolithic
# launcher fails to link on that function, which only Lua 5.5 has.
# Record the set passed to cmake in %%build (keep the two lists in step) in
# the generated BuiltInPackages file, which cmake/3rdParty/BuiltInPackages.cmake
# includes before its first ly_download_associated_package() call.
# The hook checks the upper-cased target name, so the recorded
# LY_USE_SYSTEM_VULKAN_VALIDATION_LAYERS never matches vulkan-validationlayers.
# That is intended: Patch0015 drops the 3rdParty::vulkan-validationlayers
# reference at engine configure, so no installed target asks for it. Gating
# LY_USE_SYSTEM_VULKAN-VALIDATIONLAYERS as well would make an SDK that still
# has the reference (2610.0-120 and older) fail at project configure, since
# no Findvulkan-validationlayers.cmake exists.
o3de_swap_flags=$(echo \
    %{?with_system_assimp:LY_USE_SYSTEM_ASSIMP} \
    %{?with_system_cityhash:LY_USE_SYSTEM_CITYHASH} \
    %{?with_system_expat:LY_USE_SYSTEM_EXPAT} \
    %{?with_system_freetype:LY_USE_SYSTEM_FREETYPE} \
    %{?with_system_googlebenchmark:LY_USE_SYSTEM_GOOGLEBENCHMARK} \
    %{?with_system_libsamplerate:LY_USE_SYSTEM_LIBSAMPLERATE} \
    %{?with_system_lua:LY_USE_SYSTEM_LUA} \
    %{?with_system_lz4:LY_USE_SYSTEM_LZ4} \
    %{?with_system_mcpp:LY_USE_SYSTEM_MCPP} \
    %{?with_system_mikkelsen:LY_USE_SYSTEM_MIKKELSEN} \
    %{?with_system_qt6:LY_USE_SYSTEM_QT} \
    %{?with_system_openexr:LY_USE_SYSTEM_OPENEXR LY_USE_SYSTEM_IMATH} \
    %{?with_system_png:LY_USE_SYSTEM_PNG} \
    %{?with_system_poly2tri:LY_USE_SYSTEM_POLY2TRI} \
    %{?with_system_rapidjson:LY_USE_SYSTEM_RAPIDJSON} \
    %{?with_system_rapidxml:LY_USE_SYSTEM_RAPIDXML} \
    %{?with_system_sqlite:LY_USE_SYSTEM_SQLITE} \
    %{?with_system_tiff:LY_USE_SYSTEM_TIFF} \
    %{?with_system_vulkan_validation_layers:LY_USE_SYSTEM_VULKAN_VALIDATION_LAYERS} \
    %{?with_system_xxhash:LY_USE_SYSTEM_XXHASH} \
    %{?with_system_zlib:LY_USE_SYSTEM_ZLIB})
if [ -n "$o3de_swap_flags" ]; then
    for o3de_builtin in %{buildroot}%{o3de_install_prefix}/cmake/3rdParty/Platform/Linux/BuiltInPackages_linux_*.cmake; do
        {
            echo
            echo "# o3de-rpm: system libraries this SDK was built against (Patch0014 hook)."
            for o3de_flag in $o3de_swap_flags; do
                echo "set($o3de_flag ON CACHE BOOL \"o3de-rpm: this SDK was built with $o3de_flag\")"
            done
        } >> "$o3de_builtin"
    done
fi
# development: the Source71/Source77 provider shims replace
# Code/3rdParty/<name>/CMakeLists.txt in the build tree only. The SDK keeps
# the provider directory without a recipe, so 3rdParty::sqlite
# (AzToolsFramework) and 3rdParty::mikktspace (SceneProcessing) fall through
# to Find modules that do not exist and a profile project configure stops at
# 'No "Findsqlite.cmake" found'. Install each shim %%prep copied in as the
# SDK's recipe (it includes the Find shim from the installed cmake/3rdParty/).
# stabilization/26100 has no such providers, so nothing is installed there.
o3de_install_provider() {
    if [ -f Code/3rdParty/$1/CMakeLists.txt ]; then
        install -D -p -m 0644 Code/3rdParty/$1/CMakeLists.txt \
            %{buildroot}%{o3de_install_prefix}/Code/3rdParty/$1/CMakeLists.txt
    fi
}
%{?with_system_rapidjson:o3de_install_provider rapidjson}
%{?with_system_xxhash:o3de_install_provider xxhash}
%{?with_system_cityhash:o3de_install_provider cityhash}
%{?with_system_mikkelsen:o3de_install_provider mikktspace}
%{?with_system_sqlite:o3de_install_provider sqlite}
%{?with_system_zlib:o3de_install_provider zlib}
%{?with_system_lua:o3de_install_provider lua}
%{?with_system_png:o3de_install_provider png}
%{?with_system_freetype:o3de_install_provider freetype}
%{?with_system_lz4:o3de_install_provider lz4}
%{?with_system_mcpp:o3de_install_provider mcpp}
%{?with_system_libsamplerate:o3de_install_provider libsamplerate}
%{?with_system_expat:o3de_install_provider expat}

# Normalize ambiguous '#!/usr/bin/env python' shebangs to 'python3' across
# the entire engine tree so brp-mangle-shebangs accepts them. We deliberately
# keep '/usr/bin/env' (not a hardcoded /usr/bin/python3) so the bundled
# Python venv is found via PATH when the launcher activates it.
find %{buildroot}%{o3de_install_prefix} -type f -name '*.py' \
    -exec sed -i '1s|^#!/usr/bin/env python$|#!/usr/bin/env python3|' {} +

%if %{with system_spirvcross}
# Stage 2 binary-only swap: replace the bundled spirv-cross binary
# (which the engine fetched from packages.o3de.org during cmake
# configure and `cmake --install` just copied to its expected runtime
# path) with a symlink to /usr/bin/spirv-cross from the
# o3de-spirv-cross COPR package. The engine's runtime path resolution
# (RHI::ExecuteShaderCompiler in
# Gems/Atom/RHI/Code/Source/RHI.Edit/Utils.cpp) follows the symlink
# transparently.
#
# Per the audit (2026-05-07,
# /tmp/o3de-assimp-audit/SPIRVCROSS_INVESTIGATION_NOTES.md) the engine
# treats spirv-cross as a binary executable shellout, not a library
# link, so swapping the binary at install time is sufficient. No engine
# code changes needed.
#
# Why not gate the upstream fetch via Patch0006: the bundled package
# contains a FindSPIRVCross.cmake that creates the 3rdParty::SPIRVCross
# cmake target the engine needs at configure time; gating the fetch
# without providing an equivalent target shape would break cmake config.
# Future cleanup: write a Findspirvcross-system.cmake shim that creates
# the IMPORTED EXECUTABLE target, gate Patch0006, drop the upstream
# fetch entirely. For the PoC this overlay approach is enough.
ln -sf /usr/bin/spirv-cross \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/Builders/SPIRVCross/spirv-cross
%if %{with debug}
ln -sf /usr/bin/spirv-cross \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/Builders/SPIRVCross/spirv-cross
%endif
%endif

%if %{with system_dxc}
# Stage 2 binary-only swap: same shape as system_spirvcross above, but
# DXC has three install paths to overlay (dxc, dxsc, libdxcompiler.so).
# COPR-built /usr/bin/dxc + /usr/bin/dxsc + /usr/lib64/libdxcompiler.so
# from the o3de-dxc-spirv package (license-clean Linux/SPIR-V-only
# rebuild from o3de/DirectXShaderCompiler at tag release-1.8.2505.1-o3de;
# ✓ green PoC build 10435628 since 2026-05-08; functional verification
# confirmed `dxc -spirv -T ps_6_0 -E main shader.hlsl` produces valid
# SPIR-V output).
#
# Engine's per-platform DXC path is set in
# Gems/Atom/RHI/Vulkan/Code/Source/Platform/Linux/Vulkan_Traits_Linux.h:10
# as "Builders/DirectXShaderCompiler/bin/dxc" and consumed via
# RHI::ExecuteShaderCompiler. Same install-overlay pattern as
# spirv-cross above; see SPIRV-Cross block for the architectural
# rationale.
ln -sf /usr/bin/dxc \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/Builders/DirectXShaderCompiler/bin/dxc
ln -sf /usr/bin/dxsc \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/Builders/DirectXShaderCompiler/bin/dxsc
ln -sf /usr/lib64/libdxcompiler.so \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/Builders/DirectXShaderCompiler/lib/libdxcompiler.so
%if %{with debug}
ln -sf /usr/bin/dxc \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/Builders/DirectXShaderCompiler/bin/dxc
ln -sf /usr/bin/dxsc \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/Builders/DirectXShaderCompiler/bin/dxsc
ln -sf /usr/lib64/libdxcompiler.so \
    %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/Builders/DirectXShaderCompiler/lib/libdxcompiler.so
%endif
%endif

# Editor expects engine.json + python relative to the binary's location.
# Profile binaries are always present; debug only when --with debug.
ln -s ../../../../python      %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/python
ln -s ../../../../engine.json %{buildroot}%{o3de_install_prefix}/bin/Linux/profile/Default/engine.json
%if %{with debug}
ln -s ../../../../python      %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/python
ln -s ../../../../engine.json %{buildroot}%{o3de_install_prefix}/bin/Linux/debug/Default/engine.json
%endif

# Launcher wrapper + desktop entries from real Source files. The
# o3de.desktop entry (Source11) is the user-visible menu launcher
# (Project Manager). The o3de-editor.desktop entry (Source15) is
# NoDisplay=true and exists only so GNOME/KDE can match the Editor's
# running window to our installed icon — without it, the dock falls
# through to Qt's internal icon for the Editor.
#
# Source files (sources/o3de-launcher.sh, sources/o3de-cli, sources/
# o3de.desktop, sources/o3de-editor.desktop) stay statically named and
# pass desktop-file-validate as-is. Per-version mutation lands here at
# install time (note: avoid literal %%install in comments inside this
# section -- CS10's RPM 4.19 misparses unescaped %%install as a section
# marker; F44/rawhide RPM 6.x ignores it):
#   - launcher / o3de-cli paths → %{o3de_install_prefix} via sed
#   - launcher Qt -name arg → "O3DE-%{o3de_major_tag}" (matches StartupWMClass)
#   - desktop file Exec / Icon / Name / StartupWMClass keys overridden
#     via desktop-file-install --set-key
#   - file rename: o3de.desktop → %{o3de_pkgname}.desktop, etc.
install -D -m 0755 %{SOURCE10} %{buildroot}%{_bindir}/%{o3de_pkgname}
install -D -m 0755 %{SOURCE16} %{buildroot}%{_bindir}/%{o3de_pkgname}-cli
# Substitute the @O3DE_INSTALL_PREFIX@ placeholder both source files
# define for their default engine path, and version the launcher's Qt
# `-name "O3DE"` arg so WM_CLASS matches the desktop file's
# StartupWMClass=O3DE-<major>. Targeted substitution preserves
# literal /opt/o3de occurrences in the launcher's legacy_prefixes
# list (used for one-time user-state migration from pre-versioning
# installs).
sed -i \
    -e 's|@O3DE_INSTALL_PREFIX@|%{o3de_install_prefix}|g' \
    -e 's|-name "O3DE"|-name "O3DE-%{o3de_major_tag}"|g' \
    %{?with_wayland:-e 's|^O3DE_PREFER_XCB=1$|O3DE_PREFER_XCB=0|'} \
    %{buildroot}%{_bindir}/%{o3de_pkgname} \
    %{buildroot}%{_bindir}/%{o3de_pkgname}-cli

# Project Manager menu entry — mutate visible Name, Icon, Exec, and
# StartupWMClass at install. Two installed versions need distinct
# (Name, Icon, StartupWMClass, file path) tuples to avoid collision.
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    --set-key=Exec --set-value=%{_bindir}/%{o3de_pkgname} \
    --set-key=Icon --set-value=%{o3de_pkgname} \
    --set-key=Name --set-value="O3DE %{engine_cmake_version}" \
    --set-key=StartupWMClass --set-value="O3DE-%{o3de_major_tag}" \
    %{SOURCE11}
mv %{buildroot}%{_datadir}/applications/o3de.desktop \
   %{buildroot}%{_datadir}/applications/%{o3de_pkgname}.desktop

# Editor / Material Editor / Material Canvas menu entries.
#
# StartupWMClass values match what each binary's Qt setApplicationName()
# sets at runtime, NOT a versioned form. Each tool's Application.cpp sets:
#   Editor:          setApplicationName("O3DE Editor")
#   MaterialEditor:  setApplicationName("O3DE Material Editor")
#   MaterialCanvas:  setApplicationName("O3DE Material Canvas")
# Qt translates that into the X11 WM_CLASS res_class. The desktop entry's
# StartupWMClass must match exactly for the dock to attach our icon to
# the running window. This also makes PM-launched Editor (which exec's
# the binary directly, bypassing the desktop file) attach correctly --
# the canonical user flow.
#
# Tradeoff: two installed majors (o3de2605 + future o3de2610) share these
# WM_CLASS values, so the dock will associate to whichever desktop entry
# the WM finds first when both are installed. Accepted -- multi-major is
# theoretical until 26.10.x ships, and PM-launched dock attachment is the
# canonical path that must work today.

# Editor menu entry — visible (matching the Windows installer layout
# as of 2026-05-24).
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    --set-key=Exec --set-value=%{o3de_install_prefix}/bin/Linux/profile/Default/Editor \
    --set-key=Icon --set-value=%{o3de_pkgname}-editor \
    --set-key=Name --set-value="O3DE %{engine_cmake_version} Editor" \
    --set-key=StartupWMClass --set-value="O3DE Editor" \
    %{SOURCE15}
mv %{buildroot}%{_datadir}/applications/o3de-editor.desktop \
   %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-editor.desktop

# Material Editor menu entry — standalone material authoring tool.
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    --set-key=Exec --set-value=%{o3de_install_prefix}/bin/Linux/profile/Default/MaterialEditor \
    --set-key=Icon --set-value=%{o3de_pkgname}-material-editor \
    --set-key=Name --set-value="O3DE %{engine_cmake_version} Material Editor" \
    --set-key=StartupWMClass --set-value="O3DE Material Editor" \
    %{SOURCE17}
mv %{buildroot}%{_datadir}/applications/o3de-material-editor.desktop \
   %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-material-editor.desktop

# Material Canvas menu entry — node-based material authoring complement.
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    --set-key=Exec --set-value=%{o3de_install_prefix}/bin/Linux/profile/Default/MaterialCanvas \
    --set-key=Icon --set-value=%{o3de_pkgname}-material-canvas \
    --set-key=Name --set-value="O3DE %{engine_cmake_version} Material Canvas" \
    --set-key=StartupWMClass --set-value="O3DE Material Canvas" \
    %{SOURCE18}
mv %{buildroot}%{_datadir}/applications/o3de-material-canvas.desktop \
   %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-material-canvas.desktop

# AppStream metainfo for GNOME Software / KDE Discover. Required for
# Fedora-distributed GUI applications. Mutate component ID + launchable
# + binary + name to versioned forms so two installed majors appear as
# separate apps in the GUI app store.
install -D -m 0644 %{SOURCE14} \
    %{buildroot}%{_metainfodir}/o3de.metainfo.xml
sed -i \
    -e 's|<id>org.o3de.O3DE</id>|<id>org.o3de.O3DE%{o3de_major_tag}</id>|' \
    -e 's|<launchable type="desktop-id">o3de.desktop</launchable>|<launchable type="desktop-id">%{o3de_pkgname}.desktop</launchable>|' \
    -e 's|<binary>o3de</binary>|<binary>%{o3de_pkgname}</binary>|' \
    -e 's|<name>O3DE</name>|<name>O3DE %{engine_cmake_version}</name>|' \
    %{buildroot}%{_metainfodir}/o3de.metainfo.xml
mv %{buildroot}%{_metainfodir}/o3de.metainfo.xml \
   %{buildroot}%{_metainfodir}/%{o3de_pkgname}.metainfo.xml

# Hicolor icon theme — four per-tool icon series, each in six standard
# sizes. Each tool gets its own icon name (versioned per major) so two
# installed majors don't clobber each other's icons.
for SZ in 16 32 48 64 128 256; do
    case $SZ in
        16)  PM=%{SOURCE20} ED=%{SOURCE50} ME=%{SOURCE56} MC=%{SOURCE62} ;;
        32)  PM=%{SOURCE21} ED=%{SOURCE51} ME=%{SOURCE57} MC=%{SOURCE63} ;;
        48)  PM=%{SOURCE22} ED=%{SOURCE52} ME=%{SOURCE58} MC=%{SOURCE64} ;;
        64)  PM=%{SOURCE23} ED=%{SOURCE53} ME=%{SOURCE59} MC=%{SOURCE65} ;;
        128) PM=%{SOURCE24} ED=%{SOURCE54} ME=%{SOURCE60} MC=%{SOURCE66} ;;
        256) PM=%{SOURCE25} ED=%{SOURCE55} ME=%{SOURCE61} MC=%{SOURCE67} ;;
    esac
    install -D -m 0644 "$PM" %{buildroot}%{_datadir}/icons/hicolor/${SZ}x${SZ}/apps/%{o3de_pkgname}.png
    install -D -m 0644 "$ED" %{buildroot}%{_datadir}/icons/hicolor/${SZ}x${SZ}/apps/%{o3de_pkgname}-editor.png
    install -D -m 0644 "$ME" %{buildroot}%{_datadir}/icons/hicolor/${SZ}x${SZ}/apps/%{o3de_pkgname}-material-editor.png
    install -D -m 0644 "$MC" %{buildroot}%{_datadir}/icons/hicolor/${SZ}x${SZ}/apps/%{o3de_pkgname}-material-canvas.png
done

# Ship the SBOM next to the license/docs so it's discoverable post-install.
install -D -m 0644 %{SOURCE13} \
    %{buildroot}%{_datadir}/%{o3de_pkgname}/sbom/%{o3de_pkgname}.cdx.json

%if %{with qt6}
# Qt6 PySide6 rpath cleanup. The bundled pyside6 3rdParty package ships
# shiboken6 + the libpyside6 / *.abi3.so binaries with their build-machine
# RUNPATH baked in (an absolute /home/runner/... o3de CI path) and $ORIGIN
# at the wrong position. Fedora's check-rpaths QA (ERROR 0002 invalid
# runpath + ERROR 0008 $ORIGIN position) rejects them in %%install. The
# absolute CI path is dead on any real machine anyway, so strip every
# non-$ORIGIN entry and keep only the $ORIGIN-relative ones (which also
# puts $ORIGIN first, clearing 0008). Self-limited to files that actually
# carry the CI path, so clean engine binaries are untouched. Upstream fix
# belongs in o3de/3p-package-source's pyside6 recipe.
find %{buildroot}%{o3de_install_prefix} -type f \
        \( -name 'shiboken6' -o -name '*.abi3.so*' -o -name 'libpyside6*' -o -name 'libshiboken6*' \) \
        | while read -r f; do
    rp=$(patchelf --print-rpath "$f" 2>/dev/null) || continue
    # Normalize to secure $ORIGIN-relative entries only. Two bad forms ship
    # from the pyside6 3rdParty package: an absolute CI path (/home/runner/...,
    # dead anywhere) and a relative '.'-based path (shiboken6 carries
    # '$ORIGIN:./../lib'; the './../lib' trips check-rpaths ERROR 0004). Convert
    # leading './' (or a lone '.') to $ORIGIN, then keep only $ORIGIN entries.
    # The find is scoped to pyside6/shiboken6 files, so normalizing all of them
    # is safe; clean engine binaries are never touched.
    clean=$(printf '%s' "$rp" | tr ':' '\n' \
        | sed -E 's#^\./#$ORIGIN/#; s#^\.$#$ORIGIN#' \
        | grep -E '^\$ORIGIN' | paste -sd:)
    [ -z "$clean" ] && clean='$ORIGIN'
    if [ "$clean" != "$rp" ]; then
        patchelf --set-rpath "$clean" "$f"
        echo "qt6 rpath-cleaned: ${f#%{buildroot}} -> $clean"
    fi
done
%endif

%if %{with qt6} && %{with system_zlib} && %{with snapshot} && %{without stabilization}
# Development's bundled Qt (qt-6.11.2-rev1, and 6.12.0-rev2 in 3p#406) links
# O3DE's static zlib 1.2.11 and exports it from libQt6Core/libQt6Gui (@@Qt_6).
# qt-6.12.0-rev4 (development since o3de/o3de#20260, 2026-11-16) exports no
# zlib symbols, so the check below turns this off there.
# In any process that loads Qt before libz.so.1, unversioned zlib calls
# (libAzCore, system libpng) bind to Qt's copy while libpng's versioned
# inflateReset2 stays on system zlib, and 63 PNG assets fail in the Asset
# Processor ("invalid distance too far back"; dev 127/132, 2026-11-02).
# Putting libz.so.1 first in NEEDED of every Qt-linked executable makes the
# system zlib win the global lookup (A/B: 63 failed -> 0). Does nothing unless
# the bundled libQt6Core.so.6 defines inflate, so a fixed Qt package turns it
# off by itself. Upstream fix belongs in the Qt package build.
o3de_qtcore=$(find %{buildroot}%{o3de_install_prefix} -name 'libQt6Core.so.6*' \( -type f -o -type l \) | head -n1)
if [ -n "$o3de_qtcore" ] && readelf -W --dyn-syms "$o3de_qtcore" \
        | awk '$7 != "UND" && $8 ~ /^inflate(@|$)/ { f = 1 } END { exit !f }'; then
    find %{buildroot}%{o3de_install_prefix}/bin -type f -perm -u+x | while read -r f; do
        # Executables only (they have a program interpreter); not the .so files.
        readelf -l "$f" 2>/dev/null | grep -q 'program interpreter' || continue
        o3de_needed=$(readelf -d "$f" 2>/dev/null | sed -nE 's/.*\(NEEDED\).*\[(.*)\]/\1/p')
        printf '%s\n' "$o3de_needed" | grep -qE '^libQt6(Core|Gui)\.so\.6$' || continue
        [ "$(printf '%s\n' "$o3de_needed" | head -n1)" = "libz.so.1" ] && continue
        if printf '%s\n' "$o3de_needed" | grep -qx 'libz.so.1'; then
            patchelf --remove-needed libz.so.1 "$f"
        fi
        patchelf --add-needed libz.so.1 "$f"
        echo "zlib-first: ${f#%{buildroot}}"
    done
fi
%endif

%if %{with system_qt6}
# Under the system_qt6 swap the engine's ly_copy runtime-dependency deployment
# copies the (now system) Qt6 libraries next to the binaries. They are
# byte-identical duplicates of Fedora's qt6-qtbase .so: the engine binaries
# already auto-Require the libQt6*.so.6 sonames, and the loader resolves them
# from /usr/lib64 at runtime (confirmed via ldd on the installed Editor).
# Shipping the copies is redundant, adds ~32 MB, and -- worse -- makes the RPM
# *Provide* libQt6*.so.6, which trips Fedora's duplicate-library review. Delete
# them so the package keeps only the Requires on the system sonames. Qt6
# plugins/translations are never copied (FindQt6-system.cmake drops that deploy
# path and the Requires on qt6-qtbase-gui pulls the system plugins), so only the
# libraries need removing. Root cause is the shim aliasing the config-mode Qt6::
# targets (which carry an IMPORTED_LOCATION ly_copy follows); this %%install
# sweep is the packaging-side cleanup.
find %{buildroot}%{o3de_install_prefix} -type f -name 'libQt6*.so*' -print -delete
%endif

%if %{with qt6} && %{without system_qt6}
# Replace the bundled jpeg/tiff image-format plugins with the ones rebuilt
# against Fedora's libraries in %%build (every config's copy). The script
# leaves no output directory when the bundled plugins need no rebuild
# (qt-6.12.0 on development); keep the bundled ones then.
for o3de_plugin in libqjpeg.so libqtiff.so; do
    [ -d %{_builddir}/qt-imageformats ] || break
    found=0
    while IFS= read -r -d '' target; do
        install -m 0755 %{_builddir}/qt-imageformats/$o3de_plugin "$target"
        found=1
    done < <(find %{buildroot}%{o3de_install_prefix} -path "*/imageformats/$o3de_plugin" -print0)
    [ "$found" = 1 ] || { echo "no installed $o3de_plugin to replace" >&2; exit 1; }
done
%endif

# ── Top-level profile static archives ────────────────────────────────────────
# Static archives directly in lib/Linux/profile/ (not Default/) go to
# %%{name}-devel. Which ones exist depends on the engine ref: development
# shipped only the five Recast/Detour archives there until o3de/o3de#20401
# (2026-12-11) moved recastnavigation in-tree, after which none were left and
# the old fixed glob failed %%files on every chroot (COPR build 11484254,
# development d42f9c5). List what is actually installed so the devel files
# and the main package's excludes both match it, even when it is empty.
# rpm rejects an empty "%%files -f" list, so each list also carries the
# Default/*.a glob, which always matches (verified with a toy package on
# rpm 4.19, 6.0 and 6.1, with and without top-level archives).
o3de_profile_lib=%{o3de_install_prefix}/lib/Linux/profile
find %{buildroot}${o3de_profile_lib} -maxdepth 1 \( -type f -o -type l \) -name '*.a' \
    -printf "${o3de_profile_lib}/%%f\n" | sort > %{_builddir}/%{o3de_source_dir}/o3de-devel-profile-archives.list
echo "top-level profile archives for -devel: $(wc -l < %{_builddir}/%{o3de_source_dir}/o3de-devel-profile-archives.list)"
echo "${o3de_profile_lib}/Default/*.a" >> %{_builddir}/%{o3de_source_dir}/o3de-devel-profile-archives.list
sed 's/^/%%exclude /' %{_builddir}/%{o3de_source_dir}/o3de-devel-profile-archives.list \
    > %{_builddir}/%{o3de_source_dir}/o3de-main-profile-archive-excludes.list

# ── Private shared libraries ─────────────────────────────────────────────────
# Every library under the prefix is private (see __provides_exclude_from
# near the top). Write the regex that __requires_exclude reads after
# %%install: one alternative per SONAME and per lib*.so* file name, so a
# require such as "libAzCore.so()(64bit)" or "libGLX.so.0()(64bit)" is
# dropped while system libraries (libc, libvulkan, ...) are kept.
{
    find %{buildroot}%{o3de_install_prefix} -type f -name '*.so*' -print0 \
        | xargs -0 -r readelf -d 2>/dev/null | sed -nE 's/.*\(SONAME\).*\[(.*)\]/\1/p'
    find %{buildroot}%{o3de_install_prefix} \( -type f -o -type l \) -name 'lib*.so*' -printf '%%f\n'
} | sort -u > %{_builddir}/%{o3de_source_dir}/o3de-private-sonames.txt
echo "private shared library names: $(wc -l < %{_builddir}/%{o3de_source_dir}/o3de-private-sonames.txt)"
if [ ! -s %{_builddir}/%{o3de_source_dir}/o3de-private-sonames.txt ]; then
    echo "ERROR: no shared libraries found under %{o3de_install_prefix}" >&2
    exit 1
fi
sed 's/[.+]/\\&/g' %{_builddir}/%{o3de_source_dir}/o3de-private-sonames.txt \
    | paste -sd'|' | sed 's/^/^(/; s/$/)\\(/' > %{o3de_private_sonames}

# ── Per-build file timestamps ────────────────────────────────────────────────
# Keep this the LAST step of %%install. Every packaged file gets one timestamp
# that is nonzero, different for every version-release, and not newer than
# SOURCE_DATE_EPOCH. All three properties matter to the Asset Processor (AP):
#   * Nonzero: the snapshot tarball carries mtime 0 (1970). Qt reports mtime 0
#     as an invalid QDateTime, and the AP then fingerprints the file by name
#     only, so engine asset changes were never detected after an RPM upgrade
#     and project caches went stale (found 2026-10-08: 222 of 242 shaders in a
#     project were still the August builds).
#   * Different per build: with its default fast scan the AP treats a file
#     whose timestamp AND size are both unchanged as unchanged, so a constant
#     stamp would still hide same-size edits between two builds.
#   * Not newer than SOURCE_DATE_EPOCH: rpm clamps newer mtimes down to it
#     (clamp_mtime_to_source_date_epoch), and it is the changelog date at
#     00:00 UTC. Weekly development builds share one changelog date, so a
#     commit-time stamp would collapse to the same value across them.
# The stamp is SOURCE_DATE_EPOCH minus an offset of 1..2^24 seconds (up to
# about 194 days) hashed from the version-release, so file dates look
# arbitrary on purpose. The snapshot tarball itself is left at mtime 0 so its
# checksum does not change. Verified with a toy package on rpm 6.0 (Fedora 44)
# and rpm 4.19 (CentOS Stream 10). tests/integration-test.sh Tier 2 guards it.
%if %{with wayland}
# A Wayland-enabled build copies the build host's libwayland-client,
# libwayland-cursor and libxkbcommon next to the engine binaries as runtime
# dependencies. Shipping them made the package provide those sonames to the
# whole system and pinned the engine to the build host's copies. Drop them so
# the engine uses the system libraries, which rpm then records as ordinary
# requirements.
find %{buildroot} \( -name 'libwayland-client.so*' -o -name 'libwayland-cursor.so*' -o -name 'libxkbcommon.so*' \) -print -delete
%endif

o3de_sde="${SOURCE_DATE_EPOCH:-$(date +%%s)}"
o3de_off=$(( 0x$(printf '%%s' '%{version}-%{release}' | sha256sum | cut -c1-6) + 1 ))
o3de_stamp=$(( o3de_sde - o3de_off ))
echo "per-build file timestamp: ${o3de_stamp} ($(date -u -d "@${o3de_stamp}" '+%%Y-%%m-%%d %%H:%%M:%%S UTC'))"
find %{buildroot} -xdev \( -type f -o -type l \) -exec touch -h -d "@${o3de_stamp}" {} +
# The %%doc and %%license files are copied from the source tree by rpm after
# this scriptlet, so stamp their sources too (they kept mtime 0 in -113/-114).
( cd "%{_builddir}/%{o3de_source_dir}" && \
  touch -d "@${o3de_stamp}" LICENSE.txt LICENSE_APACHE2.TXT LICENSE_MIT.TXT \
      README.md CODE_OF_CONDUCT.md CONTRIBUTING.md )

# ── CHECK ────────────────────────────────────────────────────────────────────
%check
%if %{with qt6} && %{without system_qt6}
# No packaged file may link the Ubuntu-only sonames the bundled Qt plugins
# used to need; they are no longer filtered from the auto-Requires either.
if find %{buildroot}%{o3de_install_prefix} -type f -name '*.so*' -print0 \
        | xargs -0 -r readelf -d 2>/dev/null | grep -qE 'NEEDED.*\[(libjpeg\.so\.8|libtiff\.so\.5)\]'; then
    echo "a packaged library still links libjpeg.so.8 or libtiff.so.5" >&2
    exit 1
fi
%endif
desktop-file-validate %{buildroot}%{_datadir}/applications/%{o3de_pkgname}.desktop
desktop-file-validate %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-editor.desktop
desktop-file-validate %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-material-editor.desktop
desktop-file-validate %{buildroot}%{_datadir}/applications/%{o3de_pkgname}-material-canvas.desktop
appstream-util validate-relax --nonet \
    %{buildroot}%{_metainfodir}/%{o3de_pkgname}.metainfo.xml

# ── FILES ────────────────────────────────────────────────────────────────────
%files -f o3de-main-profile-archive-excludes.list
%license LICENSE.txt LICENSE_APACHE2.TXT LICENSE_MIT.TXT
%doc README.md CODE_OF_CONDUCT.md CONTRIBUTING.md
%{o3de_install_prefix}
%if %{with debug}
# DEFAULT_DEBUG installs both runtime binaries (bin/Linux/debug/) and
# debug-config archives + shared libs (lib/Linux/debug/) — both belong
# in the %%{name}-debug subpackage, not the main one.
%exclude %{o3de_install_prefix}/bin/Linux/debug
%exclude %{o3de_install_prefix}/lib/Linux/debug
%endif
# Static archives + lib64/ (Recast/Detour bundled) → %%{name}-devel.
# Three exclude patterns cover all .a archives under the engine prefix:
#   - lib/Linux/profile/Default/*.a — engine + gem static archives
#     (~173 files, the bulk of the carve-out at ~4 GB)
#   - lib/Linux/profile/*.a — bundled 3rdParty archives one level up
#     (gmock, gtest, miniaudio, ogg, vorbis — ~13 files)
#   - lib64/ — Recast/Detour bundled archives + pkgconfig metadata
#     (5 files, ~2 MB; whole dir moves since it's exclusively
#     devel-side content). Gone on o3de/development as of 2026-05-21
#     after a Gems/RecastNavigation/3rdParty/FindRecastNavigation.cmake
#     shim landed and the bundled-install path stopped emitting lib64/.
#     Stabilization/26050 still has the old layout, so lib64/ is
#     still present there. Gate both the exclude and the devel files
#     line off on the 26.10 base (o3de_base_2610): the 26100-based
#     stabilization packages carry no lib64/ (checked 2026-10-21), so
#     listing it on a 2610.x release build would fail %%files.
# The first two are excluded and packaged in -devel through lists
# written in %%install, because the top-level set varies by engine ref
# and can be empty (development after o3de/o3de#20401); see "Top-level
# profile static archives" there.
%if !%{o3de_base_2610}
%exclude %{o3de_install_prefix}/lib64
%endif
%{_bindir}/%{o3de_pkgname}
%{_bindir}/%{o3de_pkgname}-cli
%{_datadir}/applications/%{o3de_pkgname}.desktop
%{_datadir}/applications/%{o3de_pkgname}-editor.desktop
%{_datadir}/applications/%{o3de_pkgname}-material-editor.desktop
%{_datadir}/applications/%{o3de_pkgname}-material-canvas.desktop
%{_metainfodir}/%{o3de_pkgname}.metainfo.xml
%{_datadir}/icons/hicolor/16x16/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/32x32/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/48x48/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/64x64/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/128x128/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/256x256/apps/%{o3de_pkgname}.png
%{_datadir}/icons/hicolor/16x16/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/32x32/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/48x48/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/64x64/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/128x128/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/256x256/apps/%{o3de_pkgname}-editor.png
%{_datadir}/icons/hicolor/16x16/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/32x32/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/48x48/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/64x64/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/128x128/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/256x256/apps/%{o3de_pkgname}-material-editor.png
%{_datadir}/icons/hicolor/16x16/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/icons/hicolor/32x32/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/icons/hicolor/48x48/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/icons/hicolor/64x64/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/icons/hicolor/128x128/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/icons/hicolor/256x256/apps/%{o3de_pkgname}-material-canvas.png
%{_datadir}/%{o3de_pkgname}/sbom/%{o3de_pkgname}.cdx.json

%if %{with debug}
%files debug
%{o3de_install_prefix}/bin/Linux/debug
%{o3de_install_prefix}/lib/Linux/debug
%endif

%files devel -f o3de-devel-profile-archives.list
%if !%{o3de_base_2610}
%{o3de_install_prefix}/lib64
%endif

# ── Scriptlets ───────────────────────────────────────────────────────────────
%post
# No engine registration here: the manifest is per-user (~/.o3de), %%post
# runs as root, and root has no O3DE Python venv, so the old
# "o3de.sh register --this-engine" only printed "Python has not been
# downloaded/configured yet" during the transaction. Project Manager and
# %{name}-cli (Source16) register the engine on first use instead.
/usr/bin/update-desktop-database -q %{_datadir}/applications &>/dev/null || :
/usr/bin/gtk-update-icon-cache --quiet --force \
    %{_datadir}/icons/hicolor &>/dev/null || :

cat <<EOF

O3DE %{engine_cmake_version} installed at %{o3de_install_prefix}
(profile-config binaries).

This package is %{name} — multiple O3DE majors can coexist on one
system (e.g., o3de2605 alongside a future o3de2610), each at its
own /opt/O3DE/<version>/ install root. A project builds against the
newest registered engine that its project.json accepts, and new
projects accept any major. To keep a project on this install:

    %{name}-cli edit-project-properties -pp <project> --user --engine-path %{o3de_install_prefix}

To step through engine code in a debugger, also install the debug
subpackage if available:

    sudo dnf install %{name}-debug

Building a project (Project Manager's Build, or cmake against the
engine) needs the devel subpackage:

    sudo dnf install %{name}-devel

The per-user Python runtime downloads and the engine registers itself
the first time you start Project Manager or run %{name}-cli; to set
up Python ahead of time run:

    %{o3de_install_prefix}/python/get_python.sh

Launch the editor (Project Manager GUI):

    %{name}                            # profile build (default)
    O3DE_BUILD_CONFIG=debug %{name}    # debug build (requires %{name}-debug)

Use the command-line tool for project / gem / engine management:

    %{name}-cli --help                 # list sub-commands
    %{name}-cli create-project --project-path ~/MyGame --project-name MyGame

EOF

%postun
/usr/bin/update-desktop-database -q %{_datadir}/applications &>/dev/null || :
/usr/bin/gtk-update-icon-cache --quiet --force \
    %{_datadir}/icons/hicolor &>/dev/null || :

# Changelog is %included from sources/o3de.changelog (Source99). See the
# Source99 comment above for the rationale. The included file begins with
# its own %changelog header; do not duplicate it here.
%include %{SOURCE99}
