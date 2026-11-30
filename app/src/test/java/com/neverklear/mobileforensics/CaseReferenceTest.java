package com.neverklear.mobileforensics;

import org.junit.Test;
import static org.junit.Assert.*;

public class CaseReferenceTest {
    @Test public void acceptedTicketIdentifiers() {
        assertTrue(CaseReference.valid("T-2421"));
        assertTrue(CaseReference.valid("AB_12.34"));
        assertTrue(CaseReference.valid("A2"));
    }

    @Test public void rejectsUnsafeOrUnhelpfulCaseIdentifiers() {
        assertFalse(CaseReference.valid(null));
        assertFalse(CaseReference.valid(""));
        assertFalse(CaseReference.valid("A"));
        assertFalse(CaseReference.valid("../case"));
        assertFalse(CaseReference.valid("Case 24"));
        assertFalse(CaseReference.valid("case/name"));
        assertFalse(CaseReference.valid("A".repeat(65)));
        assertFalse(CaseReference.valid("ABC\nDEF"));
    }
}
