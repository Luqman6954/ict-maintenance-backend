import React, {useState} from 'react';
import {Activity, AlertTriangle, CalendarDays, CheckCircle2, ClipboardList, Download, HardDrive, Info, Monitor, Printer, RefreshCw, ShieldCheck, Wifi, Wrench} from 'lucide-react';
import {query, rows, v} from './api';
import {Badge, Button, Empty, ErrorBox, Heading, Panel, Remote, Stat, Table, label, num, useRemote} from './ui';
import './reports.css';

type ReportKind = 'maintenance' | 'monitoring' | 'analytics';
const tabs: {id: ReportKind; title: string; icon: any}[] = [
  {id:'maintenance',title:'Maintenance',icon:Wrench},
  {id:'monitoring',title:'Monitoring',icon:Activity},
  {id:'analytics',title:'Risk analytics',icon:ShieldCheck}
];
const blank = {asset_id:'',start:'',end:''};
const formatDate = (value:any, exact=false) => {
  if (!value || Number.isNaN(new Date(value).getTime())) return '—';
  return new Date(value).toLocaleString(undefined, exact
    ? {year:'numeric',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}
    : {year:'numeric',month:'short',day:'numeric'});
};
const assetLabel = (assets:any[], id:string) => assets.find(a=>a.id===id)?.name || (id ? 'Asset '+id.slice(0,8) : 'All assets');

function Note({children}:any) {
  return <div className="report-note"><Info size={18}/><div>{children}</div></div>;
}

function StatusBreakdown({counts, statuses, emptyText}:any) {
  if (!counts) return <Empty text="Status breakdown unavailable."/>;
  const keys = Array.from(new Set<string>([...statuses,...Object.keys(counts)]));
  const total = keys.reduce((sum,k)=>sum+(Number(counts[k])||0),0);
  return <div className="report-breakdown">{keys.map(k=>{
    const value = Number(counts[k])||0;
    const tone = ['LOW','ONLINE','COMPLETED','RESOLVED','CLEARED'].includes(k) ? 'good'
      : ['MEDIUM','STALE','PENDING','OPEN','IN_PROGRESS','ACKNOWLEDGED'].includes(k) ? 'warn'
      : ['HIGH','OFFLINE','REVOKED','CRITICAL'].includes(k) ? 'bad' : 'neutral';
    return <div className="report-breakdown-row" key={k}><div><Badge value={k}/><strong>{num(value)}</strong></div><div className="report-track"><span className={tone} style={{width:(total?value/total*100:0)+'%'}}/></div></div>
  })}{total===0&&<p className="report-empty-text">{emptyText||'No records in this period.'}</p>}</div>;
}

export function MaintenanceReport({data, assets}:any) {
  const incidents=data.incidents||{}, tasks=data.maintenance_tasks||{};
  const recurring=Array.isArray(data.recurring_confirmed_faults)?data.recurring_confirmed_faults:[];
  return <>
    <div className="stats report-stats">
      <Stat title="Reported incidents" value={num(incidents.reported)} icon={ClipboardList} tone="teal"/>
      <Stat title="Resolved incidents" value={num(incidents.resolved)} icon={CheckCircle2} tone="green"/>
      <Stat title="Tasks created" value={num(tasks.created)} icon={Wrench} tone="blue"/>
      <Stat title="Tasks completed" value={num(tasks.completed)} icon={CheckCircle2} tone="green"/>
    </div>
    <div className="report-grid">
      <Panel title="Incident status" subtitle="Current status of incidents reported in the selected period">
        <StatusBreakdown counts={incidents.by_current_status} statuses={['OPEN','IN_PROGRESS','RESOLVED']}/>
        <div className="report-total"><span>Confirmed incident faults</span><strong>{num(incidents.confirmed_faults)}</strong></div>
      </Panel>
      <Panel title="Maintenance task status" subtitle="Current status of tasks created in the selected period">
        <StatusBreakdown counts={tasks.by_current_status} statuses={['PENDING','IN_PROGRESS','COMPLETED','CANCELLED']}/>
        <div className="report-total"><span>Tasks with confirmed faults</span><strong>{num(tasks.confirmed_faults)}</strong></div>
      </Panel>
    </div>
    <Panel title="Recurring confirmed faults" subtitle="Assets with two or more confirmed incidents in the selected period">
      {recurring.length?<Table items={recurring} columns={[{title:'Asset',render:(x:any)=>assetLabel(assets,x.asset_id)},{title:'Fault category',render:(x:any)=>label(x.category)},{title:'Confirmed incidents',render:(x:any)=>num(x.fault_count)}]}/>:<Empty text="No recurring confirmed faults recorded."/>}
    </Panel>
    {data.data_note&&<Note>{data.data_note}</Note>}
  </>;
}

