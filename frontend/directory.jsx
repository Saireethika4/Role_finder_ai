import React, {useState} from "react";
import {Heading,Panel,useApp} from "./shared";
import {owner,ownerFetch,importPublished} from "./visitor";

export function disconnect() {
  sessionStorage.removeItem("rf.owner");
  location.reload();
}
export function WorkspaceConnection() {
  const {notify,refresh,go} = useApp();
  const [code,setCode]=useState("");
  async function connect(event) {
    event.preventDefault();
    try {
      const response=await ownerFetch("/agent",undefined,code.trim());
      if(!response.ok) throw Error();
      if(!Array.isArray((await response.json()).tasks)) throw Error();
      sessionStorage.setItem("rf.owner",code.trim());
      location.replace(location.pathname+"#overview");
      location.reload();
    } catch {
      notify("Check the private code, local app and browser local network permission.",true);
    }
  }
  return <>
    <Heading title="API & Integrations" sub={owner?"Using your private local workspace":"Visitor workspace · this browser tab only"} />
    {owner ? <Panel title="Connected to this PC" sub="Keep the app and connection window running. Disconnect before leaving this browser.">
      <button className="btn" onClick={disconnect}>Disconnect owner</button>
    </Panel> : <>
      <Panel title="Search sources" sub="Searches send company and role terms to Wikipedia and the public directory. Results and reviews stay in this tab.">
        <button className="btn" onClick={async()=>{
          try { const n=await importPublished(); await refresh(); if(n) go(3); else notify("No published profiles yet."); }
          catch {notify("Could not load the public directory.",true);}
        }}>Load published profiles</button>
        <button className="btn" onClick={()=>{sessionStorage.removeItem("rf.visitor.v1");location.reload();}}>Clear this tab’s results</button>
      </Panel>
      <Panel title="Owner access" sub="On your PC, start Role Finder and run python connect_owner.py. Enter the private code from that window.">
        <form className="row wrap" onSubmit={connect}>
          <input aria-label="Private code" type="password" autoComplete="off" placeholder="Private code" required value={code} onChange={e=>setCode(e.target.value)} />
          <button className="btn primary">Connect my workspace</button>
        </form>
      </Panel>
    </>}
  </>;
}

export function DownloadResults() {
  const {data,notify}=useApp();
  async function download() {
    try {
      let file;
      if(owner) {
        const r=await ownerFetch("/export.xlsx");
        if(!r.ok) throw Error();
        file=await r.blob();
      } else {
        const fields=["company_name","requested_role","name","actual_title","verification_status","checked_date","reviewer_note","source_urls"];
        const escape=value=>'"'+String(value??"").replace(/^[\s]*[=+@-]/,"'$&").replaceAll('"','""')+'"';
        const lines=data.people.map(p=>fields.map(k=>escape(p[k])).join(","));
        file=new Blob(["\uFEFF"+[fields.join(","),...lines].join("\r\n")],{type:"text/csv"});
      }
      const a=document.createElement("a");
      a.href=URL.createObjectURL(file);
      a.download=owner?"role_finder.xlsx":"role_finder.csv";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    } catch {notify("Export failed. Check your connection.",true);}
  }
  return <button className="btn primary" onClick={download}>{owner?"Export all to Excel":"Export results to CSV"}</button>;
}
