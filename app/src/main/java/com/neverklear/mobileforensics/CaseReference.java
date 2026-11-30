package com.neverklear.mobileforensics;

import java.util.regex.Pattern;

/** Operator-controlled case label, not a verified legal identity. */
final class CaseReference {
    private static final Pattern VALID = Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{1,63}");

    private CaseReference() {}

    static boolean valid(String input) {
        return input != null && VALID.matcher(input).matches() && !input.contains("..");
    }
}
