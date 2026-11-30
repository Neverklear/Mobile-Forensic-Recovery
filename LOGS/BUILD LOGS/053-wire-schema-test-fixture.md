# 053 — Synthetic direct-USB catalog fixtures must include a timestamp
Date: 2026-11-30
The desktop CI failed on two synthetic catalog tests because earlier manually constructed JSON fixtures omitted last_utc. The strict runtime catalog validator correctly requires that field, and the actual Android USB provider supplies it. Updated the two fixtures to reflect the real wire schema (ISO UTC last_utc and existing SMS/MMS counts); no product validator relaxed. CI should now exercise the test's intended file-backed stream and hash behavior rather than stop on an unrelated schema omission.
