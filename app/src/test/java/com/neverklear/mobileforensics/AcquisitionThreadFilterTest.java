package com.neverklear.mobileforensics;

import org.junit.Test;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import static org.junit.Assert.*;

public class AcquisitionThreadFilterTest {
    @Test public void selectedThreadSqlAndLocalGuard() {
        AcquisitionScope s=new AcquisitionScope(30,false,1_800_000_000_000L,
                new LinkedHashSet<>(Arrays.asList(42L,57L)),Collections.emptyMap());
        assertEquals("thread_id IN (?,?) AND date >= ?",s.selection());
        assertArrayEquals(new String[]{"42","57",Long.toString(s.sinceMillis)},s.args(false));
        assertArrayEquals(new String[]{"42","57",Long.toString(s.sinceMillis/1000)},s.args(true));
        assertEquals("thread_id IN (?,?)",s.threadSelection());
        assertArrayEquals(new String[]{"42","57"},s.threadArgs());
        assertTrue(s.includeThread("42"));
        assertFalse(s.includeThread("41"));
        assertFalse(s.includeThread(null));
    }
    @Test public void allThreadScopePreservesOlderBehavior() {
        AcquisitionScope s=new AcquisitionScope(0,false,1_800_000_000_000L);
        assertNull(s.selection());
        assertNull(s.args(false));
        assertTrue(s.includeThread(null));
        assertFalse(s.scopedToThreads());
    }
    @Test public void explicitFullScopeWithExactDatesIncludesEveryThread() {
        AcquisitionScope scope=new AcquisitionScope(0,false,1_800_000_000_000L,
                Collections.emptySet(),Collections.emptyMap(),
                1_799_900_000_000L,1_799_950_000_000L);
        assertFalse(scope.scopedToThreads());
        assertNull(scope.threadSelection());
        assertTrue(scope.includeThread("999999"));
        assertTrue(scope.includeThread(null));
        assertEquals("date >= ? AND date < ?",scope.selection());
        assertArrayEquals(new String[]{"1799900000000","1799950000000"},
                scope.args(false));
        assertTrue(scope.include("1799940000000",false));
        assertFalse(scope.include("1799960000000",false));
    }
    @Test(expected=IllegalArgumentException.class)
    public void rejectsTooManyThreadIds() {
        java.util.Set<Long> set=new java.util.LinkedHashSet<>();
        for(long i=1;i<=51;i++)set.add(i);
        new AcquisitionScope(7,false,1_800_000_000_000L,set,Collections.emptyMap());
    }
}
