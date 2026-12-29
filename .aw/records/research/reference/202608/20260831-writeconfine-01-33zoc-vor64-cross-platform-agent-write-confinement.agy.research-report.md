---
id: 33zoc-vor64
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/33zoc-vor64.jsonl; use `aw show 33zoc-vor64`; agents read .aw/AGENT_QUICKSTART.md -->

> Produced by `aw research run` (`research-20261229T071313Z-476985`, 2026-12-29)
> - Participant: `agy` | Runner: `agy` | Model: `host-default`
> - Web access: `host-managed` (agy provides built-in web search when host network is enabled)
> - Originating prompt: `17rof-zuj41` | Elapsed: 768.0s
# Confining a Coding Agent's Filesystem Writes to One Directory Across macOS, Windows, and Linux Without Containers

- **Date (UTC):** 2026-12-29
- **Target Codebase:** `https://github.com/fariello/agent-workflows` (inspected in local checkout)
- **Scope:** Unprivileged, container-free, VM-free child-process write confinement for an unreliable same-user CLI worker with shell access.

---

## Executive Summary

**Recommendation:** Adopt **Option 2: a per-platform OS-confinement ladder backed by executed denial probes, paired with an honest, explicitly labeled universal fallback (detect-and-refuse plus isolated git topology)**, rather than a single universal mechanism.

No single unprivileged, container-free OS mechanism exists across Linux, macOS, and Windows. Conversely, no non-OS cross-platform strategy (separate clones, copy-out/copy-back, read-only permissions, or tool-layer allowlists) prevents a same-user process with shell access from following `..` or opening an absolute path to overwrite the main checkout. Using a single cross-platform non-OS mechanism would either force a container/VM dependency (out of scope) or degrade into a false sense of security.

The concrete, probe-verified ladder recommended for `agent-workflows` is:

| Platform | Primary Rung (Unprivileged) | Secondary Rung / Strict Tier | Honest Guarantee & Key Limit |
| :--- | :--- | :--- | :--- |
| **Linux** (existing) | **Landlock LSM** (`landlock_create_ruleset` / `add_rule` / `restrict_self`, kernel >= 5.13) | **`bubblewrap`** (`bwrap --unshare-user`) | Enforces writable / read-only / inaccessible partition (note: fix ancestor-union assumption in `host_sandbox_profile.py`). |
| **macOS** (new) | **`sandbox-exec` (Seatbelt SBPL)** with write-deny-by-default and realpath allowlist | None unprivileged without a VM/container | Enforces writable / read-only / inaccessible partition. Officially deprecated since macOS 10.12 Sierra, still functional through macOS Sequoia and Tahoe; executed denial probe fails closed if Apple removes or breaks it. |
| **Windows** (new) | **`CreateRestrictedToken` (`DISABLE_MAX_PRIVILEGE \| WRITE_RESTRICTED`)** + per-lane capability SID (`DeriveCapabilitySidsFromName`) + lane NTFS DACL (`SetNamedSecurityInfoW`) + `CreateProcessAsUserW` + Job Object | **AppContainer** (strict read/write isolation, high toolchain breakage) or **one-time admin-provisioned dedicated local user** | **Write confinement only** on NTFS/ReFS volumes: lane and scratch are writable; main checkout, sibling lanes, and `.git` common dir are readable but not writable. Does **not** hide `inaccessible` paths (such as `~/.ssh`) from reads. Fails closed on FAT32/exFAT via target-volume denial probe. |
| **All platforms (fallback / default profile)** | **Pre/post-run main-checkout integrity verification** + optional **local clone (`git clone --local`)** when worker must commit | N/A | **Advisory / detect-only.** Must NEVER satisfy `execution_profile: "hardened"`; must report `enforcement: detect-only (no OS write boundary)` in tool output. |

### Critical Findings From Inspecting the Live `agent-workflows` Codebase

Reading the actual repository revealed four facts that supersede parts of the brief's prose summary:

1. **Module reorganization:** The brief references `agent_workflows/oc_runipd.py`, which has been refactored into `agent_workflows/runners/oc.py`. Parallel `_apply_execution_profile` wiring now also exists in `agent_workflows/runners/codex.py` (lines 929-1018) and `agent_workflows/runners/kiro.py` (lines 864-947), whereas `agent_workflows/runners/agy.py` still does not read or refuse `execution_profile: "hardened"` (documented as silent degradation at `agent_workflows/host_sandbox_profile.py:78-82` and `agent_workflows/runner_profile_wizard.py:818`).
2. **Partition mismatch between brief and live code:** The brief asks for main checkout and sibling lanes to be "readable but not writable." In the actual code (`agent_workflows/host_sandbox_profile.py:16-24, 2040-2099` and `agent_workflows/runners/oc.py:2515-2523`), `control_root`, `main_worktree`, `integration_candidate`, `sibling_lane_roots`, and `credential_paths` are placed in **`inaccessible`** (neither readable nor writable), while `git_common_dir` is **`readonly`** and **`driver_owns_git_mutation=True`** (the driver runs `git add`/commit after the worker exits). This distinction matters directly for Windows: `WRITE_RESTRICTED` matches the brief's **write-only confinement** ("readable, not writable"), but does **not** enforce the code's `inaccessible` secrecy class.
3. **Empirically verified Landlock ancestor-union misconception in `host_sandbox_profile.py`:** At `agent_workflows/host_sandbox_profile.py:2106-2116`, `_readonly_rule_paths`'s docstring states: *"Landlock resolves the DEEPEST matching rule, so a deep inaccessible path is not re-granted by a shallow read-only ancestor."* This is factually inverted. Linux Landlock rules are strictly **additive (union of all ancestor rules)** with no deny semantics (confirmed in official kernel docs and empirically tested on Linux Landlock ABI 8). If `_default_toolchain_roots()` (lines 1945-1975, which includes `sys.path` and `sys.prefix`) puts any ancestor of an `inaccessible` directory into `readonly`, Landlock exposes that subdirectory for reading. Likewise, `enter_sandbox`'s `bwrap` branch (lines 2170-2177) never mounts `--tmpfs` or `/dev/null` masks over `inaccessible` descendants of a `readonly` bind.
4. **Git worktree commit model:** The brief describes the worker committing inside its worktree, while `host_sandbox_profile.py:26-33, 2004-2020` intentionally forbids making `git_common_dir` writable and assigns all git mutations to the driver. A linked worktree's `.git` file points into `<main>/.git`, so any worker allowed to `git commit` inside a linked worktree must be able to write `<main>/.git/objects`, `<main>/.git/refs`, and `<main>/.git/worktrees/<id>`, which also exposes `<main>/.git/config` and `<main>/.git/hooks`. Either the driver keeps owning commits (current design) or the lane must be an isolated local clone (`git clone --local`) with its own `.git` inside the writable lane.

---

## Detailed Findings

### 1. Per-Platform Mechanism Inventory

#### 1.1 macOS

