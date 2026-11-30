package com.neverklear.mobileforensics;
import org.junit.Test;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import static org.junit.Assert.*;

public class AcquisitionExactDateRangeTest {
    @Test public void exactUtcRangeSmsAndMms() {
        long start=1_800_000_000_000L;
        long end=start+2*86400000L;
        AcquisitionScope s=new AcquisitionScope(0,false,end,
            new LinkedHashSet<>(Arrays.asList(44L)),Collections.emptyMap(),start,end);
        assertTrue(s.customDateRange);
        assertEquals("thread_id IN (?) AND date >= ? AND date < ?",s.selection());
        assertArrayEquals(new String[]{"44",Long.toString(start),Long.toString(end)},s.args(false));
        assertArrayEquals(new String[]{"44",Long.toString(start/1000),Long.toString(end/1000)},s.args(true));
        assertFalse(s.include(Long.toString(start-1),false));
        assertTrue(s.include(Long.toString(start),false));
        assertTrue(s.include(Long.toString(end-1),false));
        assertFalse(s.include(Long.toString(end),false));
        assertTrue(s.include(Long.toString(end/1000-1),true));
        assertFalse(s.include(Long.toString(end/1000),true));
    }
    @Test(expected=IllegalArgumentException.class)
    public void invertedDateRangeRejected() {
        new AcquisitionScope(7,false,1_800_000_000_000L,
           Collections.emptySet(),Collections.emptyMap(),1000L,900L);
    }
}
