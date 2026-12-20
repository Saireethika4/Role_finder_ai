// Each guest workspace belongs to one browser tab.
export const hosted = typeof PUBLIC_API_ORIGIN !== "undefined";
export const owner = hosted && !!sessionStorage.getItem("rf.owner");
export const guest = hosted && !owner;
export function ownerFetch(path, body, code = sessionStorage.getItem("rf.owner")) {
  return fetch("http://127.0.0.1:8503" + path, {
    method: body === undefined ? "GET" : "POST", cache: "no-store", redirect: "error",
    headers: {Authorization: "Bearer " + code, "Content-Type": "application/json"},
    body: JSON.stringify(body), signal: AbortSignal.timeout(50000),
  });
}
const storage = "rf.visitor.v1";
const db = guest && JSON.parse(sessionStorage.getItem(storage) || "null") ||
  {people: [], companies: [], jobs: [], usage: [], next: 1};
const save = () => sessionStorage.setItem(storage, JSON.stringify(db));
const norm = s => s.trim().toLowerCase();
const unique = list => [...new Map(list.map(s => [norm(s), s.trim()])).values()].filter(Boolean);
const now = () => new Date().toISOString();
const initial = () => ({stage:"Idle", running:false, tasks:[], log:[], done:0, verified:0});
let run = initial(), controller;
const aliases = {cto:"chief technology officer", ceo:"chief executive officer",
  cfo:"chief financial officer", coo:"chief operating officer", hr:"human resources",
  cmo:"chief marketing officer", cio:"chief information officer",
  chro:"chief human resources officer", "head of hr":"head of human resources"};