export function MonitoringReport({data}:any) {
  const a=data.agents_by_current_status||{}, fast=data.telemetry?.fast||{}, health=data.telemetry?.health||{};
  const intervals=data.configured_intervals_seconds||{};
  const coverage=[
    {title:'Fast telemetry',samples:fast.samples,first:fast.first_sample,last:fast.last_sample,interval:intervals.fast},
    {title:'Hardware health',samples:health.samples,first:health.first_sample,last:health.last_sample,interval:intervals.health}
  ];
  const missing=[
    ['CPU usage','missing_cpu','Fast'],['Memory usage','missing_memory','Fast'],['Disk capacity','missing_disk_capacity','Fast'],
    ['Battery health','missing_battery_health','Health'],['SMART storage health','missing_smart','Health']
  ].map(([metric,key,type])=>({metric,type,count:data.missing_metric_samples?.[key]}));
  return <>
    <div className="stats report-stats">
      <Stat title="Agents online now" value={num(a.ONLINE)} icon={Wifi} tone="green"/>
      <Stat title="Agents offline now" value={num(a.OFFLINE)} icon={Monitor} tone="amber"/>
      <Stat title="Fast samples received" value={num(fast.samples)} icon={Activity}/>
      <Stat title="Health samples received" value={num(health.samples)} icon={HardDrive} tone="blue"/>
    </div>
    <div className="report-grid">
      <Panel title="Agent connectivity" subtitle="Current connection status, not historical uptime">
        <StatusBreakdown counts={data.agents_by_current_status} statuses={['ONLINE','STALE','OFFLINE','REVOKED']} emptyText="No registered agents in this scope."/>
        <div className="report-total"><span>Heartbeat interval</span><strong>{num(intervals.heartbeat,' s')}</strong></div>
      </Panel>
      <Panel title="Telemetry collection" subtitle="Samples recorded in the selected period">
        <div className="report-collection">{coverage.map(c=><div className="report-collection-item" key={c.title}><div><strong>{c.title}</strong><span>Every {num(c.interval,' s')}</span></div><b>{num(c.samples)}</b><dl><dt>First sample</dt><dd>{formatDate(c.first,true)}</dd><dt>Latest sample</dt><dd>{formatDate(c.last,true)}</dd></dl></div>)}</div>
      </Panel>
    </div>
    <Panel title="Missing metric samples" subtitle="Identify where collection coverage needs attention">
      <Table items={missing} columns={[{title:'Metric',key:'metric'},{title:'Telemetry type',key:'type'},{title:'Samples missing this metric',render:(x:any)=>num(x.count)}]}/>
    </Panel>
    <Note><strong>Collection reliability: {data.collection_reliability_percent==null?'Not measured yet':num(data.collection_reliability_percent,'%')}</strong><p>{data.reliability_note||'Historical availability records are required to measure reliability.'}</p></Note>
  </>;
}

export function AnalyticsReport({data}:any) {
  const current=data.current_asset_risk_distribution, historical=data.historical_risk_distribution, evaluation=data.evaluation||{};
  const statuses=['LOW','MEDIUM','HIGH','UNKNOWN'];
  return <>
    <div className="stats report-stats">
      <Stat title="Risk assessments" value={num(data.total_assessments)} icon={ShieldCheck}/>
      <Stat title="Generated risk alerts" value={num(data.alerts?.total)} icon={AlertTriangle} tone="amber"/>
      <Stat title="High-risk assets now" value={num(current?.HIGH)} icon={Monitor} tone="amber"/>
      <Stat title="Confirmed incidents" value={num(data.recorded_confirmed_incidents)} icon={ClipboardList} tone="blue"/>
    </div>
    <div className="report-grid">
      <Panel title="Current asset risk" subtitle="Latest available assessment for each active asset">
        <StatusBreakdown counts={current} statuses={statuses} emptyText="No assets assessed."/>
      </Panel>
      <Panel title="Historical risk assessments" subtitle="All stored assessment outcomes, including repeated assessments">
        <StatusBreakdown counts={historical} statuses={statuses} emptyText="No historical assessments."/>
      </Panel>
    </div>
    <div className="report-grid">
      <Panel title="Assessment methods">
        <Table items={data.methods||[]} columns={[{title:'Method',render:(x:any)=>label(x.method)},{title:'Version',key:'version'},{title:'Assessments',render:(x:any)=>num(x.assessment_count)}]}/>
      </Panel>
      <Panel title="Risk alert status">
        <StatusBreakdown counts={data.alerts?.by_status} statuses={['OPEN','ACKNOWLEDGED','DISMISSED','CLEARED']} emptyText="No risk alerts generated."/>
      </Panel>
    </div>
    <Panel title="Prediction evaluation" action={<Badge value={evaluation.status||'NOT_EVALUATED'}/>}>
      <div className="report-evaluation">{[['Precision',evaluation.precision],['Recall',evaluation.recall],['F1 score',evaluation.f1_score]].map(([key,value])=><div key={String(key)}><span>{key}</span><strong>{value==null?'Not measured':num(Number(value), '')}</strong></div>)}</div>
      <div className="report-evaluation-note"><span>Trained machine-learning model: <strong>{evaluation.trained_ml_model==null?'Not available':String(evaluation.trained_ml_model)}</strong></span>{evaluation.limitation&&<Note>{evaluation.limitation}</Note>}</div>
    </Panel>
  </>;
}

