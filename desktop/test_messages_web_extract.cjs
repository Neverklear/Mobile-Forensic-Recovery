/* Synthetic DOM regression checks; no Google login or personal messages used. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const code=fs.readFileSync(__dirname+"/messages_web_extract.js","utf8");
function page(records,{host="https://messages.google.com",withPaging=false}={}){
  let loaded=[records[0]];
  const parts=(record)=>({
    tagName:"MWS-TEXT-MESSAGE-PART",
    innerText:record.body, textContent:record.body,
    getAttribute:name=>name==="aria-label"?record.aria:null,
    querySelector:()=>null
  });
  const wrappers=()=>loaded.map((record,index)=>{
    const part=parts(record);
    return {
      getAttribute:name=>name==="msg-id"?record.id:name==="is-outgoing"?
        (record.outgoing?"true":"false"):null,
      querySelectorAll:selector=>selector==="mws-message-part-router > *"?
        [part]:selector==="[aria-label]"?[part]:[],
      querySelector:()=>null
    };
  });
  const control=withPaging?{click:()=>{if(loaded.length<records.length)
        loaded=[records[1],...loaded];}}:null;
  const conversation={
    querySelector:selector=>selector==="mws-header"?
      {innerText:"Synthetic contact\nTesting"}:
      selector==="mws-messages-list button.load-more"?control:null,
    querySelectorAll:selector=>selector==="mws-message-wrapper"?
      wrappers():[]
  };
  const context={
    location:{origin:host,pathname:"/web/conversations/synthetic",hash:""},
    document:{querySelector:selector=>selector==="mw-conversation-container"?
      conversation:null,contains:element=>element===conversation},
    setTimeout,Intl,Date,Math,Number,Promise
  };
  return vm.runInNewContext("("+code+")",context);
}
(async ()=>{
  const newer={id:"synthetic-new",body:"Hello <world>",
    outgoing:true,aria:"Sent on November 30, 2026 at 3:57 PM"};
  const older={id:"synthetic-old",body:"Older visible item",
    outgoing:false,aria:"Received from Test on November 20, 2026 at 3:57 PM"};
  const now=Date.parse("November 30, 2026 3:57 PM");
  const since=Date.parse("November 28, 2026");
  const capture=page([newer,older],{withPaging:true});
  const out=await capture({since_ms:since,until_ms:now+60000,max_clicks:3});
  assert.equal(out.records.length,1);
  assert.equal(out.records[0].text,"Hello <world>");
  assert.equal(out.records[0].direction,"outgoing");
  assert.equal(out.coverage.rendered_initial,1);
  assert.equal(out.coverage.rendered_final,2);
  assert.equal(out.coverage.load_more_clicks,1);
  assert.equal(out.coverage.stop_reason,"date_boundary_reached");
  assert.equal(out.coverage.requested_since_ms,since);
  assert.equal(out.coverage.requested_until_exclusive_ms,now+60000);
  assert.equal(out.coverage.complete_history_verified,false);
  assert.equal(out.coverage.transport_verified,false);
  assert.equal(out.coverage.outside_requested_range,1);
  const one=await page([newer])({since_ms:null,until_ms:null,max_clicks:0});
  assert.equal(one.records.length,1);
  assert.equal(one.coverage.stop_reason,"paging_limit_reached");
  await assert.rejects(page([newer],{host:"https://example.org"})
    ({since_ms:null,until_ms:null,max_clicks:3}),/Google Messages/);
  await assert.rejects(page([newer])
    ({since_ms:now+10000,until_ms:now+30000,max_clicks:0}),/No dated messages/);
  console.log("Google Messages web synthetic DOM tests passed.");
})().catch(e=>{console.error(e);process.exitCode=1});
