/* Neverklear Research: user-approved Google Messages for web snapshot.
 * Evaluated only inside the operator's already paired messages.google.com tab.
 * No fetch, XHR, network endpoint, storage access, account token access, or app writes.
 * Source transport cannot be established as RCS vs SMS/MMS from this DOM.
 * Notes: https://github.com/s0meguy1/messages-takeout (MIT) documents
 * the page's lazy-load button and message-wrapper attributes.
 */
async (options) => {
  "use strict";
  if (location.origin !== "https://messages.google.com") {
    throw new Error("Only an explicitly paired Google Messages for web tab is supported");
  }
  if (!options || typeof options !== "object") {
    throw new Error("A bounded capture scope is required");
  }
  const bounds = [options.since_ms, options.until_ms];
  for (const value of bounds) {
    if (value !== null && (!Number.isSafeInteger(value) || value < 0)) {
      throw new Error("Invalid UTC millisecond date bound");
    }
  }
  if (bounds[0] !== null && bounds[1] !== null && bounds[1] <= bounds[0]) {
    throw new Error("Invalid date range");
  }
  const maxClicks = Math.min(160, Math.max(0, Number(options.max_clicks ?? 80)));
  if (!Number.isInteger(maxClicks)) throw new Error("Invalid paging cap");
  const conversation = document.querySelector("mw-conversation-container");
  if (!conversation) throw new Error("Open the authorized conversation in Google Messages for web first");
  const wrappers = () => [...conversation.querySelectorAll("mws-message-wrapper")];
  if (!wrappers().length) {
    throw new Error("No message bubbles are rendered. Pair the phone and open a conversation first");
  }
  const partElements = (wrapper) => {
    const routed = [...wrapper.querySelectorAll("mws-message-part-router > *")];
    return routed.length ? routed :
      [...wrapper.querySelectorAll("mws-text-message-part,mws-image-message-part,mws-video-message-part,mws-audio-message-part,mws-file-message-part")];
  };
  const partTimestamp = (wrapper) => {
    const elements = [wrapper, ...partElements(wrapper),
      ...wrapper.querySelectorAll("[aria-label]")];
    for (const element of elements) {
      const aria = (element.getAttribute("aria-label") || "").trim();
      const match = aria.match(/\b(?:sent|received|delivered)(?:\s+from\s+.*?)?\s+on\s+(.+)$/i);
      if (!match) continue;
      const candidate = match[1].replace(/\s+at\s+/i, " ").trim();
      const epoch = Date.parse(candidate);
      if (!Number.isFinite(epoch) || epoch < 0) continue;
      const from = aria.match(/\breceived\s+from\s+(.+?)\s+on\s+/i);
      return { utc: new Date(epoch).toISOString(),
               epoch, original_label: aria,
               sender: from ? from[1].trim().slice(0, 256) : "" };
    }
    return null;
  };
  const textContent = wrapper => {
    const pieces = [];
    for (const part of partElements(wrapper)) {
      const name = part.tagName.toLowerCase();
      const visible = part.querySelector("mws-message-part-content") || part;
      if (name === "mws-text-message-part") {
        const content = (visible.innerText || visible.textContent || "").trim();
        if (content) pieces.push(content);
        continue;
      }
      const media = name.match(/^mws-(image|video|audio|file|sticker|location)-message-part$/);
      if (media) pieces.push("[" + media[1] + " shown in browser; attachment bytes not acquired]");
      else if (name !== "mws-message-part-router") {
        const text = (visible.innerText || "").trim();
        if (text) pieces.push(text);
      }
    }
    return pieces.join("\n").slice(0, 2 * 1024 * 1024);
  };
  const hash = text => {
    let h = 2166136261;
    for (const char of String(text)) {
      h ^= char.charCodeAt(0); h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(16).padStart(8, "0");
  };
  const initial = wrappers().length;
  const threadFingerprint = "web-" + hash(location.pathname + "|" + location.hash);
  const title = (conversation.querySelector("mws-header")?.innerText || "")
    .trim().split("\n")[0].trim().slice(0, 256);
  const firstDate = () => {
    const first = wrappers()[0];
    return first ? partTimestamp(first)?.epoch ?? null : null;
  };
  const stopAt = bounds[0] ?? null;
  let loadClicks = 0, missedBatches = 0;
  let endReason = "no_more_batches_confirmed";
  const startOldest = firstDate();
  if (stopAt === null || startOldest === null || startOldest >= stopAt) {
    while (loadClicks < maxClicks) {
      if (!document.contains(conversation)) {
        throw new Error("Conversation changed while the capture was running; no mixed-thread export saved");
      }
      const currentOldest = firstDate();
      if (stopAt !== null && currentOldest !== null && currentOldest < stopAt) {
        endReason = "date_boundary_reached"; break;
      }
      const button = conversation.querySelector("mws-messages-list button.load-more");
      if (!button) { endReason = "load_more_control_absent"; break; }
      const before = wrappers().length;
      button.click(); loadClicks++;
      const until = Date.now() + 10000;
      let grew = false;
      while (Date.now() < until) {
        await new Promise(resolve => setTimeout(resolve, 250));
        if (!document.contains(conversation)) {
          throw new Error("Conversation changed while loading older messages");
        }
        if (wrappers().length > before) { grew = true; break; }
      }
      if (grew) {
        missedBatches = 0;
      } else if (++missedBatches >= 2) {
        endReason = "no_new_messages_after_two_attempts"; break;
      }
    }
    if (loadClicks >= maxClicks) endReason = "paging_limit_reached";
  } else endReason = "initial_page_already_covers_date_boundary";
  const all = wrappers();
  const records = [], unparsed = [], seen = new Set();
  let outsideWindow = 0;
  for (let index = 0; index < all.length; index++) {
    const wrapper = all[index];
    const stamp = partTimestamp(wrapper);
    const text = textContent(wrapper);
    const sourceId = wrapper.getAttribute("msg-id") || wrapper.getAttribute("data-message-id") || "";
    const safeId = /^[A-Za-z0-9_.:-]{1,128}$/.test(sourceId) ?
      sourceId : "rendered-" + String(index) + "-" + hash(sourceId + "|" + text);
    if (!stamp) {
      if (unparsed.length < 1000) unparsed.push({
        local_position: index, source_id: safeId, text: text.slice(0, 20000),
        limitation: "No parseable absolute time; not included in normalized PDF"
      });
      continue;
    }
    if ((bounds[0] !== null && stamp.epoch < bounds[0]) ||
        (bounds[1] !== null && stamp.epoch >= bounds[1])) {
      outsideWindow++; continue;
    }
    if (seen.has(safeId)) continue;
    seen.add(safeId);
    const outgoing = wrapper.getAttribute("is-outgoing") === "true";
    records.push({
      message_id: safeId, conversation_id: threadFingerprint,
      timestamp_utc: stamp.utc, sender: outgoing ? "" : stamp.sender,
      participants: (!outgoing && stamp.sender) ? [stamp.sender] : [],
      direction: outgoing ? "outgoing" : "incoming",
      event: "message", text,
      attachments: [],
      source_observation: { aria_label: stamp.original_label,
                            position: index, web_transport: "unknown" }
    });
    if (records.length > 20000) throw new Error("20,000 record safeguard exceeded");
  }
  if (!records.length) {
    throw new Error("No dated messages in selected range; nothing will be labeled as an RCS acquisition");
  }
  return {
    conversation_label: title || "Unresolved web conversation",
    conversation_id: threadFingerprint,
    records, undated_observations: unparsed,
    coverage: {
      rendered_initial: initial, rendered_final: all.length,
      in_requested_range: records.length, outside_requested_range: outsideWindow,
      undated_count: all.length - records.length - outsideWindow,
      load_more_clicks: loadClicks, paging_cap: maxClicks,
      oldest_at_start_utc: startOldest === null ? null : new Date(startOldest).toISOString(),
      oldest_at_end_utc: firstDate() === null ? null : new Date(firstDate()).toISOString(),
      stop_reason: endReason,
      requested_since_ms: bounds[0],
      requested_until_exclusive_ms: bounds[1],
      requested_since_utc: bounds[0] === null ? null : new Date(bounds[0]).toISOString(),
      requested_until_exclusive_utc: bounds[1] === null ? null : new Date(bounds[1]).toISOString(),
      complete_history_verified: false,
      transport_verified: false,
      media_bytes_captured: false,
      browser_timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
    }
  };
}