# CV03-FILTER01 historical subset audit
2026-12-01. Local Python execution on artifact 15351332900, 32 raw CSVs and saved peak2-watch CSVs. Summary logic copied from blob 38d9109bd15716d1a6d0961df8bf9452f7142dc3. Actual stdout:
```
bars            41600
events            964
summary_rows       96
active              0
symbols 32
PASS: saved peak event subset, not full engine or UI
```
Assertions: session count >=1 and new flag equals last data date. Scope limited to saved continuation/pending/reentry transitions; not a fresh engine run, live feed, full UI or validation of active lifecycle. Zero active rows does not prove active handling. Automatic scanning and durable history remain open. No main changes.
