"""Derived human-readable forensic PDF; original source ZIP remains unchanged."""
import hashlib
import os
from pathlib import Path
from datetime import datetime,timezone
from xml.sax.saxutils import escape
from conversation_ui import (summarize_threads,preview,outgoing,labels_from_manifest)

def export_pdf(destination,manifest,records,archive_sha256,source_path,extra_labels=None):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.units import inch
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,HRFlowable,PageBreak
    except ImportError as exc:
        raise RuntimeError("PDF support missing. Install it once with: python -m pip install reportlab") from exc
    if not isinstance(archive_sha256,str) or len(archive_sha256)!=64:
        raise ValueError("Verified source SHA-256 required")
    dest=Path(destination)
    if dest.exists():raise FileExistsError("Derived PDF must use a new filename")
    if not dest.parent.is_dir():raise ValueError("PDF destination directory does not exist")
    from adb_bridge import sha256_file
    if sha256_file(source_path)!=archive_sha256:
        raise ValueError("The original verified archive changed")
    fonts=[Path("C:/Windows/Fonts/arial.ttf"),
           Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    font="Helvetica"
    for candidate in fonts:
        if candidate.is_file():
            try:
                pdfmetrics.registerFont(TTFont("NeverklearUnicode",str(candidate)))
                font="NeverklearUnicode"
                break
            except Exception:pass
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="NKTitle",parent=styles["Title"],
        fontName=font,fontSize=17,leading=22,spaceAfter=12))
    styles.add(ParagraphStyle(name="NKHeading",fontName=font,
        fontSize=12,leading=17,spaceBefore=14,spaceAfter=6))
    styles.add(ParagraphStyle(name="NKBody",fontName=font,
        fontSize=9,leading=13,spaceAfter=7,splitLongWords=True))
    styles.add(ParagraphStyle(name="NKMeta",fontName=font,
        fontSize=8,leading=11,textColor=colors.HexColor("#555555"),spaceAfter=4))
    external=manifest.get("source_kind")=="external_rcs_interchange"
    web=manifest.get("source_capture_surface")=="google_messages_web"
    title=("NEVERKLEAR | GOOGLE MESSAGES WEB REVIEW" if web else
           "NEVERKLEAR | EXTERNAL CHAT REVIEW" if external else
           "NEVERKLEAR | CONVERSATION REPORT")
    disclaimer=("Derived from paired, user-visible Google Messages web, which mixes RCS, SMS, "
                "and MMS. Source authenticity, exact transport, attachment bytes and historical "
                "completeness have NOT been independently verified."
                if web else "Derived from externally supplied interchange JSON. The claimed "
                "chat protocol, identities and completeness are NOT independently verified."
                if external else
                "Derived from a verified Android Telephony-provider export (SMS/MMS and potentially "
                "accessible restricted RCS-like records). Original source remains unchanged. "
                "This is not proof of complete conversation history, identity, or court admissibility.")
    story=[Paragraph(title,styles["NKTitle"]),Paragraph(disclaimer,styles["NKBody"])]
    def para(text,style="NKBody"):
        return Paragraph(escape(str(text)).replace("\n","<br/>"),styles[style])
    for text in (
        "Case reference: "+str(manifest.get("case_reference","unavailable")),
        "Device: "+str(manifest.get("manufacturer",""))+" "+
                    str(manifest.get("model","")),
        "Acquisition scope: "+str(manifest.get("scope_description","not recorded")),
        ("Web conversation label (unverified): "+
          str(manifest.get("conversation_label_unverified","")) if web else
         "Source: Android SMS/MMS provider" if not external else "Source: external chat interchange"),
        ("Browser capture end reason: "+
          str(manifest.get("web_coverage",{}).get("stop_reason","unknown")) if web else
         "Unverified coverage/completeness"),
        "SMS count: "+str(manifest.get("sms_count","?"))+
          " | MMS count: "+str(manifest.get("mms_count","?"))+
          " | displayed records: "+str(len(records)),
        ("Imported RCS JSON SHA-256: " if external else "Verified source ZIP SHA-256: ")+archive_sha256,
        "Report generated UTC: "+datetime.now(timezone.utc).isoformat(),
        "Saved contact names are convenience labels; not independently verified identities.",
        ("External source protocol claims are not independently attested." if external else
         "Some Google Messages RCS records may be accessible through the MMS provider with Android 17 "
         "restricted-message authorization; protocol per record and completeness are not verified.")
    ):story.append(para(text,"NKMeta"))
    labels=labels_from_manifest(manifest)
    if extra_labels:labels.update(extra_labels)
    groups={}
    for r in records:groups.setdefault(str(r.get("thread_id","?")),[]).append(r)
    from conversation_ui import moment
    for tid,count,_,title in summarize_threads(records,labels):
        if web:
            title=str(manifest.get("conversation_label_unverified") or title)
        story.append(Paragraph("Conversation "+escape(tid)+" — "+escape(title),
                               styles["NKHeading"]))
        for record in sorted(groups[tid],key=moment):
            header,text=preview(record,labels)
            story.append(para(header,"NKMeta"))
            # Split long text without discarding content; force visible continued markers.
            if not text:text="(empty message body)"
            for i in range(0,len(text),1500):
                story.append(para(text[i:i+1500]+(
                    "\n[continued]" if i+1500<len(text) else "")))
            story.append(Spacer(1,5))
        story.append(HRFlowable(width="100%",thickness=0.5,color=colors.HexColor("#dddddd")))
    doc=SimpleDocTemplate(str(dest),pagesize=letter,
        rightMargin=45,leftMargin=45,topMargin=55,bottomMargin=55,
        title="Neverklear Derived Conversation Report",
        author="Neverklear Technologies — derived report")
    def page(canvas,doc):
        canvas.saveState();canvas.setFont("Helvetica",8)
        canvas.drawString(45,30,"DERIVED REPORT — source SHA-256 "+archive_sha256[:16]+"…")
        canvas.drawRightString(letter[0]-45,30,f"Page {doc.page}")
        canvas.restoreState()
    doc.build(story,onFirstPage=page,onLaterPages=page)
    if sha256_file(source_path)!=archive_sha256:
        raise ValueError("Source ZIP changed during PDF generation; quarantine derived PDF")
    return sha256_file(dest)
