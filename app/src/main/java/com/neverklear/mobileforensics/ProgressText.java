package com.neverklear.mobileforensics;

/** Human-readable progress text; never includes message contents or addresses. */
final class ProgressText {
    private ProgressText() {}
    static String format(String detail,long elapsedMs,long idleMs,boolean cancelling) {
        long elapsedSec=Math.max(0,elapsedMs)/1000;
        long idleSec=Math.max(0,idleMs)/1000;
        StringBuilder out=new StringBuilder(detail)
                .append("\nElapsed: ").append(elapsedSec/60).append("m ")
                .append(elapsedSec%60).append("s");
        if(cancelling) out.append("\nCancellation requested; waiting for current operation to stop.");
        else if(idleSec>=30) out.append("\nNo new progress for ").append(idleSec)
                .append("s; Android provider or storage may be busy or stalled.");
        out.append("\nKeep the phone connected; do not treat incomplete ZIPs as evidence.");
        return out.toString();
    }
}
