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
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class MainActivity extends ComponentActivity {
    private CheckBox consent, sms, mms, mmsBinary, desktopTrust;
    private Spinner dateWindow;
    private static final int[] RECENT_DAYS={7,30,90,365,0};
    private int chosenDays=30;
    private boolean chosenMmsBinary;
    private Button start, cancel, permission, findConversations, clearConversations, contactPermission, exportCatalog, loadRequest;
    private boolean requestPending, requestLoading;
    private boolean catalogPending, catalogRunning;
    private TextView conversationScopeLabel;
    private final Set<Long> selectedThreads=new LinkedHashSet<>();
    private final Map<String,String> selectedContactLabels=new LinkedHashMap<>();
    private boolean scanningConversations;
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
    private final ActivityResultLauncher<String> contactsPermissionLauncher=registerForActivityResult(
            new ActivityResultContracts.RequestPermission(), granted -> {
                if(status!=null)status.setText(hasContactAccess()?
                        "Contact labels permitted; tap Select conversations to refresh names. Only selected participant labels are exported.":
                        "Contact access denied. Conversation IDs and raw numbers remain available.");
            });
    private final ActivityResultLauncher<Intent> requestLauncher=registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result ->
                    handleRequestResult(result.getResultCode(),result.getData()));
    private final ActivityResultLauncher<Intent> catalogLauncher = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result ->
                    handleCatalogResult(result.getResultCode(),result.getData()));
    private final ActivityResultLauncher<Intent> documentLauncher = registerForActivityResult(
            new ActivityResultContracts.StartActivityForResult(), result ->
                    handleDocumentResult(result.getResultCode(),result.getData()));
    private ProgressBar progress;
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private LinearLayout visualCard(LinearLayout parent, String heading) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setTag("ui_card");
        card.setPadding(dp(16),dp(16),dp(16),dp(16));
        LinearLayout.LayoutParams bounds=new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        bounds.bottomMargin=dp(14);
        parent.addView(card,bounds);
        if(heading!=null) {
            TextView label=new TextView(this);
            label.setText(heading);
            label.setTag("ui_section");
            label.setTypeface(null,android.graphics.Typeface.BOLD);
            label.setPadding(0,0,0,dp(10));
            card.addView(label);
        }
        return card;
    }

    private void spaceCards(LinearLayout card) {
        for(int i=0;i<card.getChildCount();i++) {
            View view=card.getChildAt(i);
            if(!(view.getLayoutParams() instanceof LinearLayout.LayoutParams))continue;
            LinearLayout.LayoutParams params=(LinearLayout.LayoutParams)view.getLayoutParams();
            if(view instanceof Button) {
                params.topMargin=dp(6);
                params.bottomMargin=dp(3);
            } else if(view instanceof CheckBox) {
                params.topMargin=dp(5);
                params.bottomMargin=dp(2);
            } else if(view instanceof EditText) {
                params.topMargin=dp(5);
                params.bottomMargin=dp(9);
            } else if(view instanceof ProgressBar) {
                params.topMargin=dp(10);
                params.bottomMargin=dp(10);
            }
            view.setLayoutParams(params);
        }
    }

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
        LinearLayout hero=visualCard(root,null);
        hero.setTag("ui_hero");
        LinearLayout heroRow=new LinearLayout(this);
        heroRow.setOrientation(LinearLayout.HORIZONTAL);
        heroRow.setGravity(android.view.Gravity.CENTER_VERTICAL);
        hero.addView(heroRow);
        ImageView icon=new ImageView(this);
        icon.setImageResource(R.drawable.neverklear_icon);
        LinearLayout.LayoutParams iconSize=new LinearLayout.LayoutParams(dp(64),dp(64));
        iconSize.rightMargin=dp(12);
        heroRow.addView(icon,iconSize);
        LinearLayout heroNames=new LinearLayout(this);
        heroNames.setOrientation(LinearLayout.VERTICAL);
        heroRow.addView(heroNames,new LinearLayout.LayoutParams(0,
                LinearLayout.LayoutParams.WRAP_CONTENT,1f));
        TextView brand = new TextView(this);
        brand.setText("NEVERKLEAR TECHNOLOGIES");
        brand.setTag("ui_brand");
        brand.setTypeface(null,android.graphics.Typeface.BOLD);
        heroNames.addView(brand);
        TextView title = new TextView(this);
        title.setText("Mobile Forensic Recovery");
        title.setTag("ui_title");
        title.setTypeface(null,android.graphics.Typeface.BOLD);
        heroNames.addView(title);
        Button themeButton=new Button(this);
        themeButton.setText("Appearance: "+AndroidAppearance.NAMES[AndroidAppearance.load(this)]+"  ▾");
        hero.addView(themeButton);
        TextView note = new TextView(this);
        note.setText("AUTHORIZED LOCAL COLLECTION  •  ANDROID "+Build.VERSION.RELEASE+
                " / API "+Build.VERSION.SDK_INT+
                "\nReads only records available to authorized apps. " +
                "Not a complete device image or a guarantee of court admissibility. " +
                "Installation and export can alter device state.");
        note.setTag("ui_note");
        note.setPadding(0,dp(10),0,0);
        hero.addView(note);
        Button helpButton=new Button(this);
        helpButton.setText("Help & Support  ↗");
        helpButton.setContentDescription("Open Neverklear support website");
        helpButton.setOnClickListener(v -> {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW,
                     Uri.parse("https://www.neverklear.tech")));
            } catch(android.content.ActivityNotFoundException exception) {
                if(status!=null)status.setText(
                    "No browser available; visit https://www.neverklear.tech");
            }
        });
        hero.addView(helpButton);
        LinearLayout identityCard=visualCard(root,"01   /   CASE & AUTHORIZATION");
        LinearLayout scopeCard=visualCard(root,"02   /   MESSAGE SOURCES & DATE RANGE");
        LinearLayout conversationsCard=visualCard(root,"03   /   CONVERSATION SCOPE");
        LinearLayout exportCard=visualCard(root,"04   /   ACQUIRE & VERIFY");
        themeButton.setOnClickListener(v->{
            if(running || pending || catalogPending || catalogRunning ||
                    requestPending || requestLoading || scanningConversations) {
                if(status!=null)status.setText(
                    "Finish or cancel the active task before changing appearance.");
                return;
            }
            int active=AndroidAppearance.load(this);
            new AlertDialog.Builder(this).setTitle("Appearance")
                .setSingleChoiceItems(AndroidAppearance.NAMES,active,(dialog,choice)->{
                    AndroidAppearance.save(this,choice);
                    AndroidAppearance.apply(this,root,choice);
                    themeButton.setText("Appearance: "+
                        AndroidAppearance.NAMES[choice]+"  ▾");
                    dateWindow.invalidate();
                    dialog.dismiss();
                })
                .setNegativeButton("Cancel",null).show();
        });
        TextView caseLabel = new TextView(this);
        caseLabel.setText("Case / ticket reference (2–64 letters, numbers, dots, dashes or underscores; no customer names)");
        identityCard.addView(caseLabel);
        caseReference = new EditText(this);
        caseReference.setSingleLine(true);
        caseReference.setHint("Case ID, e.g. T-2421");
        caseReference.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(64)});
        identityCard.addView(caseReference);
        consent = new CheckBox(this);
        consent.setText("I am the device owner or authorized custodian and consent to this specific local export.");
        identityCard.addView(consent);
        desktopTrust=new CheckBox(this);
        desktopTrust.setText("Allow trusted USB desktop acquisition on this device until disabled (requires Android message permission).");
        desktopTrust.setChecked(getSharedPreferences("neverklear_usb",MODE_PRIVATE).getBoolean("enabled",false));
        desktopTrust.setOnCheckedChangeListener((button,enabled)->{
            if(enabled && (!hasAccess() || !consent.isChecked())){
                desktopTrust.setChecked(false);
                status.setText("Grant Android SMS permission and acknowledge authorization before trusting USB desktop access.");
                return;
            }
            getSharedPreferences("neverklear_usb",MODE_PRIVATE).edit()
                .putBoolean("enabled",enabled)
                .putString("acknowledged_utc",enabled?Instant.now().toString():"")
                .apply();
            if(status!=null)status.setText(enabled?
                "Trusted USB desktop session enabled. The desktop can list permitted SMS/MMS threads and request authorized exports. Disable when finished.":
                "Trusted USB desktop acquisition disabled.");
        });
        identityCard.addView(desktopTrust);
        sms = new CheckBox(this); sms.setText("Include accessible SMS records"); scopeCard.addView(sms);
        mms = new CheckBox(this); mms.setText("Include accessible MMS records and parts"); scopeCard.addView(mms);
        TextView rangeLabel=new TextView(this);
        rangeLabel.setText("Date scope (based on the phone clock; limits exported records)");
        scopeCard.addView(rangeLabel);
        dateWindow=new Spinner(this);
        String[] dateOptions={"Last 7 days","Last 30 days","Last 90 days","Last 365 days","All accessible history"};
        ArrayAdapter<String> dateAdapter=new ArrayAdapter<String>(this,
                android.R.layout.simple_spinner_item,dateOptions) {
            private TextView themed(View original) {
                TextView label=(TextView)original;
                AndroidAppearance.Palette active=AndroidAppearance.palette(
                        AndroidAppearance.load(MainActivity.this));
                label.setTextColor(active.text);
                label.setBackgroundColor(active.surface);
                label.setPadding(dp(10),dp(10),dp(10),dp(10));
                return label;
            }
            @Override public View getView(int position,View recycled,
                                         android.view.ViewGroup container) {
                return themed(super.getView(position,recycled,container));
            }
            @Override public View getDropDownView(int position,View recycled,
                                         android.view.ViewGroup container) {
                return themed(super.getDropDownView(position,recycled,container));
            }
        };
        dateAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        dateWindow.setAdapter(dateAdapter);
        dateWindow.setSelection(1);
        scopeCard.addView(dateWindow);
        mmsBinary=new CheckBox(this);
        mmsBinary.setText("Include MMS photo, video and other binary payloads (can be several GB)");
        mmsBinary.setChecked(false);
        mmsBinary.setEnabled(false);
        mms.setOnCheckedChangeListener((button,checked)->mmsBinary.setEnabled(checked && !running));
        scopeCard.addView(mmsBinary);
        TextView scopeTitle=new TextView(this);
        scopeTitle.setText("Conversation scope (SMS/MMS only; RCS-only chats may be absent)");
        scopeTitle.setTextSize(17);scopeTitle.setTag("ui_note");conversationsCard.addView(scopeTitle);
        conversationScopeLabel=new TextView(this);
        conversationScopeLabel.setText("All accessible SMS/MMS conversations — select a subset to avoid unrelated messages.");
        conversationsCard.addView(conversationScopeLabel);
        findConversations=new Button(this);
        findConversations.setText("Select conversations / contacts");
        findConversations.setOnClickListener(v -> scanConversations());
        conversationsCard.addView(findConversations);
        clearConversations=new Button(this);
        clearConversations.setText("Reset to all accessible conversations");
        clearConversations.setOnClickListener(v -> {
            selectedThreads.clear();selectedContactLabels.clear();
            conversationScopeLabel.setText("All accessible SMS/MMS conversations.");
        });
        conversationsCard.addView(clearConversations);
        contactPermission=new Button(this);
        contactPermission.setText("Enable saved contact names (optional)");
        contactPermission.setOnClickListener(v -> {
            if(!consent.isChecked()){status.setText("Confirm authorization first.");return;}
            if(hasContactAccess()) {
                status.setText("Contact lookup already allowed. Scan conversations to display saved names.");
            } else {
                contactsPermissionLauncher.launch(Manifest.permission.READ_CONTACTS);
            }
        });
        conversationsCard.addView(contactPermission);
        exportCatalog=new Button(this);
        exportCatalog.setText("Save conversation catalog for PC (no message bodies)");
        exportCatalog.setOnClickListener(v -> chooseCatalogDestination());
        conversationsCard.addView(exportCatalog);
        loadRequest=new Button(this);
        loadRequest.setText("Load desktop selection request (approve on phone)");
        loadRequest.setOnClickListener(v -> selectRequest());
        conversationsCard.addView(loadRequest);
        permission = new Button(this); permission.setText("Request message access");
        permission.setOnClickListener(v -> {
            if (!consent.isChecked()) { status.setText("Confirm authorization first."); return; }
            if (hasAccess()) { status.setText("Message access granted by Android."); return; }
            messagePermissionLauncher.launch(Manifest.permission.READ_SMS);
        }); exportCard.addView(permission);
        start = new Button(this); start.setText("Choose local export destination"); start.setTag("ui_primary"); exportCard.addView(start);
        cancel = new Button(this); cancel.setText("Cancel acquisition"); cancel.setTag("ui_danger"); cancel.setEnabled(false); exportCard.addView(cancel);
        progress = new ProgressBar(this); progress.setVisibility(View.GONE); exportCard.addView(progress);
        status = new TextView(this); status.setTextSize(16); status.setTextIsSelectable(true); status.setText("Awaiting authorization."); status.setTag("ui_status"); exportCard.addView(status);
        start.setOnClickListener(v -> choose());
        cancel.setOnClickListener(v -> { cancelled.set(true); status.setText("Cancellation requested. Keep app open."); });
        for(LinearLayout block:new LinearLayout[]{
                hero,identityCard,scopeCard,conversationsCard,exportCard}) {
            spaceCards(block);
        }
        AndroidAppearance.apply(this,root,AndroidAppearance.load(this));
    }
    private boolean hasAccess() { return checkSelfPermission(Manifest.permission.READ_SMS)==PackageManager.PERMISSION_GRANTED; }
    private boolean hasContactAccess() { return checkSelfPermission(Manifest.permission.READ_CONTACTS)==PackageManager.PERMISSION_GRANTED; }

    private void selectRequest(){
        if(running || pending || catalogPending || catalogRunning ||
           requestPending || requestLoading || scanningConversations)return;
        if(!hasAccess()) {status.setText("SMS permission needed before reviewing request.");return;}
        Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE).setType("application/json")
            .putExtra(Intent.EXTRA_LOCAL_ONLY,true);
        requestPending=true;
        try{requestLauncher.launch(intent);}
        catch(RuntimeException ex){requestPending=false;status.setText("Request picker unavailable.");}
    }
    private void handleRequestResult(int result,Intent intent){
        if(!requestPending)return;
        requestPending=false;
        if(result!=RESULT_OK || intent==null || intent.getData()==null){
            status.setText("No request selected.");return;
        }
        Uri uri=intent.getData();String authority=uri.getAuthority();
        if(!"com.android.externalstorage.documents".equals(authority) &&
           !"com.android.providers.downloads.documents".equals(authority)){
            status.setText("Select a device-local Downloads/Documents JSON request.");return;
        }
        requestLoading=true;loadRequest.setEnabled(false);
        status.setText("Checking desktop request against current SMS/MMS conversation index...");
        new Thread(()->{
            AcquisitionRequest parsed=null;Exception failure=null;
            Map<String,String> names=new LinkedHashMap<>();
            try{
                parsed=AcquisitionRequest.read(getApplicationContext(),uri);
                List<ConversationIndex.ThreadInfo> listed=
                    new ConversationIndex(getApplicationContext(),hasContactAccess()).list();
                Set<Long> valid=new LinkedHashSet<>();
                for(ConversationIndex.ThreadInfo thread:listed){
                    valid.add(thread.id);
                    if(parsed.ids.contains(thread.id))names.putAll(thread.labels);
                }
                if(!valid.containsAll(parsed.ids))
                    throw new IllegalArgumentException("Some selected IDs are unavailable; no fallback");
            }catch(Exception e){failure=e;}
            final AcquisitionRequest request=parsed;
            final Exception issue=failure;
            final Map<String,String> labels=names;
            runOnUiThread(()->{
                requestLoading=false;if(isDestroyed())return;
                loadRequest.setEnabled(true);
                if(issue!=null){
                    status.setText("Request rejected ("+issue.getClass().getSimpleName()+
                        "); no settings changed. Confirm the catalog came from this phone.");
                    return;
                }
                new AlertDialog.Builder(this).setTitle("Review desktop-selected acquisition")
                    .setMessage("Case: "+request.caseId+
                        "\nConversations: "+request.ids.size()+
                        "\nDate range: "+(request.days==0?"all accessible dates":"last "+request.days+" days")+
                        "\nSMS: "+request.sms+" | MMS: "+request.mms+
                        "\nMMS media: "+request.media+
                        "\nCatalog SHA-256 (reference only): "+request.catalogSha+
                        "\nRCS-only history is NOT included. Applying only fills controls; you must separately confirm consent and export.")
                    .setNegativeButton("Reject",null)
                    .setPositiveButton("Apply selection",(dialog,which)->{
                        selectedThreads.clear();selectedThreads.addAll(request.ids);
                        selectedContactLabels.clear();selectedContactLabels.putAll(labels);
                        caseReference.setText(request.caseId);
                        sms.setChecked(request.sms);mms.setChecked(request.mms);
                        mmsBinary.setChecked(request.media);
                        for(int i=0;i<RECENT_DAYS.length;i++)
                            if(RECENT_DAYS[i]==request.days)dateWindow.setSelection(i);
                        chosenDays=request.days;consent.setChecked(false);
                        conversationScopeLabel.setText(request.ids.size()+
                            " PC-selected conversation(s). Confirm authorization to proceed.");
                        status.setText("Selections loaded, not acquired. Check consent and choose export destination.");
                    }).show();
            });
        },"request-validation").start();
    }

    private void chooseCatalogDestination() {
        if(running || catalogRunning || catalogPending || pending || scanningConversations)return;
        if(!consent.isChecked() || !hasAccess() ||
           !CaseReference.valid(caseReference.getText().toString().trim())){
            status.setText("Valid case ID, authorization and SMS permission are required to list metadata.");
            return;
        }
        new AlertDialog.Builder(this).setTitle("Share SMS/MMS catalog metadata")
            .setMessage("Export read-only conversation identifiers and participants to a local JSON file for selecting conversations on the desktop. No message bodies or attachments. Names are included only if contacts permission was granted. Numbers and names are still private case data. This cannot list RCS-only Google Messages private chats.")
            .setNegativeButton("Cancel",null)
            .setPositiveButton("Choose local file",(dialog,which)->{
                Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("application/json")
                    .putExtra(Intent.EXTRA_LOCAL_ONLY,true)
                    .putExtra(Intent.EXTRA_TITLE,"neverklear-catalog-"+System.currentTimeMillis()+".json");
                catalogPending=true;
                try {catalogLauncher.launch(intent);}
                catch(RuntimeException e){catalogPending=false;status.setText("Catalog picker unavailable.");}
            }).show();
    }

    private void handleCatalogResult(int code,Intent data) {
        if(!catalogPending)return;
        catalogPending=false;
        if(code!=RESULT_OK || data==null || data.getData()==null){
            status.setText("Catalog save cancelled.");return;
        }
        Uri dest=data.getData();
        String authority=dest.getAuthority();
        if(!"com.android.externalstorage.documents".equals(authority) &&
           !"com.android.providers.downloads.documents".equals(authority)){
            status.setText("Choose device Downloads/Documents for catalog transfer; cloud provider rejected.");
            return;
        }
        if(!consent.isChecked() || !hasAccess() || !CaseReference.valid(
                caseReference.getText().toString().trim())){
            status.setText("Authorization, case ID or SMS permission is no longer valid.");
            return;
        }
        final String caseId=caseReference.getText().toString().trim();
        final boolean names=hasContactAccess();
        catalogRunning=true;
        exportCatalog.setEnabled(false);
        status.setText("Writing conversation metadata catalog. No message bodies are read...");
        new Thread(()->{
            String outcome;
            try { outcome=ConversationCatalog.write(getApplicationContext(),dest,caseId,names); }
            catch(Exception ex){outcome="Catalog export failed ("+ex.getClass().getSimpleName()+"). Destination may contain incomplete data.";}
            final String result=outcome;
            runOnUiThread(()->{
                if(isDestroyed())return;
                catalogRunning=false;exportCatalog.setEnabled(true);
                status.setText(result);
            });
        },"catalog-export").start();
    }

    private void scanConversations() {
        if(running || pending || scanningConversations)return;
        if(!consent.isChecked() || !hasAccess()) {
            status.setText("Confirm authorization and grant Android message access before listing conversations.");
            return;
        }
        scanningConversations=true;findConversations.setEnabled(false);
        status.setText("Listing SMS/MMS conversations and optional saved contact labels. No messages are exported yet.");
        final boolean contacts=hasContactAccess();
        new Thread(()->{
            List<ConversationIndex.ThreadInfo> found;
            Exception failure=null;
            try { found=new ConversationIndex(getApplicationContext(),contacts).list(); }
            catch(Exception ex){found=Collections.emptyList();failure=ex;}
            final List<ConversationIndex.ThreadInfo> rows=found;
            final Exception issue=failure;
            runOnUiThread(()->{
                scanningConversations=false;
                if(isDestroyed())return;
                findConversations.setEnabled(!running);
                if(issue!=null) {
                    status.setText("Conversation index unavailable ("+issue.getClass().getSimpleName()+
                            "). No scope changed; check Android SMS provider access.");
                    return;
                }
                if(rows.isEmpty()) {
                    status.setText("No accessible SMS/MMS conversations found in the thread provider. RCS-only messages are not covered.");
                    return;
                }
                chooseConversations(rows);
            });
        },"conversation-index").start();
    }

    private void chooseConversations(List<ConversationIndex.ThreadInfo> rows) {
        String[] labels=new String[rows.size()];
        boolean[] checked=new boolean[rows.size()];
        for(int i=0;i<rows.size();i++) {
            labels[i]=rows.get(i).display;
            checked[i]=selectedThreads.contains(rows.get(i).id);
        }
        new AlertDialog.Builder(this)
                .setTitle("Select up to 50 SMS/MMS conversations")
                .setMultiChoiceItems(labels,checked,(dialog,which,isChecked)->checked[which]=isChecked)
                .setNegativeButton("Cancel",null)
                .setNeutralButton("All conversations",(dialog,which)->{
                    selectedThreads.clear();selectedContactLabels.clear();
                    conversationScopeLabel.setText("All accessible SMS/MMS conversations.");
                })
                .setPositiveButton("Apply selection",(dialog,which)->{
                    Set<Long> chosen=new LinkedHashSet<>();
                    Map<String,String> names=new LinkedHashMap<>();
                    for(int i=0;i<rows.size();i++)if(checked[i]) {
                        chosen.add(rows.get(i).id);
                        names.putAll(rows.get(i).labels);
                    }
                    if(chosen.isEmpty() || chosen.size()>50 || names.size()>200) {
                        status.setText("Choose 1–50 conversations (and at most 200 contact labels), or use All conversations. Previous selection preserved.");
                        return;
                    }
                    selectedThreads.clear();selectedThreads.addAll(chosen);
                    selectedContactLabels.clear();selectedContactLabels.putAll(names);
                    conversationScopeLabel.setText(chosen.size()+" selected conversation(s). Only these thread IDs will be queried and exported.");
                    status.setText("Selected "+chosen.size()+" conversations. Contact-name annotations: "+names.size()+".");
                }).show();
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        state.putBoolean(KEY_PENDING,pending);
        state.putBoolean(KEY_SMS,chosenSms);
        state.putBoolean(KEY_MMS,chosenMms);
        state.putInt(KEY_DAYS,chosenDays);
        state.putBoolean(KEY_MMS_BINARY,chosenMmsBinary);
        super.onSaveInstanceState(state);
    }
    private void choose() {
        if(running || pending || catalogPending || catalogRunning || requestPending || requestLoading) return;
        if(!consent.isChecked() || (!sms.isChecked()&&!mms.isChecked()) || !hasAccess() || !CaseReference.valid(caseReference.getText().toString().trim())) {
            status.setText("A valid case reference, consent, at least one source, and Android message permission are required."); return;
        }
        chosenSms=sms.isChecked(); chosenMms=mms.isChecked();
        chosenDays=RECENT_DAYS[dateWindow.getSelectedItemPosition()];
        chosenMmsBinary=chosenMms && mmsBinary.isChecked();
        new AlertDialog.Builder(this).setTitle("Confirm scoped export")
                .setMessage("Date scope: "+(chosenDays==0?"all accessible history":"last "+chosenDays+" days")+
                        "\nConversations: "+(selectedThreads.isEmpty()?
                                "all accessible SMS/MMS":selectedThreads.size()+" selected only")+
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
        final AcquisitionScope acquisitionScope=new AcquisitionScope(chosenDays,chosenMmsBinary,
                System.currentTimeMillis(),new LinkedHashSet<>(selectedThreads),
                new LinkedHashMap<>(selectedContactLabels));
        final String caseId=caseReference.getText().toString().trim();
        final String acknowledgedUtc=Instant.now().toString();
        start.setEnabled(false); consent.setEnabled(false); sms.setEnabled(false); mms.setEnabled(false);
        dateWindow.setEnabled(false); mmsBinary.setEnabled(false);
        findConversations.setEnabled(false);clearConversations.setEnabled(false);contactPermission.setEnabled(false);exportCatalog.setEnabled(false);loadRequest.setEnabled(false);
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
                findConversations.setEnabled(true);clearConversations.setEnabled(true);
                contactPermission.setEnabled(true);exportCatalog.setEnabled(true);loadRequest.setEnabled(true);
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

