package com.neverklear.mobileforensics;

import android.Manifest;
import android.content.ContentResolver;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.provider.ContactsContract;
import android.provider.Telephony;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** Read-only SMS/MMS thread index. Does not inspect app-private RCS chats. */
final class ConversationIndex {
    static final int MAX_THREADS=1000;
    static final int MAX_ADDRESSES_PER_THREAD=32;
    private static final Pattern DIGITS=Pattern.compile("[0-9]{1,18}");
    static final class ThreadInfo {
        final long id;
        final String display;
        final Map<String,String> labels;
        final List<String> addresses;
        ThreadInfo(long id,String display,Map<String,String> labels,List<String> addresses) {
            this.id=id;this.display=display;this.labels=labels;this.addresses=addresses;
        }
    }
    private final ContentResolver resolver;
    private final boolean canReadContacts;
    private final Map<String,String> canonicalCache=new HashMap<>();
    private final Map<String,String> contactCache=new HashMap<>();
    ConversationIndex(Context context,boolean contactNamesRequested) {
        resolver=context.getContentResolver();
        canReadContacts=contactNamesRequested &&
                context.checkSelfPermission(Manifest.permission.READ_CONTACTS)
                        ==PackageManager.PERMISSION_GRANTED;
    }
    private static String value(Cursor c,String field) {
        int i=c.getColumnIndex(field);
        return i<0 || c.isNull(i)?null:c.getString(i);
    }
    private String canonicalAddress(String id) {
        if(!DIGITS.matcher(id).matches())return null;
        if(canonicalCache.containsKey(id))return canonicalCache.get(id);
        String address=null;
        try(Cursor c=resolver.query(
                Uri.parse("content://mms-sms/canonical-address/"+id),
                null,null,null,null)) {
            if(c!=null && c.moveToFirst()) {
                address=value(c,"address");
                if(address==null && c.getColumnCount()==1 && !c.isNull(0))
                    address=c.getString(0);
            }
        }catch(SecurityException|IllegalArgumentException ex) {
            // Some OEMs do not expose this provider view: show thread ID instead.
        }
        if(address!=null && (address.length()>256 || address.isEmpty()))address=null;
        canonicalCache.put(id,address);
        return address;
    }
    private String contactName(String address) {
        if(!canReadContacts || address==null || address.isEmpty())return null;
        if(contactCache.containsKey(address))return contactCache.get(address);
        String label=null;
        try(Cursor c=resolver.query(
                Uri.withAppendedPath(ContactsContract.PhoneLookup.CONTENT_FILTER_URI,
                        Uri.encode(address)),
                new String[]{ContactsContract.PhoneLookup.DISPLAY_NAME},
                null,null,null)){
            if(c!=null && c.moveToFirst()) {
                label=value(c,ContactsContract.PhoneLookup.DISPLAY_NAME);
            }
        }catch(SecurityException|IllegalArgumentException ex) {
            // A failed lookup must not prevent a raw-number-only acquisition.
        }
        if(label!=null && (label.length()>200 || label.trim().isEmpty()))label=null;
        contactCache.put(address,label);
        return label;
    }
    List<ThreadInfo> list() throws Exception {
        List<ThreadInfo> found=new ArrayList<>();
        try(Cursor cursor=resolver.query(Telephony.Threads.CONTENT_URI,
                null,null,null,null)) {
            if(cursor==null)throw new IllegalStateException("Android thread provider returned no cursor");
            if(cursor.getColumnIndex("_id")<0) {
                throw new IllegalStateException("Android thread provider omitted _id");
            }
            while(cursor.moveToNext()) {
                if(found.size()>=MAX_THREADS)
                    throw new IllegalStateException("More than 1000 SMS/MMS threads. Picker is capped; no subset selected.");
                String rawId=value(cursor,"_id");
                if(rawId==null || !DIGITS.matcher(rawId).matches())continue;
                long id=Long.parseLong(rawId);
                if(id<=0)continue;
                String recipientIds=value(cursor,"recipient_ids");
                Map<String,String> labels=new LinkedHashMap<>();
                List<String> display=new ArrayList<>();
                List<String> addresses=new ArrayList<>();
                if(recipientIds!=null) {
                    String[] split=recipientIds.trim().split("\\s+");
                    for(int index=0;index<split.length && index<MAX_ADDRESSES_PER_THREAD;index++) {
                        String address=canonicalAddress(split[index]);
                        if(address==null)continue;
                        String name=contactName(address);
                        addresses.add(address);
                        if(name!=null)labels.put(address,name);
                        display.add(name==null?address:name+" ("+address+")");
                    }
                }
                String text=display.isEmpty()?"Participants unavailable":String.join(", ",display);
                if(recipientIds!=null && recipientIds.trim().split("\\s+").length>MAX_ADDRESSES_PER_THREAD)
                    text+=", ... (more recipients)";
                found.add(new ThreadInfo(id,"Conversation #"+id+" — "+text,labels,addresses));
            }
        }
        return found;
    }
}
