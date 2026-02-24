# OmniForge Forensic Audit

- Generated: `2026-02-24T08:33:33.572467+00:00`
- Root: `/Users/carriefetes/Documents/legion/scripts`
- Files scanned: `11`
- Lines scanned: `422`
- Findings: `high=4` `medium=0` `low=1`

## Folder Coverage
- `.`: 11 files

## Findings (Top 250 by Severity)
- [HIGH] `hardcoded_password_like` at `deploy_omniforge_printer.sh:19` -> `PASSWORD="$3"`
- [HIGH] `hardcoded_password_like` at `deploy_omniforge_printer.sh:29` -> `SSH_CMD=(sshpass -p "$PASSWORD" ssh -o StrictHostKeyChecking=no -p "$PORT" "${USER_NAME}@${HOST}")`
- [HIGH] `hardcoded_password_like` at `deploy_omniforge_printer.sh:30` -> `SCP_CMD=(sshpass -p "$PASSWORD" scp -o StrictHostKeyChecking=no -P "$PORT")`
- [HIGH] `hardcoded_password_like` at `forensic_audit.py:60` -> `re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret|token)\b.{0,40}[=:]"),`
- [LOW] `todo_fixme` at `forensic_audit.py:65` -> `"todo_fixme": ("low", re.compile(r"(?i)\b(TODO|FIXME|HACK|XXX)\b")),`
