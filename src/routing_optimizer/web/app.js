"use strict";
const by = id => document.getElementById(id);
const node = (tag, text, parent) => {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
};
let scenario, result, generation=0, dirty=false;
function invalidate(message="Inputs changed. Compare again.") {
  ++generation;
  result=null;
  by("results").replaceChildren();
  by("status").textContent=message;
  by("error").textContent="";
  for(const k of ["report","proposal","export"]) by(k).disabled=true;
}
function sync() {
  invalidate();
  dirty=false;
  by("source").value=JSON.stringify(scenario,null,2);
}
function field(parent,label,obj,key,type="text") {
  const input=node("input","",node("label",label,parent));
  input.value=obj[key]??"";
  if(type==="number") {input.type="number";input.min="0";input.step="any";}
  input.oninput=()=>{
    const v=input.value.trim();
    obj[key]=type==="list"?v.split(",").map(x=>x.trim()).filter(Boolean):
             type==="number"?(v===""?null:Number(v)):v;
    if(key==="when"&&!obj[key].length) delete obj[key];
    sync();
    if(key==="weight") weights();
  };
  return input;
}
function grid(parent) {
  const g=node("div","",parent);g.className="grid";return g;
}
function weights() {
  const groups=Object.entries(scenario.cohorts);
  const total=groups.reduce((n,[,g])=>n+g.weight,0);
  by("mix").textContent=groups.map(([k,g])=>k+" "+(total? (100*g.weight/total).toFixed(1)+"%":"—")).join(" · ");
}
const userMode=()=>scenario?.schema==="routing-optimizer-assessment/1";
function render() {
  const user=userMode();
  by("mode").textContent=user
    ?scenario.synthetic?"Synthetic assessment example · Replace sample data before using your own inputs.":"Your assessment · Import a profile or edit JSON below, apply it, then compare. Missing values stay unknown."
    :"Synthetic simulation · Example results only. Choose Clear to use an assessment profile.";
  by("designer").hidden=user;
  by("volumes").parentElement.hidden=user;
  by("editor").open=user;
  if(user){
    by("volumes").value="";
    by("steps").replaceChildren();
    by("inputs").replaceChildren();
    sync();return;
  }
  const stages=scenario.stages, graph=scenario.schema==="routing-optimizer/2";
  by("steps").replaceChildren();
  stages.forEach((stage,i)=>{
    const li=node("li","",by("steps")),g=grid(li);
    field(g,"Stage ID",stage,"id");
    if(graph) {
      const t=node("select","",node("label","Operation",g));
      for(const k of ["model","rule","tool"]) t.add(new Option(k,k));
      t.value=stage.type;
      t.onchange=()=>{
        stage.type=t.value;
        if(t.value==="model"){delete stage.usd;delete stage.ms;stage.models=Object.keys(scenario.models);}
        else {delete stage.models;stage.usd=null;stage.ms=null;}
        render();
      };
      field(g,"After",stage,"after","list");
      field(g,"Only for cohorts",stage,"when","list");
    }
    if(stage.models) field(g,"Eligible models",stage,"models","list");
    else {field(g,"USD",stage,"usd","number");field(g,"Duration (ms)",stage,"ms","number");}
    for(const [label,d] of [["Move up",-1],["Move down",1],["Remove",0]]) {
      const b=node("button",label,li);
      b.disabled=i+d<0||i+d>=stages.length;
      b.setAttribute("aria-label",label+" "+stage.id);
      b.onclick=()=>{
        stages.splice(i,1); if(d) stages.splice(i+d,0,stage);
        render();by("add").focus();
      };
    }
  });
  by("graph").disabled=graph;
  const inputs=by("inputs");inputs.replaceChildren();
  node("h3","Workload and monthly costs",inputs);
  const main=grid(inputs);
  field(main,"Monthly requests",scenario,"volume","number");
  for(const k of Object.keys(scenario.costs))field(main,k.replaceAll("_"," ")+" (USD)",scenario.costs,k,"number");
  node("p","",inputs).id="mix";weights();
  for(const [key,m] of Object.entries(scenario.models)){
    const g=grid(inputs);
    field(g,key+" USD per call",m,"usd","number");field(g,key+" ms",m,"ms","number");
  }
  for(const [key,c] of Object.entries(scenario.cohorts)){
    const box=node("details","",inputs);node("summary",key+" · limits and assignments",box);
    const g=grid(box);field(g,"Weight",c,"weight","number");
    for(const group of [c.limits,c.default])for(const k of Object.keys(group))field(g,k.replaceAll("_"," "),group,k,"number");
    field(g,"Offline models",c,"outages","list");
    const reserves=c.reserves||{};
    for(const stage of stages.filter(s=>s.models)){
      const k=stage.id;
      const a=field(g,k+" allowed",c.allowed,k,"list");
      a.placeholder="Stage defaults";
      const r=field(g,k+" reserve",reserves,k);
      r.addEventListener("input",()=>{c.reserves=reserves;sync();});
      for(const [input,target] of [[a,c.allowed],[r,reserves]]) input.addEventListener("input",()=>{
        if(!input.value.trim()) {delete target[k];sync();}
      });
    }
  }
  sync();
}
function table(container,heads,rows) {
  const wrap=node("div","",container);wrap.className="scroll";wrap.tabIndex=0;
  const t=node("table","",wrap),head=node("tr","",t);
  heads.forEach(h=>node("th",h,head).scope="col");
  return rows.map(values=>{
    const row=node("tr","",t);
    values.forEach(v=>node("td",v??"—",row));return row;
  });
}
function present({report:r,chart}) {
  const area=by("results"),winner=r.recommendation;
  by("status").textContent=r.decision+" · "+r.reason;
  by("report").disabled=by("export").disabled=false;
  by("proposal").disabled=!r.policy;
  if(r.schema==="assessment-report/1"){
    node("h3",(r.synthetic?"Synthetic assessment example":"Your assessment")+" · workflow costs",area);
    if(r.comparison){
      const c=r.comparison;
      node("h3","Incumbent comparison · "+c.quality.replaceAll("_"," "),area);
      node("p",c.validated_savings_usd==null?"No validated savings":"Validated monthly savings · $"+c.validated_savings_usd,area);
      if(c.failures.length||c.gaps.length)node("p","Review · "+[...c.failures,...c.gaps].join(", "),area);
      table(area,["Cohort","Matched","Incumbent score","Candidate score","Lower bound","Lost"],
        Object.entries(c.cohorts).map(([k,v])=>[k,v.matched,v.incumbent?.score,v.candidate?.score,v.score?.lower,v.losses]));
    }else node("p","Selection forecast only · No matched quality comparison",area);
    if(r.measurements)table(area,["Cohort","Stage","Model","Mean USD","Mean ms","Missing"],
      r.measurements.cells.map(c=>[c.cohort,c.stage,c.model,c.metrics.usd.mean,c.metrics.elapsed_ms.mean,c.missing]));
    if(r.missing.length)node("p","Required inputs · "+r.missing.join(", "),area);
    if(r.projected.length)node("p","Hypothetical changes · "+r.projected.join(", "),area);
    if(r.without_fallbacks)node("p","Without fallbacks · "+r.without_fallbacks.decision,area);
    if(r.economics){
      const e=r.economics;
      if(!r.comparison)node("p",e.missing.length?"Full cost comparison needs · "+e.missing.join(", "):
        "Lower spend · "+e.lower_spend+" · Net benefit over "+e.months+" months · $"+e.net_benefit_usd,area);
      if(Object.keys(r.metering.attempts).length)
        table(area,["Attempt","Stage","USD","Source","ms","Tokens / s"],Object.values(r.metering.attempts)
          .map(a=>[a.id,a.stage,a.usd,a.source,a.elapsed_ms,a.tokens_per_second]));
    }
    const details=node("details","",area);
    node("summary","Inputs, sources and model revisions",details);
    table(details,["Key","Provider","Deployment","Revision"],Object.entries(r.catalogue)
      .map(([k,v])=>[k,v.provider,v.deployment,v.revision]));
    table(details,["Input","Value","Unit","Source"],Object.entries(r.inputs)
      .map(([k,v])=>[k,v.value,v.unit,v.source]));
    if(!r.search||r.comparison&&r.comparison.status!=="recommend")return;
  }
  if(winner){
    const summary=node("article","",area);
    node("h3","$"+winner.monthly_usd+" per month · "+winner.counts.paths+" path(s)",summary);
    if(r.path_basis)node("p",winner.counts.routing_choices+" routing choice(s) · "+
      winner.counts.execution_shapes+" execution shape(s) · Cap and upkeep basis: "+r.path_basis,summary);
    node("p","Best fixed path · "+(r.baselines.fixed?"$"+r.baselines.fixed.monthly_usd:r.baseline_evidence.fixed.status),summary);
    node("p","Pairwise comparison · "+(r.break_even?.first_cheaper_integer?
      "two designs cross at "+r.break_even.first_cheaper_integer+" requests (first cheaper integer)":
      r.break_even?.status==="no_volume_advantage"?"no volume advantage":"no comparable pair"),summary);
    node("h3","Inspect a stage",area);
    const groups=Object.keys(winner.mapping);
    const rows=table(area,["Stage","Choice",...groups,"Lock penalty (USD per accepted answer)"],
      r.stages.map(k=>{const s=r.stage_analysis[k];return [k,s.choice,...groups.map(g=>s.models[g]),s.penalty_if_locked??s.evidence.status];}));
    const pane=node("article","Select a model to inspect its path.",area);
    rows.forEach((row,i)=>groups.forEach((g,j)=>{
      const cell=row.children[j+2],label=cell.textContent;cell.replaceChildren();
      const b=node("button",label,cell);b.setAttribute("aria-label",g+" "+r.stages[i]+" "+label);
      b.onclick=()=>{pane.textContent=g+" · "+winner.mapping[g].join(" → ")+
        " · "+winner.outcomes[g].latency+" ms · Shared incremental handoff cost for this policy $"+winner.costs_usd.extra_handoff;};
    }));
    node("h3","Efficient alternatives",area);
    table(area,["Paths","Variable stages","USD / accepted","Monthly USD"],r.frontier.map(p=>[p.counts.paths,p.variable_stages.join(", ")||"Fixed",p.usd_per_accepted,p.monthly_usd]));
  }
  for(const [g,d] of Object.entries(r.search.cohorts)){
    const section=node("details","",area);
    node("summary",g+" · "+d.passing+" of "+d.eligible+" paths passed",section);
    if(d.blocked_stages.length)node("p","No eligible model at "+d.blocked_stages.join(", "),section);
    d.rejections.forEach(v=>{
      node("p",v.path.join(" → ")+" · "+v.checks.join(", "),section);
      if(v.trace?.failed_nodes){
        const a=v.accounting;
        const amounts=(cost,delay)=>(cost==null?"unknown cost":"$"+cost)+" · "+(delay==null?"unknown delay":delay+" ms");
        node("p","Failed at "+v.trace.failed_nodes.join(", ")+" · Total "+amounts(v.usd,v.latency_ms),section);
        node("p","Dispatched "+amounts(a.dispatched_usd,a.elapsed_ms)+" · Additional rework "+amounts(a.rework_usd,a.extra_ms),section);
        for(const [id,step] of Object.entries(v.trace.steps))
          node("p",id+" · "+step.state+" · "+step.attempts+" attempt(s) · $"+step.usd,section);
      }
    });
  }
  if(!chart.length)return;
  node("h3","Re-optimised at each volume",area);
  node("p","Each bar shows monthly USD. Saving compares the next smaller path cap. Gaps indicate infeasible choices.",area);
  const max=Math.max(1,...chart.map(p=>p.monthly_usd||0));
  const rows=table(area,["Volume","Cap","Paths","USD / accepted","Saving","Monthly USD"],
    chart.map(p=>[p.volume,p.cap,p.paths,p.usd_per_accepted,p.saving_usd,p.monthly_usd??p.evidence.status]));
  rows.forEach((tr,i)=>{
    if(chart[i].feasible){
      const m=node("meter","",tr.lastChild);m.max=max;m.value=chart[i].monthly_usd;m.setAttribute("aria-label","Monthly USD");
    }
  });
}
async function evaluateCase(source, importing=false){
  invalidate("Checking scenario…");
  const token=generation;
  const volumes=importing||userMode()||!by("volumes").value.trim()?[]:by("volumes").value.split(",").map(Number);
  const data=await window.calculate({source,volumes});
  if(token!==generation)return;
  if(data.error){
    by("error").textContent=data.error;
    by("status").textContent=importing?"Import rejected. Current scenario retained.":"Correct the workflow and try again.";
    return;
  }
  if(importing){
    by("volumes").value="";scenario=JSON.parse(source);render();by("source").value=source;
    by("status").textContent="Scenario loaded. Compare paths to inspect results.";
    return;
  }
  result=data.report;present(data);
}
function start(samples){
  function load(name) {by("volumes").value="2000,3333,3334,10000";scenario=JSON.parse(samples[name]);render();}
  by("reset").onclick=()=>load("card_portfolio");
  by("parallel").onclick=()=>load("parallel");
  by("blank").onclick=()=>{
    scenario={schema:"routing-optimizer-assessment/1",as_of:null,evidence_revision:null,split:null,
      workflow:{schema:"routing-optimizer/1",volume:null,max_paths:null,models:{},stages:[],cohorts:{},costs:{}}};
    render();
  };
  by("graph").onclick=()=>{
    scenario.schema="routing-optimizer/2";
    scenario.stages.forEach((s,i)=>{s.type="model";s.after=i?[scenario.stages[i-1].id]:[];});
    render();
  };
  by("add").onclick=()=>{
    const stages=scenario.stages;
    let n=stages.length+1;
    while(stages.some(s=>s.id==="stage"+n))n++;
    const s={id:"stage"+n,models:Object.keys(scenario.models)};
    if(scenario.schema==="routing-optimizer/2")Object.assign(s,{type:"model",after:stages.length?[stages.at(-1).id]:[]});
    stages.push(s);render();by("steps").lastChild.querySelector("input").focus();
  };
  by("file").onchange=async e=>{
    const file=e.target.files[0];if(!file)return;
    e.target.value="";await evaluateCase(await file.text(),true);
  };
  by("source").oninput=()=>{dirty=true;invalidate("Apply JSON to validate these edits.");};
  by("apply").onclick=()=>evaluateCase(by("source").value,true);
  by("volumes").oninput=()=>invalidate();
  by("solve").onclick=()=>{
    if(dirty){by("error").textContent="Apply JSON edits first.";return;}
    return evaluateCase(by("source").value);
  };
  for(const [id,file] of [["export","scenario"],["report","report"],["proposal","proposal"]]){
    by(id).onclick=()=>{
      const text=id==="export"?by("source").value:JSON.stringify(id==="report"?result:result.policy,null,2);
      const a=document.createElement("a");a.download=file+".json";
      a.href=URL.createObjectURL(new Blob([text],{type:"application/json"}));a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    };
  }
  by("blank").click();
}
