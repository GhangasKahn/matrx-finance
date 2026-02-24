# Zero-Trust 3D/Printer Forensic Audit

Generated UTC: 2026-02-24T15:52:56Z
Repository: /Users/carriefetes/Documents/legion

## Scope
- Full filesystem walk of all files excluding .git.
- Path-name keyword scan (3D/printer domain terms).
- File-content keyword scan using ripgrep binary-text mode.
- Directory-name keyword scan.
- ZIP archive listing scan (member names).

## Keyword Policy
3d, 3d print, printer, filament, extruder, nozzle, hotend, bed mesh, gcode, klipper, moonraker, firmware, neptune, opennept4une, display connector, omniforge, stepper, slicer, resin, fdm.

## Results Summary
- Total files scanned: 9379
- Raw suspect files (path/content match): 1
- Normalized suspect files (excluding self-generated audit artifact): 0
- Clean files: 9379
- Suspect directories: 0
- ZIP listing hits: 0

## Notes
- The only raw hit was: reports/forensics/3d_zero_trust_audit.md (self-reference from keyword list in this report).
- No active repository source/deploy/test/docs files matched 3D/printer keywords after normalization.

## Git Deletion State (3D Stack Purge)
- 3D/printer-related files currently staged as deletions in working tree: 82
- This confirms removal is present locally and will be removed from the repo history on next commit/push.

## Artifacts
- Full per-file classification map: reports/forensics/3d_forensic_file_map.csv
- Path-hit raw list: /tmp/legion_3d_path_hits.txt
- Content-hit raw list: /tmp/legion_3d_content_hits.txt
- ZIP listing scan: /tmp/legion_zip_listing.txt

## Conclusion
Audit status: CLEAN for active filesystem content with respect to 3D/printer overlap.
