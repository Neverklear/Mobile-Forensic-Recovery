package com.neverklear.mobileforensics;
import org.junit.Test;
import static org.junit.Assert.*;
public class ProgressTextTest {
    @Test public void countsElapsedWithoutSensitiveFields() {
        String text=ProgressText.format("SMS: 125",125000,5000,false);
        assertTrue(text.contains("2m 5s"));
        assertFalse(text.contains("No new progress"));
    }
    @Test public void declaresProviderStallWithoutClaimingFailure() {
        String text=ProgressText.format("Querying MMS provider",300000,65000,false);
        assertTrue(text.contains("65s"));
        assertTrue(text.contains("may be busy or stalled"));
    }
    @Test public void cancellationOverridesStallNotice() {
        String text=ProgressText.format("Verifying",30000,60000,true);
        assertTrue(text.contains("Cancellation requested"));
        assertFalse(text.contains("No new progress"));
    }
}
