package com.neverklear.mobileforensics;

import android.content.Context;
import android.net.Uri;
import android.os.Build;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.Map;

/** User-initiated, read-only public SMS/MMS conversation catalog for desktop selection. */
final class ConversationCatalog {
    static final String SCHEMA="neverklear.conversation_catalog.v1";
    static final int MAX_CATALOG_BYTES=12*1024*1024;
    private ConversationCatalog() {}
    static String write(Context context,Uri selectedDestination,String caseId,boolean names) throws Exception {
        if(!CaseReference.valid(caseId))throw new IllegalArgumentException("Invalid case reference");
        List<ConversationIndex.ThreadInfo> threads =
                new ConversationIndex(context,names).list();
        JSONObject root=new JSONObject();
        root.put("schema",SCHEMA);
        root.put("case_reference",caseId);
        root.put("source","android_telephony_threads_provider");
        root.put("source_scope","Accessible SMS/MMS thread metadata; no message bodies or RCS-only private chats");
        root.put("created_device_utc",Instant.now().toString());
        root.put("device_manufacturer",Build.MANUFACTURER);
        root.put("device_model",Build.MODEL);
        root.put("device_android_api",Build.VERSION.SDK_INT);
        root.put("saved_contact_name_lookup_enabled",names);
        root.put("name_lookup_not_identity_verification",true);
        JSONArray rows=new JSONArray();
        for(ConversationIndex.ThreadInfo thread:threads) {
            JSONObject item=new JSONObject();
            item.put("thread_id",Long.toString(thread.id));
            JSONArray participants=new JSONArray();
            for(String address:thread.addresses) {
                JSONObject person=new JSONObject();
                person.put("address",address);
                String label=thread.labels.get(address);
                person.put("display_name",label==null?JSONObject.NULL:label);
                participants.put(person);
            }
            item.put("participants",participants);
            rows.put(item);
        }
        root.put("conversations",rows);
        byte[] bytes=root.toString().getBytes(StandardCharsets.UTF_8);
        if(bytes.length>MAX_CATALOG_BYTES)throw new IllegalStateException("Conversation catalog too large");
        try(OutputStream out=context.getContentResolver().openOutputStream(selectedDestination,"w")){
            if(out==null)throw new java.io.IOException("Cannot open catalog destination");
            out.write(bytes);
            out.flush();
        }
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        long count=0;
        byte[] buffer=new byte[65536];
        try(InputStream source=context.getContentResolver().openInputStream(selectedDestination)){
            if(source==null)throw new java.io.IOException("Cannot verify catalog");
            int n;
            while((n=source.read(buffer))!=-1){
                count+=n;
                digest.update(buffer,0,n);
            }
        }
        byte[] expected=MessageDigest.getInstance("SHA-256").digest(bytes);
        if(count!=bytes.length || !MessageDigest.isEqual(expected,digest.digest()))
            throw new java.io.IOException("Catalog readback SHA-256 mismatch");
        StringBuilder hex=new StringBuilder();
        for(byte v:expected)hex.append(String.format(java.util.Locale.ROOT,"%02x",v&0xff));
        return threads.size()+" conversation metadata entries saved and SHA-256 readback verified.\n"+
                "Catalog SHA-256: "+hex+"\nThis contains phone numbers and optional names; protect it like case data. RCS-only threads may be absent.";
    }
}