function ReportBody({kind,notify,assets}:any) {
  const [draft,setDraft]=useState({...blank});
  const [filters,setFilters]=useState<{[key:string]:any}>({});
  const state=useRemote(v('/reports/'+kind)+query(filters));
  const data=state.data;
  function exportReport(){
    if(!data||state.loading||state.error)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    const link=document.createElement('a');link.href=url;link.download='ict-'+kind+'-report.json';
    document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    notify('Report exported');
  }
  function apply(e:React.FormEvent){
    e.preventDefault();
    setFilters({asset_id:draft.asset_id,start:draft.start?new Date(draft.start+'T00:00:00').toISOString():undefined,end:draft.end?new Date(draft.end+'T23:59:59.999').toISOString():undefined});
  }
  const invalid=!!draft.start&&!!draft.end&&draft.start>draft.end;
  return <>
    <Panel className="report-filter-panel">
      <div className="report-filter-top">
        <div><h2>{tabs.find(t=>t.id===kind)?.title} report</h2><p>{kind==='analytics'?'All recorded risk assessments':kind==='monitoring'?'Review telemetry coverage and device availability':'Review incident and maintenance activity'}</p></div>
        <div className="report-actions"><Button kind="secondary" icon={RefreshCw} disabled={state.loading} onClick={state.reload}>Refresh</Button><Button kind="secondary" icon={Download} disabled={!data||state.loading||!!state.error} onClick={exportReport}>Export JSON</Button><Button kind="secondary" icon={Printer} disabled={!data||state.loading||!!state.error} onClick={()=>window.print()}>Print</Button></div>
      </div>
      {kind!=='analytics'&&<form className="report-filters" onSubmit={apply}>
        <label>Asset<select value={draft.asset_id} onChange={e=>setDraft({...draft,asset_id:e.target.value})}><option value="">All assets</option>{assets.map((a:any)=><option key={a.id} value={a.id}>{a.name} · {a.asset_tag}</option>)}</select></label>
        <label>From<input type="date" value={draft.start} max={draft.end||undefined} onChange={e=>setDraft({...draft,start:e.target.value})}/></label>
        <label>To<input type="date" value={draft.end} min={draft.start||undefined} onChange={e=>setDraft({...draft,end:e.target.value})}/></label>
        <Button type="submit" disabled={invalid}>Apply filters</Button>
        <button type="button" className="report-reset" onClick={()=>{setDraft({...blank});setFilters({});}}>Reset</button>
        {invalid&&<span className="report-invalid" role="alert">End date must not precede start date.</span>}
      </form>}
    </Panel>
    <Remote state={state}>{d=><>
      <div className="report-period"><CalendarDays size={17}/><strong>{kind==='analytics'?'All assets':assetLabel(assets,d.asset_id)}</strong><span>{kind==='analytics'?'All assessment history':d.period?formatDate(d.period.start,true)+' — '+formatDate(d.period.end,true):'Reporting period unavailable'}</span></div>
      {kind==='maintenance'?<MaintenanceReport data={d} assets={assets}/>:kind==='monitoring'?<MonitoringReport data={d}/>:<AnalyticsReport data={d}/>}
    </>}</Remote>
  </>;
}
export function Reports({notify}:any) {
  const [tab,setTab]=useState<ReportKind>('maintenance');
  const assets=useRemote(v('/assets')+query({page:1,page_size:100}));
  return <section className="reports-page">
    <Heading title="Reports" description="Maintenance activity, monitoring coverage and risk assessment results."/>
    <div className="tabs report-tabs">{tabs.map(t=><button type="button" aria-pressed={tab===t.id} key={t.id} className={tab===t.id?'selected':''} onClick={()=>setTab(t.id)}><t.icon size={17}/>{t.title}</button>)}</div>
    {assets.error&&<ErrorBox error={assets.error} retry={assets.reload}/>}
    <ReportBody key={tab} kind={tab} assets={rows(assets.data)} notify={notify}/>
  </section>;
}
