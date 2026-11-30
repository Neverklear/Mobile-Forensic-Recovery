# Contact-based selective USB acquisition — November 30, 2026

## Implemented
- Added **Select by contact…** to the desktop's main USB acquisition screen.
- The contact picker indexes saved contact labels and telephone addresses **already observed in the current, date-scoped authorized phone conversation catalog**.
- Search matches exact saved-label text or partial contact name/phone number (case-insensitive); multi-selection supports choosing multiple contact-number entries.
- A selected contact-number entry resolves to every associated conversation thread in the loaded catalog. Those IDs are sent to the existing explicit-thread phone acquisition command with the same preset or custom date range. No unselected conversation is silently added.
- Distinct numbers carrying the same saved display name are separate entries. The user may explicitly select both; labels are not independently verified identities.
- Group conversations are flagged, and a confirmation explains that the entire selected group thread (including other participants) is acquired.
- Existing 50-thread cap, authorization checkbox, integrity verification, and PDF workflow remain intact.
- Source phone serial and case ID are checked against the loaded catalog immediately before acquisition; switching phones or cases requires a fresh load.
- Added synthetic tests in `desktop/test_contact_selection.py`.

## Limitations / follow-up
- This is **contact-based selection among accessible message conversations**, **not a full unrelated phone address-book export**. A saved contact with no visible conversation in the chosen period will not appear.
- Phone-side READ_CONTACTS permission is needed to resolve most saved names. Unresolved participants remain selectable as numbers.
- Matching phone number formatting and aliases follows the source provider's supplied address labels. Contacts spanning multiple numbers must be selected explicitly. Contact identity is not independently established.
- Android 17 restricted RCS visibility remains dependent on the device's provider and explicit RCS AppOp permission. Contact selection cannot recover records unavailable to the provider.
- Group-chat export includes all records in the group thread; it is not filtered by individual sender.
- Live Pixel USB test, Android 17 RCS contact matching, PDF review, and full regression tests are still required. GitHub's existing desktop CI is triggered by pull requests and manual workflow dispatch, not each development-branch commit.

## Suggested testing
`python -m unittest discover -s desktop -p 'test_*.py'`
`python desktop/viewer.py`

Choose custom From/Through or a preset, click Load conversations and contacts, then Select by contact. Search for a known saved name, add matching threads, review the checked rows, and acquire. Verify source SHA-256 and the derived PDF, then repeat with a known group conversation.
