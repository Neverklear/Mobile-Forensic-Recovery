package com.neverklear.mobileforensics;

import android.Manifest;
import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.Process;
import android.os.ParcelFileDescriptor;
import android.provider.Telephony;
import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Sideload APK USB bridge; only the authorized Android shell UID may call it.
 *
 * Exported surface is additionally protected by android.permission.DUMP. The
 * operator must grant SMS permission and enable the USB trust switch on-device.
 * No app-private file is exposed to arbitrary third-party applications.
 */
public final class UsbControlProvider extends ContentProvider {
    private static final int MAX_CATALOG_RECORDS=300000;
    private static final int MAX_CATALOG_BYTES=8*1024*1024;
    private static final int MAX_PREVIEW_PARTICIPANTS=32;
    private static final int MAX_MMS_ADDRESS_LOOKUPS_PER_THREAD=8;
    private static final Object LOCK=new Object();
    private static volatile Job current;
    private static final String ROOT="usb-control";
    private static class Job {
        final String id;
        final AtomicBoolean cancelled=new AtomicBoolean();
        volatile String status="running",phase="Preparing private export",message="",filename="",sha="";
        volatile long sms,mms,parts,addresses,bytes;
        Job(String id){this.id=id;}
    }
    @Override public boolean onCreate(){return true;}
    private Context context(){return Objects.requireNonNull(getContext());}
    private void authorized() {
        if(Binder.getCallingUid()!=Process.SHELL_UID)
            throw new SecurityException("Only the Android USB-debugging shell may use this endpoint");
        Context ctx=context();
        if(ctx.checkSelfPermission(Manifest.permission.READ_SMS)!=PackageManager.PERMISSION_GRANTED)
            throw new SecurityException("Android READ_SMS permission not granted to companion");
        if(!ctx.getSharedPreferences("neverklear_usb",Context.MODE_PRIVATE).getBoolean("enabled",false))
            throw new SecurityException("Enable trusted USB desktop acquisition on the phone once");
    }
    private File workspace() throws IOException {
        File directory=new File(context().getFilesDir(),ROOT);
        if(!directory.isDirectory() && !directory.mkdirs())
            throw new IOException("Cannot create private USB acquisition directory");
        return directory;
    }
    /** Filename allowlist used for shell-restricted file reads. */
    static boolean isTransferFilename(String filename) {
        if(filename==null)return false;
        return filename.matches("catalog-[A-Za-z0-9_.-]{1,128}\\.json") ||
               filename.matches("contacts-[A-Za-z0-9_.-]{1,128}\\.json") ||
               filename.matches("evidence-[a-f0-9-]{36}\\.zip");
    }

