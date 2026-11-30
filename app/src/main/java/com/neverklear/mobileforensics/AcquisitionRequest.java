package com.neverklear.mobileforensics;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.Pattern;
import org.json.*;

final class AcquisitionRequest {
    final String caseId,catalogSha;
    final Set<Long> ids;
    final int days;
    final boolean sms,mms,media;
    private AcquisitionRequest(String c,String hash,Set<Long> s,int d,boolean x,boolean y,boolean z){
        caseId=c;catalogSha=hash;ids=Collections.unmodifiableSet(s);
        days=d;sms=x;mms=y;media=z;
    }
    static AcquisitionRequest read(Context context,Uri uri)throws Exception {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(InputStream in=context.getContentResolver().openInputStream(uri)){
            if(in==null)throw new IOException("Request unavailable");
            byte[] buf=new byte[4096];int n;
            while((n=in.read(buf))!=-1){
                if(out.size()+n>65536)throw new IllegalArgumentException("Request exceeds 64 KiB");
                out.write(buf,0,n);
            }
        }
        JSONObject o=new JSONObject(new String(out.toByteArray(),StandardCharsets.UTF_8));
        if(!"neverklear.acquisition_request.v1".equals(o.optString("schema")))
            throw new IllegalArgumentException("Unsupported request");
        String caseId=o.optString("case_reference");
        if(!CaseReference.valid(caseId))throw new IllegalArgumentException("Invalid case");
        if(!Build.MODEL.equals(o.optString("device_model")) ||
           !Build.MANUFACTURER.equals(o.optString("device_manufacturer")) ||
           Build.VERSION.SDK_INT!=o.optInt("device_android_api",-1))
            throw new IllegalArgumentException("Request was made for a different device");
        try{UUID.fromString(o.getString("request_id"));}
        catch(IllegalArgumentException e){throw new IllegalArgumentException("Invalid request UUID",e);}
        String sha=o.optString("catalog_sha256");
        if(!sha.matches("[0-9a-f]{64}"))throw new IllegalArgumentException("Invalid catalog digest");
        int days=o.optInt("recent_days",-1);
        if(days!=0 && days!=7 && days!=30 && days!=90 && days!=365)
            throw new IllegalArgumentException("Invalid date scope");
        for(String key:new String[]{"sms_requested","mms_requested","mms_binary_payloads_requested"})
            if(!(o.opt(key) instanceof Boolean))
                throw new IllegalArgumentException("Invalid source choice");
        boolean sms=o.getBoolean("sms_requested"),mms=o.getBoolean("mms_requested");
        boolean media=o.getBoolean("mms_binary_payloads_requested");
        if(!(sms||mms) || (media&&!mms))
            throw new IllegalArgumentException("No valid message provider selected");
        JSONArray array=o.optJSONArray("thread_ids");
        if(array==null || array.length()<1 || array.length()>50)
            throw new IllegalArgumentException("Select 1–50 conversations");
        Set<Long> threads=new LinkedHashSet<>();
        for(int j=0;j<array.length();j++){
            if(!(array.opt(j) instanceof String))throw new IllegalArgumentException("Invalid thread");
            String raw=array.getString(j);
            if(!raw.matches("[1-9][0-9]{0,17}"))throw new IllegalArgumentException("Invalid thread");
            if(!threads.add(Long.parseLong(raw)))throw new IllegalArgumentException("Duplicate thread");
        }
        return new AcquisitionRequest(caseId,sha,threads,days,sms,mms,media);
    }
}
