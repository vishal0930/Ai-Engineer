# Q4 test inputs

Run each file with a new `--call-id` while `nudge_engine.py` is running.
The text simulator sends one utterance per second through the same WebSocket
ingestion endpoint used by the audio replay path.

| File | Expected result |
|---|---|
| `01_compliance_gap.txt` | High-priority missing-disclosure nudge |
| `02_risky_statement.txt` | High-priority absolute-coverage compliance risk |
| `03_customer_signals.txt` | Frustration, cross-sell, and buying-signal nudges |
| `04_no_signal.txt` | No nudge; demonstrates false-positive suppression |
