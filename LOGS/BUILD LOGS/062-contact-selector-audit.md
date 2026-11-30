# Contact-selector review and focused regression test — 2026-11-30

Branch: `development/logical-export`

## Issues found and corrected
1. Repeated participant addresses in one thread incorrectly identified a one-to-one conversation as a group. Group detection now uses **distinct addresses**.
2. The first picker appended contact matches to an existing manual selection, risking unrelated conversation collection. **Use only these contacts** now replaces the entire selected set and clears the prior authorization checkbox.
3. Multiple inconsistent saved names for one phone address created duplicated picker entries. The index now keys by address and explicitly displays conflicting labels; different numbers remain separate.
4. The existing **Select first 50** operation could add hidden/previously selected threads, potentially exceeding the 50-thread cap. It now replaces selection with up to the first 50 **visible** rows.
5. Reusing a catalog after a phone/case switch or an RCS AppOp change risked mismatched selection. Phone/case are bound to the loaded catalog, stale catalogs are immediately invalidated during reload, and any permission change invalidates selected threads.
6. Applying a contact-only choice now clears the search text so all selected conversation rows can be reviewed.

## Tests actually executed
A locally reconstructed copy of the committed `desktop/contact_selection.py` and `desktop/test_contact_selection.py` passed **8/8 synthetic unit tests** with Python. Cases: saved name search, duplicate names on different numbers, unsaved number search, invalid/empty selection, repeated participants, repeated thread IDs, conflicting saved names, 50-thread cap. This does **not** establish that the entire GitHub checkout, Tkinter GUI, or Android USB integration ran locally.

## Important limitations and open validation
- The feature indexes contact-number labels in the date-scoped message catalog, **not every phone address-book record**. One contact with multiple numbers requires explicitly selecting all applicable numbers.
- Identity is not attested. Phone number formatting may differ by source. Group threads contain other participants and require an affirmative warning.
- Android's source catalog combines canonical recipient IDs with observed SMS and bounded MMS address records. On some devices, MMS address rows could include the handset's own number. Verify participant mappings on the physical Pixel before treating contact matching as exhaustive or exclusively correspondent-specific.
- Restricted Android 17 provider RCS visibility remains device-dependent; no RCS-only private database extraction is promised.
- Full repo test suite, Windows Tk GUI, and physical Pixel USB/end-to-end PDF validation remain necessary. Existing CI runs on PR or manual dispatch, not ordinary development-branch pushes.

## Suggested technician commands
```powershell
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p 'test_*.py'
.\Launch-Neverklear.cmd
```

If the current Android debug companion with RCS access is already installed, the new contact picker is desktop-only and no APK rebuild is required. To install the debug companion afresh, see `scripts/Build-Android.ps1`.
