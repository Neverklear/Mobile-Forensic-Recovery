# 070 — Windows + Android UX audit and theme redesign

Date: 2026-11-30
Branch: `development/logical-export`

## User goals
Professional, original, clean UI for Windows and Android; explicit File / View / Help menus; theme picker with **Clean**, **Matrix**, **Cherry Blossom**; Neverklear brand icon; Help button directs to **https://www.neverklear.tech**. Preserve forensic evidence and permission safety.

## UI inspection before changes
- Desktop used a single long Tkinter page, with phone permissions, scope selectors, conversation table, acquisition, media export and transcript in one vertical view. It could feel crowded even when maximized; status and exports were hard to find.
- Controls used hard-coded foreground colors. Legacy Tk Listbox and transcript did not follow ttk widget styling automatically.
- Android MainActivity used a long ungrouped LinearLayout containing all authorization, scan/export and debug-oriented actions; no branded launcher icon or visual theme selector.
- Original desktop and phone-side acquisition code, Android USB permissions, ZIP hash verification and restricted-message handling were deliberately left in place.

## Library research
- [ttkbootstrap](https://www.ttkbootstrap.org/en/latest/user-guide/feature-guides/theming.html): actively documented Tk extension with 30 built-in light/dark palettes and custom theme support. Good candidate for future component-by-component modernization; its widgets and styling engine introduce a dependency. An immediate replacement of the ~1,000-line desktop forensic acquisition GUI could change widget behavior and regression risk.
- [CustomTkinter 6.0](https://customtkinter.tomschimansky.com/documentation/whats-new/): released June 24, 2026, modern rounded widgets and UI appearance modes. Full benefit requires migrating many Tk widgets (notably Treeview, which is ttk-based); not chosen for this compatibility-first phase.
- [Material Components for Android (Views)](https://github.com/material-components/material-components-android): maintenance mode from 2026; Google encourages Jetpack Compose for new apps. An all-Compose migration would be a significant Kotlin/Java architecture rewrite for a companion focused on permissions and evidence handling. Existing native View widgets are retained and styled.
- The existing Pillow dependency can load an application PNG and provide Tk icon rendering without network calls.

Decision: **a native ttk theme engine with no new dependency on desktop, plus a native Android Appearance palette helper**, while leaving room for future ttkbootstrap/Compose migration after field testing.

## Desktop changes
- Main application organized into **Acquisition**, **Review & Export**, and **Guide** tabs. Case and phone authorization, date/source scope and phone-side catalog remain only on Acquisition; reading verified message transcripts and exporting files move to Review & Export.
- Standalone acquisition controls remain in Acquisition, including source ZIP destination selection, authorization and cancel.
- New branded header and Neverklear PNG window icon; a top Help button opens https://www.neverklear.tech.
- Desktop menubar:
  - File: open verified ZIP, choose case export folder, create case package, save MMS images/videos, Exit.
  - View: switch between Clean / Matrix / Cherry Blossom with mutually exclusive options, and jump between tabs.
  - Help: Neverklear website (F1), Getting Started guide, About.
- Theme colors are applied to ttk buttons, label frames, Treeview, selection, progress bars, notebook tabs, and native listbox/transcript. Palettes maintain high readability and selected-row contrast.
- Preference file stores only theme name at `~/.neverklear/mobile_forensics_ui.json`, not phone, case, contact or evidence content; invalid preferences fall back to Clean.

## Android changes
- The existing Java activity now groups all previous controls into branded cards: Case & Authorization, Message Sources & Date Range, Conversation Scope, Acquire & Verify.
- Includes the user's Neverklear forensic icon, dynamic Appearance picker, the three identical theme names, and a Help & Support button opening the specified site in an external browser.
- Appearance preference persists independently of case ID, consent, contacts and evidence. Theme changes are blocked during collection or provider catalog scans to avoid disturbing active tasks.
- No new Android library, new network permission, ads/analytics, background service, or change to content provider authorization. Existing `FLAG_SECURE` remains enabled.
- Colors, card outlines, buttons, text, edit field affordances and status panel change with theme. Native screen remains scrollable, selectable and compatible with minSdk 29.
- PNG is a small, optimized derived icon from the user-provided Neverklear artwork; original higher-resolution branding should be retained by the owner. It is not stored in the evidence package.

## Test and validation checklist
1. Run complete desktop Python tests, static compilation, and Android debug compile/lint in GitHub Actions.
2. Open Windows GUI on a real desktop and switch all three themes. Check menu, Help website, tabs, phone picker, checkbox selection and text contrast at 100–150% DPI.
3. Validate Android on test devices Android 10, 13 and 17; inspect light/dark system navigation, text contrast, card scrolling, and accessibility touch-targets.
4. Confirm no theme change affects a running acquisition, stops RCS permission handling, alters local case storage, or modifies ZIP/source hashes.
5. Re-test full and contact-only phone workflows, archive verification, MMS media export and court-readable case packaging.
6. Remember: a GitHub build green result is not equivalent to verified pixel-perfect layout or field acquisition coverage.

## Update
```powershell
git fetch origin
git switch development/logical-export
git pull --ff-only origin development/logical-export
python -m pip install -r .\desktop\requirements.txt
python -m unittest discover -s .\desktop -p "test_*.py"
.\Launch-Neverklear.cmd
```

For the Android changes, rebuild and install `app-debug.apk` with `scripts/Build-Android.ps1` and `adb install -r`. Do not install an older APK if the build fails.