| Mechanism | Unprivileged? | Inherited by Descendants? | Writable vs. Read-Only Partition? | Violation Presentation | Support Status | Min OS Version |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`sandbox-exec` / Seatbelt (`sandbox_init`)** | **Yes** | **Yes** (kernel MAC label on task/ucred; survives `fork`/`exec`, cannot be shed) | **Yes** (full write-deny + subpath allowlist; can also deny reads on `inaccessible` paths) | `EPERM` (`errno 1`, Operation not permitted); indistinguishable from other MAC/SIP `EPERM` without reading Unified Log (`sandboxd`) | **Deprecated since macOS 10.12 Sierra**; undocumented SBPL; still ships and functions on macOS 14 Sonoma, 15 Sequoia, and macOS 26 Tahoe | Mac OS X 10.5 (modern SBPL v1: macOS 10.12+; practical target: macOS 12+) |
| **App Sandbox (`com.apple.security.app-sandbox`)** | No (requires code signing with static entitlements; cannot confine arbitrary third-party CLI binaries dynamically) | Yes (for `fork`/`exec` children of a sandboxed app; cannot spawn nested sandboxes) | No (cannot dynamically grant an arbitrary runtime worktree path without GUI `NSOpenPanel` / security-scoped bookmarks) | `EPERM` (`errno 1`) | Supported (Apple's official app model) | macOS 10.7+ |
| **Endpoint Security (`EndpointSecurity.framework` / `es_new_client`)** | **No** (requires Apple-approved restricted entitlement `com.apple.developer.endpoint-security.client`, provisioning profile inside app bundle/System Extension, and root/admin installation) | Yes (system-wide AUTH hooks filter all processes) | Yes (via `ES_EVENT_TYPE_AUTH_OPEN` / `CREATE` / `UNLINK` / `RENAME`) | `EPERM` / `EACCES` per auth response | Supported (for security vendors) | macOS 10.15 Catalina |
| **`chroot(2)`** | **No** (requires `root` / UID 0) | Yes (unless escaped by root) | No (all-or-nothing root tree; breaks dynamic linker/frameworks without duplicating OS) | `ENOENT` | Legacy POSIX | Classic macOS |
| **APFS Read-Only Volume / `hdiutil` DMG / `mount -r`** | Partial (`hdiutil attach -readonly` works unprivileged for a DMG, but cannot remount existing host directories read-only in place) | Yes (filesystem-level) | Coarse (whole volume RO; requires copying/packaging the repo into a DMG) | `EROFS` (`errno 30`, Read-only file system) | Supported | macOS 10.13+ (APFS) |
| **macFUSE / FSKit** | **No** (macFUSE requires kernel extension / admin approval; FSKit is macOS 15.4+ app-extension model for filesystems, not unprivileged process confinement) | Yes (for paths accessed via mount, but worker can bypass via real host paths) | No (does not block direct access to underlying host paths) | Varies | Third-party / specialized | macOS 15.4+ (FSKit) |

##### Clear-Eyed Assessment of `sandbox-exec` (Seatbelt) on Current macOS

1. **Does it still work?** Yes. Despite Apple marking `sandbox-exec(1)` and `sandbox_init(3)` deprecated starting in macOS 10.12 Sierra, Apple has never removed `/usr/bin/sandbox-exec` because Apple's own internal daemons, build systems (Bazel, Nix, SwiftPM), and modern AI coding harnesses (Anthropic's Claude Code / `@anthropic-ai/sandbox-runtime` and OpenAI's Codex CLI) still depend on it. There is **no unprivileged Apple-supported replacement** for applying dynamic per-run path confinement to an arbitrary third-party CLI binary (Apple's newer `containerization` Swift framework runs Linux VMs via `Virtualization.framework`, which is a VM, not host-process confinement).
2. **Can an unprivileged process allowlist one writable subtree while keeping the rest readable (or hiding specific paths)?** Yes. SBPL evaluates rules sequentially using **"last match wins"** semantics. A profile using `(version 1)` with `(allow default)`, followed by `(deny file-write*)`, followed by `(allow file-write* (subpath "<realpath-of-lane>") (subpath "<realpath-of-scratch>") (literal "/dev/null"))`, denies writes everywhere outside the allowlist while keeping reads and normal process execution intact. Adding `(deny file-read* (subpath "<realpath-of-secret>"))` after `(allow default)` also enforces the `inaccessible` class (unlike Linux Landlock, SBPL *does* support deny carve-outs inside broader allow rules).
3. **Does confinement survive into grandchildren?** Yes. Seatbelt attaches the compiled sandbox profile to the kernel `ucred` / task structure (`Sandbox.kext` TrustedBSD MAC hook). Every `fork()`, `vfork()`, `posix_spawn()`, and `execve()` inherits the exact sandbox profile and cannot weaken or shed it.
4. **What breaks in practice on macOS?**
   - **Symlink mismatch (most common silent failure / bug):** On macOS, `/tmp` -> `/private/tmp`, `/var` -> `/private/var`, and `/etc` -> `/private/etc`. Seatbelt matches against resolved vnode paths, so allowing `(subpath "/tmp/...")` instead of `(subpath "/private/tmp/...")` fails to match (or worse, denying `/var/...` fails to block `/private/var/...`). Every path must be canonicalized via `os.path.realpath()` before generating the SBPL profile.
   - **macOS release regressions (Sequoia / Tahoe):** Rigid `(deny default)` profiles frequently break across OS upgrades. For example, on macOS Tahoe (Darwin 25), `zsh` startup probes `hw.*` sysctls that older `(deny default)` profiles blocked, breaking tools like Claude Code until profiles were patched. Starting from `(allow default)` + `(deny file-write*)` (restricting writes rather than trying to enumerate every Mach service, sysctl, and dyld cache needed to boot a binary) avoids ~90% of OS-upgrade breakage!
   - **Nested sandboxes fail:** Running `sandbox-exec` from inside an already-sandboxed parent (e.g., an App-Sandboxed IDE or nested `sandbox-exec`) fails with `sandbox_apply: Operation not permitted`. An executed probe catches this immediately and fails closed.
   - **Rosetta 2 (`oahd`), `xcrun`, and Homebrew:** Under `(deny default)`, Rosetta translation caches, `xcrun` developer-directory lookup (`/Library/Developer`, `/Applications/Xcode.app`, `/private/var/folders/...` temporary caches), and Apple Silicon Homebrew (`/opt/homebrew`) vs. Intel (`/usr/local`) dyld symlinks all fail if omitted. Under `(allow default)` + `(deny file-write*)`, reads and Mach IPC keep working, **except** tools that try to write caches under `/private/var/folders/...` or `~/Library/Caches` (such as `xcrun` / Clang module caches, SwiftPM, or Node/Python caches) will hit `EPERM` unless `TMPDIR` and cache env vars are redirected into `lane_scratch`.
   - **Code signing, Hardened Runtime, and Notarization:** `sandbox-exec` does not require the driver or worker to be notarized or hold special entitlements. However, invoking `sandbox-exec` is forbidden for Mac App Store distributed apps (Apple rejects binaries calling deprecated private/sandbox APIs). For an open-source developer CLI (`aw`), this does not block local execution.
   - **SIP interaction:** Seatbelt is strictly restrictive; it can never weaken System Integrity Protection (SIP). Note also that Seatbelt does not prevent a confined process from talking to an *unsandboxed* user LaunchAgent/Mach service (for example, `launchctl`, `osascript` talking to Terminal/Finder, or an unsandboxed MCP server) if Mach IPC is left open under `(allow default)`! That is acceptable for an *unreliable* (non-hostile) worker, but must be documented honestly as a limit against a *malicious* worker.

---

#### 1.2 Windows

