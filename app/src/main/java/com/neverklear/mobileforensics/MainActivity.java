package com.neverklear.mobileforensics;

import android.Manifest;
import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.time.Instant;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MainActivity extends ComponentActivity {
    private CheckBox consent, sms, mms, mmsBinary;
    private Spinner dateWindow;
    private static final int[] RECENT_DAYS={7,30,90,365,0};
    private int chosenDays=30;
    private boolean chosenMmsBinary;
    private Button start, cancel, permission;
    private TextView status;
    private EditText caseReference;
    private boolean running, pending;
    private AtomicBoolean cancelled = new AtomicBoolean(false);
    private boolean chosenSms, chosenMms;
    private final Handler progressHandler = new Handler(Looper.getMainLooper());
    private Runnable progressTicker;
    private volatile String currentProgress = "Initializing";
    private volatile long lastProgressElapsed;
    private long acquisitionStartedElapsed;
    private void startProgressTicker() {
        acquisitionStartedElapsed=SystemClock.elapsedRealtime();
        lastProgressElapsed=acquisitionStartedElapsed;
        currentProgress="Initializing acquisition";
        progressTicker=new Runnable() {
            @Override public void run() {
                if(!running || isDestroyed()) return;
                long now=SystemClock.elapsedRealtime();
                status.setText(ProgressText.format(currentProgress,
                        now-acquisitionStartedElapsed,now-lastProgressElapsed,cancelled.get()));
                progressHandler.postDelayed(this,1000);
            }
        };
        progressHandler.post(progressTicker);
    }
    private void stopProgressTicker() {
        if(progressTicker!=null) progressHandler.removeCallbacks(progressTicker);
        progressTicker=null;
    }
    private static final String KEY_PENDING = "picker_pending";
    private static final String KEY_SMS = "picker_sms";
    private static final String KEY_MMS = "picker_mms";
    private static final String KEY_DAYS = "picker_days";
    private static final String KEY_MMS_BINARY = "picker_mms_binary";
    private final ActivityResultLauncher<String> messagePermissionLauncher = registerForActivityResult(
            new ActivityResultContracts.RequestPermission(), granted -> {
                if(status != null) status.setText(hasAccess() ? "Message access granted by Android." :
                        "Access denied or restricted by installer/device policy. No acquisition attempted. Use an owner-authorized export from the messaging app instead.");
            });
    private final ActivityResultLauncher<Intent> documentLauncher = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result ->
                    handleDocumentResult(result.getResultCode(),result.getData()));
    private ProgressBar progress;
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if(state != null) {
            pending=state.getBoolean(KEY_PENDING,false);
            chosenSms=state.getBoolean(KEY_SMS,false);
            chosenMms=state.getBoolean(KEY_MMS,false);
            chosenDays=state.getInt(KEY_DAYS,30);
            chosenMmsBinary=state.getBoolean(KEY_MMS_BINARY,false);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(22), dp(22), dp(22), dp(22));
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(dp(22)+bars.left, dp(22)+bars.top, dp(22)+bars.right, dp(22)+bars.bottom);
            return insets;
        });
        scroll.addView(root);
        setContentView(scroll);
        int oldStages=Exporter.pruneStaleStages(getApplicationContext());
        if (oldStages>0) android.util.Log.i("NeverklearForensics","Removed "+oldStages+" stale app-owned temporary ZIPs");
        TextView brand = new TextView(this);
        brand.setText("NEVERKLEAR TECHNOLOGIES");
        brand.setTextColor(Color.rgb(0,110,115)); brand.setTextSize(13); root.addView(brand);
        TextView title = new TextView(this);
        title.setText("Mobile Forensic Recovery"); title.setTextSize(28); root.addView(title);
        TextView note = new TextView(this);
        note.setText("LOCAL LOGICAL EXPORT • ALPHA\nAndroid "+Build.VERSION.RELEASE+" / API "+Build.VERSION.SDK_INT+
                "\nThis tool reads only messages Android makes available to authorized apps. It cannot establish completeness, recover deleted data or guarantee court admissibility. Installation and export change device state. Use a test device first.");
        note.setTextSize(16); root.addView(note);
        TextView caseLabel = new TextView(this);
        caseLabel.setText("Case / ticket reference (2–64 letters, numbers, dots, dashes or underscores; no customer names)");
        root.addView(caseLabel);
        caseReference = new EditText(this);
        caseReference.setSingleLine(true);
        caseReference.setHint("Case ID, e.g. T-2421");
        caseReference.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(64)});
        root.addView(caseReference);
        consent = new CheckBox(this);
        consent.setText("I am the device owner or authorized custodian and consent to this specific local export.");
        root.addView(consent);
        sms = new CheckBox(this); sms.setText("Include accessible SMS records"); root.addView(sms);
        mms = new CheckBox(this); mms.setText("Include accessible MMS records and parts"); root.addView(mms);
        TextView rangeLabel=new TextView(this);
        rangeLabel.setText("Date scope (based on the phone clock; limits exported records)");
        root.addView(rangeLabel);
        dateWindow=new Spinner(this);
        String[] dateOptions={"Last 7 days","Last 30 days","Last 90 days","Last 365 days","All accessible history"};
        ArrayAdapter<String> dateAdapter=new ArrayAdapter<>(this,
                android.R.layout.simple_spinner_item,dateOptions);
        dateAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        dateWindow.setAdapter(dateAdapter);
        dateWindow.setSelection(1);
        root.addView(dateWindow);
        mmsBinary=new CheckBox(this);
        mmsBinary.setText("Include MMS photo, video and other binary payloads (can be several GB)");
        mmsBinary.setChecked(false);
        mmsBinary.setEnabled(false);
        mms.setOnCheckedChangeListener((button,checked)->mmsBinary.setEnabled(checked && !running));
        root.addView(mmsBinary);
        permission = new Button(this); permission.setText("Request message access");
        permission.setOnClickListener(v -> {
            if (!consent.isChecked()) { status.setText("Confirm authorization first."); return; }
            if (hasAccess()) { status.setText("Message access granted by Android."); return; }
            messagePermissionLauncher.launch(Manifest.permission.READ_SMS);
        }); root.addView(permission);
        start = new Button(this); start.setText("Choose local export destination"); root.addView(start);
        cancel = new Button(this); cancel.setText("Cancel acquisition"); cancel.setEnabled(false); root.addView(cancel);
        progress = new ProgressBar(this); progress.setVisibility(View.GONE); root.addView(progress);
        status = new TextView(this); status.setTextSize(16); status.setTextIsSelectable(true); status.setText("Awaiting authorization."); root.addView(status);
        start.setOnClickListener(v -> choose());
        cancel.setOnClickListener(v -> { cancelled.set(true); status.setText("Cancellation requested. Keep app open."); });
    }
    private boolean hasAccess() { return checkSelfPermission(Manifest.permission.READ_SMS)==PackageManager.PERMISSION_GRANTED; }
    @Override protected void onSaveInstanceState(Bundle state) {
        state.putBoolean(KEY_PENDING,pending);
        state.putBoolean(KEY_SMS,chosenSms);
        state.putBoolean(KEY_MMS,chosenMms);
        state.putInt(KEY_DAYS,chosenDays);
        state.putBoolean(KEY_MMS_BINARY,chosenMmsBinary);
        super.onSaveInstanceState(state);
    }
    private void choose() {
        if(running || pending) return;
        if(!consent.isChecked() || (!sms.isChecked()&&!mms.isChecked()) || !hasAccess() || !CaseReference.valid(caseReference.getText().toString().trim())) {
            status.setText("A valid case reference, consent, at least one source, and Android message permission are required."); return;
        }
        chosenSms=sms.isChecked(); chosenMms=mms.isChecked();
        chosenDays=RECENT_DAYS[dateWindow.getSelectedItemPosition()];
        chosenMmsBinary=chosenMms && mmsBinary.isChecked();
        new AlertDialog.Builder(this).setTitle("Confirm scoped export")
                .setMessage("Date scope: "+(chosenDays==0?"all accessible history":"last "+chosenDays+" days")+
                        "\nSMS: "+chosenSms+"; MMS: "+chosenMms+
                        "; MMS binary payloads: "+chosenMmsBinary+
                        "\nOnly these records will be exported; omissions are deliberate and recorded in the manifest. The ZIP is NOT encrypted. No complete-device recovery is claimed.")
                .setNegativeButton("Cancel",null).setPositiveButton("Choose file",(d,w)->{
                    Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("application/zip").putExtra(Intent.EXTRA_LOCAL_ONLY,true)
                            .putExtra(Intent.EXTRA_TITLE,"neverklear-evidence-"+System.currentTimeMillis()+".zip");
                    pending=true;
                    try { documentLauncher.launch(i); }
                    catch (RuntimeException ex) { pending=false; status.setText("Local document picker unavailable."); }
                }).show();
    }
    private void handleDocumentResult(int result,Intent data) {
        if(!pending) return;
        pending=false;
        if(result!=RESULT_OK || data==null || data.getData()==null) { status.setText("No destination chosen."); return; }
        Uri uri=data.getData();
        String a=uri.getAuthority();
        if(!"com.android.externalstorage.documents".equals(a) && !"com.android.providers.downloads.documents".equals(a)) {
            status.setText("Destination rejected: select device storage or Downloads, not a third-party provider."); return;
        }
        if(!consent.isChecked() || !hasAccess() || !CaseReference.valid(caseReference.getText().toString().trim())) {
            status.setText("Case reference or authorization no longer available."); return;
        }
        running=true; cancelled=new AtomicBoolean(false);
        final AtomicBoolean token=cancelled;
        final boolean s=chosenSms,m=chosenMms;
        final AcquisitionScope acquisitionScope=new AcquisitionScope(chosenDays,chosenMmsBinary,System.currentTimeMillis());
        final String caseId=caseReference.getText().toString().trim();
        final String acknowledgedUtc=Instant.now().toString();
        start.setEnabled(false); consent.setEnabled(false); sms.setEnabled(false); mms.setEnabled(false);
        dateWindow.setEnabled(false); mmsBinary.setEnabled(false);
        caseReference.setEnabled(false);
        permission.setEnabled(false); cancel.setEnabled(true); progress.setVisibility(View.VISIBLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        status.setText("Acquiring accessible records. Keep this screen open.");
        startProgressTicker();
        final Exporter.ProgressListener onProgress=(phase,smsTotal,mmsTotal,partsTotal,addrTotal,mediaBytes)->{
            currentProgress=phase+" | SMS: "+smsTotal+" | MMS: "+mmsTotal+
                    " | Parts: "+partsTotal+" | Addresses: "+addrTotal+
                    " | Media: "+(mediaBytes/1024)+" KiB";
            lastProgressElapsed=SystemClock.elapsedRealtime();
        };
        new Thread(()->{
            String outcome;
            try { outcome=new Exporter(getApplicationContext(),token,onProgress).export(uri,s,m,caseId,acknowledgedUtc,acquisitionScope); }
            catch(Exception ex) { outcome="Export failed or cancelled ("+ex.getClass().getSimpleName()+"). Treat any destination file as incomplete; do not use it as evidence. Temporary app-cache data may require authorized cleanup."; }
            final String resultText=outcome;
            runOnUiThread(()->{
                if(isDestroyed()) return;
                stopProgressTicker();
                running=false; start.setEnabled(true); consent.setEnabled(true); consent.setChecked(false);
                sms.setEnabled(true); mms.setEnabled(true); permission.setEnabled(true);
                dateWindow.setEnabled(true); mmsBinary.setEnabled(mms.isChecked());
                caseReference.setEnabled(true);
                cancel.setEnabled(false); progress.setVisibility(View.GONE);
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                status.setText(resultText);
            });
        },"consented-export").start();
    }
    @Override protected void onStop() { super.onStop(); if(running) cancelled.set(true); }
    @Override protected void onDestroy() { stopProgressTicker(); cancelled.set(true); super.onDestroy(); }
}

