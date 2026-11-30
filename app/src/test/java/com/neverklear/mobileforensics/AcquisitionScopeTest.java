package com.neverklear.mobileforensics;

import org.junit.Test;
import static org.junit.Assert.*;

public class AcquisitionScopeTest {
    @Test public void filtersSmsMillisecondsAndMmsSeconds() {
        AcquisitionScope scope=new AcquisitionScope(7,false,1_800_000_000_000L);
        assertEquals("date >= ?",scope.selection());
        assertEquals(Long.toString(scope.sinceMillis),scope.args(false)[0]);
        assertEquals(Long.toString(scope.sinceMillis/1000L),scope.args(true)[0]);
        assertTrue(scope.include(Long.toString(scope.sinceMillis),false));
        assertFalse(scope.include(Long.toString(scope.sinceMillis-1L),false));
        assertTrue(scope.include(Long.toString(scope.sinceMillis/1000L),true));
        assertFalse(scope.include(Long.toString(scope.sinceMillis/1000L-1L),true));
    }
    @Test public void allDatesDoNotImplyAttachments() {
        AcquisitionScope scope=new AcquisitionScope(0,false,1_800_000_000_000L);
        assertNull(scope.selection());
        assertNull(scope.args(false));
        assertTrue(scope.include(null,true));
        assertFalse(scope.includeMmsBinary);
    }
    @Test public void badTimestampIsOmittedWhenFiltering() {
        AcquisitionScope scope=new AcquisitionScope(30,true,1_800_000_000_000L);
        assertFalse(scope.include(null,false));
        assertFalse(scope.include("unknown",true));
        assertFalse(scope.include("-100",false));
        assertTrue(scope.include("1800000000000",false));
        assertTrue(scope.include("1800000000",true));
    }
    @Test(expected=IllegalArgumentException.class)
    public void invalidDaysRejected() { new AcquisitionScope(14,false,1_800_000_000_000L); }
}
