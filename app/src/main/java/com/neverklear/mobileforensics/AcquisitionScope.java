package com.neverklear.mobileforensics;

import java.time.Instant;

/** Fixed, explicit acquisition boundary based on the device clock. */
final class AcquisitionScope {
    final int recentDays; // 0 = all accessible dates
    final boolean includeMmsBinary;
    final long sinceMillis;

    AcquisitionScope(int recentDays,boolean includeMmsBinary,long deviceNowMillis) {
        if(recentDays!=0 && recentDays!=7 && recentDays!=30 &&
                recentDays!=90 && recentDays!=365) {
            throw new IllegalArgumentException("Unrecognized date window");
        }
        if(deviceNowMillis<=0) throw new IllegalArgumentException("Invalid device clock");
        this.recentDays=recentDays;
        this.includeMmsBinary=includeMmsBinary;
        this.sinceMillis=recentDays==0?0:Math.subtractExact(deviceNowMillis,
                recentDays*86400000L);
    }
    String selection() { return sinceMillis==0?null:"date >= ?"; }
    String[] args(boolean mms) {
        if(sinceMillis==0) return null;
        // SMS dates are milliseconds; MMS dates are seconds on Android's Telephony provider.
        long cutoff=mms?Math.floorDiv(sinceMillis,1000L):sinceMillis;
        return new String[]{Long.toString(cutoff)};
    }
    boolean include(String rawDate,boolean mms) {
        if(sinceMillis==0) return true;
        if(rawDate==null) return false;
        try {
            long timestamp=Long.parseLong(rawDate);
            if(timestamp<0) return false;
            if(mms) {
                // MMS has whole-second resolution: compare in its native unit.
                return timestamp>=Math.floorDiv(sinceMillis,1000L);
            }
            return timestamp>=sinceMillis;
        } catch(NumberFormatException ex) {
            return false;
        }
    }
    String sinceUtc() { return sinceMillis==0?null:Instant.ofEpochMilli(sinceMillis).toString(); }
    String description() {
        return recentDays==0?"All accessible message dates":
                "Last "+recentDays+" days relative to device clock";
    }
}