    /** Streams original bytes through Android's content read command.
     * This works in non-debuggable, sideload-signed APKs: no adb run-as,
     * public/external storage, or broad file-provider permissions required.
     */
    @Override public ParcelFileDescriptor openFile(Uri uri,String mode)
            throws FileNotFoundException {
        authorized(); // Shell UID, READ_SMS and on-phone trust enforcement.
        if(!"r".equals(mode))
            throw new SecurityException("Forensic USB files are read-only");
        if(uri==null ||
                !"com.neverklear.mobileforensics.usb".equals(uri.getAuthority()))
            throw new FileNotFoundException("Unknown evidence authority");
        List<String> parts=uri.getPathSegments();
        if(parts.size()!=2 || !"file".equals(parts.get(0)) ||
                !isTransferFilename(parts.get(1)))
            throw new FileNotFoundException("Invalid forensic file request");
        try {
            File directory=workspace().getCanonicalFile();
            File requested=new File(directory,parts.get(1)).getCanonicalFile();
            if(!directory.equals(requested.getParentFile()) || !requested.isFile())
                throw new FileNotFoundException("Verified USB export not found");
            return ParcelFileDescriptor.open(requested,ParcelFileDescriptor.MODE_READ_ONLY);
        }catch(IOException error) {
            FileNotFoundException problem=new FileNotFoundException(
                "Forensic transfer file is unavailable");
            problem.initCause(error);
            throw problem;
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder out=new StringBuilder();
        for(byte b:bytes)out.append(String.format(Locale.ROOT,"%02x",b&255));
        return out.toString();
    }
    private static String sha256(File path)throws Exception {
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        try(InputStream input=new FileInputStream(path)) {
            byte[] buf=new byte[65536];int n;
            while((n=input.read(buf))!=-1)d.update(buf,0,n);
        }
        return hex(d.digest());
    }
    private static JSONObject request(String arg)throws Exception {
        if(arg==null || arg.length()>16384)
            throw new IllegalArgumentException("Invalid USB request");
        byte[] raw=Base64.getUrlDecoder().decode(arg);
        if(raw.length>12288)throw new IllegalArgumentException("USB request too large");
        return new JSONObject(new String(raw,StandardCharsets.UTF_8));
    }
    private static long cutoff(int days,long now){
        if(days!=0 && days!=7 && days!=30 && days!=90 && days!=365)
            throw new IllegalArgumentException("Unsupported date window");
        return days==0?0:now-days*86400000L;
    }
    private static boolean flag(JSONObject o,String key,boolean fallback)throws Exception {
        if(!o.has(key))return fallback;
        if(!(o.opt(key) instanceof Boolean))throw new IllegalArgumentException("Invalid "+key);
        return o.getBoolean(key);
    }
    private static int days(JSONObject o) {
        int n=o.optInt("days",7);
        cutoff(n,System.currentTimeMillis());
        return n;
    }
    private static String val(Cursor c,String name) {
        int index=c.getColumnIndex(name);
        return index<0||c.isNull(index)?null:c.getString(index);
    }
    private static class Bounds {
        final long start,end;
        Bounds(long start,long end){this.start=start;this.end=end;}
    }
    private static Bounds bounds(JSONObject options,int days) {
        boolean hasStart=options.has("start_ms"),hasEnd=options.has("end_ms");
        if(hasStart!=hasEnd)throw new IllegalArgumentException("Both custom date bounds required");
        if(hasStart) {
            if(!(options.opt("start_ms") instanceof Number) ||
               !(options.opt("end_ms") instanceof Number))
                throw new IllegalArgumentException("Date bounds must be integer milliseconds");
            long start=options.optLong("start_ms"),end=options.optLong("end_ms");
            if(start<=0 || end<=start || end>253402300799999L)
                throw new IllegalArgumentException("Invalid inclusive date range");
            return new Bounds(start,end);
        }
        return new Bounds(cutoff(days,System.currentTimeMillis()),0);
    }
    private static boolean recent(String raw,long threshold,long until,boolean mms) {
        if(raw==null)return false;
        try {
            long stamp=Long.parseLong(raw);
            if(stamp<0)return false;
            long lower=mms?threshold/1000:threshold;
            long upper=mms?(until==0?0:(until+999)/1000):until;
            return stamp>=lower && (upper==0 || stamp<upper);
        }catch(NumberFormatException error){return false;}
    }
    private static class Preview {
        long count,last;
        String snippet="";
        final LinkedHashSet<String> addresses=new LinkedHashSet<>();
        int addressLookups,lookupFailures;
    }
    private static boolean usableAddress(String address) {
        return address!=null && !address.trim().isEmpty() &&
                address.length()<=256 &&
                !"insert-address-token".equalsIgnoreCase(address.trim());
    }
    private static void addAddress(Preview entry,String address) {
        if(usableAddress(address) && entry.addresses.size()<MAX_PREVIEW_PARTICIPANTS)
            entry.addresses.add(address);
    }
    private void sampleMmsAddresses(String messageId,Preview entry) {
        if(messageId==null || !messageId.matches("[1-9][0-9]{0,17}") ||
                entry.addressLookups>=MAX_MMS_ADDRESS_LOOKUPS_PER_THREAD ||
                entry.addresses.size()>=MAX_PREVIEW_PARTICIPANTS)return;
        entry.addressLookups++;
        try(Cursor cursor=context().getContentResolver().query(
                Uri.parse("content://mms/"+messageId+"/addr"),
                new String[]{"address","type"},null,null,null)) {
            if(cursor==null) {
                entry.lookupFailures++;
                return;
            }
            while(cursor.moveToNext() && entry.addresses.size()<MAX_PREVIEW_PARTICIPANTS){
                String address=val(cursor,"address");
                // MMS contains a placeholder FROM address for outgoing messages.
                // Never expose it as a participant or use it for identity matching.
                addAddress(entry,address);
            }
        }catch(SecurityException|IllegalArgumentException exception){
            // Address preview is best effort; the verified exporter separately
            // records MMS address provider errors in the evidence manifest.
            entry.lookupFailures++;
        }
    }
    private String mmsTextPreview(String messageId){
        if(messageId==null || !messageId.matches("[1-9][0-9]{0,17}"))
            return "MMS (attachment or message)";
        try(Cursor cursor=context().getContentResolver().query(
                Uri.parse("content://mms/part"),
                new String[]{"ct","text"},"mid=?",new String[]{messageId},null)){
            if(cursor!=null){
                while(cursor.moveToNext()){
                    String mime=val(cursor,"ct"),text=val(cursor,"text");
                    if("text/plain".equalsIgnoreCase(mime) &&
                            text!=null && !text.trim().isEmpty()){
                        text=text.trim();
                        return text.length()>100?text.substring(0,100):text;
                    }
                }
            }
        }catch(SecurityException|IllegalArgumentException ignored){
            // The readable message preview is optional; source ZIP acquisition
            // still retains original provider records and media-scope details.
        }
        return "MMS (attachment or message)";
    }
    private static List<String> orderedObservedThreads(Map<String,Preview> sms,
                                                          Map<String,Preview> mms){
        LinkedHashSet<String> ids=new LinkedHashSet<>();
        ids.addAll(sms.keySet());ids.addAll(mms.keySet());
        List<String> order=new ArrayList<>(ids);
        order.sort((left,right)->{
            Preview ls=sms.get(left),lm=mms.get(left),rs=sms.get(right),rm=mms.get(right);
            long l=Math.max(ls==null?0:ls.last,lm==null?0:lm.last);
            long r=Math.max(rs==null?0:rs.last,rm==null?0:rm.last);
            int newest=Long.compare(r,l);
            return newest!=0?newest:left.compareTo(right);
        });
        return order;
    }
    private Map<String,Preview> scan(String providerUri,boolean mms,long since,long until)throws Exception {
        return scan(providerUri,mms,since,until,null);
    }
    private Map<String,Preview> scan(String providerUri,boolean mms,long since,long until,
            Set<String> onlyThreads)throws Exception {
        Map<String,Preview> result=new HashMap<>();
        if(onlyThreads!=null && onlyThreads.isEmpty())return result;
        String[] fields=mms?
                new String[]{"_id","thread_id","date","sub"}:
                new String[]{"thread_id","date","body","address"};
        long threshold=mms?since/1000:since;
        String threadFilter=null;
        List<String> threadArgs=new ArrayList<>();
        if(onlyThreads!=null) {
            if(onlyThreads.size()>50)
                throw new IllegalArgumentException("Too many contact threads");
            String[] holders=new String[onlyThreads.size()];
            Arrays.fill(holders,"?");
            threadFilter="thread_id IN ("+String.join(",",holders)+")";
            threadArgs.addAll(onlyThreads);
        }
        String selection=threadFilter;
        List<String> values=new ArrayList<>(threadArgs);
        if(since>0) {
            selection=(selection==null?"":selection+" AND ")+"date >= ?";
            values.add(Long.toString(threshold));
        }
        if(until>0) {
            selection=(selection==null?"":selection+" AND ")+"date < ?";
            values.add(Long.toString(mms?(until+999)/1000:until));
        }
        Cursor cursor;
        try {
            cursor=context().getContentResolver().query(Uri.parse(providerUri),fields,
                    selection,values.isEmpty()?null:values.toArray(new String[0]),"date DESC");
        }catch(IllegalArgumentException exception){
            // For selected contacts, never fall back to reading unrelated
            // conversation bodies when an OEM rejects combined filters.
            if(onlyThreads!=null)
                cursor=context().getContentResolver().query(Uri.parse(providerUri),fields,
                    threadFilter,threadArgs.toArray(new String[0]),null);
            else
                cursor=context().getContentResolver().query(Uri.parse(providerUri),fields,
                    null,null,null);
        }
        if(cursor==null)throw new IOException("Messaging provider unavailable for "+providerUri);
        try(Cursor c=cursor){
            int rows=0;
            while(c.moveToNext()){
                if(++rows>MAX_CATALOG_RECORDS)
                    throw new IOException("Catalog row cap reached; narrow date range");
                String thread=val(c,"thread_id");
                String timestamp=val(c,"date");
                if(thread==null || !thread.matches("[1-9][0-9]{0,17}") ||
                   (onlyThreads!=null && !onlyThreads.contains(thread)) ||
                   !recent(timestamp,since,until,mms))continue;
                Preview item=result.computeIfAbsent(thread,key->new Preview());
                item.count++;
                long time=Long.parseLong(timestamp)*(mms?1000:1);
                if(mms) {
                    sampleMmsAddresses(val(c,"_id"),item);
                } else {
                    addAddress(item,val(c,"address"));
                }
                if(time>=item.last){
                    item.last=time;
                    String raw=val(c,mms?"sub":"body");
                    String text=(raw==null || raw.trim().isEmpty())?
                            (mms?mmsTextPreview(val(c,"_id")):"SMS (empty body)"):raw;
                    item.snippet=text.length()>100?text.substring(0,100):text;
                }
            }
        }
        return result;
    }
    private JSONObject contacts() throws Exception {
        JSONObject directory=PhoneContactIndex.directory(context());
        byte[] bytes=directory.toString().getBytes(StandardCharsets.UTF_8);
        if(bytes.length>MAX_CATALOG_BYTES)
            throw new IOException("Contact directory exceeds USB transfer limit");
        File file=File.createTempFile("contacts-",".json",workspace());
        try(OutputStream out=new FileOutputStream(file)) {
            out.write(bytes);
            out.flush();
        }
        return new JSONObject().put("state","ready").put("filename",file.getName())
                .put("sha256",sha256(file));
    }

    /** Lightweight discovery: thread/contact identifiers and timestamps only.
     *  Does not retrieve message body text, MMS subjects, attachments or
     *  previews from conversations outside the chosen contact.
     */
    private Cursor metadataQuery(String providerUri,String[] fields,boolean mms,
            Bounds range)throws Exception {
        long threshold=mms?range.start/1000:range.start;
        long until=mms?(range.end==0?0:(range.end+999)/1000):range.end;
        String where=range.start==0?null:"date >= ?";
        List<String> values=new ArrayList<>();
        if(range.start>0)values.add(Long.toString(threshold));
        if(range.end>0) {
            where=(where==null?"":where+" AND ")+"date < ?";
            values.add(Long.toString(until));
        }
        Cursor cursor;
        try {
            cursor=context().getContentResolver().query(Uri.parse(providerUri),
                    fields,where,values.isEmpty()?null:values.toArray(new String[0]),
                    "date DESC");
        }catch(IllegalArgumentException exception) {
            // Only lightweight metadata is being read here; still apply
            // on-device date guards before accepting an ID.
            cursor=context().getContentResolver().query(Uri.parse(providerUri),
                    fields,null,null,null);
        }
        if(cursor==null)throw new IOException("Message metadata provider unavailable");
        return cursor;
    }

    private Set<String> discoverContactThreads(String contactId,boolean sms,boolean mms,
            Bounds range,ConversationIndex resolver)throws Exception {
        Set<String> wanted=PhoneContactIndex.numbers(context(),contactId);
        Set<String> ids=new LinkedHashSet<>();
        Set<String> canonicalKnown=new HashSet<>();
        try {
            for(ConversationIndex.ThreadInfo info:resolver.list()) {
                String id=Long.toString(info.id);
                if(!info.addresses.isEmpty())canonicalKnown.add(id);
                for(String address:info.addresses) {
                    if(PhoneContactIndex.matches(address,wanted)) {
                        ids.add(id);
                        break;
                    }
                }
            }
        }catch(Exception ignored) {
            // OEM thread indexes may be incomplete; read only recipient/date
            // metadata for fallback discovery below.
        }
        if(sms) {
            try(Cursor cursor=metadataQuery("content://sms",
                    new String[]{"thread_id","date","address"},false,range)) {
                int rows=0;
                while(cursor.moveToNext()) {
                    if(++rows>MAX_CATALOG_RECORDS)
                        throw new IOException("SMS metadata exceeds safety limit");
                    String id=val(cursor,"thread_id");
                    if(id==null || !id.matches("[1-9][0-9]{0,17}") ||
                            !recent(val(cursor,"date"),range.start,range.end,false))
                        continue;
                    if(PhoneContactIndex.matches(val(cursor,"address"),wanted))
                        ids.add(id);
                }
            }
        }
        if(mms) {
            Map<String,Preview> sampled=new HashMap<>();
            try(Cursor cursor=metadataQuery("content://mms",
                    new String[]{"_id","thread_id","date"},true,range)) {
                int rows=0;
                while(cursor.moveToNext()) {
                    if(++rows>MAX_CATALOG_RECORDS)
                        throw new IOException("MMS metadata exceeds safety limit");
                    String id=val(cursor,"thread_id");
                    if(id==null || !id.matches("[1-9][0-9]{0,17}") ||
                            !recent(val(cursor,"date"),range.start,range.end,true))
                        continue;
                    if(ids.contains(id) || canonicalKnown.contains(id))continue;
                    Preview preview=sampled.computeIfAbsent(id,key->new Preview());
                    sampleMmsAddresses(val(cursor,"_id"),preview);
                    for(String address:preview.addresses) {
                        if(PhoneContactIndex.matches(address,wanted)) {
                            ids.add(id);
                            break;
                        }
                    }
                }
            }
        }
        if(ids.size()>50)
            throw new IllegalArgumentException(
                "This contact maps to more than 50 conversation threads; narrow the dates");
        return ids;
    }

    private JSONObject catalog(JSONObject options)throws Exception {
        int days=days(options);
        boolean sms=flag(options,"sms",true),mms=flag(options,"mms",true);
        if(!sms&&!mms)throw new IllegalArgumentException("Select SMS or MMS");
        Bounds range=bounds(options,days);
        ConversationIndex resolver=new ConversationIndex(context(),
                context().checkSelfPermission(Manifest.permission.READ_CONTACTS)==
                    PackageManager.PERMISSION_GRANTED);
        String contactId=options.has("contact_id")?options.optString("contact_id",""):null;
        Set<String> contactMatches=contactId==null?null:
                discoverContactThreads(contactId,sms,mms,range,resolver);
        if(contactMatches!=null && contactMatches.isEmpty())
            throw new IllegalArgumentException("No accessible conversations for this contact in the chosen dates");
        // Contact-only acquisition never builds previews for other threads.
        Map<String,Preview> smsFound=sms?
                scan("content://sms",false,range.start,range.end,contactMatches):
                Collections.emptyMap();
        Map<String,Preview> mmsFound=mms?
                scan("content://mms",true,range.start,range.end,contactMatches):
                Collections.emptyMap();
        // The Telephony Threads provider can repeat or omit thread-index rows.
        // Use the observed SMS/MMS source provider records as the catalog index.
        // Canonical thread recipients are a supplementary participant source.
        Map<String,LinkedHashSet<String>> canonical=new LinkedHashMap<>();
        boolean indexUnavailable=false;
        try {
            for(ConversationIndex.ThreadInfo info:resolver.list()){
                String id=Long.toString(info.id);
                if(!smsFound.containsKey(id) && !mmsFound.containsKey(id))continue;
                LinkedHashSet<String> names=canonical.computeIfAbsent(id,key->new LinkedHashSet<>());
                for(String address:info.addresses){
                    if(usableAddress(address) && names.size()<MAX_PREVIEW_PARTICIPANTS)
                        names.add(address);
                }
            }
        }catch(Exception exception){
            // Do not discard independently observed SMS/MMS threads just because
            // the OEM's combined thread index is unavailable.
            indexUnavailable=true;
        }
        List<String> observed=orderedObservedThreads(smsFound,mmsFound);
        if(contactId!=null && observed.isEmpty())
            throw new IllegalArgumentException(
                "No accessible messages for this contact in the chosen date range");
        if(observed.size()>ConversationIndex.MAX_THREADS)
            throw new IOException("More than 1000 matching SMS/MMS threads. Narrow date range.");
        JSONObject obj=new JSONObject();
        obj.put("schema","neverklear.usb_catalog.v1");
        obj.put("device_model",android.os.Build.MODEL);
        obj.put("android_api",android.os.Build.VERSION.SDK_INT);
        obj.put("generated_device_utc",Instant.now().toString());
        obj.put("days",days);
        obj.put("start_utc",range.start>0?Instant.ofEpochMilli(range.start).toString():JSONObject.NULL);
        obj.put("end_exclusive_utc",range.end>0?Instant.ofEpochMilli(range.end).toString():JSONObject.NULL);
        obj.put("sms",sms);obj.put("mms",mms);
        if(contactId!=null) {
            obj.put("contact_scoped",true);
            obj.put("contact_id",contactId);
            obj.put("limitations_contact","Contact matches were resolved on the handset from its phonebook. SMS/MMS provider visibility, canonical recipient mapping and fallback MMS addresses can be incomplete or ambiguous.");
        }
        obj.put("limitations","Accessible SMS/MMS and possible RCS-like Telephony provider rows only. Google Messages private or unsynced data may remain unavailable. Counts and contact identities are not proof of completeness.");
        obj.put("thread_index_unavailable",indexUnavailable);
        obj.put("thread_index_policy","Deduplicated source-provider thread IDs with optional combined-thread canonical recipient references");
        JSONArray threads=new JSONArray();
        int missingParticipantThreads=0;
        int mmsAddressLookupFailures=0;
        for(String id:observed){
            if(contactMatches!=null && !contactMatches.contains(id))continue;
            Preview a=smsFound.get(id),b=mmsFound.get(id);
            JSONObject data=new JSONObject();
            data.put("thread_id",id);
            data.put("sms_count",a==null?0:a.count);
            data.put("mms_count",b==null?0:b.count);
            data.put("last_utc",Instant.ofEpochMilli(Math.max(
                    a==null?0:a.last,b==null?0:b.last)).toString());
            data.put("preview",a!=null&&(b==null||a.last>=b.last)?a.snippet:b.snippet);
            LinkedHashSet<String> addresses=new LinkedHashSet<>();
            if(canonical.containsKey(id))addresses.addAll(canonical.get(id));
            if(a!=null)addresses.addAll(a.addresses);
            if(b!=null)addresses.addAll(b.addresses);
            JSONArray people=new JSONArray();
            int count=0;
            for(String address:addresses){
                if(count>=MAX_PREVIEW_PARTICIPANTS)break;
                JSONObject person=new JSONObject();
                person.put("address",address);
                String name=resolver.contactName(address);
                person.put("name",name==null?JSONObject.NULL:name);
                people.put(person);
                count++;
            }
            if(people.length()==0)missingParticipantThreads++;
            if(b!=null)mmsAddressLookupFailures+=b.lookupFailures;
            data.put("participants",people);
            data.put("participant_sources","Observed SMS address / bounded MMS address rows / optional thread recipients");
            threads.put(data);
        }
        obj.put("threads_without_resolved_participant_addresses",missingParticipantThreads);
        obj.put("mms_preview_address_lookup_failures",mmsAddressLookupFailures);
        obj.put("conversations",threads);
        byte[] bytes=obj.toString().getBytes(StandardCharsets.UTF_8);
        if(bytes.length>MAX_CATALOG_BYTES)throw new IOException("Catalog too large");
        File file=File.createTempFile("catalog-",".json",workspace());
        try(OutputStream output=new FileOutputStream(file)){output.write(bytes);output.flush();}
        JSONObject reply=new JSONObject();
        reply.put("state","ready");
        reply.put("filename",file.getName());
        reply.put("sha256",sha256(file));
        reply.put("threads",threads.length());
        return reply;
    }
    private JSONObject start(JSONObject options)throws Exception {
        int days=days(options);
        boolean sms=flag(options,"sms",true),mms=flag(options,"mms",true);
        boolean media=flag(options,"media",false);
        if(!sms&&!mms || (media&&!mms))
            throw new IllegalArgumentException("Select valid SMS/MMS sources");
        String caseId=options.optString("case","USB-LAB");
        if(!CaseReference.valid(caseId))throw new IllegalArgumentException("Invalid case ID");
        // Only an explicit all_threads=true request may omit selected IDs.
        // A missing/empty selection without this flag must fail closed.
        boolean allThreads=flag(options,"all_threads",false);
        String contactId=options.has("contact_id")?options.optString("contact_id",""):null;
        if(allThreads && contactId!=null)
            throw new IllegalArgumentException("Full acquisition cannot also select a contact");
        JSONArray raw=options.optJSONArray("threads");
        if(allThreads && raw!=null && raw.length()!=0)
            throw new IllegalArgumentException("Full scope cannot include selected thread IDs");
        if(!allThreads && (raw==null || raw.length()<1 || raw.length()>50))
            throw new IllegalArgumentException("Select 1 to 50 conversations, or explicitly choose all");
        Set<Long> chosen=new LinkedHashSet<>();
        if(!allThreads)for(int i=0;i<raw.length();i++){
            String id=raw.optString(i,"");
            if(!id.matches("[1-9][0-9]{0,17}"))
                throw new IllegalArgumentException("Invalid thread ID");
            if(!chosen.add(Long.parseLong(id)))
                throw new IllegalArgumentException("Repeated thread ID");
        }
        Bounds range=bounds(options,days);
        ConversationIndex resolver=new ConversationIndex(context(),
                context().checkSelfPermission(Manifest.permission.READ_CONTACTS)==
                    PackageManager.PERMISSION_GRANTED);
        Set<String> contactMatches=contactId==null?null:
                discoverContactThreads(contactId,sms,mms,range,resolver);
        if(contactMatches!=null && contactMatches.isEmpty())
            throw new IllegalArgumentException("No contact conversations in this date range");
        // Contact-only acquisition queries message bodies only for the
        // selected person's resolved threads; never all threads.
        Map<String,Preview> smsFound=sms?
                scan("content://sms",false,range.start,range.end,contactMatches):
                Collections.emptyMap();
        Map<String,Preview> mmsFound=mms?
                scan("content://mms",true,range.start,range.end,contactMatches):
                Collections.emptyMap();
        Set<Long> present=new LinkedHashSet<>();
        for(String id:orderedObservedThreads(smsFound,mmsFound))
            present.add(Long.parseLong(id));
        if(allThreads && present.isEmpty())
            throw new IllegalArgumentException("No accessible conversations in the chosen date/source scope");
        if(allThreads && present.size()>ConversationIndex.MAX_THREADS)
            throw new IllegalArgumentException("Too many conversations; narrow date range");
        if(!present.containsAll(chosen))
            throw new IllegalArgumentException("Selected conversation has no accessible messages in the chosen scope");
        if(contactMatches!=null) {
            for(Long id:chosen) {
                if(!contactMatches.contains(Long.toString(id)))
                    throw new IllegalArgumentException(
                        "Conversation no longer belongs to the selected contact; reload contact");
            }
        }
        Map<String,String> labels=new LinkedHashMap<>();
        // The all-conversation request has no selected IDs. Annotate its
        // observed addresses too, within AcquisitionScope's 200-label cap.
        List<String> labelThreads=allThreads?orderedObservedThreads(smsFound,mmsFound):
                new ArrayList<>();
        if(!allThreads)for(Long id:chosen)labelThreads.add(Long.toString(id));
        for(String id:labelThreads){
            Preview a=smsFound.get(id);
            Preview b=mmsFound.get(id);
            if(a!=null)for(String address:a.addresses){
                if(labels.size()>=200)break;
                String name=resolver.contactName(address);
                if(name!=null)labels.put(address,name);
            }
            if(b!=null)for(String address:b.addresses){
                if(labels.size()>=200)break;
                String name=resolver.contactName(address);
                if(name!=null)labels.put(address,name);
            }
            if(labels.size()>=200)break;
        }
        Job job;
        synchronized(LOCK){
            if(current!=null&&"running".equals(current.status))
                throw new IllegalStateException("An acquisition is already running");
            job=new Job(UUID.randomUUID().toString());
            current=job;
        }
        final AcquisitionScope scope=new AcquisitionScope(days,media,System.currentTimeMillis(),
                chosen,labels,options.has("start_ms")?range.start:0,range.end);
        final String authorizationTime=Instant.now().toString();
        final File out=new File(workspace(),"evidence-"+job.id+".zip");
        new Thread(()->{
            try{
                String result=new Exporter(context(),job.cancelled,(phase,s,m,p,a,bytes)->{
                    job.phase=phase;job.sms=s;job.mms=m;job.parts=p;job.addresses=a;job.bytes=bytes;
                }).exportToPrivateFile(out,sms,mms,caseId,authorizationTime,scope);
                job.sha=sha256(out);
                job.filename=out.getName();
                job.message=result;
                job.status="complete";
            }catch(Exception ex){
                if(out.exists()&&!out.delete())
                    android.util.Log.w("NeverklearForensics","Failed USB stage may remain in private storage");
                job.message=ex.getClass().getSimpleName()+": "+ex.getMessage();
                job.status="error";
            }
        },"usb-controlled-acquisition").start();
        JSONObject res=new JSONObject();res.put("state","running");res.put("job",job.id);
        return res;
    }
    private JSONObject status(JSONObject options)throws Exception {
        Job job=current;
        if(job==null||!job.id.equals(options.optString("job")))
            throw new IllegalArgumentException("No matching current acquisition");
        JSONObject o=new JSONObject();
        o.put("state",job.status);o.put("job",job.id);o.put("phase",job.phase);
        o.put("sms",job.sms);o.put("mms",job.mms);o.put("parts",job.parts);
        o.put("addresses",job.addresses);o.put("media_bytes",job.bytes);
        o.put("filename",job.filename);o.put("sha256",job.sha);
        o.put("message",job.message);
        return o;
    }
    @Override public Bundle call(String method,String arg,Bundle extras){
        // Never send exception details to logcat; source record contents are sensitive.
        JSONObject result;
        try {
            authorized();
            JSONObject options="ping".equals(method)?new JSONObject():request(arg);
            switch(method){
                case "ping":
                    result=new JSONObject().put("state","ready").put("bridge","usb-sideload-2");
                    break;
                case "contacts":result=contacts();break;
                case "catalog":result=catalog(options);break;
                case "acquire":result=start(options);break;
                case "status":result=status(options);break;
                case "cancel":
                    Job job=current;
                    if(job!=null)job.cancelled.set(true);
                    result=new JSONObject().put("state","cancel_requested");
                    break;
                default:throw new IllegalArgumentException("Unsupported USB method");
            }
        }catch(Exception error){
            result=new JSONObject();
            try{
                result.put("state","error");
                result.put("error",error.getClass().getSimpleName()+
                    (error.getMessage()==null?"":": "+error.getMessage()));
            }catch(Exception ignored){}
        }
        Bundle reply=new Bundle();
        reply.putString("payload",Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(result.toString().getBytes(StandardCharsets.UTF_8)));
        return reply;
    }
    @Override public Cursor query(Uri uri,String[] projection,String selection,String[] args,String order){
        throw new UnsupportedOperationException();
    }
    @Override public String getType(Uri uri){return null;}
    @Override public Uri insert(Uri uri,ContentValues values){throw new UnsupportedOperationException();}
    @Override public int delete(Uri uri,String selection,String[] args){throw new UnsupportedOperationException();}
    @Override public int update(Uri uri,ContentValues values,String selection,String[] args){
        throw new UnsupportedOperationException();
    }
}