| Mechanism | Unprivileged? | Inherited by Descendants? | Writable vs. Read-Only Partition? | Violation Presentation | Support Status | Min OS Version |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Restricted Token (`CreateRestrictedToken` with `WRITE_RESTRICTED` + per-lane capability SID + lane DACL + `CreateProcessAsUserW`)** | **Yes** (no admin, no `SeAssignPrimaryTokenPrivilege` needed for restricted copy of caller's own token; caller owns lane dir so `WRITE_DAC` succeeds) | **Yes** (child processes inherit primary token; restricting SIDs cannot be removed) | **Yes for write vs. read-only** (writes require matching restricting SID on NTFS DACL; reads use normal user SIDs). **No for `inaccessible`** (cannot hide readable user files) | `ERROR_ACCESS_DENIED` (Win32 error 5, `STATUS_ACCESS_DENIED` `0xC0000022`, Python `PermissionError` `errno 13`); indistinguishable from ordinary NTFS permission errors | **Supported, documented Win32 API** (used by Windows Service Hardening and OpenAI Codex `windows-sandbox-rs`) | Windows Vista (`WRITE_RESTRICTED`); **Windows 10 1507 / Build 10240** for `DeriveCapabilitySidsFromName` |
| **AppContainer (`CreateAppContainerProfile` + `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` + `CreateProcessW`)** | **Yes** (standard user can create AppContainer profile and spawn process) | **Yes** (descendants inherit AppContainer token and package SID) | **Partially / high friction:** Default-deny for BOTH read and write. Worker CANNOT read `%USERPROFILE%`, main repo, or non-standard toolchains unless their DACLs explicitly grant `ALL APPLICATION PACKAGES` (`S-1-15-2-1`) or the container's package SID | `ERROR_ACCESS_DENIED` (Win32 error 5) | **Supported, modern Microsoft isolation model** (Edge, Chromium, UWP, Win32 App Isolation) | Windows 8 / Server 2012 (LPAC: Windows 10 1703+) |
| **Mandatory Integrity Control (MIC) Low Integrity (`SetTokenInformation(TokenIntegrityLevel, S-1-16-4096)` + `SetNamedSecurityInfoW(LABEL_SECURITY_INFORMATION)`)** | **Yes** (lowering own token to Low is unprivileged; setting `LABEL_SECURITY_INFORMATION` without `SACL_SECURITY_INFORMATION` needs only `WRITE_OWNER` / ownership, NOT `SeSecurityPrivilege`) | **Yes** (children inherit Low integrity token; cannot raise integrity) | **Coarse:** Blocks writes to all Medium/High files (main checkout, `.git`, Program Files) while permitting reads (`NO_WRITE_UP`). **Weakness:** Cannot separate concurrent lanes or block `%LOCALAPPDATA%Low` (all Low-labeled dirs are writable by any Low process!) | `ERROR_ACCESS_DENIED` (Win32 error 5) | **Supported, documented Win32 API** | Windows Vista / Server 2008 |
| **Job Objects (`CreateJobObjectW` + `SetInformationJobObject`)** | **Yes** | **Yes** (unless `JOB_OBJECT_LIMIT_BREAKAWAY_OK` is set) | **No.** Governs process lifetime (`KILL_ON_JOB_CLOSE`), CPU/memory/process-count limits, and UI limits (`JOB_OBJECT_UILIMIT_*`). **Cannot restrict filesystem paths.** (`JOBOBJECT_SECURITY_LIMIT_INFORMATION` was removed in Windows Vista.) | N/A for file writes (`ERROR_ACCESS_DENIED` / `ERROR_NOT_ENOUGH_QUOTA` for process/resource limits) | Supported (complementary primitive for process-tree cleanup, NOT a filesystem sandbox) | Windows 2000+ (nested jobs: Windows 8 / Server 2012+) |
| **Per-run NTFS ACL manipulation alone (same token)** | Partial (owner can edit DACL on owned dirs) | N/A | **Broken for same-user confinement:** An owner of a file implicitly has `WRITE_DAC` (unless ownership is moved to another account), so a same-user worker with shell access can run `icacls` to undo a Deny ACE on its own files! Also leaves main checkout broken after a crash and breaks concurrent humans/agents. | `ERROR_ACCESS_DENIED` (5), trivially undoable by owner | Supported API, **invalid security boundary for same-user process** | Windows NT / NTFS |
| **Separate low-privilege local user account + NTFS ACLs (`CreateProcessWithLogonW` / scheduled task)** | **No** (requires **one-time Administrator setup** to create local user, store/manage credential or service, and configure ACLs; also needs write ACE on each lane dir) | **Yes** (OS security boundary between distinct user SIDs) | **Yes** (full writable / read-only / inaccessible via standard NTFS DACLs) | `ERROR_ACCESS_DENIED` (5) | Supported (used by `openai/codex` elevated mode and `anthropics/sandbox-runtime` Windows backend) | Windows NT / 10 / 11 |
| **Windows Sandbox (`.wsb`)** | **No** (requires Windows 10/11 **Pro, Enterprise, or Education**; NOT available on Windows Home; requires BIOS virtualization + admin one-time feature enable; launches a Hyper-V VM) | Yes (VM boundary) | Yes (`<MappedFolders>` supports `<ReadOnly>true/false</ReadOnly>`) | `ERROR_ACCESS_DENIED` / `ERROR_WRITE_PROTECT` | Supported, but **violates no-VM and unprivileged constraints** and excludes Windows Home users | Windows 10 1903 Pro/Enterprise/Education |

##### Deep-Dive Assessment of Windows Options

1. **Why `CreateRestrictedToken(..., WRITE_RESTRICTED)` + per-lane capability SID is the standout unprivileged Windows primitive:**
   - Standard restricted tokens perform a **dual access check** on *every* operation (both the normal enabled SIDs and the restricting SIDs must allow access), which breaks reads across the OS and user profile just like AppContainer.
   - Adding **`WRITE_RESTRICTED` (`0x00000008`)** changes the kernel check so restricting SIDs are evaluated **only on write/modify/delete operations**; read operations evaluate only the normal user token.
   - Because `CreateProcessAsUserW` explicitly waives `SeAssignPrimaryTokenPrivilege` when passed a restricted derivative of the caller's own primary token (Microsoft Learn, *Restricted Tokens*), the entire mechanism works **100% unprivileged**.
   - **Critical pitfalls (discovered in real-world agent sandboxes like `openai/codex`):**
     - **Never pass `LUA_TOKEN` unconditionally:** On a standard (unelevated) user account without an admin split token, passing `LUA_TOKEN` (`0x4`) fails with `ERROR_INVALID_PARAMETER` (87). Check `GetTokenInformation(TokenElevationType)` first and pass `LUA_TOKEN` only when the parent is running under an elevated/split admin token (`TokenElevationTypeFull`).
     - **Never put `Everyone` (`S-1-1-0`) or `Authenticated Users` (`S-1-5-11`) in `SidsToRestrict`:** Doing so allows writes to any directory whose DACL grants write permission to `Everyone` or `Authenticated Users` (such as `%PUBLIC%`, `C:\Windows\Temp`, or permissive shares), creating silent isolation bypasses. Use a **unique per-lane derived capability SID** (`DeriveCapabilitySidsFromName(L"aw.lane.<uuid>", ...)`) stamped **only** onto `lane_worktree` and `lane_scratch` (and do not traverse massive pre-existing trees like `%TEMP%`, which caused multi-minute ACL-stamping delays in Codex; instead point `TEMP`/`TMP` to an empty `lane_scratch\tmp` directory stamped before launch).
     - **No read secrecy (`inaccessible` not enforced):** Because `WRITE_RESTRICTED` skips restricting SIDs on reads, the worker can still *read* `main_worktree`, sibling lanes, and `~/.ssh` (anything the user can read). This satisfies the brief's stated goal ("main checkout readable, not writable") but is strictly weaker than `host_sandbox_profile.py`'s Linux `inaccessible` guarantee and must be reported honestly in capability metadata.
     - **Volume filesystem requirement:** NTFS and ReFS enforce DACLs; **FAT32 and exFAT do not**. The runtime probe MUST run on the same volume as the target lane (or explicitly verify the target volume supports persistent ACLs and passes a denial write test) so it fails closed on exFAT/FAT32 drives.
     - **NUL device, consoles, TLS/Schannel, and handle leaks:** Always close the restricted token handle promptly after `CreateProcessAsUserW` (avoiding `lsass.exe` logon-session handle leaks seen in early Codex builds). Verify `NUL` (`\Device\Null`) and HTTPS/Schannel behavior during the probe or integration tests: because `NUL` has a DACL granting `Everyone`, a token whose `SidsToRestrict` omits `Everyone` may hit `ERROR_ACCESS_DENIED` opening `NUL` for write (inherited parent pipe handles still work, and Python/Node/Git behavior on `NUL` needs empirical Windows testing; see Open Questions).
2. **Why AppContainer is NOT recommended as Rung 1 for coding agents:**
   - An AppContainer process runs with `ALL APPLICATION PACKAGES` (`S-1-15-2-1`) and its package SID, and is **denied read access to `%USERPROFILE%`** (including user-installed Python virtualenvs, `scoop`/`nvm`/`rustup`/`cargo` toolchains under `%USERPROFILE%`, `.gitconfig`, and repos cloned inside `%USERPROFILE%\source\repos`). Making real developer toolchains (Git, Python, Node, pytest) run inside a raw AppContainer requires stamping read ACEs across user-profile toolchains and repo ancestors (which weakens user-profile privacy and takes minutes on large trees) or building a full filesystem broker.
3. **Why Low Integrity (MIC) alone is inferior to `WRITE_RESTRICTED` + per-lane capability SID:**
   - Low Integrity blocks writes to Medium-integrity files (`main_worktree`, `git_common_dir`), and works unprivileged, **but** every Low Integrity process shares the single `S-1-16-4096` label. Therefore: (a) two concurrent lanes labeled Low can overwrite *each other*, (b) any Low process can write to `%LOCALAPPDATA%Low`, and (c) Low Integrity triggers additional UIPI / COM / Schannel / named-pipe breakage in Win32 tools. Combining Low Integrity *on top of* `WRITE_RESTRICTED` is possible for extra defense against cross-process `OpenProcess` injection, but `WRITE_RESTRICTED` with a per-lane capability SID is what provides true per-lane write partitioning.
4. **Separate local user account on Windows:**
   - Provides the cleanest, strongest OS boundary (both write confinement and read secrecy, zero `NUL`/Schannel restricted-token quirks), which is why both `openai/codex` (elevated mode) and `anthropics/sandbox-runtime` (Windows) adopted a dedicated sandbox user. **However, it strictly requires one-time Administrator setup** (creating the local account, provisioning credentials/helper service, configuring directory ACLs), violating the zero-admin requirement for Rung 1. It is a realistic **opt-in admin-provisioned tier**, not an out-of-the-box unprivileged rung.

---

#### 1.3 Linux

| Mechanism | Unprivileged? | Inherited by Descendants? | Writable vs. Read-Only Partition? | Violation Presentation | Support Status | Min OS Version |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Landlock LSM** (`landlock_create_ruleset`, `landlock_add_rule`, `landlock_restrict_self` + `prctl(PR_SET_NO_NEW_PRIVS, 1)`) | **Yes** (no root, no userns, no setuid binary) | **Yes** (inherited across `fork`/`exec`, stackable, cannot be relaxed) | **Yes** (allowlist per path hierarchy: RW on lane/scratch, RO on toolchain & `.git` common dir, omit inaccessible paths). **Limit:** Strictly additive (union of ancestor rules); cannot carve out a deny hole inside an allowed parent | `EACCES` (`errno 13`, Permission denied); `EXDEV` (`errno 18`) for cross-directory rename on ABI v1 without `REFER`. Indistinguishable from standard DAC `EACCES` | **Supported, stable upstream Linux kernel LSM** (active by default on Ubuntu, Debian, Fedora, Arch) | Linux **5.13** (ABI v1); 5.19 (ABI v2 `REFER`); 6.2 (ABI v3 `TRUNCATE`); 6.7 (ABI v4 TCP); 6.10 (ABI v5 `IOCTL_DEV`); 6.12 (ABI v6 IPC scope) |
| **`bubblewrap` (`bwrap --unshare-user`)** | **Yes**, *when* unprivileged user namespaces are allowed. **Blocked by default on Ubuntu 24.04+** (`kernel.apparmor_restrict_unprivileged_userns=1` without `/etc/apparmor.d/bwrap`) and inside nested containers with restricted `uid_map` | **Yes** (private mount namespace inherited by all children; `--die-with-parent` reaps tree) | **Yes** (`--ro-bind`, `--bind`, plus `--tmpfs` / `--ro-bind /dev/null` can actually mask subdirectories inside a RO parent, unlike Landlock!) | `EROFS` (`errno 30`, Read-only file system) on `--ro-bind` writes (distinguishable from ordinary `EACCES`!). `ENOENT` for unbound paths | **Supported, actively maintained** (Flatpak core, used by Anthropic `sandbox-runtime`) | Linux 3.8+ (unprivileged userns) + `bwrap` binary installed |
| **Bare `unshare -Umr`** | Same userns caveats as `bwrap` | Yes | **NO** (restricts zero paths by itself unless paired with explicit `pivot_root` / `mount --bind` + `MS_REMOUNT\|MS_RDONLY` setup) | None (writes succeed!) | Already **rejected** in `host_sandbox_profile.py:631-649` | Linux 3.8+ |
| **`seccomp-bpf` / `seccomp_unotify`** | **Yes** (`PR_SET_NO_NEW_PRIVS`) | **Yes** | **No** (seccomp-BPF cannot dereference path-string pointers in `openat`/`unlinkat`; `seccomp_unotify` path mediation suffers from TOCTOU races between reading guest memory and kernel path lookup unless the supervisor opens the FD itself via `SECCOMP_ADDFD_FLAG_SETFD`, which is complex and fragile) | `EPERM` or `SIGSYS` | Supported kernel API, wrong abstraction for path filtering | Linux 3.5+ (BPF), 5.0+ (`unotify`) |
| **`systemd-run --user` (`ProtectSystem` / `ReadWritePaths`)** | **No** (mount-namespace directives require `CAP_SYS_ADMIN` in the initial userns and are silently ignored or fail in unprivileged `--user` units) | Yes (when privileged) | **Fails / no-op unprivileged** | None (silently unenforced) or unit startup failure | Supported for system services only, **dangerous trap** for `--user` | N/A unprivileged |
| **User-space `ptrace` / `LD_PRELOAD`** | Yes | Partial (`LD_PRELOAD` stripped by static binaries like Go/Rust/musl or setuid; `ptrace` high overhead and breaks debuggers/strace) | Fragile (`LD_PRELOAD` bypassed by direct syscalls or static binaries) | Custom | **Not a security boundary** | N/A |

##### Specific Linux Improvements Needed in `agent-workflows`

- **Fix the Landlock ancestor-union bug (`agent_workflows/host_sandbox_profile.py:2106-2116`):** `_readonly_rule_paths` must verify that NO path in `readonly` is an ancestor of any path in `inaccessible` (or split the ancestor into sibling grants, or refuse with `SandboxProfileError` if an ancestor overlap would leak an `inaccessible` path). Also check `_default_toolchain_roots()` (lines 1945-1975): if `sys.path` or `sys.prefix` points inside `main_worktree`, document or narrow it explicitly.
- **Mask `inaccessible` paths in `bwrap` (`host_sandbox_profile.py:2170-2177`):** If any `inaccessible` path lies beneath a bound `readonly` ancestor, append `--tmpfs <path>` (for directories) or `--ro-bind /dev/null <path>` (for files) after the `--ro-bind` rules so `bwrap` genuinely hides them.
- **Update Landlock FS mask for ABI >= 5:** `landlock_bootstrap_source` (`host_sandbox_profile.py:279-301`) caps `ALL` at ABI 3 (`(1 << 15) - 1`). That remains safe on ABI 4-8 (unhandled bits are not restricted), and `LANDLOCK_ACCESS_FS_IOCTL_DEV` (ABI 5) is deliberately safe to omit when `/dev` is allowed, so no urgent change is required, though ABI 6 `LANDLOCK_SCOPE_SIGNAL` is worth considering later so workers cannot signal sibling processes.

---

### 2. Cross-Platform Strategies That Avoid OS Confinement

#### 2.1 Separate Local Clone Instead of a Git Worktree (`git clone --local`)

- **How it works:** Instead of `git worktree add <repo>/.aw/worktrees/<id>`, create an isolated repository via `git clone --local <repo> <lane>` (or `--no-hardlinks` to prevent hardlink-inode sharing) outside the main repo tree (e.g., in a dedicated temp/cache directory), then `git fetch` the resulting commit back into the main repo after review.
- **Does it remove the observed failure class?** **Partially, not completely.**
  - It **completely eliminates git-plumbing cross-talk**: the worker's `.git` directory is self-contained inside the lane, so `git add`, `git commit`, `git config`, and `.git/hooks` cannot mutate the main checkout's shared `.git` common directory, refs, or hooks. It also removes the need for `driver_owns_git_mutation=True` when you want the worker to commit directly.
  - It **does NOT prevent direct filesystem writes** to the main checkout! A same-user worker that knows or discovers the main repo's path (from `git remote -v` showing `origin = <main_repo>`, from error traces, from `..` traversal if placed under `<repo>/.aw/`, or from environment/history) can still open and edit files in the main checkout directly. Placing the clone *outside* `<repo>` (for example under an OS temp/cache root) and removing the `origin` remote after cloning makes *accidental* `../../../SOMEFILE.md` traversal vastly less likely, which addresses the exact accidental-climb failure described in the brief, though not an arbitrary-path write.
- **Real costs:** Disk space (if `--no-hardlinks`, full copy of `.git/objects`; with `--local` hardlinks on the same filesystem, `.git/objects` is nearly zero-cost, and only the working tree is duplicated; on APFS/Btrfs/ReFS, CoW copies are fast too), clone time for large monorepos (hundreds of MB to multi-GB checkouts), submodule re-initialization, untracked local build caches / `.venv` not copied, and an extra `git fetch` / branch-import step in the driver.

#### 2.2 Copy-Out / Copy-Back (Exported Directory, Diff-Apply Back)

- **How it works:** Copy the tracked working tree into an isolated temporary directory with no `.git` link back to the main repo (or a fresh single-commit orphan repo), run the worker there, compute a diff/patch, and apply it back to the branch in the main repo.
- **Failure modes & what breaks:**
  - **Still does not block OS-level writes** if the worker guesses or reads the main repo path from tool config, shell history, or absolute paths embedded in files.
  - **Git history & workflows break:** `git log`, `git blame`, `git merge-base`, `git diff main...HEAD`, and `aw` record/lifecycle tools that inspect git history or `git_common_dir` break unless a full `.git` clone is included (at which point it reduces to Strategy 2.1).
  - **Absolute paths in build artifacts & virtualenvs break:** Python `.venv` shebangs (`#!/path/to/repo/.venv/bin/python`), CMake `CMakeCache.txt`, compiled Rust/C/C++ incremental artifacts, Node `node_modules` symlinks, and editable installs (`pip install -e .`) embed absolute paths pointing back to the original checkout. Running tests in the copy can accidentally import or mutate files in the original checkout via hardcoded paths!
  - **Submodules & symlinks:** Relative symlinks pointing outside the tree break; git submodules need separate materialization.
  - **Patch fidelity:** Binary files, file mode changes, symlinks, and large refactors can fail cleanly applying via plain `diff`/`patch` (requiring `git format-patch` / `git apply --binary` or `rsync`).

#### 2.3 Per-Run (or Dedicated) Local User Account

- **How it works:** Create a dedicated low-privilege local user account (e.g., `aw-worker`) that has read-only (or no) permissions on the developer's main checkout and home directory, and write permission only on the assigned lane directory. Launch the worker as that user (`sudo -u aw-worker` / `runuser` on Linux/macOS; `CreateProcessWithLogonW` or a helper service on Windows).
- **Strengths:** True OS-enforced boundary on **all three platforms** (Linux, macOS, Windows), inherited by all descendants, supports full writable/read-only/inaccessible partitioning, and avoids restricted-token / `sandbox-exec` quirks.
- **Operational cost & blockers:**
  - **Requires one-time Administrator / `sudo` setup** on every machine (creating the user account, configuring `sudoers` NOPASSWD rules on Linux/macOS or storing credentials / installing a Windows setup service on Windows). Fails the "unprivileged, no prior system configuration" requirement.
  - **File ownership & permission friction:** Files created by `aw-worker` inside the lane are owned by `aw-worker`, so the driver (running as the primary user) needs group-write / ACL inheritance (`setgid`, POSIX default ACLs, or NTFS inherited ACEs) to read, commit, and delete the lane afterward.
  - **Credential & toolchain breakage:** The worker no longer sees the developer's `~/.config`, `~/.gitconfig`, language toolchains installed under `$HOME` (`~/.cargo`, `~/.nvm`, `~/.pyenv`, `%USERPROFILE%\.local`), or API keys/OAuth tokens stored in the developer's home directory or OS Keychain / Credential Manager, unless the driver explicitly proxies or copies them.
  - **Concurrent lane isolation:** A *single* shared `aw-worker` account cannot isolate concurrent sibling lanes from each other without per-lane ACL toggling or a pool of accounts (`aw-worker-1..N`).

#### 2.4 Filesystem-Level Tricks (Read-Only Bind Mounts, Loopback/DMG, `chmod`/`chflags`, Per-Run ACL Changes)

- **Read-only bind mounts (Linux) / read-only loopback or DMG (macOS/Linux):**
  - Mounting a host bind mount requires `CAP_SYS_ADMIN` (root) unless inside an unprivileged user namespace (which is just `bwrap`).
  - Mounting a read-only DMG (`hdiutil attach -readonly`) works unprivileged on macOS, but only mounts a *copy* inside an image; it does not make the live main checkout read-only, so the worker can still write to the real main checkout path!
- **Making the main checkout read-only (`chmod -R a-w`, macOS `chflags -R uchg`, Windows `attrib +R` / NTFS Deny ACE) for the duration of the run:**
  - **Security failure (same-user bypass):** Because the worker runs as the **same UID/SID that owns the files**, the worker (or a tool it invokes) can run `chmod u+w`, `chflags nouchg`, or `icacls` to undo the read-only bit or Deny ACE! (Only `root`'s `chattr +i` on Linux or `chflags schg` on macOS cannot be undone by the owner, and both require root.)
  - **Concurrency hazard:** Breaks any human developer, IDE, language server, or sibling driver process legitimately writing to the main checkout (or `.aw/records/`) concurrently.
  - **Crash-recovery hazard:** If the driver is `SIGKILL`ed, OOM-killed, or the machine reboots mid-run, the developer's entire main checkout is left wedged read-only until manually repaired.
  - **Performance hazard:** Recursively walking and mutating permissions across a 50,000-file repository before and after every turn is slow and mutates `ctime` (triggering full rebuilds in `make`, IDEs, and file watchers).

#### 2.5 Detect-and-Refuse (Pre/Post Snapshot & Integrity Check)

- **How it works:** Before launching the worker, record a manifest of the main checkout (git `HEAD`, `git status --porcelain=v2`, index hash, and file mtime/size/SHA-256 of working-tree + `.git` refs/config/hooks). After the worker exits, verify the main checkout matches the snapshot; if unexpected mutations occurred, quarantine/fail the run (and optionally revert only if no concurrent writer is present).
- **Strengths:** 100% cross-platform, zero privileges, zero toolchain breakage, converts *silent* corruption into a *loud* failure.
- **Failure modes & race conditions:**
  - **Does NOT prevent damage:** If the worker deletes untracked files, overwrites uncommitted human edits, runs `git reset --hard`, or triggers a side effect (e.g., modifying `.git/hooks` that a concurrent human immediately triggers), post-run detection is too late to prevent data loss.
  - **Concurrent human / peer-agent race:** If a human developer or another concurrent `aw` lane legitimately edits a file or commits to `main` during a 5-minute worker turn, naive byte-identical verification produces **false positives**, and **auto-reverting would destroy the human's work!**
  - **Mitigation:** Never auto-revert a shared main checkout. Scope detection to an explicit `detect-only` audit check (comparing against expected driver-owned receipts/locks, or using OS file-event tracing where available), and flag main-checkout drift as a loud `warning`/`quarantine` requiring human review rather than claiming isolation.

#### 2.6 Tool-Layer Permission Systems (Agent CLI Allow/Deny Rules)

- **How it works:** Built-in harness rules such as Claude Code's `permissions.allow`/`deny`, OpenCode's tool permissions, or Codex's approval rules that restrict built-in `Edit`/`Write` tools to paths inside the project directory.
- **Honest assessment:** **Insufficient whenever shell execution is permitted.**
  - Built-in file-edit tool checks only govern the agent's structured file-edit tool calls. As soon as the worker invokes a shell (`bash`, `sh`, `pwsh`, `cmd.exe`, `python -c`, `git -C ../../..`, `sed -i`), the harness cannot reliably parse arbitrary shell syntax, indirection, scripts, Makefiles, or test runners to prove which paths will be written.
  - Security audits of real coding agents (for example the *Beltdown* class of findings) also show that fencing only one tool while leaving companion tools (like unsandboxed `git` or MCP servers) unfenced lets a write inside the workspace (e.g., modifying `.git/config` `core.fsmonitor` or a `Makefile`) execute code outside the boundary.
  - **Value:** Useful as a *first-line UX guardrail* (producing fast, clear error messages when an agent tries an out-of-lane structured edit), **never** a substitute for an OS write boundary.

---

### 3. Comparison Table and Recommendation

#### 3.1 Candidate Comparison Matrix

| Candidate | Platforms | Privilege Required | Inherited by Descendants | Expressiveness (RW / RO / Inaccessible) | Violation Failure Mode | Impl. Effort | Operational Cost | Runtime Probeability |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Linux Landlock LSM** | Linux (>= 5.13) | None | Yes | RW / RO / Inaccessible *(additive only; no deny holes)* | `EACCES` (13) | Low *(shipped)* | Near zero | **High:** two-sided allow/deny subprocess write probe |
| **Linux `bubblewrap` (`bwrap`)** | Linux (userns enabled) | None *(blocked on stock Ubuntu 24.04 AppArmor without admin profile)* | Yes | RW / RO / Inaccessible *(full masking via `--tmpfs`)* | `EROFS` (30) - distinct! | Low *(shipped)* | Low (requires `bwrap` pkg) | **High:** two-sided allow/deny subprocess write probe |
| **macOS `sandbox-exec` (Seatbelt)** | macOS (10.5+, verified active through Sequoia/Tahoe) | None | Yes | RW / RO / Inaccessible *(full last-match-wins allow/deny)* | `EPERM` (1) | Low-Medium (SBPL generator + realpath) | Low (cache/TMPDIR env tuning; OS-upgrade watch) | **High:** two-sided allow/deny subprocess write probe |
| **Windows `CreateRestrictedToken(WRITE_RESTRICTED)` + capability SID + Job Object** | Windows 10 1507+ / 11 (NTFS/ReFS) | None | Yes | **RW / RO only** *(cannot hide readable files)* | `ERROR_ACCESS_DENIED` (5) | Medium (ctypes/Win32 ACL + token + `CreateProcessAsUserW`) | Low-Medium (per-lane ACL stamp & cleanup; NTFS only) | **High:** two-sided allow/deny probe **on target volume** |
| **Windows AppContainer** | Windows 8+ / 10 / 11 | None | Yes | RW / RO / Inaccessible *(default-deny read breaks toolchains)* | `ERROR_ACCESS_DENIED` (5) | High (profile + capability + toolchain ACLs) | **Very High** (breaks user-profile toolchains, git, caches) | High: two-sided probe |
| **Windows Low Integrity (MIC) alone** | Windows Vista+ | None | Yes | Coarse RW/RO *(cannot isolate sibling lanes or block `LocalLow`)* | `ERROR_ACCESS_DENIED` (5) | Medium | Medium (UIPI/Schannel breakage; weak lane isolation) | Medium (passes single-lane probe, **fails** cross-lane isolation probe!) |
| **Dedicated Local User Account + ACLs** | Linux, macOS, Windows | **One-time Admin / `sudo`** | Yes | Full RW / RO / Inaccessible | `EACCES` (13) / Error 5 | Medium-High (OS-specific account + launcher) | **High** (admin provisioning, file ownership, missing user credentials/toolchains) | High: two-sided probe as worker user |
| **Separate Local Clone (`git clone --local`)** | Linux, macOS, Windows | None | N/A | Eliminates `.git` common-dir sharing only; **no OS write boundary** | None on out-of-lane direct writes | Low | Medium (disk/clone time, fetch-back step) | N/A (cannot prove OS denial) |
| **Copy-Out / Copy-Back** | Linux, macOS, Windows | None | N/A | None (OS writes unrestricted) | None | Medium | High (breaks git history, venvs, absolute-path build caches) | N/A |
| **Read-Only `chmod` / `chflags` / ACL on Main** | Linux, macOS, Windows | None | N/A | **Broken** (same-user owner can undo) | Undoable `EACCES` | Low | High (concurrency + crash wedging + rebuild churn) | **Fails adversarial/shell probe** |
| **Detect-and-Refuse Snapshot** | Linux, macOS, Windows | None | N/A | None (post-hoc detection only) | Loud post-run error | Low | Low (false positives with concurrent human edits) | Self-testable as detector, **never** as preventer |
| **Tool-Layer Allow/Deny Rules** | All (agent-dependent) | None | **No** (bypassed by shell) | Structured tools only | Agent tool refusal | Low | Low | **Fails shell-escape probe** |

#### 3.2 Explicit Design Choice and Rationale

We explicitly recommend **Option 2: a per-platform OS-confinement ladder + one honest universal fallback**, and explicitly reject Option 1 ("one universal mechanism").

**Why Option 1 fails:**
- Every truly universal mechanism either (a) requires **containers/VMs** (Docker, Podman, Lima, WSL2/Hyper-V), which the requirements forbid, (b) requires **admin setup** (dedicated local user account + sudoers/Windows helper), which fails the unprivileged bar, or (c) provides **no kernel write boundary** (separate clones, detect-and-refuse, tool-layer rules), which fails to prevent the exact shell-escape and `../` write failure class.

**Why Option 2 fits `agent-workflows` cleanly:**
`agent_workflows/host_sandbox_profile.py` already has the exact architectural skeleton needed: a per-platform ladder (`_SANDBOX_LADDER`), an executed two-sided denial probe (`_denial_checker_source`), a `HostSandboxCapabilities` contract recording `sandbox_mechanism` and `probe_notes`, and fail-closed dispatch (`select_execution_profile` raising `HardModeUnavailableError`).

Extending it requires only **two** new platform rungs plus one explicit capability-precision distinction:

1. **Distinguish `write_confinement` from `read_secrecy` in `HostSandboxCapabilities`:**
   - Add an explicit field or level (for example `sandbox_enforces_read_isolation: bool = False` alongside `supports_os_sandbox: bool = False`), because **Linux Landlock/`bwrap` and macOS `sandbox-exec` can enforce both write confinement and `inaccessible` read isolation**, whereas **Windows `CreateRestrictedToken(WRITE_RESTRICTED)` enforces write confinement ONLY (read-only main checkout, no read secrecy)**.
   - Being explicit in the capability snapshot and CLI output prevents over-claiming on Windows while still delivering the core requirement ("writes outside the lane fail").
2. **Per-platform ladder inside `host_sandbox_profile.py`:**
   - **Linux:** `landlock` -> `bwrap` (fix Landlock ancestor-union check and `bwrap` `--tmpfs` masking).
   - **macOS (`sys.platform == "darwin"`):** `seatbelt` (`sandbox-exec` with generated SBPL).
   - **Windows (`sys.platform == "win32"`):** `win_write_restricted` (`CreateRestrictedToken` with `WRITE_RESTRICTED` + per-lane capability SID + lane NTFS DACL + `CreateProcessAsUserW` + Job Object).
3. **Honest universal fallback (default profile, NEVER `hardened`):**
   - When `execution_profile` is `"default"`, keep the current worktree isolation plus a **pre/post-run main-checkout drift detector** (never auto-reverting shared user edits; emitting a loud finding if unexpected mutations occurred) and report plainly in run metadata: `sandbox: none (detect-only; OS write boundary not active)`.
   - Optionally support **isolated local clones** (`git clone --local` placed outside `<repo>`) when an operator wants the worker itself to run `git commit` without exposing `<main>/.git` (while retaining `driver_owns_git_mutation=True` for linked worktrees).
4. **Close the `agy.py` silent-degradation gap:**
   - Wire `_apply_execution_profile` (or an explicit `HardModeUnavailableError` refusal when `execution_profile == "hardened"`) into `agent_workflows/runners/agy.py` so every runner honors fail-closed semantics consistently.

---

### 4. Minimum Viable Implementation Sketches (Top Two New Candidates)

Both sketches follow the exact contract of `agent_workflows/host_sandbox_profile.py`: zero third-party packages (Python standard library + OS built-ins), executed two-sided denial probe (allowed write MUST succeed; denied write MUST fail), and fail-closed on any unexpected error.

#### 4.1 Candidate A: macOS `sandbox-exec` (Seatbelt SBPL)

##### Sequence of Operations
1. **Canonicalize every path with `os.path.realpath()`** (resolves `/tmp` -> `/private/tmp`, `/var` -> `/private/var`, and symlinked repo paths). Escape backslashes and double quotes for SBPL string literals.
2. **Generate an SBPL profile file** inside `lane_scratch` (for example `aw-seatbelt-profile.sb`):
   ```scheme
   (version 1)
   ;; Start permissive for process execution, dyld, sysctl, Mach IPC, and reads
   ;; to avoid macOS Sequoia/Tahoe upgrade regressions on zsh/xcrun/Rosetta.
   (allow default)

   ;; Block ALL filesystem writes by default.
   (deny file-write*)

   ;; Allow device nodes required by git/shells (e.g., /dev/null, /dev/tty).
   (allow file-write*
       (literal "/dev/null")
       (literal "/dev/zero")
       (literal "/dev/tty")
       (regex #"^/dev/ttys[0-9]+$")
       (regex #"^/dev/fd/[0-9]+$"))

   ;; Allow writes ONLY inside canonicalized writable roots (lane worktree, lane scratch, explicit caches).
   (allow file-write*
       (subpath "<REALPATH_LANE_WORKTREE>")
       (subpath "<REALPATH_LANE_SCRATCH>"))

   ;; Optional: enforce `inaccessible` class for credentials / sibling lanes / control root.
   ;; IMPORTANT: Do NOT deny reading an ancestor of LANE_WORKTREE or GIT_COMMON_DIR;
   ;; if main_worktree is an ancestor of .aw/worktrees/<id>, place sibling/control denials
   ;; specifically on those paths or re-allow (subpath "<REALPATH_LANE_WORKTREE>") AFTER the deny!
   (deny file-read*
       (subpath "<REALPATH_CONTROL_ROOT>")
       (subpath "<REALPATH_CREDENTIAL_SSH>"))
   (allow file-read*
       (subpath "<REALPATH_LANE_WORKTREE>")
       (subpath "<REALPATH_LANE_SCRATCH>")
       (subpath "<REALPATH_GIT_COMMON_DIR>"))
   ```
   *Critical SBPL ordering note:* Because `<repo>/.aw/worktrees/<id>` is physically **inside** `<repo>` (`main_worktree`), a naive `(deny file-read* (subpath "<repo>"))` followed by nothing would block reading the lane itself! Because SBPL is **last-match-wins**, placing `(allow file-read* (subpath "<lane>") (subpath "<git_common_dir>"))` *after* `(deny file-read* (subpath "<repo>"))` works cleanly (and `file-read-metadata` on ancestor directories of `<lane>` should remain allowed so `realpath()`/`getcwd()` succeed: `(allow file-read-metadata)`).
3. **Redirect temp/cache env vars** (`TMPDIR`, `XDG_CACHE_HOME`, `PYTHONPYCACHEPREFIX`, etc.) into `<REALPATH_LANE_SCRATCH>/tmp` so normal CLI tools do not fail writing to `/private/var/folders/...`.
4. **Launch wrapper argv:**
   ```python
   ["/usr/bin/sandbox-exec", "-f", str(profile_path), "--", *argv]
   ```
   (`sandbox-exec` applies the profile via `sandbox_init_with_parameters` / `sandbox_apply` and `execvp`s `argv` directly; all descendants inherit the profile.)

##### Runtime Probe & Proof of Denial (`_probe_macos_seatbelt`)
1. Check `sys.platform == "darwin"` and `Path("/usr/bin/sandbox-exec").is_file()`.
2. Create a `tempfile.TemporaryDirectory(prefix="aw-sb-probe-")`, resolve `tmp = Path(os.path.realpath(tmp))`, and create `allowed = tmp / "allowed"` and `denied = tmp / "denied"`.
3. Write a minimal SBPL profile denying `file-write*` globally and allowing `(subpath "<allowed>")` plus `(literal "/dev/null")`.
4. Write `_denial_checker_source(allowed / "ok.txt", denied / "bad.txt")` **extended with a grandchild check**: have the checker spawn a child subprocess (`subprocess.run([sys.executable, "-c", ...])`) that *also* verifies the denied write fails with `PermissionError` (`errno.EPERM`) and the allowed write succeeds.
5. Run `["/usr/bin/sandbox-exec", "-f", str(profile), "--", sys.executable, str(checker)]` with `_PROBE_TIMEOUT_SECONDS`.
6. Return `(True, ...)` **only if** exit code is `0` (meaning: `sandbox-exec` launched, direct write to `allowed` succeeded, direct write to `denied` raised `OSError` with `EPERM`, AND grandchild write to `denied` was also refused with `EPERM`). Any nonzero exit (including nested-sandbox `sandbox_apply` error or future Apple removal) returns `(False, note)` and fails closed.

---

#### 4.2 Candidate B: Windows `CreateRestrictedToken(WRITE_RESTRICTED)` + Per-Lane Capability SID + Job Object

##### Sequence of Operations (All Unprivileged, Python `ctypes` to `advapi32.dll` / `kernelbase.dll` / `kernel32.dll`)
1. **Generate a unique per-lane capability SID** (zero privileges required):
   - Call `DeriveCapabilitySidsFromName(f"aw.lane.{uuid4().hex}", &capGroupSids, &capGroupCount, &capSids, &capCount)` in `kernelbase.dll`.
   - Use `capSids[0]` (an `S-1-15-3-...` capability SID) as `lane_sid`. Free the returned arrays on cleanup with `LocalFree`.
2. **Grant the lane SID write access ONLY to `lane_worktree` and `lane_scratch`** (and explicit `build_caches` if any):
   - Ensure `lane_scratch` (including `lane_scratch\tmp`) exists before stamping so it inherits the ACE cleanly.
   - For each writable root, call:
     1. `GetNamedSecurityInfoW(path, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, NULL, NULL, &pOldDacl, NULL, &pSD)`
     2. Build an `EXPLICIT_ACCESS_W` granting `FILE_ALL_ACCESS` (or `FILE_GENERIC_READ | FILE_GENERIC_WRITE | FILE_GENERIC_EXECUTE | DELETE | FILE_DELETE_CHILD`) to `lane_sid` with `GRANT_ACCESS` and `SUB_CONTAINERS_AND_OBJECTS_INHERIT`.
     3. `SetEntriesInAclW(1, &ea, pOldDacl, &pNewDacl)`
     4. `SetNamedSecurityInfoW(path, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, NULL, NULL, pNewDacl, NULL)`
   - **Never** modify DACLs on `main_worktree`, `git_common_dir`, or `%TEMP%`! Redirect `TEMP` and `TMP` in the child environment to `lane_scratch\tmp`.
   - On lane teardown (or in a `finally` block), strip the temporary `lane_sid` ACE or delete the ephemeral worktree/scratch directory.
3. **Create the write-restricted primary token:**
   - `OpenProcessToken(GetCurrentProcess(), TOKEN_DUPLICATE | TOKEN_ASSIGN_PRIMARY | TOKEN_QUERY, &hCurrentToken)`
   - Query `GetTokenInformation(hCurrentToken, TokenElevationType, ...)` to check whether `TokenElevationTypeFull` is active:
     - Base flags: `DISABLE_MAX_PRIVILEGE | WRITE_RESTRICTED` (`0x1 | 0x8`).
     - Add `LUA_TOKEN` (`0x4`) **only** if `elevation_type == TokenElevationTypeFull` (prevents `ERROR_INVALID_PARAMETER` 87 on standard non-admin accounts).
   - Call `CreateRestrictedToken(hCurrentToken, flags, 0, NULL, 0, NULL, 1, &restrictSidEntry, &hRestrictedToken)` where `restrictSidEntry` contains **only** `lane_sid` (do NOT include `Everyone` or `Authenticated Users`).
   - Close `hCurrentToken` immediately.
4. **Spawn the worker and bind to a Job Object:**
   - Create a Job Object (`CreateJobObjectW`) with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` so driver exit/timeout cleanly reaps the entire worker process tree (closing Windows' lack of POSIX `os.killpg`).
   - Launch with `CreateProcessAsUserW(hRestrictedToken, NULL, cmdline, NULL, NULL, TRUE, CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT, env_block, cwd, &startup_info, &proc_info)` (inheriting stdout/stderr pipe handles created by the parent).
   - Call `AssignProcessToJobObject(hJob, proc_info.hProcess)`, then `ResumeThread(proc_info.hThread)`.
   - **Close `hRestrictedToken` and `proc_info.hThread` immediately** (prevents `lsass.exe` logon-session reference leaks).
   - Note on `enter_sandbox` architecture: unlike POSIX `argv`-wrapping (`bwrap`, `sandbox-exec`, `landlock` bootstrap), `CreateProcessAsUserW` is a **spawn-time** API. Either (a) wrap via a tiny Python helper bootstrap script invoked by `enter_sandbox` (`[sys.executable, str(win_launcher_py), ...]`) that creates the restricted token + Job Object, spawns `argv`, forwards exit code, and cleans up the lane ACE, OR (b) add a spawn hook beside `enter_sandbox`. The Python bootstrap wrapper preserves `enter_sandbox(...) -> List[str]`'s exact interface across all three OSes!

##### Runtime Probe & Proof of Denial (`_probe_windows_write_restricted`)
1. Check `sys.platform == "win32"`.
2. **Volume-aware probe directory:** Create the probe directory under the target repository/worktree root (or fallback temp dir for host-level `detect_host_capabilities`, plus re-verify volume ACL support via `GetVolumeInformationW` flag `FILE_PERSISTENT_ACLS` `0x00000008` on the actual lane volume at `enter_sandbox` time!).
3. Create `allowed` and `denied` subdirectories.
4. Derive a probe capability SID, stamp `allowed` ONLY with that SID's write ACE, and build the `WRITE_RESTRICTED` token.
5. Spawn a child Python checker via `CreateProcessAsUserW` that verifies **four** things:
   - Reading a pre-created file in `denied` **succeeds** (proves read-only access to main checkout / toolchain works).
   - Writing a file in `allowed` **succeeds** (proves lane is writable).
   - Writing a file in `denied` **fails** with `PermissionError` / `WinError 5` (`ERROR_ACCESS_DENIED`) (proves denial).
   - A **grandchild** subprocess spawned by the checker is **also refused** with `ERROR_ACCESS_DENIED` writing to `denied` (proves inheritance).
   - Bonus hygiene check: attempt opening `NUL` for write (`open("NUL", "w")`) and record the result in `probe_notes` so any `NUL`-device friction is visible immediately rather than failing mysteriously in `git`.
6. Clean up handles and temp directory. Return `(True, ...)` only on exit code `0`.

---

## Trade-offs & Risks

### 1. Mechanisms That Appear to Work But Enforce Nothing (False-Sense-of-Security Catalog)

These are the highest-risk traps because an operator believes confinement is active while writes silently escape:

1. **Linux bare `unshare -Umr`:** Exits 0, creates a user/mount namespace, restricts zero paths. Already rejected in `agent_workflows/host_sandbox_profile.py:631-649`.
2. **Linux `systemd-run --user -p ProtectSystem=strict -p ReadWritePaths=...`:** Unprivileged user managers lack `CAP_SYS_ADMIN` to build mount namespaces; directives can silently fail or be ignored without blocking writes.
3. **Linux Landlock / `bwrap` ancestor overlap:** Putting any ancestor of an `inaccessible` path in `readonly` silently exposes it for reading under Landlock (union semantics) and under `bwrap` (if no `--tmpfs` mask is overlaid). Verified empirically on Linux Landlock ABI 8.
4. **macOS `sandbox-exec` with unresolved symlinks or misordered SBPL rules:** Denying `/var/...` instead of `/private/var/...` misses the resolved vnode path; putting `(allow default)` *after* `(deny file-write*)` silently overrides the deny because SBPL is last-match-wins.
5. **Windows `CreateRestrictedToken` with `DISABLE_MAX_PRIVILEGE` alone (no restricting SIDs):** Strips admin privileges, leaves user SID intact, allows writes to every file the user owns.
6. **Windows `CreateRestrictedToken(WRITE_RESTRICTED)` with `Everyone` (`S-1-1-0`) in `SidsToRestrict`:** Satisfies the secondary check on any directory where `Everyone` has write access, leaking writes outside the lane.
7. **Windows `WRITE_RESTRICTED` on FAT32 / exFAT:** No NTFS DACLs exist on the filesystem; if the probe only ran on `C:\` (NTFS) while the repo lives on `D:\` (exFAT), confinement silently vanishes. Always check `FILE_PERSISTENT_ACLS` / probe on the lane's volume.
8. **Windows Job Objects:** Enforce process termination and resource caps, zero filesystem write confinement.
9. **Same-user `chmod a-w` / `chflags uchg` / `attrib +R` / NTFS Deny ACE:** File owner can revert its own permissions from any shell command.
10. **Agent tool-layer allow/deny lists:** Easily bypassed whenever the agent has a shell tool (`bash`, `pwsh`, `python -c`, `git -C`).

### 2. What Breaks Normal Development Work If Enabled by Default

Any OS-level write confinement (Landlock, `bwrap`, `sandbox-exec`, Windows `WRITE_RESTRICTED`) will break routine developer workflows unless explicitly accommodated:

- **Temporary directories:** Tools write heavily to `/tmp`, `/private/tmp`, `/private/var/folders/...`, and `%TEMP%`/`%TMP%`. **Fix:** Set `TMPDIR`, `TEMP`, and `TMP` to `<lane_scratch>/tmp` before spawning the worker.
- **Language & package caches outside the tree:** `pip` (`~/.cache/pip`, `%LOCALAPPDATA%\pip\Cache`), `uv` (`~/.cache/uv`), `npm`/`pnpm` (`~/.npm`, `%APPDATA%\npm-cache`), `cargo` (`~/.cargo`), `go` (`~/go/pkg`, `GOCACHE`), `pytest` (`.pytest_cache` inside lane is fine, but global caches fail), macOS `xcrun`/Clang module caches (`~/Library/Caches`). **Fix:** Redirect cache env vars (`UV_CACHE_DIR`, `PIP_CACHE_DIR`, `NPM_CONFIG_CACHE`, `GOCACHE`, `PYTHONDONTWRITEBYTECODE=1` or `PYTHONPYCACHEPREFIX`) into `lane_scratch` or pass opt-in `build_caches` in `SandboxPlan`.
- **Worker CLI state & credentials:** Coding agent CLIs (`opencode`, `codex`, `claude`, `agy`, `kiro`) often write session logs, SQLite state, telemetry, or refreshed OAuth tokens under `~/.config/<agent>`, `~/.local/share/<agent>`, `~/.codex`, or `%APPDATA%\<agent>`. Blocking those silently breaks agent startup! Each runner adapter must either redirect the agent's state dir via its env var into `lane_scratch` or explicitly allowlist the narrow agent state directory (never all of `$HOME`).
- **Device files:** Git and shells open `/dev/null` for read-write (already noted at `agent_workflows/host_sandbox_profile.py:1996-2000`); interactive/PTY tools open `/dev/tty`. On Windows, verify `NUL` and `CONOUT$` behavior under `WRITE_RESTRICTED`.
- **Git commits inside linked worktrees:** With `git_common_dir` read-only, `git add` and `git commit` inside the worker fail by design. If a workflow expects the worker to commit, either keep `driver_owns_git_mutation=True` (current `agent-workflows` design) or switch lane provisioning to an isolated `git clone --local` so the worker's `.git` lives inside its writable lane.
- **Windows Schannel / DPAPI / Local SQL / IPC:** Restricted tokens on Windows can break Windows Integrated Authentication (`SEC_E_NO_CREDENTIALS`) or certain local named pipes/COM servers; HTTPS API calls to LLM providers (using TLS client sockets with API keys) generally work with `WRITE_RESTRICTED` because network sockets are not blocked by `WRITE_RESTRICTED` (unlike zero-capability AppContainer), but Schannel cert-cache writes should be verified empirically on Windows.

### 3. Consequence of Not Supporting "Readable But Not Writable" vs. "Inaccessible"

- If a mechanism **cannot express "readable but not writable"** (e.g., raw AppContainer without toolchain/repo read ACEs, or `chroot`), the worker cannot read the toolchain, shared libraries, repository decision logs, sibling documentation, or `.git` history (`git status`/`git diff`/`git log`), breaking real coding tasks immediately.
- Conversely, Windows `WRITE_RESTRICTED` **can** express "readable but not writable", which satisfies normal reading of repo-wide docs and toolchains, **but cannot express "inaccessible"** (blocking reads of `~/.ssh`, `~/.aws`, or sibling lanes). On Windows, `host_sandbox_profile.py` must therefore clearly distinguish **write confinement** (proven) from **credential/read secrecy** (not proven under `WRITE_RESTRICTED`) rather than silently claiming parity with Linux Landlock/`bwrap` or macOS `sandbox-exec`.

---

## What I Verified vs. What I Inferred

### Directly Verified (Code Inspection + Live Execution)

1. **Inspected live `agent-workflows` repository files:**
   - Read `agent_workflows/host_sandbox_profile.py` (all 2,654 lines): verified the Linux-only ladder (`landlock`, `bwrap`, rejected `userns`), `_denial_checker_source`, `SandboxPlan` (`writable`, `readonly`, `inaccessible`, `git_common_dir`, `driver_owns_git_mutation=True`), `_default_toolchain_roots`, `enter_sandbox`, and `select_execution_profile`.
   - Read `agent_workflows/runners/oc.py` (lines 2420-2565, 3200-3260) and grepped `agent_workflows/runners/`: verified `oc_runipd.py` is now `agent_workflows/runners/oc.py`, verified `codex.py` and `kiro.py` also wire `_apply_execution_profile`, and verified `agy.py` still ignores `execution_profile`.
2. **Empirically executed a Linux Landlock test on this Linux host:**
   - Ran an isolated Python script in a temporary directory on Linux (Landlock ABI 8 reported by `syscall(444, NULL, 0, LANDLOCK_CREATE_RULESET_VERSION)`).
   - Granted read-only access to `parent/` and omitted `parent/secret/`.
   - **Observed result:** Reading `parent/secret/data.txt` **succeeded** (`secret-value`), while writing to it failed with `errno 13 (Permission denied)`. This empirically proves Landlock's ancestor-union behavior and confirms that the docstring comment at `agent_workflows/host_sandbox_profile.py:2109-2112` is incorrect.

### Verified From Primary Official Documentation & Public Source References (Accessed 2026-12-29)

3. **Linux:** Landlock ABI versions 1-6, `PR_SET_NO_NEW_PRIVS`, additive path-beneath rule semantics (`docs.kernel.org/userspace-api/landlock.html`), and Ubuntu 24.04 `kernel.apparmor_restrict_unprivileged_userns=1` blocking stock `bwrap`.
4. **macOS:** `sandbox-exec(1)` and `sandbox_init(3)` deprecation since macOS 10.12 Sierra, continued presence through macOS Sequoia/Tahoe, SBPL last-match-wins semantics, `EPERM` denial errno, `fork`/`exec` inheritance, App Sandbox static-entitlement architecture, and Endpoint Security's restricted `com.apple.developer.endpoint-security.client` entitlement + app-bundle/System-Extension requirement (`developer.apple.com`).
5. **Windows:** `CreateRestrictedToken` flags (`DISABLE_MAX_PRIVILEGE=0x1`, `LUA_TOKEN=0x4`, `WRITE_RESTRICTED=0x8`) and write-only restricting-SID evaluation (`learn.microsoft.com`), `CreateProcessAsUserW` waiving `SeAssignPrimaryTokenPrivilege` for restricted copies of the caller's own primary token (`learn.microsoft.com`), `DeriveCapabilitySidsFromName` availability on Windows 10 1507+ (`learn.microsoft.com`), `SetNamedSecurityInfoW` `LABEL_SECURITY_INFORMATION` needing `WRITE_OWNER` rather than `SeSecurityPrivilege`, removal of `JOBOBJECT_SECURITY_LIMIT_INFORMATION` in Windows Vista (`learn.microsoft.com`), AppContainer `ALL APPLICATION PACKAGES` read exclusion on `%USERPROFILE%`, and Windows Sandbox requiring Pro/Enterprise/Education + Hyper-V virtualization (`learn.microsoft.com`).
6. **Production agent sandbox precedents:** Anthropic `@anthropic-ai/sandbox-runtime` (`sandbox-exec` on macOS, `bwrap` on Linux, dedicated user + WFP on Windows) and OpenAI `openai/codex` (`windows-sandbox-rs` using `CreateRestrictedToken` + `WRITE_RESTRICTED` + capability SIDs + elevated user mode, including tracked issues on `LUA_TOKEN` error 87, `Everyone` SID leakage, ACL-stamping latency, and `lsass.exe` handle leaks).

### Inferred / Not Directly Executed in This Environment

7. **macOS and Windows execution:** This research ran on a Linux host; **no macOS `sandbox-exec` command or Windows Win32 API call was executed directly.** All macOS and Windows behaviors, edge cases, and implementation sketches above are derived from primary documentation and public production implementations and **must be executed and verified on real macOS (Apple Silicon + Intel, Sequoia/Tahoe) and Windows 10/11 (standard user + elevated admin) hosts before shipping.**

---

## Open Questions / Unverified Claims

1. **Windows `NUL` (`\Device\Null`) and console writes under `WRITE_RESTRICTED` without `Everyone`:**
   - *Uncertainty:* If `SidsToRestrict` contains *only* the per-lane capability SID (omitting `Everyone`), does `git`, `python`, or `node` opening `NUL` for write (`> NUL` or `open("NUL", "w")`) fail with `ERROR_ACCESS_DENIED` on Windows 10/11?
   - *What would settle it:* Run the Candidate B probe on Windows 11 (standard user) testing `open("NUL", "w")`, `git status`, `git diff`, and `python -m pytest` inside the `WRITE_RESTRICTED` token. If `NUL` fails, test whether adding a narrow device/logon SID or handling inherited stdout/stderr suffices without re-introducing `Everyone` write leaks on `%PUBLIC%` or `C:\Windows\Temp`.
2. **Windows `CreateRestrictedToken` accepting `DeriveCapabilitySidsFromName` SIDs across Windows 10/11 builds:**
   - *Uncertainty:* Some reports note `ERROR_INVALID_PARAMETER` (87) on certain Windows builds depending on flag combinations (`LUA_TOKEN` on standard users, or specific SID authorities in `SidsToRestrict`).
   - *What would settle it:* Matrix test of `CreateRestrictedToken` with `DeriveCapabilitySidsFromName` capability SID (`S-1-15-3-...`) vs. group SID (`S-1-5-32-...` / custom logon SID) on Windows 10 22H2 and Windows 11 23H2/24H2, under both a standard user account and an admin account (unelevated and elevated).
3. **Windows HTTPS / LLM API clients (`opencode`, `codex`, `agy`, `kiro`, Python `ssl`, Node `fetch`) under `WRITE_RESTRICTED`:**
   - *Uncertainty:* Does Schannel or Windows cert-store caching attempt registry/filesystem writes under `%APPDATA%\Microsoft\SystemCertificates` or `HKCU` that fail under `WRITE_RESTRICTED` and break outbound HTTPS API calls to model providers?
   - *What would settle it:* Execute a real end-to-end turn (or HTTPS TLS request using both OpenSSL-backed Python/Node and Schannel-backed `curl.exe`/PowerShell `Invoke-WebRequest`) inside the Candidate B wrapper on Windows 11.
4. **macOS `sandbox-exec` with real coding-agent CLIs (`opencode`, `codex`, `agy`, `kiro`) on macOS Sequoia and Tahoe:**
   - *Uncertainty:* Which exact agent-specific state/config paths (SQLite DBs, auth token refresh caches, Unix domain sockets, Keychain access) require write allowlisting or env-var redirection under `(allow default)` + `(deny file-write*)`?
   - *What would settle it:* Run each supported agent CLI wrapped in the Candidate A SBPL profile on macOS 15 Sequoia and macOS 26 Tahoe, inspecting Unified Log (`log stream --predicate 'subsystem == "com.apple.sandbox"'`) for `deny(1) file-write*` events during a real edit + `pytest` turn.
5. **macOS `sandbox-exec` lifetime / Apple removal horizon:**
   - *Uncertainty:* Apple has kept `sandbox-exec` deprecated for a decade (since 10.12 Sierra) with no announced removal date, but could remove or restrict it in a future macOS release.
   - *What would settle it:* Nothing short of an Apple announcement or beta release; operationally, the **executed denial probe + fail-closed contract** ensures `agent-workflows` will detect any breakage immediately rather than silently running unsandboxed.
6. **Clean-delta repositories and Windows/macOS read-only project resolution:**
   - *Uncertainty:* `agent_workflows/runners/oc.py:2494-2499` currently refuses `hardened` mode on clean-delta repos because `<AW_HOME>/projects/<id>/{config,system,records}` is not granted read access. Under macOS `(allow default)` + `(deny file-write*)` and Windows `WRITE_RESTRICTED`, those paths *would* be readable by default, creating a behavioral difference vs. Linux unless intentionally harmonized.
   - *What would settle it:* A maintainer design decision on whether `SandboxPlan` should add an explicit `aw_project_readonly` root across all platforms or keep clean-delta refused uniformly.

---

## Sources & References

### Repository Files Inspected (Local Checkout of `https://github.com/fariello/agent-workflows`)
- `agent_workflows/host_sandbox_profile.py` (lines 1-2654): Published guarantees, Linux ladder (`_probe_landlock`, `_probe_bwrap`, `_probe_userns`), `_denial_checker_source`, `_default_toolchain_roots` (lines 1945-1975), `SandboxPlan` and `build_sandbox_plan` (lines 1984-2100), `_readonly_rule_paths` (lines 2106-2116), `enter_sandbox` (lines 2119-2193), `select_execution_profile` (lines 2200-2226).
- `agent_workflows/runners/oc.py` (lines 2420-2565, 3200-3260): `_apply_execution_profile`, `_git_common_dir`, `_hardened_credential_paths`, and launch-path sandbox integration.
- `agent_workflows/runners/codex.py` (lines 929-1018, 1715): Parallel `_apply_execution_profile` integration.
- `agent_workflows/runners/kiro.py` (lines 864-947, 1554): Parallel `_apply_execution_profile` integration.
- `agent_workflows/runners/agy.py` and `agent_workflows/runner_profile_wizard.py` (line 818): Confirmation that `execution_profile` is currently ignored on Antigravity.

### External Primary Documentation & Engineering References (Accessed 2026-12-29)
- **Linux Landlock LSM (Official Kernel Docs):**
  - *Landlock: unprivileged access control* - https://docs.kernel.org/userspace-api/landlock.html
  - *Landlock: Security design* - https://docs.kernel.org/security/landlock.html
  - *Landlock: system-wide management* - https://docs.kernel.org/admin-guide/landlock.html
- **macOS App Sandbox & Endpoint Security (Apple Developer Documentation):**
  - *App Sandbox* - https://developer.apple.com/documentation/security/app_sandbox
  - *Protecting user data with App Sandbox* - https://developer.apple.com/documentation/security/app_sandbox/protecting_user_data_with_app_sandbox
  - *Endpoint Security* - https://developer.apple.com/documentation/endpointsecurity
  - *`com.apple.developer.endpoint-security.client` Entitlement* - https://developer.apple.com/documentation/bundleresources/entitlements/com_apple_developer_endpoint_security_client
- **Windows Security, Tokens, ACLs, AppContainer, Job Objects, Windows Sandbox (Microsoft Learn):**
  - *`CreateRestrictedToken` function (`securitybaseapi.h`)* - https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken
  - *Restricted Tokens (including `CreateProcessAsUser` privilege waiver)* - https://learn.microsoft.com/en-us/windows/win32/secauthz/restricted-tokens
  - *`CreateProcessAsUserW` function (`processthreadsapi.h`)* - https://learn.microsoft.com/en-us/windows/win32/procthread/createprocessasuserw
  - *`DeriveCapabilitySidsFromName` function (`securitybaseapi.h`)* - https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-derivecapabilitysidsfromname
  - *`CreateAppContainerProfile` function (`userenv.h`)* - https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createappcontainerprofile
  - *`SetNamedSecurityInfoW` function (`aclapi.h`)* - https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-setnamedsecurityinfow
  - *Mandatory Integrity Control* - https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control
  - *Job Objects (and Vista removal of `JOBOBJECT_SECURITY_LIMIT_INFORMATION`)* - https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
  - *Windows Sandbox Overview* - https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-overview
- **Production Coding-Agent Sandbox Precedents:**
  - *Anthropic Sandbox Runtime (`@anthropic-ai/sandbox-runtime`)* - https://github.com/anthropics/sandbox-runtime
  - *OpenAI Codex CLI (including `windows-sandbox-rs`)* - https://github.com/openai/codex
