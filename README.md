# SEBA Naming Assistant: three-source edition

## Data precedence
1. Reviewed stack mappings: `data/reviewed_stack.csv` (reconstructed from your final pasted review; 332 rows).
2. Schneider naming reference: `data/schneider.csv` (4728 rows from supplied workbook).
3. Historical manual mappings: `data/manual_low_priority.csv` (lower priority, used when no reviewed/Schneider exact match exists).

No data source is overwritten by another. Conflicting reviewed mappings are preserved and shown together. Historical manual mappings are not substituted for reviewed mappings.

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Important provenance
The reviewed stack CSV was carefully reconstructed from the final list pasted in the conversation, rather than read from the original edited workbook. The historical manual CSV was reconstructed from the earlier pasted mapping list; entries without a mapped name were excluded. Review both CSVs before production use. Generated names are suggestions, not Schneider approvals.

_______________________________________________________________-------------------------------