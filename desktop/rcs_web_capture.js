/* Neverklear — explicitly user-triggered Google Messages for web visible-conversation capture.
 * Alpha: current rendered DOM only; NOT a full RCS database export or protocol attestation.
 * No network calls, no permissions, no credential access, no automatic background operation.
 *
 * At https://messages.google.com/web, open one conversation, paste this script into
 * DevTools Console, then run NeverklearCaptureVisible({days: 7}).
 */
(() => {
  "use strict";
  if (location.origin !== "https://messages.google.com") {
    throw new Error("Neverklear capture only runs on Google Messages for web.");
  }
  function stableThreadId() {
    const value=location.pathname+"|"+location.hash;
    let hash=2166136261;
    for(const c of value) {
      hash^=c.charCodeAt(0);
      hash=Math.imul(hash,16777619);
    }
    return "web-"+(hash>>>0).toString(16);
  }
  const safeId = value => {
    const s=String(value||"");
    return /^[A-Za-z0-9_.:-]{1,128}$/.test(s)?s:null;
  };
  function readStamp(wrapper) {
    const nodes=[wrapper,...wrapper.querySelectorAll("[aria-label]")];
    for (const node of nodes) {
      const raw=(node.getAttribute("aria-label")||"").trim();
      // Google Messages web has used explicit labels such as
      // "Sent on August 16, 2026 at 4:43 PM".
      const match=raw.match(/\b(?:sent|delivered|received(?:\s+from\s+.+?)?)\s+on\s+(.+)$/i);
      if(!match)continue;
      const candidate=match[1].replace(/\s+at\s+/i," ");
      const milliseconds=Date.parse(candidate);
      if (!Number.isFinite(milliseconds) || milliseconds<0)continue;
      let direction="unknown";
      if(/\bsent\s+on\s+/i.test(raw))direction="outgoing";
      else if(/\breceived(?:\s+from\s+.+?)?\s+on\s+/i.test(raw))direction="incoming";
      let sender="";
      const from=raw.match(/\breceived\s+from\s+(.+?)\s+on\s+/i);
      if(from) sender=from[1].trim().slice(0,256);
      return {iso:new Date(milliseconds).toISOString(),direction,sender,sourceLabel:raw};
    }
    return null;
  }
  function textFrom(wrapper) {
    const fields=[
      ...wrapper.querySelectorAll(
        "mws-text-message-part, mws-message-text, [data-e2e='message-text']")
    ];
    const texts=fields.map(el=>(el.innerText||el.textContent||"").trim())
                      .filter(Boolean);
    if(texts.length)return [...new Set(texts)].join("\n").slice(0,2*1024*1024);
    const types=["mws-image-message-part","mws-video-message-part",
                 "mws-audio-message-part"].filter(tag=>wrapper.querySelector(tag));
    return types.length?
      "[Non-text media visible in web conversation; media bytes NOT captured: "+
      types.join(", ")+"]":"";
  }
  function capture(options={}) {
    if(options===null || typeof options!=="object")throw new Error("Options must be an object.");
    const days=options.days===undefined?0:Number(options.days);
    if(!Number.isInteger(days)||days<0||days>3650)throw new Error("days must be 0–3650.");
    const wrappers=[...document.querySelectorAll("mws-message-wrapper")];
    if(!wrappers.length)throw new Error("No rendered message wrappers. Open a conversation first.");
    const cutoff=days?Date.now()-days*86400000:-Infinity;
    const messages=[];
    const seen=new Set();
    let skipped=0,tooOld=0;
    const tid=stableThreadId();
    wrappers.forEach((wrapper,index)=>{
      const timestamp=readStamp(wrapper);
      if(!timestamp){skipped++;return;}
      const time=Date.parse(timestamp.iso);
      if(time<cutoff){tooOld++;return;}
      const body=textFrom(wrapper);
      const attr=wrapper.getAttribute("data-message-id")||
                 wrapper.getAttribute("data-id")||wrapper.id;
      const id=safeId(attr)||"rendered-"+index;
      const key=id+"|"+timestamp.iso;
      if(seen.has(key))return;
      seen.add(key);
      messages.push({
        message_id:id,
        conversation_id:tid,
        timestamp_utc:timestamp.iso,
        sender:timestamp.sender,
        participants:timestamp.sender?[timestamp.sender]:[],
        direction:timestamp.direction,
        event:"message",
        text:body,
        attachments:[]
      });
    });
    if(!messages.length) {
      throw new Error("No timestamped messages captured. Browser UI may have changed; nothing exported.");
    }
    const result={
      schema:"neverklear.rcs.interchange.v1",
      provenance:{
        method:"authorized_manual_export",
        source_tool:"Neverklear visible Google Messages web DOM capture alpha",
        source_description:"User-approved single open web conversation; only rendered/loaded DOM messages captured. RCS vs SMS/MMS transport NOT verified.",
        acquired_utc:new Date().toISOString(),
        capture_surface:"Google Messages for web",
        observed_rendered_wrappers:wrappers.length,
        omitted_unknown_timestamp:skipped,
        omitted_before_requested_window:tooOld,
        selected_recent_days:days,
        source_attestation:"None: source content, completeness and browser DOM are unverified"
      },
      messages
    };
    const blob=new Blob([JSON.stringify(result,null,2)],{type:"application/json"});
    const link=document.createElement("a");
    const url=URL.createObjectURL(blob);
    link.href=url;
    link.download="neverklear-web-visible-"+Date.now()+".json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),2000);
    console.info("Neverklear: downloaded",messages.length,
      "visible records; skipped uncertain timestamps:",skipped,
      "older than window:",tooOld,
      "— PROTOCOL AND COMPLETENESS UNVERIFIED.");
    return {count:messages.length,skipped,tooOld};
  }
  Object.defineProperty(window,"NeverklearCaptureVisible",
                        {value:capture,configurable:true,writable:false});
  console.info("Neverklear visible-message capture loaded. Open the intended conversation and run NeverklearCaptureVisible({days:7}) or {days:0} for all currently rendered messages.");
})();
