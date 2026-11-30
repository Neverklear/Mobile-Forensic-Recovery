package com.neverklear.mobileforensics;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Fixed, explicit acquisition boundary based on the device clock. */
final class AcquisitionScope {
    final int recentDays; // 0 = all accessible dates
    final boolean includeMmsBinary;
    final long sinceMillis;
    final long untilMillis;
    final boolean customDateRange;
    final Set<Long> threadIds; // Empty = all accessible SMS/MMS threads
    final Map<String,String> contactLabels; // Optional, only selected participants

    AcquisitionScope(int recentDays,boolean includeMmsBinary,long deviceNowMillis) {
        this(recentDays,includeMmsBinary,deviceNowMillis,
             Collections.emptySet(),Collections.emptyMap());
    }
    AcquisitionScope(int recentDays,boolean includeMmsBinary,long deviceNowMillis,
                     Set<Long> threads,Map<String,String> labels) {
        this(recentDays,includeMmsBinary,deviceNowMillis,threads,labels,0,0);
    }
    AcquisitionScope(int recentDays,boolean includeMmsBinary,long deviceNowMillis,
                     Set<Long> threads,Map<String,String> labels,
                     long customStartMs,long customEndExclusiveMs) {
        if(recentDays!=0 && recentDays!=7 && recentDays!=30 &&
                recentDays!=90 && recentDays!=365) {
            throw new IllegalArgumentException("Unrecognized date window");
        }
        if(deviceNowMillis<=0) throw new IllegalArgumentException("Invalid device clock");
        if(threads==null || threads.size()>50)
            throw new IllegalArgumentException("Select 1–50 conversations or all");
        Set<Long> checked=new LinkedHashSet<>();
        for(Long id:threads) {
            if(id==null || id<=0)throw new IllegalArgumentException("Invalid conversation ID");
            checked.add(id);
        }
        this.recentDays=recentDays;
        this.includeMmsBinary=includeMmsBinary;
        customDateRange=customStartMs!=0 || customEndExclusiveMs!=0;
        if(customDateRange && (customStartMs<=0 || customEndExclusiveMs<=customStartMs ||
                customEndExclusiveMs>253402300799999L))
            throw new IllegalArgumentException("Invalid custom UTC date bounds");
        this.sinceMillis=customDateRange?customStartMs:recentDays==0?0:
                Math.subtractExact(deviceNowMillis,recentDays*86400000L);
        this.untilMillis=customDateRange?customEndExclusiveMs:0;
        threadIds=Collections.unmodifiableSet(checked);
        if(labels==null || labels.size()>200)
            throw new IllegalArgumentException("Too many contact labels");
        Map<String,String> limited=new LinkedHashMap<>();
        for(Map.Entry<String,String> e:labels.entrySet()){
            if(e.getKey()==null || e.getValue()==null ||
                e.getKey().length()>256 || e.getValue().length()>200)
                throw new IllegalArgumentException("Invalid contact label");
            limited.put(e.getKey(),e.getValue());
        }
        contactLabels=Collections.unmodifiableMap(limited);
    }
    boolean scopedToThreads() {return !threadIds.isEmpty();}
    String threadSelection() {
        if(!scopedToThreads())return null;
        String[] holders=new String[threadIds.size()];
        Arrays.fill(holders,"?");
        return "thread_id IN ("+String.join(",",holders)+")";
    }
    String selection() {
        String threads=threadSelection();
        List<String> conditions=new ArrayList<>();
        if(threads!=null)conditions.add(threads);
        if(sinceMillis!=0)conditions.add("date >= ?");
        if(untilMillis!=0)conditions.add("date < ?");
        return conditions.isEmpty()?null:String.join(" AND ",conditions);
    }
    String[] args(boolean mms) {
        List<String> args=new ArrayList<>();
        for(Long id:threadIds)args.add(Long.toString(id));
        if(sinceMillis!=0) {
            long cutoff=mms?Math.floorDiv(sinceMillis,1000L):sinceMillis;
            args.add(Long.toString(cutoff));
        }
        if(untilMillis!=0) {
            long bound=mms?Math.floorDiv(untilMillis+999L,1000L):untilMillis;
            args.add(Long.toString(bound));
        }
        return args.isEmpty()?null:args.toArray(new String[0]);
    }
    String[] threadArgs() {
        if(!scopedToThreads())return null;
        List<String> ids=new ArrayList<>();
        for(Long id:threadIds)ids.add(Long.toString(id));
        return ids.toArray(new String[0]);
    }
    boolean includeThread(String rawThreadId) {
        if(!scopedToThreads())return true;
        if(rawThreadId==null)return false;
        try {return threadIds.contains(Long.parseLong(rawThreadId));}
        catch(NumberFormatException ex){return false;}
    }
    boolean include(String rawDate,boolean mms) {
        if(sinceMillis==0 && untilMillis==0)return true;
        if(rawDate==null) return false;
        try {
            long timestamp=Long.parseLong(rawDate);
            if(timestamp<0) return false;
            if(mms) return (sinceMillis==0 || timestamp>=Math.floorDiv(sinceMillis,1000L))
                    && (untilMillis==0 || timestamp<Math.floorDiv(untilMillis+999L,1000L));
            return (sinceMillis==0 || timestamp>=sinceMillis)
                    && (untilMillis==0 || timestamp<untilMillis);
        } catch(NumberFormatException ex) {
            return false;
        }
    }
    String sinceUtc() { return sinceMillis==0?null:Instant.ofEpochMilli(sinceMillis).toString(); }
    String untilUtc() { return untilMillis==0?null:Instant.ofEpochMilli(untilMillis).toString(); }
    String description() {
        String when=customDateRange?"UTC range ["+sinceUtc()+", "+untilUtc()+")":
                recentDays==0?"All accessible message dates":
                "Last "+recentDays+" days relative to device clock";
        return when+(scopedToThreads()?" • "+threadIds.size()+" selected conversation(s)":
                " • all accessible SMS/MMS conversations");
    }
}
