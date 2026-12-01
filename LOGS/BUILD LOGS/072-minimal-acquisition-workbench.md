# Minimal acquisition workbench redesign — 2026-11-30

## Field problem
At 1600×900 the prior Windows UI displayed a large three-line brand header, three tabs, separate Phone / Date / Confirm / Conversations regions, many troubleshooting buttons, an always-visible but idle progress bar and a conversation table squeezed to approximately one or two visible records. Repeated rearrangements made core buttons visible but did not fix the screen hierarchy.

## UX objective
**One task on the Acquire tab:** connect → load scope → check conversations → Acquire. Secondary tools do not compete with the case workflow. Preserve dual, *phone-side* All versus One Contact loading paths and original verification semantics; this change is desktop layout only.

## Workbench changes
- Shrink title bar to two short lines with a 38px brand logo and a Help button linking directly to `https://www.neverklear.tech`.
- Use only **Acquire** and **Results & Export** tabs. Move the full Quick start guide into **Help > Quick start guide** (on-demand window).
- Keep **Phone** to one compact row: device, refresh, case ID and read-only RCS status. Put **Open Android companion/permissions** and **Manage RCS access** in **Tools**.
- Keep **Message scope** to one line: date preset, SMS, MMS/RCS-like, include media. Hide exact start/end date inputs until **Custom dates…** is clicked. If dates remain populated while hidden, label the toggle **Custom dates (active)…**.
- Put **All conversations** and **Choose one contact…** directly in the **Conversations** header, keeping these independent acquisition-entry paths obvious.
- Give the searchable, checkable conversation table the expandable center of the screen. Show only a short selection hint and select all/clear controls when a contact/manual subset is active. Remove the redundant **Show checked** toolbar action and duplicate status strings.
- Pin a compact **evidence action footer** at the bottom of Acquire with selected conversation count, estimated message counts, output folder and Browse, authorization and an explicit dynamic **Acquire N selected / Acquire all N** button.
- Show the animated acquisition progress bar, phases, elapsed time and Cancel only when an acquisition or derived export is actually running; hide the unused progress bar while idle.
- Simplify Results & Export to **Open evidence ZIP**, **Save readable case reports**, **Save photos/videos**, **Open case folder**. Move full PDF, separate RCS import and other auxiliary functions to **File**.
- Keep **View > Themes** for Clean / Matrix / Cherry Blossom; no separate theme selector competing in the workbench.

## Non-goals
No Android code, permissions, RCS AppOp, contact-index rules, ZIP structure, source records, AES or hash calculation were changed. Logical acquisition and court/evidence limits are unchanged.

## Validation
The existing Linux/Xvfb desktop CI smoke now exercises all themes and exactly two tabs, and asserts at 1100×720 and 1250×780 that:
- the Acquire action is mapped,
- the main conversation table has meaningful vertical space (greater than 130 logical pixels),
- idle progress is hidden,
- custom dates are hidden by default.

All synthetic Python tests must still pass. This test does not replace a real Windows review at 100%/125%/150% scaling, with a phone and both acquisition paths.

## Update Windows only
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```
No APK rebuild needed.
