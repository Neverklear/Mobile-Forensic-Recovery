package com.neverklear.mobileforensics;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

/** Visual styling only. Never stores device, contact, case or evidence data. */
public final class AndroidAppearance {
    private AndroidAppearance() {}
    public static final String[] NAMES={"Clean","Matrix","Cherry Blossom"};

    static final class Palette {
        final int background,surface,soft,text,muted,accent,accentText,outline,success;
        final boolean dark;
        Palette(String bg,String panel,String secondary,String main,String sub,
                String accentColor,String onAccent,String stroke,String good,boolean darkMode) {
            background=Color.parseColor(bg);surface=Color.parseColor(panel);
            soft=Color.parseColor(secondary);text=Color.parseColor(main);
            muted=Color.parseColor(sub);accent=Color.parseColor(accentColor);
            accentText=Color.parseColor(onAccent);outline=Color.parseColor(stroke);
            success=Color.parseColor(good);dark=darkMode;
        }
    }
    static Palette palette(int selected) {
        switch(selected) {
            case 1:return new Palette("#06100B","#102118","#1B3324",
                    "#DBFFE5","#9EC8AC","#39EE87","#07120A","#356647",
                    "#55EAA4",true);
            case 2:return new Palette("#FFF5F9","#FFFFFF","#FFF0F5",
                    "#47293C","#72566A","#B64979","#FFFFFF","#E8C3D2",
                    "#317E69",false);
            default:return new Palette("#EDF3F8","#FFFFFF","#F1F6F9",
                    "#1B2D3E","#52677A","#087F98","#FFFFFF","#C7D6DF",
                    "#14866C",false);
        }
    }
    public static int sanitize(int index) {
        return index>=0 && index<NAMES.length ? index : 0;
    }
    public static int load(Activity activity) {
        return sanitize(activity.getSharedPreferences("neverklear_appearance",0)
                .getInt("theme",0));
    }
    public static void save(Activity activity,int index) {
        activity.getSharedPreferences("neverklear_appearance",0).edit()
                .putInt("theme",sanitize(index)).apply();
    }
    private static int dp(Activity activity,int value) {
        return Math.round(activity.getResources().getDisplayMetrics().density*value);
    }
    private static GradientDrawable shape(Activity activity,int fill,int stroke,int radius) {
        GradientDrawable drawable=new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(dp(activity,radius));
        if(stroke!=Color.TRANSPARENT)drawable.setStroke(dp(activity,1),stroke);
        return drawable;
    }
    private static ColorStateList stateful(int enabled,int disabled) {
        return new ColorStateList(
            new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{}},
            new int[]{disabled,enabled});
    }
    @SuppressWarnings("deprecation")  // Android 10–17 window color APIs remain best effort.
    public static void apply(Activity activity,View root,int selected) {
        Palette color=palette(sanitize(selected));
        activity.getWindow().setStatusBarColor(color.background);
        activity.getWindow().setNavigationBarColor(color.background);
        View decor=activity.getWindow().getDecorView();
        int flags=decor.getSystemUiVisibility();
        int light=View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        decor.setSystemUiVisibility(color.dark ? flags & ~light : flags | light);
        paint(activity,root,color);
    }
    private static void paint(Activity activity,View view,Palette c) {
        Object tag=view.getTag();
        String role=tag instanceof String ? (String)tag : "";
        if("app_root".equals(role))view.setBackgroundColor(c.background);
        else if("ui_card".equals(role))
            view.setBackground(shape(activity,c.surface,c.outline,16));
        else if("ui_hero".equals(role))
            view.setBackground(shape(activity,c.surface,c.outline,20));
        if(view instanceof CheckBox) {
            CheckBox checkbox=(CheckBox)view;
            checkbox.setTextColor(c.text);
            checkbox.setButtonTintList(stateful(c.accent,c.muted));
            checkbox.setTextSize(14f);
        } else if(view instanceof Button) {
            Button button=(Button)view;
            boolean primary="ui_primary".equals(role);
            boolean danger="ui_danger".equals(role);
            int fill=primary?c.accent:(danger?c.soft:c.soft);
            button.setBackground(shape(activity,fill,primary?c.accent:c.outline,12));
            button.setTextColor(primary?c.accentText:c.text);
            button.setAllCaps(false);
            button.setTextSize(14f);
            button.setMinHeight(dp(activity,46));
            button.setPadding(dp(activity,13),dp(activity,9),
                              dp(activity,13),dp(activity,9));
        } else if(view instanceof EditText) {
            EditText editor=(EditText)view;
            editor.setTextColor(c.text);
            editor.setHintTextColor(c.muted);
            editor.setBackground(shape(activity,c.soft,c.outline,10));
            editor.setPadding(dp(activity,12),dp(activity,9),
                              dp(activity,12),dp(activity,9));
        } else if(view instanceof TextView) {
            TextView text=(TextView)view;
            text.setTextColor("ui_brand".equals(role)?c.accent:
                              "ui_note".equals(role)?c.muted:
                              "ui_section".equals(role)?c.accent:
                              "ui_status".equals(role)?c.text:c.text);
            if("ui_title".equals(role))text.setTextSize(25f);
            if("ui_section".equals(role))text.setTextSize(14f);
            if("ui_brand".equals(role))text.setTextSize(12f);
            if("ui_note".equals(role))text.setTextSize(13f);
            if("ui_status".equals(role)) {
                text.setBackground(shape(activity,c.soft,c.outline,10));
                text.setPadding(dp(activity,12),dp(activity,12),
                                dp(activity,12),dp(activity,12));
            }
        }
        if(view instanceof ViewGroup) {
            ViewGroup group=(ViewGroup)view;
            for(int index=0;index<group.getChildCount();index++)
                paint(activity,group.getChildAt(index),c);
        }
    }
}
