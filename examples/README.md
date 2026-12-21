# Examples

Small, synthetic, privacy-safe examples that show the skills working without a real media library.

## Collection reconciliation demo

`examples/reconciliation/` contains two tiny inventories:

- `local.json` — synthetic local library (`{"items": [...]}` wrapper is accepted).
- `share.json` — synthetic external collection list.
- `report.json` / `report.txt` — committed output from the command below.

Run it from the repository root:

```bash
python skills/collection-reconciliation/scripts/reconcile.py \
  --baseline examples/reconciliation/local.json \
  --candidate examples/reconciliation/share.json \
  --report-out examples/reconciliation/report.json \
  --text-out examples/reconciliation/report.txt
```

Expected summary: `missing=1 covered=1 local_only=1 review=0` — *Interstellar* is available externally but missing locally, *Inception* is local-only, and two different releases of *Toy Story* collapse into one covered title.

Malformed inventories (for example a JSON object without an `items` array, or an item that is not an object) now fail with a clear argparse error and exit code 2 instead of a traceback.

## Notes

- All examples use placeholder paths such as `D:/VideoLibrary/...` and `share:/...`.
- No real media names, account identifiers or personal paths are included.
- Add new examples with synthetic data only, and include the exact command used to regenerate committed output.