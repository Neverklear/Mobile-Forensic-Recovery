package com.neverklear.mobileforensics;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.provider.ContactsContract;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/** Phone-side contacts directory. Never reads message history or exports unrelated messages. */
final class PhoneContactIndex {
    private static final int MAX_CONTACTS = 5000;
    private static final int MAX_NUMBERS_PER_CONTACT = 24;
    private static final String ID = ContactsContract.CommonDataKinds.Phone.CONTACT_ID;
    private static final String NUMBER = ContactsContract.CommonDataKinds.Phone.NUMBER;
    private static final String NAME = ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME;

    private PhoneContactIndex() {}

    private static void requirePermission(Context context) {
        if (context.checkSelfPermission(Manifest.permission.READ_CONTACTS)
                != PackageManager.PERMISSION_GRANTED)
            throw new SecurityException("Grant Contacts permission on the phone before searching contacts");
    }

    static String normalized(String number) {
        if (number == null) return "";
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < number.length(); i++) {
            char c = number.charAt(i);
            if (c >= '0' && c <= '9') result.append(c);
        }
        String digits = result.toString();
        // Reconcile +1 NANP with a 10-digit national number, not arbitrary
        // suffixes that could match unrelated contacts or short codes.
        if (digits.length() == 11 && digits.charAt(0) == '1')
            return digits.substring(1);
        return digits;
    }

    static boolean matches(String observedAddress, Set<String> contactNumbers) {
        String digits = normalized(observedAddress);
        return digits.length() >= 7 && contactNumbers.contains(digits);
    }

    static LinkedHashSet<String> numbers(Context context, String id) {
        requirePermission(context);
        if (id == null || !id.matches("[1-9][0-9]{0,17}"))
            throw new IllegalArgumentException("Select a valid phone contact");
        LinkedHashSet<String> numbers = new LinkedHashSet<>();
        try (Cursor cursor = context.getContentResolver().query(
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                new String[]{NUMBER}, ID + "=?", new String[]{id}, null)) {
            if (cursor == null) throw new IllegalStateException("Contacts provider unavailable");
            while (cursor.moveToNext()) {
                String number = cursor.getString(0);
                String normalized = normalized(number);
                if (normalized.length() >= 7) numbers.add(normalized);
                if (numbers.size() > MAX_NUMBERS_PER_CONTACT)
                    throw new IllegalArgumentException("Contact has too many phone numbers");
            }
        }
        if (numbers.isEmpty())
            throw new IllegalArgumentException("Selected contact has no usable phone numbers");
        return numbers;
    }

    static JSONObject directory(Context context) throws Exception {
        requirePermission(context);
        Map<String, Entry> people = new LinkedHashMap<>();
        try (Cursor cursor = context.getContentResolver().query(
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                new String[]{ID, NAME, NUMBER}, null, null, NAME + " ASC")) {
            if (cursor == null) throw new IllegalStateException("Contacts provider unavailable");
            while (cursor.moveToNext()) {
                String id = cursor.getString(0);
                String name = cursor.getString(1);
                String number = cursor.getString(2);
                if (id == null || !id.matches("[1-9][0-9]{0,17}")) continue;
                if (name == null || name.trim().isEmpty()) name = "(unnamed contact)";
                if (name.length() > 200) name = name.substring(0,200);
                if (number == null || number.length() > 256) continue;
                String normalized = normalized(number);
                if (normalized.length() < 7) continue;
                Entry person = people.get(id);
                if (person == null) {
                    if (people.size() >= MAX_CONTACTS)
                        throw new IllegalArgumentException(
                            "Contacts directory exceeds 5000 entries; use a smaller supported device");
                    person = new Entry(name);
                    people.put(id, person);
                }
                person.numbers.add(number);
                if (person.numbers.size() > MAX_NUMBERS_PER_CONTACT)
                    throw new IllegalArgumentException("Contact has too many phone numbers");
            }
        }
        JSONObject payload = new JSONObject();
        payload.put("schema", "neverklear.usb_contacts.v1");
        JSONArray rows = new JSONArray();
        for (Map.Entry<String, Entry> person : people.entrySet()) {
            JSONObject item = new JSONObject();
            item.put("contact_id", person.getKey());
            item.put("name", person.getValue().name);
            JSONArray phones = new JSONArray();
            for (String number : person.getValue().numbers) phones.put(number);
            item.put("numbers", phones);
            rows.put(item);
        }
        payload.put("contacts", rows);
        return payload;
    }

    private static final class Entry {
        final String name;
        final LinkedHashSet<String> numbers = new LinkedHashSet<>();
        Entry(String name) { this.name = name; }
    }
}
