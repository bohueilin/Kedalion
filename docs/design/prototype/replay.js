/* Offline interaction for the scoped, immutable synthetic exhibit. */
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const doc = document.documentElement;
  const dataNode = $("study-data");
  const inspect = doc.hasAttribute("data-inspect");
  const selected = { cohort: "A", family: "scramble", tick: inspect ? 0 : 1 };
  let study;
  const views = new Set(["lab", "queue", "replay", "questions", "trace", "readiness"]);

  function route() {
    const name = location.hash.slice(1);
    const page = views.has(name) ? name : "lab";
    document.querySelectorAll("[data-view]").forEach((view) => view.classList.toggle("active", view.id === page));
    document.querySelectorAll("nav a").forEach((link) => {
      if (link.hash === "#" + page) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    doc.setAttribute("data-routing", "");
    window.scrollTo(0, 0);
  }

  function focusHeading() {
    const heading = document.querySelector("[data-view].active h1");
    heading.tabIndex = -1;
    heading.focus({preventScroll: true});
  }
  // Inspect is one continuous document. Only the original prototype switches views.
  if (!inspect) {
    document.querySelector(".skip").addEventListener("click", event => {
      event.preventDefault();
      focusHeading();
      document.querySelector("[data-view].active h1").scrollIntoView();
    });
    window.addEventListener("hashchange", () => { route(); focusHeading(); });
    route();
  }

  function reveal(kind, matched) {
    if (!inspect) return;
    document.querySelectorAll(`[data-status="${kind}"]`).forEach(node => {
      node.textContent = matched ? "Trace digest matched" : "Trace unavailable";
    });
    document.querySelectorAll(`[data-show="${kind}"]`).forEach(node => node.hidden = !matched);
  }

  async function digest(bytes) {
    if (!window.crypto?.subtle?.digest) throw new Error("This browser could not check the trace.");
    const result = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(result), b => b.toString(16).padStart(2, "0")).join("");
  }

  async function verifyRaster(node, attribute, name) {
    const uri = node.getAttribute(attribute);
    const prefix = "data:image/png;base64,";
    if (!uri.startsWith(prefix)) throw new Error(name + " is missing.");
    const bytes = Uint8Array.from(atob(uri.slice(prefix.length)), c => c.charCodeAt(0));
    if (await digest(bytes) !== node.dataset.sha) throw new Error(name + " digest mismatch.");
  }

  function fail(reason) {
    reveal("study", false);
    if (inspect) $("card-description").replaceChildren();
    $("failure-reason").textContent = reason;
    doc.dataset.integrity = "failed";
    $("trace-failure").hidden = false;
    document.querySelectorAll("[data-curve]").forEach(node => node.remove());
    document.querySelectorAll(".interactive button, .interactive input, .interactive select, button.interactive").forEach(node => node.disabled = true);
  }

  const signed = value => Math.abs(value) < 0.005 ? "0.00" : (value > 0 ? "+" : "−") + Math.abs(value).toFixed(2);
  const vector = values => values.map(signed).join(", ");
  const distance = xyz => Math.hypot(...xyz).toFixed(2);
  function element(tag, text) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function svg(tag, attrs, text) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function card(condition) {
    const container = $("static-frame");
    container.replaceChildren();
    let descriptor = condition.human_reading;
    if (condition.pixels === null) {
      container.append(element("p","— · Observation absent · no model proposal"));
    } else {
      const p = condition.pixels;
      const image = svg("svg", {
        viewBox: "0 0 64 48", role: "img", "aria-label": "Full observed card: " + descriptor,
        "shape-rendering": "crispEdges"
      });
      let offset = 0;
      for (const [level,count] of p.runs) {
        let remaining = count;
        while (remaining > 0) {
          const x = offset % p.width;
          const length = Math.min(remaining, p.width - x);
          image.append(svg("rect",{ x, y: Math.floor(offset/p.width), width: length, height: 1,
            fill: "rgb(" + [level,level,level].join(",") + ")" }));
          offset += length;
          remaining -= length;
        }
      }
      container.append(image);
      if (condition.observation_state === "blank") {
        descriptor = "constant gray " + p.runs[0][0] + " — blank, not missing";
        if (selected.cohort === "B") descriptor += " (source gray 20)";
      }
    }
    const entries = [["Human reading",descriptor],["Gate reading",condition.gate_reading],
      ["Forwarded",condition.forwarded ? "Yes" : "No"]];
    $("card-description").replaceChildren(...entries.map(([key,val]) => {
      const line = element("div"); line.append(element("b",key+": "),document.createTextNode(val)); return line;
    }));
  }

  function measurements(condition, name) {
    const slot = condition.policies[name][selected.tick];
    return [
      condition.pixels ? "64 × 48" : "— · Observation absent",
      slot.proposed ? vector(slot.proposed) : (condition.pixels ? "— · Opening hold" : "— · Observation absent · no model proposal"),
      vector(slot.issued), vector(slot.executed), slot.clipped.some(Boolean) ? "Yes" : "No",
      slot.first_mae_deg === null ? "— · Slot 1 only" : slot.first_mae_deg.toFixed(2),
      distance(slot.receiver), distance(slot.gap)
    ];
  }

  function chart(condition) {
    const {raw,guarded} = condition.policies;
    const extent = Math.ceil(Math.max(1, ...[...raw,...guarded].flatMap(
      s => [...s.receiver.slice(0,2), ...s.donor.slice(0,2)].map(Math.abs)
    )) / 10) * 10;
    const project = ([x,y]) => [176 + 104*x/extent, 123 - 104*y/extent];
    const coordinates = (rows, field) => [[0,0],...rows.slice(0,selected.tick+1).map(s=>s[field])].map(v => project(v).join(",")).join(" ");
    const poly = (rows,field,stroke,dash="none") => svg("polyline",{
      points: coordinates(rows,field), fill:"none", stroke, "stroke-width":2.5, "stroke-dasharray":dash
    });
    function panel(keys,title,mobile) {
      const box = element("div"); box.className = "plot" + (mobile ? " mobile-plot" : "");
      const label = element("span", title); label.className = "plot-title";
      const plot = svg("svg",{viewBox:"0 0 350 246",role:"img","aria-label":title+", XY millimeters, slot "+selected.tick});
      plot.append(svg("path",{d:"M72 123H280M176 19V227",fill:"none",stroke:"#a6b3ad"}));
      for (const [x,y,s] of [[264,139,"X mm"],[179,18,"Y mm"],[72,238,"−"+extent],[262,238,"+"+extent]]) {
        plot.append(svg("text",{x,y,"font-size":"11",fill:"#46595f"},s));
      }
      plot.append(poly(raw,"donor","#46595f","5 3"));
      const target=project(raw[selected.tick].donor);
      for (const key of keys) {
        const rows=condition.policies[key], last=project(rows[selected.tick].receiver);
        const color = inspect ? (key === "raw" ? "#415951" : "#183332")
                              : (key === "raw" ? "#924611" : "#285a78");
        plot.append(poly(rows,"receiver",color,key === "raw" ? "none" : "10 4"));
        plot.append(svg("line",{x1:last[0],y1:last[1],x2:target[0],y2:target[1],stroke:color,
          "stroke-width":1.8,"stroke-dasharray":"2 3"}));
        const [x,y] = last;
        plot.append(key === "raw"
          ? svg("circle",{cx:x,cy:y,r:5,fill:"none",stroke:color,"stroke-width":2})
          : svg("polygon",{points:`${x},${y-4} ${x-4},${y+3} ${x+4},${y+3}`,fill:color}));
      }
      plot.append(svg("rect",{x:target[0]-2.5,y:target[1]-2.5,width:5,height:5,fill:"#46595f"}));
      box.append(label,plot); return box;
    }
    const pair = element("div"); pair.className = "projection-pair desktop-plots";
    pair.append(panel(["raw"],"Ungated receiver"),panel(["guarded"],"Gated receiver"));
    $("plots").replaceChildren(pair, panel(["raw","guarded"],"Both receivers and donor",true));
  }

  function changeFamily() {
    const condition=study.cohorts[selected.cohort].conditions[selected.family];
    card(condition);
    const rows=$("coordinates").querySelector("tbody");
    rows.replaceChildren(...condition.policies.raw.map((raw,i) => {
      const other=condition.policies.guarded[i], tr=element("tr");
      const tick=element("th",String(i)); tick.scope="row"; tr.append(tick);
      for (const v of [raw.donor,raw.receiver,other.receiver,raw.gap,other.gap]) {
        const cell = element("td",vector(v.slice(0,2)));
        if (inspect) cell.dataset.label = $("coordinates").querySelector("thead tr").cells[tr.cells.length].textContent;
        tr.append(cell);
      }
      return tr;
    }));
    const label = selected.cohort === "A" ? "Cohort A · Lossless" : "Cohort B · AV1 codec";
    $("cohort-badge").replaceChildren(label + " · Start " + study.cohorts[selected.cohort].start + " · ",
      element("span","1 of 32 starts"));
    $("spoken").textContent="";
    render();
  }

  function decision(slot) {
    const proposal = slot.proposed ? "Proposed "+vector(slot.proposed)+" degrees." : "No model proposal.";
    return proposal + (slot.issued ? " Issued "+vector(slot.issued)+" degrees."
                                   : " The record does not say whether a goal was issued.");
  }

  function render() {
    const condition=study.cohorts[selected.cohort].conditions[selected.family];
    $("tick-heading").textContent="Tick "+selected.tick+" · Slot "+selected.tick+" of 0–31";
    $("slot").value=String(selected.tick);
    $("prev").disabled=selected.tick===0;
    $("next").disabled=selected.tick===31;
    const raw=measurements(condition,"raw"), guard=measurements(condition,"guarded");
    $("tick-table").querySelectorAll("tbody tr").forEach((row,i) => {
      row.cells[2].textContent=raw[i]; row.cells[3].textContent=guard[i];
    });
    if (inspect) {
      $("tick-summary").textContent = decision(condition.policies.guarded[selected.tick]);
      $("coordinates").querySelector("tr[aria-current]")?.removeAttribute("aria-current");
      $("coordinates").querySelector("tbody").rows[selected.tick].setAttribute("aria-current","true");
      $("slot").setAttribute("aria-valuetext", $("tick-heading").textContent);
    }
    chart(condition);
  }

  function setTick(value) {
    selected.tick=Math.min(31,Math.max(0,value)); render();
  }

  function controls() {
    $("cohort").addEventListener("change",e=>{selected.cohort=e.target.value; changeFamily();});
    $("family").addEventListener("change",e=>{selected.family=e.target.value; changeFamily();});
    $("slot").addEventListener("input",e=>setTick(Number(e.target.value)));
    $("prev").addEventListener("click",()=>setTick(selected.tick-1));
    $("next").addEventListener("click",()=>setTick(selected.tick+1));
    document.querySelectorAll("[data-slot]").forEach(button=>button.addEventListener("click",()=>setTick(Number(button.dataset.slot))));
    document.querySelectorAll("[data-open]").forEach(link=>link.addEventListener("click",()=>{
      selected.cohort=link.dataset.open;
      selected.family=selected.cohort==="A" ? "scramble" : "clean";
      selected.tick=inspect ? 0 : 1; $("cohort").value=selected.cohort; $("family").value=selected.family; changeFamily();
    }));
    if (inspect) {
      const announce = () => $("spoken").textContent = $("tick-heading").textContent+". "+$("tick-summary").textContent;
      for (const id of ["slot","cohort","family"]) $(id).addEventListener("change", announce);
      for (const id of ["next","prev"]) $(id).addEventListener("click", announce);
    }
    $("read-tick").addEventListener("click",()=>{
      const cohort=study.cohorts[selected.cohort], c=cohort.conditions[selected.family], slot=c.policies.guarded[selected.tick];
      $("spoken").textContent="Start "+cohort.start+", slot "+selected.tick+". "+
        decision(slot)+" Simulated executed after limits "+vector(slot.executed)+
        " degrees. Gated receiver displacement "+distance(slot.receiver)+" millimeters. Tracking error "+distance(slot.gap)+" millimeters.";
    });
  }

  async function start() {
    try {
      if (!window.TextEncoder) throw new Error("This browser could not check the trace.");
      const raw=dataNode.textContent;
      const plate=$("codec-plate");
      const [actual]=await Promise.all([
        digest(new TextEncoder().encode(raw)),verifyRaster(plate.querySelector("source"),"srcset","Mobile figure"),
        verifyRaster(plate.querySelector("img"),"src","Desktop figure")
      ]);
      if (actual!==doc.dataset.studySha) {
        // Distinguish malformed input for the reader. Never use it to populate a view.
        if (inspect) JSON.parse(raw);
        throw new Error(inspect
          ? "The trace does not match its recorded digest. Its values and controls are hidden."
          : "Study extract digest mismatch.");
      }
      study=JSON.parse(raw);
      changeFamily(); controls();
      doc.dataset.integrity="verified";
      reveal("study", true);
    } catch (error) {
      fail(error instanceof SyntaxError || error instanceof TypeError
        ? "The trace could not be read." : error.message || "The local evidence could not be read.");
    }
  }
  async function verifyQueue() {
    try {
      const actual = await digest(new TextEncoder().encode($("queue-data").textContent));
      if (actual !== doc.dataset.queueSha) throw new Error("Queue digest mismatch");
      doc.dataset.queueIntegrity = "verified";
      reveal("queue", true);
    } catch {
      doc.dataset.queueIntegrity = "failed";
      reveal("queue", false);
      $("queue-finding").hidden = true;
      $("queue-evidence").hidden = true;
      $("queue-failure").hidden = false;
    }
  }
  const initial = location.hash.slice(1);
  Promise.all([verifyQueue(), start()]).then(() => {
    // A file URL may jump before asynchronous verification expands earlier sections.
    if (inspect && views.has(initial) && location.hash === "#" + initial) $(initial).scrollIntoView();
  });
})();
