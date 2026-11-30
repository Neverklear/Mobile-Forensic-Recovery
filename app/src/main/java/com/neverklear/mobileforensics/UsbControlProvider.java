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
import android.provider.Telephony;
import android.database.Cursor;
import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Development-only ADB-to-companion bridge; strictly limited to Android shell UID.
 *
 * The provider is NOT a general IPC API for third-party apps. Its exported surface
 * additionally requires android.permission.DUMP. The operator must have previously
 * granted SMS access and explicitly enabled the desktop-USB trust switch on-device.
 */
public final class UsbControlProvider extends ContentProvider {
    private static final int MAX_CATALOG_RECORDS=300000;
    private static final int MAX_CATALOG_BYTES=8*1024*1024;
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
        if(threshold==0 && until==0)return true;
        if(raw==null)return false;
        try {
            long stamp=Long.parseLong(raw);
            long lower=mms?threshold/1000:threshold;
            long upper=mms?(until==0?0:(until+999)/1000):until;
            return stamp>=lower && (upper==0 || stamp<upper);
        }catch(NumberFormatException error){return false;}
    }
    private static class Preview {
        long count,last;
        String snippet="";
    }
    private Map<String,Preview> scan(String providerUri,boolean mms,long since,long until)throws Exception {
        Map<String,Preview> result=new HashMap<>();
        String[] fields=mms?new String[]{"thread_id","date","sub"}:
                            new String[]{"thread_id","date","body"};
        long threshold=mms?since/1000:since;
        String selection=since==0?null:"date >= ?";
        String[] args=since==0?null:new String[]{Long.toString(threshold)};
        if(until>0) {
            selection=(selection==null?"":selection+" AND ")+"date < ?";
            long end=mms?(until+999)/1000:until;
            args=since==0?new String[]{Long.toString(end)}:
                    new String[]{Long.toString(threshold),Long.toString(end)};
        }
        Cursor cursor;
        try {
            cursor=context().getContentResolver().query(Uri.parse(providerUri),fields,
                    selection,args,"date DESC");
        }catch(IllegalArgumentException exception){
            // OEMs may not support a date selection; continue with local row guards.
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
                   !recent(timestamp,since,until,mms))continue;
                Preview item=result.computeIfAbsent(thread,key->new Preview());
                item.count++;
                long time=Long.parseLong(timestamp)*(mms?1000:1);
                if(time>=item.last){
                    item.last=time;
                    String raw=val(c,mms?"sub":"body");
                    String text=raw==null || raw.trim().isEmpty()?
                            (mms?"MMS (attachment or message)":"SMS (empty body)"):raw;
                    item.snippet=text.length()>100?text.substring(0,100):text;
                }
            }
        }
        return result;
    }
    private JSONObject catalog(JSONObject options)throws Exception {
        int days=days(options);
        boolean sms=flag(options,"sms",true),mms=flag(options,"mms",true);
        if(!sms&&!mms)throw new IllegalArgumentException("Select SMS or MMS");
        Bounds range=bounds(options,days);
        Map<String,Preview> smsFound=sms?scan("content://sms",false,range.start,range.end):
                Collections.emptyMap();
        Map<String,Preview> mmsFound=mms?scan("content://mms",true,range.start,range.end):
                Collections.emptyMap();
        List<ConversationIndex.ThreadInfo> all=
            new ConversationIndex(context(),context().checkSelfPermission(
                Manifest.permission.READ_CONTACTS)==PackageManager.PERMISSION_GRANTED).list();
        JSONObject obj=new JSONObject();
        obj.put("schema","neverklear.usb_catalog.v1");
        obj.put("device_model",android.os.Build.MODEL);
        obj.put("android_api",android.os.Build.VERSION.SDK_INT);
        obj.put("generated_device_utc",Instant.now().toString());
        obj.put("days",days);
        obj.put("start_utc",range.start>0?Instant.ofEpochMilli(range.start).toString():JSONObject.NULL);
        obj.put("end_exclusive_utc",range.end>0?Instant.ofEpochMilli(range.end).toString():JSONObject.NULL);
        obj.put("sms",sms);obj.put("mms",mms);
        obj.put("limitations","SMS/MMS Telephony provider only; RCS-only chats unavailable. Counts reflect readable source provider records; not proof of completeness.");
        JSONArray threads=new JSONArray();
        for(ConversationIndex.ThreadInfo item:all){
            String id=Long.toString(item.id);
            Preview a=smsFound.get(id),b=mmsFound.get(id);
            if(a==null&&b==null)continue;
            JSONObject data=new JSONObject();
            data.put("thread_id",id);
            data.put("sms_count",a==null?0:a.count);
            data.put("mms_count",b==null?0:b.count);
            data.put("last_utc",Instant.ofEpochMilli(Math.max(
                    a==null?0:a.last,b==null?0:b.last)).toString());
            data.put("preview",a!=null&&(b==null||a.last>=b.last)?a.snippet:b.snippet);
            JSONArray people=new JSONArray();
            for(String address:item.addresses){
                JSONObject person=new JSONObject();
                person.put("address",address);
                String name=item.labels.get(address);
                person.put("name",name==null?JSONObject.NULL:name);
                people.put(person);
            }
            data.put("participants",people);
            threads.put(data);
        }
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
        JSONArray raw=options.optJSONArray("threads");
        if(raw==null||raw.length()<1||raw.length()>50)
            throw new IllegalArgumentException("Select 1 to 50 conversations");
        Set<Long> chosen=new LinkedHashSet<>();
        for(int i=0;i<raw.length();i++){
            String id=raw.optString(i,"");
            if(!id.matches("[1-9][0-9]{0,17}"))
                throw new IllegalArgumentException("Invalid thread ID");
            if(!chosen.add(Long.parseLong(id)))
                throw new IllegalArgumentException("Repeated thread ID");
        }
        Map<String,String> labels=new LinkedHashMap<>();
        Set<Long> present=new LinkedHashSet<>();
        for(ConversationIndex.ThreadInfo t:new ConversationIndex(context(),
                context().checkSelfPermission(Manifest.permission.READ_CONTACTS)==
                    PackageManager.PERMISSION_GRANTED).list()){
            present.add(t.id);
            if(chosen.contains(t.id))labels.putAll(t.labels);
        }
        if(!present.containsAll(chosen))
            throw new IllegalArgumentException("Selected conversations are no longer present on device");
        Job job;
        synchronized(LOCK){
            if(current!=null&&"running".equals(current.status))
                throw new IllegalStateException("An acquisition is already running");
            job=new Job(UUID.randomUUID().toString());
            current=job;
        }
        Bounds range=bounds(options,days);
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
                    result=new JSONObject().put("state","ready").put("bridge","usb-alpha-1");
                    break;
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
