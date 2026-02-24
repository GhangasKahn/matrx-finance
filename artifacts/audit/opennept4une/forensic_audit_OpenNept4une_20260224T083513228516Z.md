# OmniForge Forensic Audit

- Generated: `2026-02-24T08:35:13.226884+00:00`
- Root: `/private/tmp/OpenNept4une`
- Files scanned: `80`
- Lines scanned: `19324`
- Findings: `high=2` `medium=8` `low=1`

## Folder Coverage
- `.`: 6 files
- `.github`: 1 files
- `dtb`: 4 files
- `img-config`: 26 files
- `mcu-firmware`: 7 files
- `orca-profiles`: 3 files
- `pictures`: 1 files
- `printer-confs`: 32 files

## Findings (Top 250 by Severity)
- [HIGH] `hardcoded_password_like` at `img-config/base_image_configuration.sh:33` -> `h="$(getent passwd "$u" | cut -d: -f6 || true)"`
- [HIGH] `hardcoded_password_like` at `img-config/dev-image-cleanup.sh:19` -> `USER_HOME="$(getent passwd "$USER_NAME" | awk -F: '{print $6}')"`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:2` -> `host: 0.0.0.0`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:8` -> `10.10.0.0/16`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:9` -> `10.0.0.0/8`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:10` -> `127.0.0.0/8`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:11` -> `169.254.0.0/16`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:12` -> `172.16.0.0/12`
- [MEDIUM] `hardcoded_ipv4` at `img-config/printer-data/moonraker.conf:13` -> `192.168.0.0/16`
- [MEDIUM] `hardcoded_ipv4` at `supported-wifi-adapters:727` -> `dvb-fe-xc5000c-4.1.30.7.fw         rtl8852au_config`
- [LOW] `todo_fixme` at `printer-confs/base.cfg:515` -> `# Gcode Hack to trigger the mainboard fan from printer boot`
