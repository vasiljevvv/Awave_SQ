# AwaveSQ — Windows installation and update policy

Status: implementation requirements and installer configuration.

## Installer identity and upgrade behavior

- Use Inno Setup for the Windows x64 installer.
- Keep one stable Inno Setup `AppId` for every release. Do not generate a new AppId per version.
- Keep the default installation directory at `%ProgramFiles%\\AwaveSQ`; honor the previous installation directory when upgrading.
- A new installer must detect the existing AwaveSQ installation and use Inno Setup's previous-version uninstall flow before copying the new application files.
- Close a running AwaveSQ process through the installer's application-close handling. Do not silently terminate it while unsaved work may exist.
- Do not launch the application automatically after a silent installation.
- Prevent accidental downgrade by comparing installed and incoming semantic versions in a future installer enhancement; downgrade should require an explicit user choice.
- Preserve the existing Start Menu and desktop shortcut choices where supported.

## User data separation

Application binaries and user data must never share a directory.

- Application binaries: `%ProgramFiles%\\AwaveSQ`.
- User settings, calibration files, measurement sessions, custom target curves, PEQ presets and projects: a stable per-user directory under `%LOCALAPPDATA%\\AwaveSQ`.
- Diagnostic WAV files: `%LOCALAPPDATA%\\AwaveSQ\\Diagnostics`.
- Pre-update backup snapshots: `%LOCALAPPDATA%\\AwaveSQ\\Backups`.

The exact data root must be centralized in one application path service. Do not build different paths independently in UI modules. Use an explicit stable path under `LOCALAPPDATA` rather than depending on Qt organization/application naming defaults. If `LOCALAPPDATA` is unavailable, fall back to `%USERPROFILE%\\AppData\\Local\\AwaveSQ` and create the directory before writing.

## Update transaction

1. Verify installer package integrity and supported architecture.
2. Detect installed AwaveSQ version and installation path.
3. Check free disk space and ensure the application is closed.
4. Create a timestamped backup of user settings and project metadata before modifying application files. Large raw WAV/measurement data should not be duplicated by default; preserve them in place and include their paths in the backup manifest.
5. Run the previous version's registered uninstaller using the stable AppId. User data must remain outside the application directory and must not be included in uninstall deletion rules.
6. Install the new version into the previous installation directory.
7. Verify required executable/runtime files and write the installed version metadata.
8. Offer to launch the new version.
9. If installation fails, retain the backup and provide a clear recovery route. A future transactional updater may restore the previous application payload; do not claim automatic rollback until implemented and tested.

## Installation modes

- **Update:** remove old application binaries, install the new version, preserve all user data.
- **Repair/reinstall:** reinstall application binaries without deleting projects, calibration files, settings or diagnostics.
- **Uninstall application:** remove application binaries and shortcuts only.
- **Full cleanup:** offer a separate, explicit confirmation to delete user data. Never make this the default uninstall behavior.

## Compatibility and migration

- Store a schema version with persistent settings/projects.
- Each release must include an idempotent migration step from supported prior schema versions.
- Back up persistent settings before migration.
- If migration fails, preserve the original data and explain the recovery path; never overwrite the only copy.
- Keep a migration log with source schema, target schema, result and application version.

## Validation before shipping

Test on a clean Windows profile and on a machine with the previous beta installed:

- fresh install;
- upgrade over the previous beta;
- upgrade while AwaveSQ is running;
- preserve settings, microphone calibration files, diagnostics and sample projects;
- repair/reinstall;
- normal uninstall leaves user data intact;
- explicit full cleanup removes only AwaveSQ user data;
- interrupted install and insufficient disk space;
- paths containing spaces and non-Latin Windows usernames;
- verify Start Menu and desktop shortcuts;
- verify that the installed version and uninstaller entry show the correct version.

Do not describe the update flow as fully tested until these scenarios have been exercised on Windows.