function results() {
  const {people, jobs, companies} = db;
  return structuredClone({...db, stats: {
    total_companies: companies.length, total_roles:new Set(jobs.map(j=>norm(j.role))).size,
    total_searches:jobs.length, identified_people:people.length,
    verified_matches:people.filter(p=>p.verification_status==="verified").length,
    pending_reviews:people.filter(p=>p.verification_status==="needs_review").length,
    not_found:jobs.filter(j=>j.status==="not_found").length,
    coverage_pct: jobs.length ? +(100*jobs.filter(j=>j.status==="done").length/jobs.length).toFixed(1) : 0,
  }});
}
function record(stage, message) {
  run.stage=stage;
  run.log.push({stage,message,time:now()});
}
async function get(url, signal, wiki=false) {
  const response = await fetch(url, {signal:AbortSignal.any([signal,AbortSignal.timeout(wiki?20000:65000)]),
    credentials:"omit", referrerPolicy:"no-referrer",
    headers: wiki ? {"Api-User-Agent":"RoleFinderAI/1.0 (https://rolefinderai-frontend.vercel.app/)"} : {}});
  if (!response.ok) throw Error("Source unavailable");
  return response.json();
}
async function biographies(company, role, signal) {
  const title = Object.hasOwn(aliases,norm(role)) ? aliases[norm(role)] : role;
  const phrase = s => '"' + s.replace(/["\\\n]/g," ") + '"';
  const params = new URLSearchParams({action:"query",format:"json",origin:"*",generator:"search",
    gsrsearch:phrase(company)+" "+phrase(title)+' incategory:"Living people"',gsrlimit:10,
    prop:"extracts",exintro:1,explaintext:1,exlimit:10,exchars:1100});
  const json = await get("https://en.wikipedia.org/w/api.php?"+params, signal, true);
  if (json.error) throw Error("Biography search failed");
  const matches = (text, term) => new RegExp("(^|[^\\p{L}\\p{N}])" +
    term.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&") + "(?![\\p{L}\\p{N}])","iu").test(text);
  return Object.values(json.query?.pages || {}).flatMap(page => {
    const excerpt = (page.extract || "").split(/(?<=[.!?])\s+/).find(s =>
      matches(s,company) && (matches(s,title) || matches(s,role)));
    if (!excerpt) return [];
    return [{name:page.title.replace(/ \([^)]*\)$/,""),actual_title:null,
      verification_status:"needs_review",source_urls:["https://en.wikipedia.org/?curid="+page.pageid],
      confidence_reason:"One biography mentions both terms. Check the employer, dates and current title.",
      evidence_summary:excerpt + " (Wikipedia contributors, CC BY-SA 4.0)", search_provider:"Wikipedia"}];
  });
}
function storeRows(company, role, candidates, status) {
  let c = db.companies.find(x=>norm(x.name)===norm(company));
  if(!c) { c={id:db.next++,name:company}; db.companies.push(c); }
  let job = db.jobs.find(j=>j.company_id===c.id && norm(j.role)===norm(role));
  if(!job) { job={id:db.next++,company_id:c.id,company,role}; db.jobs.push(job); }
  Object.assign(job,{updated_at:now(),attempts:1,status});
  for (const p of candidates) {
    if(db.people.some(x=>x.job_id===job.id && norm(x.name)===norm(p.name))) continue;
    db.people.push({...p,id:db.next++,company_id:c.id,company_name:company,job_id:job.id,
      requested_role:role,checked_date:p.checked_date||now(),confidence_level:"Unscored",confidence_score:0});
  }
  save();
}
function published(row) {
  return {name:row.name,actual_title:row.actual_title,checked_date:row.checked_date,
    verification_status:"verified",search_provider:"Published directory",confidence_reason:"Published by the directory owner."};
}
async function execute(signal) {
  try {
    for(const task of run.tasks) {
      const {company,role}=task;
      Object.assign(run,{company,role,query:company+" "+role,attempt:1,provider:"Wikipedia + directory",model:"Rules"});
      record("Searching",run.query);
      task.stage="Searching";
      const sources=await Promise.allSettled([
        get(PUBLIC_API_ORIGIN+"/results?"+new URLSearchParams({company,role}),signal),
        biographies(company,role,signal)
      ]);
      if(signal.aborted) break;
      const rows=sources[0].status==="fulfilled" ? sources[0].value.filter(p=>norm(p.company_name)===norm(company)).map(published) : [];
      if(sources[1].status==="fulfilled") rows.push(...sources[1].value);
      const failed=sources.every(s=>s.status==="rejected");
      for (const [i,s] of sources.entries()) if (s.status==="rejected")
        record("Warning", (i ? "Wikipedia" : "Published directory")+" unavailable. Retry later.");
      const uniqueRows=[...new Map(rows.reverse().map(p=>[norm(p.name),p])).values()];
      storeRows(company,role,uniqueRows,failed?"error":uniqueRows.length?"done":"not_found");
      task.found=uniqueRows.length;
      task.stage=failed?"Error":task.found?"Done":"Not Found";
      run.done++;
      run.verified+=uniqueRows.filter(p=>p.verification_status==="verified").length;
      record(task.stage,run.query+" · "+task.found+" candidates");
      if(run.done<run.tasks.length) await new Promise(resolve=>setTimeout(resolve,1100));
      if(signal.aborted) break;
    }
    record(signal.aborted?"Stopped":run.tasks.every(t=>t.stage==="Error")?"Failed":"Completed","Search ended");
  } catch { record("Failed","Search could not be saved. Check browser storage."); }
  finally {run.running=false;}
}
export async function visitorRequest(path, body) {
  if(path==="/results") return results();
  if(path==="/agent") return structuredClone(run);
  if(path==="/connections") return {items:[],fallback:[],local:false,offline:false};
  if(path==="/stop") {controller?.abort(); return {};}
  if(path==="/agent/start") {
    if(run.running) throw Error("A search is already running.");
    const companies=unique(body.companies),roles=unique(body.roles);
    if(!companies.length || !roles.length || companies.length*roles.length>10 ||
       [...companies,...roles].some(s=>s.length>100)) throw Error("Use 1–10 combinations, up to 100 characters per term.");
    controller=new AbortController();
    run={...initial(),running:true,limit:1,tasks:companies.flatMap(company=>roles.map(role=>({company,role,stage:"Queued"})))};
    void execute(controller.signal);
    return {started:run.tasks.length};
  }
  if(path.startsWith("/review/")) {
    const person=db.people.find(p=>p.id===Number(path.split("/").pop()));
    if(!person || person.verification_status!=="needs_review") throw Error("Review unavailable");
    if(body.action==="edited") {
      if(!body.name.trim() || !body.title.trim()) throw Error("Enter name and title");
      Object.assign(person,{name:body.name.trim(),actual_title:body.title.trim(),linkedin_url:body.link});
    }
    person.reviewer_note=body.note;
    person.verification_status=({approved:"verified",rejected:"rejected",not_found:"not_found"})[body.action]||"needs_review";
    save(); return {};
  }
  throw Error("This operation is available only on the local dashboard.");
}
export async function importPublished() {
  const rows=await get(PUBLIC_API_ORIGIN+"/results",new AbortController().signal);
  for(const row of rows) storeRows(row.company_name,row.actual_title,[published(row)],"done");
  return rows.length;
}
