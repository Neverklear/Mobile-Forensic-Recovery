package com.neverklear.mobileforensics;

import android.content.Context;
import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.SystemClock;
import android.provider.Telephony;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Locale;
import java.util.TimeZone;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

final class Exporter {
    private final Context context;
    private final ContentResolver resolver;
    private final AtomicBoolean cancel;
    private final JSONObject hashes=new JSONObject();
    private final JSONObject problems=new JSONObject();
    private long smsCount,mmsCount,partCount,addrCount,payloadBytes;
    private long lastEmitMs;
    private String lastPhase="";
    interface ProgressListener {
        void onProgress(String phase,long sms,long mms,long parts,long addresses,long mediaBytes);
    }
    private final ProgressListener progress;
    private AcquisitionScope scope;
    private long omittedMmsPayloads;
    private void announce(String phase,boolean force) {
        if(progress==null) return;
        long now=SystemClock.elapsedRealtime();
        if(force || !phase.equals(lastPhase) || now-lastEmitMs>=1000) {
            lastEmitMs=now;
            lastPhase=phase;
            progress.onProgress(phase,smsCount,mmsCount,partCount,addrCount,payloadBytes);
        }
    }
    private static final String[] SMS={"_id","thread_id","address","date","date_sent","type","body","read","status","sub_id","service_center","locked","error_code"};
    private static final String[] MMS={"_id","thread_id","date","date_sent","msg_box","sub","sub_cs","m_type","m_id","ct_t","read","st","sub_id","locked","m_size"};
    private static final String[] PART={"_id","mid","seq","ct","name","chset","cid","cl","fn","text"};
    private static final String[] ADDR={"_id","msg_id","address","type","charset"};
    Exporter(Context c,AtomicBoolean token,ProgressListener observer){
        context=c;resolver=c.getContentResolver();cancel=token;progress=observer;
    }
    static int pruneStaleStages(Context ctx) {
        File[] old=ctx.getCacheDir().listFiles((dir,name) ->
                name.startsWith("acquisition-") && name.endsWith(".zip"));
        if(old==null) return 0;
        long cutoff=System.currentTimeMillis()-72L*60*60*1000;
        int removed=0;
        for(File candidate:old) {
            if(candidate.isFile() && candidate.lastModified()>0 && candidate.lastModified()<cutoff
                    && candidate.delete()) removed++;
        }
        return removed;
    }
    private void check() throws InterruptedIOException {
        if(cancel.get() || Thread.currentThread().isInterrupted()) throw new InterruptedIOException("Cancelled");
    }
    private void issue(String key) throws Exception { problems.put(key,problems.optLong(key,0)+1); }
    private static String hex(byte[] bytes) {
        StringBuilder b=new StringBuilder();
        for(byte v:bytes) b.append(String.format(Locale.ROOT,"%02x",v&255));
        return b.toString();
    }
    private static String value(Cursor c,String key) {
        int i=c.getColumnIndex(key); return i<0 || c.isNull(i) ? null : c.getString(i);
    }
    private JSONObject row(Cursor c,String[] fields) throws Exception {
        JSONObject j=new JSONObject();
        for(String field:fields) {
            int i=c.getColumnIndex(field);
            if(i>=0) j.put(field,c.isNull(i)?JSONObject.NULL:c.getString(i));
        }
        return j;
    }
    private void schema(Cursor c,String[] expected,String source) throws Exception {
        for(String key:expected) if(c.getColumnIndex(key)<0) issue(source+"_column_missing_"+key);
    }
    private Cursor query(Uri uri,String selection,String[] args) {
        return resolver.query(uri,null,selection,args,null);
    }
    private Cursor scopedQuery(Uri uri,boolean isMms,String source) throws Exception {
        if(scope.selection()==null) return query(uri,null,null);
        try {
            return query(uri,scope.selection(),scope.args(isMms));
        } catch(IllegalArgumentException ex) {
            if(scope.scopedToThreads()) {
                // Fail CLOSED on providers that cannot enforce thread filtering.
                // Date-only SQL may be rejected; retry only the SAME selected IDs.
                if(scope.sinceMillis!=0 || scope.untilMillis!=0) {
                    try {
                        Cursor filtered=query(uri,scope.threadSelection(),scope.threadArgs());
                        issue(source+"_date_filter_fallback");
                        return filtered;
                    } catch(IllegalArgumentException unsupported) {
                        throw new IOException("Android provider rejected selected conversation filter",unsupported);
                    }
                }
                throw new IOException("Android provider rejected selected conversation filter",ex);
            }
            issue(source+"_date_filter_fallback");
            return query(uri,null,null);
        }
    }
    private void entry(ZipOutputStream zip,String name,InputStream input) throws Exception {
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        zip.putNextEntry(new ZipEntry(name));
        byte[] buffer=new byte[65536]; int n;
        try {
            while((n=input.read(buffer))!=-1){
                check();zip.write(buffer,0,n);d.update(buffer,0,n);
                if(name.endsWith(".bin")) {
                    payloadBytes+=n;
                    announce("Reading MMS attachment content",false);
                }
            }
            zip.closeEntry(); hashes.put(name,hex(d.digest()));
        } catch (RuntimeException ex) {
            // Once a ZIP entry has started, do not downgrade an interrupted stream to a provider warning.
            throw new IOException("Entry stream failed",ex);
        }
    }
    private void json(ZipOutputStream zip,String name,JSONObject data) throws Exception {
        try(InputStream in=new ByteArrayInputStream(data.toString().getBytes(StandardCharsets.UTF_8))){entry(zip,name,in);}
    }
    private void sms(ZipOutputStream zip) throws Exception {
        announce("Querying SMS provider",true);
        try(Cursor c=scopedQuery(Telephony.Sms.CONTENT_URI,false,"sms")){
            if(c==null){issue("sms_null_cursor");return;}
            schema(c,SMS,"sms");
            while(c.moveToNext()){
                check();
                if(!scope.includeThread(value(c,"thread_id")))continue;
                String date=value(c,"date");
                if(!scope.include(date,false)) {
                    if(date==null || !date.matches("[0-9]+")) issue("sms_invalid_date_omitted");
                    continue;
                }
                JSONObject j=row(c,SMS); j.put("source","sms"); j.put("timestamp_unit","milliseconds");
                json(zip,"sms/"+smsCount+".json",j); smsCount++;
                announce("Writing SMS entries",false);
            }
        } catch(SecurityException e){issue("sms_access_denied");}
          catch(IllegalArgumentException e){issue("sms_provider_incompatible");}
    }
    private void addresses(ZipOutputStream zip,String prefix,String id) throws Exception {
        announce("Querying MMS addresses",false);
        Uri u=Uri.parse("content://mms/"+id+"/addr");
        try(Cursor c=query(u,null,null)){
            if(c==null){issue("mms_address_null_cursor");return;}
            schema(c,ADDR,"address"); long count=0;
            while(c.moveToNext()){
                check(); json(zip,prefix+"/addresses/"+count+".json",row(c,ADDR));count++;addrCount++;
                announce("Writing MMS addresses",false);
            }
            if(count==0) issue("mms_no_addresses");
        }catch(SecurityException e){issue("mms_address_access_denied");}
         catch(IllegalArgumentException e){issue("mms_address_provider_incompatible");}
    }
    private void parts(ZipOutputStream zip,String prefix,String id) throws Exception {
        announce("Querying MMS parts",false);
        try(Cursor c=query(Uri.parse("content://mms/part"),"mid=?",new String[]{id})){
            if(c==null){issue("mms_part_null_cursor");return;}
            schema(c,PART,"part"); long count=0;
            while(c.moveToNext()){
                check();
                JSONObject j=row(c,PART);
                String p=value(c,"_id"),path=prefix+"/parts/"+count;
                String text=value(c,"text"), type=value(c,"ct");
                boolean inline=text!=null && ("text/plain".equalsIgnoreCase(type)||"application/smil".equalsIgnoreCase(type));
                if(inline && value(c,"_data")==null) j.put("payload_status","inline_text");
                else if(!scope.includeMmsBinary) {
                    j.put("payload_status","excluded_by_scope");
                    omittedMmsPayloads++;
                }
                else if(p!=null && p.matches("[0-9]+")){
                    InputStream in=null;
                    try { in=resolver.openInputStream(Uri.parse("content://mms/part/"+p)); }
                    catch(FileNotFoundException|SecurityException|IllegalArgumentException e){issue("mms_payload_unavailable");}
                    if(in==null){
                        j.put("payload_status","unavailable"); issue("mms_payload_missing");
                    } else {
                        // A mid-stream failure aborts the archive, rather than silently accepting truncated evidence.
                        try(InputStream stream=in){entry(zip,path+".bin",stream);}
                        j.put("payload_status","stream_copied"); j.put("payload_entry",path+".bin");
                    }
                } else {j.put("payload_status","invalid_part_id");issue("mms_invalid_part_id");}
                json(zip,path+".json",j);count++;partCount++;
                announce("Writing MMS part metadata",false);
            }
            if(count==0) issue("mms_no_parts");
        }catch(SecurityException e){issue("mms_part_access_denied");}
         catch(IllegalArgumentException e){issue("mms_part_provider_incompatible");}
    }
    private void mms(ZipOutputStream zip) throws Exception {
        announce("Querying MMS provider",true);
        try(Cursor c=scopedQuery(Telephony.Mms.CONTENT_URI,true,"mms")){
            if(c==null){issue("mms_null_cursor");return;}
            schema(c,MMS,"mms");
            while(c.moveToNext()){
                check();
                if(!scope.includeThread(value(c,"thread_id")))continue;
                String date=value(c,"date");
                if(!scope.include(date,true)) {
                    if(date==null || !date.matches("[0-9]+")) issue("mms_invalid_date_omitted");
                    continue;
                }
                String id=value(c,"_id"),prefix="mms/"+mmsCount;
                JSONObject j=row(c,MMS);j.put("source","mms");j.put("timestamp_unit","seconds");
                json(zip,prefix+"/message.json",j);mmsCount++;
                announce("Writing MMS entries",false);
                if(id==null || !id.matches("[0-9]+")){issue("mms_invalid_id");continue;}
                addresses(zip,prefix,id);parts(zip,prefix,id);
            }
        }catch(SecurityException e){issue("mms_access_denied");}
         catch(IllegalArgumentException e){issue("mms_provider_incompatible");}
    }
    private String digest(InputStream input) throws Exception {
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        byte[] b=new byte[65536];int n;
        while((n=input.read(b))!=-1){check();d.update(b,0,n);}
        return hex(d.digest());
    }
    String export(Uri dest,boolean includeSms,boolean includeMms,String caseReference,String consentUtc,
            AcquisitionScope scope) throws Exception {
        return exportInternal(dest,null,includeSms,includeMms,caseReference,consentUtc,scope);
    }
    String exportToPrivateFile(File destination,boolean includeSms,boolean includeMms,String caseReference,
            String consentUtc,AcquisitionScope scope) throws Exception {
        if(destination==null || destination.exists() ||
           !destination.getParentFile().equals(new File(context.getFilesDir(),"usb-control")))
            throw new IllegalArgumentException("Invalid private acquisition file");
        return exportInternal(null,destination,includeSms,includeMms,caseReference,consentUtc,scope);
    }
    private String exportInternal(Uri dest,File privateFile,boolean includeSms,boolean includeMms,
            String caseReference,String consentUtc,AcquisitionScope scope) throws Exception {
        if(scope==null) throw new IllegalArgumentException("Missing acquisition scope");
        this.scope=scope;
        if(!CaseReference.valid(caseReference) || consentUtc==null || consentUtc.isEmpty()) {
            throw new IllegalArgumentException("Missing case reference or acknowledgment");
        }
        announce("Creating private staging ZIP",true);
        File stage=File.createTempFile("acquisition-",".zip",context.getCacheDir());
        String start=Instant.now().toString();
        try {
            try(ZipOutputStream zip=new ZipOutputStream(new BufferedOutputStream(new FileOutputStream(stage)))){
                if(includeSms) sms(zip);
                if(includeMms) mms(zip);
                if(includeSms && smsCount==0) issue("sms_zero_rows_observed");
                if(includeMms && mmsCount==0) issue("mms_zero_rows_observed");
                check();
                announce("Finalizing archive manifest",true);
                JSONObject manifest=new JSONObject();
                manifest.put("format_version",1);manifest.put("export_id",UUID.randomUUID().toString());
                manifest.put("case_reference",caseReference);
                manifest.put("authorization_acknowledged_device_utc",consentUtc);
                manifest.put("authorization_note",privateFile==null?
                        "An in-app checkbox acknowledged authorization; this does not verify identity or legal authority.":
                        "An explicitly enabled trusted desktop USB acquisition session authorized the local capture; this is not independent identity/legal-authority attestation.");
                manifest.put("application","Neverklear Mobile Forensic Recovery 0.1.0-alpha");
                manifest.put("started_device_utc",start);manifest.put("ended_device_utc",Instant.now().toString());
                manifest.put("device_timezone",TimeZone.getDefault().getID());
                manifest.put("manufacturer",Build.MANUFACTURER);manifest.put("model",Build.MODEL);
                manifest.put("android",Build.VERSION.RELEASE);manifest.put("api",Build.VERSION.SDK_INT);
                manifest.put("build_fingerprint",Build.FINGERPRINT);
                manifest.put("sms_requested",includeSms);manifest.put("mms_requested",includeMms);
                manifest.put("scope_description",scope.description());
                manifest.put("scope_recent_days",scope.recentDays);
                org.json.JSONArray selectedThreads=new org.json.JSONArray();
                for(Long id:scope.threadIds)selectedThreads.put(id);
                manifest.put("scope_thread_ids",selectedThreads);
                manifest.put("scope_conversation_filter_applied",scope.scopedToThreads());
                manifest.put("contact_labels_origin",scope.contactLabels.isEmpty()?
                        "none":"optional_on_device_phone_lookup_not_identity_verified");
                manifest.put("contact_labels",new JSONObject(scope.contactLabels));
                manifest.put("scope_since_device_utc",scope.sinceUtc()==null?
                        JSONObject.NULL:scope.sinceUtc());
                manifest.put("scope_custom_date_range",scope.customDateRange);
                manifest.put("scope_until_exclusive_utc",scope.untilUtc()==null?
                        JSONObject.NULL:scope.untilUtc());
                manifest.put("scope_date_bound_basis",scope.customDateRange?
                        "explicit UTC boundaries supplied by authorized desktop":
                        "device clock for recent-day cutoff");
                manifest.put("scope_since_device_unix_ms",scope.sinceMillis==0?
                        JSONObject.NULL:scope.sinceMillis);
                manifest.put("mms_binary_payloads_requested",includeMms && scope.includeMmsBinary);
                manifest.put("mms_binary_payloads_excluded_by_scope",omittedMmsPayloads);
                manifest.put("sms_count",smsCount);manifest.put("mms_count",mmsCount);
                manifest.put("part_count",partCount);manifest.put("address_count",addrCount);
                manifest.put("issues",problems);manifest.put("entry_sha256",hashes);
                manifest.put("status",problems.length()==0?"accessible_records_only":"partial_or_schema_warning");
                manifest.put("limitations","Live logical export, not atomic; selected source/date/media scope only. Filter uses device clock, not independently verified. Hidden/deleted/private/RCS/OTP data may be absent; counts cannot establish completeness.");
                zip.putNextEntry(new ZipEntry("manifest.json"));zip.write(manifest.toString(2).getBytes(StandardCharsets.UTF_8));zip.closeEntry();
            }
            announce("Hashing completed staging archive",true);
            String expected;
            try(InputStream in=new FileInputStream(stage)){expected=digest(in);}
            check();
            announce("Copying archive to selected local destination",true);
            try(InputStream in=new FileInputStream(stage);OutputStream out=
                    privateFile==null?resolver.openOutputStream(dest,"w"):
                            new FileOutputStream(privateFile)){
                if(out==null) throw new IOException("Destination unavailable");
                byte[] b=new byte[65536];int n;
                while((n=in.read(b))!=-1){check();out.write(b,0,n);}
                out.flush();
            }
            announce("Verifying SHA-256 of destination copy",true);
            try(InputStream in=privateFile==null?resolver.openInputStream(dest):
                    new FileInputStream(privateFile)){
                if(in==null||!expected.equals(digest(in))) throw new IOException("Readback verification failed");
            }
            check();
            announce("Archive verified",true);
            return (problems.length()==0 ? "Export written and SHA-256 readback verified." : "Export verified with source/schema warnings; inspect manifest before relying on it.")+"\nSMS: "+smsCount+" • MMS: "+mmsCount+
                   " • parts: "+partCount+"\nMMS binaries excluded by scope: "+omittedMmsPayloads+
                   "\nScope: "+scope.description()+(scope.includeMmsBinary?" (MMS binaries included)":" (MMS binaries omitted)")+
                   "\nIssue categories: "+problems.length()+
                   "\nAccessible records only; compare with the messaging app.\nSHA-256: "+expected;
        }catch(Exception e){
            // Never delete an existing destination. Failed files must be quarantined by the operator.
            throw e;
        }finally{
            if(!stage.delete() && stage.exists()) {
                android.util.Log.w("NeverklearForensics","Private stage could not be removed; stale-stage cleanup will retry");
            }
        }
    }
}

