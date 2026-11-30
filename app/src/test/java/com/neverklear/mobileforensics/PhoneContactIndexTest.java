package com.neverklear.mobileforensics;

import org.junit.Test;
import java.util.LinkedHashSet;
import static org.junit.Assert.*;

/** Pure number normalization: no phone records or device needed. */
public class PhoneContactIndexTest {
    @Test public void matchesFormattedNationalAndE164UsNumbers() {
        LinkedHashSet<String> numbers=new LinkedHashSet<>();
        numbers.add(PhoneContactIndex.normalized("+1 (555) 123-4567"));
        assertTrue(PhoneContactIndex.matches("5551234567",numbers));
        assertTrue(PhoneContactIndex.matches("+1 555-123-4567",numbers));
        assertFalse(PhoneContactIndex.matches("+1 (555) 123-4568",numbers));
    }
    @Test public void doesNotMatchShortcodesOrSevenDigitSuffixes() {
        LinkedHashSet<String> numbers=new LinkedHashSet<>();
        numbers.add(PhoneContactIndex.normalized("+1-555-123-4567"));
        assertFalse(PhoneContactIndex.matches("1234567",numbers));
        assertFalse(PhoneContactIndex.matches("12345",numbers));
        assertFalse(PhoneContactIndex.matches(null,numbers));
    }
    @Test public void internationalNumbersRetainCountryPrefix() {
        assertEquals("442079460123",
                PhoneContactIndex.normalized("+44 20 7946 0123"));
    }
}
