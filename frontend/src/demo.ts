const now=()=>new Date().toISOString();
const date=(mins:number)=>new Date(Date.now()-mins*60000).toISOString();
const id=()=>crypto.randomUUID();
const assets:any[]=[
 ['a1','ICT-0001','Dell Vostro 14','Development Lab','Ubuntu 26.04','ACTIVE','Dell','Vostro 14-3468'],
 ['a2','ICT-0002','HP EliteDesk 800','Computer Lab A','Windows 11','ACTIVE','HP','EliteDesk 800'],
 ['a3','ICT-0003','Lenovo ThinkCentre','Computer Lab A','Windows 11','UNDER_MAINTENANCE','Lenovo','M720'],
 ['a4','ICT-0004','Dell OptiPlex 7090','Administration','Windows 11','ACTIVE','Dell','OptiPlex 7090'],
 ['a5','ICT-0005','HP ProBook 450','Computer Lab B','Windows 10','ACTIVE','HP','ProBook 450'],
 ['a6','ICT-0006','Lenovo ThinkPad E14','ICT Office','Windows 11','ACTIVE','Lenovo','ThinkPad E14'],
 ['a7','ICT-0007','Dell Latitude 5420','Computer Lab B','Windows 11','RETIRED','Dell','Latitude 5420'],
 ['a8','ICT-0008','Acer Aspire 5','ICT Office','Windows 11','ACTIVE','Acer','Aspire 5']
].map(([id,asset_tag,name,location,operating_system,status,manufacturer,model])=>({id,asset_tag,name,location,operating_system,status,manufacturer,model,created_at:date(1800),serial_number:null}));
const users:any[]=[{id:'u1',full_name:'Demo Administrator',email:'admin@example.test',role:'ADMIN',is_active:true},{id:'u2',full_name:'Demo Technician',email:'tech@example.test',role:'TECHNICIAN',is_active:true}];
const agents:any[]=assets.filter(a=>a.status!=='RETIRED').map((a,i)=>({id:'g'+i,asset_id:a.id,hostname:a.name.toLowerCase().replaceAll(' ','-'),agent_version:'1.0.0',last_seen_at:date(i===2?12:0.5),status:i===2?'OFFLINE':'ONLINE',enrolled_at:date(1200),revoked_at:null}));
const alerts:any[]=[
 {id:'l1',asset_id:'a1',reason_code:'BATTERY_DEGRADATION',title:'Battery degradation detected',risk_level:'MEDIUM',status:'OPEN',explanation:'Reported full-charge capacity is below 60% of design capacity.',recommendation:'Inspect battery condition and plan replacement if reduced runtime affects operations.',evidence:{health_percent:54.46},opened_at:date(38),last_detected_at:date(1)},
 {id:'l2',asset_id:'a3',reason_code:'SMART_FAILURE',title:'Storage health concern',risk_level:'HIGH',status:'OPEN',explanation:'Demo sample reports an unsuccessful SMART health check.',recommendation:'Back up authorized data and inspect the drive.',evidence:{smart_passed:false},opened_at:date(70),last_detected_at:date(4)},
 {id:'l3',asset_id:'a5',reason_code:'HIGH_MEMORY_USAGE',title:'Sustained memory utilization',risk_level:'MEDIUM',status:'ACKNOWLEDGED',explanation:'Demo samples exceed the configured threshold.',recommendation:'Review memory-intensive processes.',evidence:{average_percent:93.2},opened_at:date(140),last_detected_at:date(7)}
];
const incidents:any[]=[{id:'i1',asset_id:'a3',title:'Storage performance issue',symptoms:'Intermittent slow response',category:'STORAGE',severity:'HIGH',status:'IN_PROGRESS',reported_at:date(180),reported_by:'u2',alert_id:'l2'},{id:'i2',asset_id:'a5',title:'Slow application response',symptoms:'High memory usage',category:'PERFORMANCE',severity:'MEDIUM',status:'OPEN',reported_at:date(60),reported_by:'u1'}];
const tasks:any[]=[{id:'t1',asset_id:'a3',title:'Inspect storage device',description:'Confirm drive health and review maintenance options',priority:'HIGH',status:'IN_PROGRESS',assigned_to:'u2',incident_id:'i1',due_at:new Date(Date.now()+86400000).toISOString()},{id:'t2',asset_id:'a1',title:'Inspect battery condition',description:'Check runtime and capacity',priority:'MEDIUM',status:'PENDING',assigned_to:'u2',due_at:new Date(Date.now()+172800000).toISOString()}];
let events:any[]=[];
const registrationRequests:any[]=[
 {id:'r1',device_id:'00000000-0000-4000-8000-000000000001',device_name:'Laboratory PC 09',computer_name:'LAB-PC-09',location:'Computer Lab A',manufacturer:'HP',model:'EliteDesk 800',processor:'Intel Core i5',ram_gb:16,operating_system:'Windows',os_version:'11',architecture:'AMD64',agent_version:'1.0.0',status:'PENDING',created_at:date(3),expires_at:new Date(Date.now()+86400000).toISOString(),asset_id:null,agent_id:null,decided_at:null,decision_reason:null}
];

const risk=(asset:string)=>{const active=alerts.filter(a=>a.asset_id===asset&&a.status!=='CLEARED');const level=active.some(a=>a.risk_level==='HIGH')?'HIGH':active.length?'MEDIUM':!agents.some(a=>a.asset_id===asset&&!a.revoked_at)?'UNKNOWN':'LOW';return {asset_id:asset,risk_level:level,assessment_status:'AVAILABLE',age_seconds:21,assessment:{risk_level:level,method:'RULE_BASED',method_version:'rules-1.0',assessed_at:date(.4),reasons:active.map(a=>({code:a.reason_code,...a})),coverage:{fast_telemetry_fresh:true,health_telemetry_fresh:true,SMART_FAILURE:{state:asset==='a3'?'TRIGGERED':'UNKNOWN',evidence:{}},HIGH_CPU_USAGE:{state:'CLEAR',evidence:{sample_count:10}},BATTERY_DEGRADATION:{state:asset==='a1'?'TRIGGERED':'CLEAR',evidence:{health_percent:asset==='a1'?54.46:91}}}}}};
function sample(asset:string,i=0,type='fast'){return {id:asset+'-'+type+i,agent_id:'g0',telemetry_type:type,collected_at:date(i*.5),received_at:date(i*.5),data:type==='fast'?{cpu:{usage_percent:Math.round(34+18*Math.sin(i*.7)+8*Math.cos(i*1.7)),temperature_celsius:47},memory:{ram:{usage_percent:Math.round(66+7*Math.sin(i*.4)),total_gb:8,used_gb:5.5}},battery:{percent:64},disk_rates:[{device:'sda',busy_percent:2.4}],disk_capacity:null,system:{operating_system:'Linux'}}:{battery_health:{status:'available',health_percent:asset==='a1'?54.46:91},storage_health:[{storage:{device:'sda',model:'Demo SSD',size:'256 GB'},smart_health:{smart_passed:asset==='a3'?false:null,status:'collected'}}]}}}
function list(items:any[],p:URLSearchParams){let a=items.slice();for(const k of ['status','asset_id','risk_level','priority','severity','assigned_to','category'])if(p.get(k))a=a.filter(x=>x[k]===p.get(k));if(p.get('search')){const q=p.get('search')!.toLowerCase();a=a.filter(x=>JSON.stringify(x).toLowerCase().includes(q))}const page=Number(p.get('page')||1),size=Number(p.get('page_size')||20);return {items:a.slice((page-1)*size,page*size),total:a.length,page,page_size:size}}
function mutate(arr:any[],key:string,method:string,data:any,extra:any={}){if(method==='POST'){const x={id:id(),created_at:now(),...extra,...data};arr.unshift(x);return x}const x=arr.find(x=>x.id===key);if(!x)throw Error('Demo record not found');Object.assign(x,data,{updated_at:now()});return x}
export async function demoRequest(raw:string,method='GET',data:any={}):Promise<any>{
 await new Promise(r=>setTimeout(r,100));const u=new URL(raw,'http://demo.local');const p=u.searchParams;const path=u.pathname.replace('/api/v1','');const seg=path.split('/').filter(Boolean);const [area,key,action]=seg;
 if(path==='/health')return{status:'healthy',database:'demo'};
 if(path==='/auth/me')return users[0];
 if(area==='dashboard')return{total_assets:assets.length,active_assets:assets.filter(a=>a.status==='ACTIVE').length,online_agents:agents.filter(a=>a.status==='ONLINE').length,open_alerts:alerts.filter(a=>a.status==='OPEN').length,open_incidents:incidents.filter(a=>a.status!=='RESOLVED').length,pending_tasks:tasks.filter(a=>['PENDING','IN_PROGRESS'].includes(a.status)).length,risk_distribution:assets.reduce((acc,a)=>{acc[risk(a.id).risk_level]++;return acc},{LOW:0,MEDIUM:0,HIGH:0,UNKNOWN:0})};
 if(area==='reports'){
  const asset_id=p.get('asset_id')||null;
  const end=p.get('end')||now(), start=p.get('start')||date(key==='maintenance'?43200:1440);
  const period={start,end};
  const scope=(items:any[])=>items.filter(x=>!asset_id||x.asset_id===asset_id);
  const inPeriod=(t:any)=>!!t&&new Date(t).getTime()>=new Date(start).getTime()&&new Date(t).getTime()<=new Date(end).getTime();
  const counts=(items:any[],get:(x:any)=>string)=>items.reduce((acc,x)=>{const k=get(x);acc[k]=(acc[k]||0)+1;return acc;},{} as Record<string,number>);
  if(key==='maintenance'){
   const incidentScope=scope(incidents), taskScope=scope(tasks);
   const reported=incidentScope.filter(x=>inPeriod(x.reported_at)), created=taskScope.filter(x=>inPeriod(x.created_at||date(120)));
   const resolved=incidentScope.filter(x=>x.status==='RESOLVED'&&inPeriod(x.resolved_at||x.updated_at));
   const completed=taskScope.filter(x=>x.status==='COMPLETED'&&inPeriod(x.completed_at||x.updated_at));
   return {asset_id,period,incidents:{reported:reported.length,resolved:resolved.length,confirmed_faults:resolved.filter(x=>x.fault_confirmed===true).length,by_current_status:counts(reported,x=>x.status)},maintenance_tasks:{created:created.length,completed:completed.length,confirmed_faults:completed.filter(x=>x.fault_confirmed===true).length,by_current_status:counts(created,x=>x.status)},recurring_confirmed_faults:[],data_note:'Simulated maintenance records. These counts are not validated prediction outcomes.'};
  }
  if(key==='monitoring'){
   const scoped=scope(agents);
   const demoSamples=(kind:string)=>scoped.filter(g=>!g.revoked_at).flatMap(g=>Array.from({length:kind==='fast'?30:3},(_,i)=>sample(g.asset_id,kind==='fast'?i:i*20,kind))).filter(x=>inPeriod(x.collected_at));
   const fast=demoSamples('fast'), health=demoSamples('health');
   const summary=(items:any[])=>{const dates=items.map(x=>x.collected_at).sort();return {samples:items.length,first_sample:dates[0]||null,last_sample:dates.at(-1)||null}};
   return {asset_id,period,agents_by_current_status:counts(scoped,x=>x.status),telemetry:{fast:summary(fast),health:summary(health)},missing_metric_samples:{missing_cpu:0,missing_memory:0,missing_disk_capacity:fast.length,missing_battery_health:0,missing_smart:health.filter(x=>x.data?.storage_health?.[0]?.smart_health?.smart_passed==null).length},configured_intervals_seconds:{fast:30,health:600,heartbeat:60},collection_reliability_percent:null,reliability_note:'Simulated data; no historical uptime evaluation.'};
  }
  const current=counts(assets.filter(a=>a.status!=='RETIRED'),a=>risk(a.id).risk_level);
  return {total_assessments:assets.filter(a=>a.status!=='RETIRED').length,historical_risk_distribution:current,current_asset_risk_distribution:current,methods:[{method:'RULE_BASED',version:'rules-1.0',assessment_count:assets.filter(a=>a.status!=='RETIRED').length}],alerts:{total:alerts.length,by_status:counts(alerts,x=>x.status)},recorded_confirmed_incidents:incidents.filter(x=>x.fault_confirmed===true&&x.status==='RESOLVED').length,evaluation:{status:'NOT_EVALUATED',trained_ml_model:null,precision:null,recall:null,f1_score:null,limitation:'Synthetic interface preview only. Predictive accuracy has not been evaluated.'}};
 }
 if(area==='assets'){
  if(!key)return method==='POST'?mutate(assets,'',method,data,{status:'ACTIVE'}):list(assets,p);
  const a=assets.find(x=>x.id===key);if(!a)throw Error('Asset not found');
  if(action==='enrollments')return {enrollment_code:'DEMO-CODE-NOT-VALID',expires_at:new Date(Date.now()+1800000).toISOString()};
  if(action==='risk')return risk(key);
  if(action==='telemetry'){if(!agents.some(g=>g.asset_id===key&&!g.revoked_at))return seg[3]==='latest'?{asset_id:key,fast:{status:'MISSING',sample:null},health:{status:'MISSING',sample:null}}:list([],p);if(seg[3]==='latest')return {asset_id:key,fast:{status:'AVAILABLE',age_seconds:12,sample:sample(key)},health:{status:'AVAILABLE',age_seconds:80,sample:sample(key,0,'health')}};return list(Array.from({length:30},(_,i)=>sample(key,i,p.get('telemetry_type')||'fast')),p)}
  if(action==='events')return list(events.filter(x=>x.asset_id===key),p);
  if(action==='history')return {asset:a,agents:agents.filter(x=>x.asset_id===key),incidents:incidents.filter(x=>x.asset_id===key),maintenance_tasks:tasks.filter(x=>x.asset_id===key),alerts:alerts.filter(x=>x.asset_id===key),audit_logs:[]};
  return method==='PATCH'?mutate(assets,key,method,data):a;
 }
 if(area==='registration-requests'){
 if(!key)return list(registrationRequests,p);
 const r=registrationRequests.find(x=>x.id===key);if(!r||r.status!=='PENDING')throw Error('Registration is not pending');
 if(action==='decision'){
  if(data.decision==='REJECTED'){Object.assign(r,{status:'REJECTED',decision_reason:data.reason,decided_at:now()});return r}
  let asset=assets.find(x=>x.id===data.asset_id);
  if(data.asset_id&&!asset)throw Error('Asset not found');
  if(asset&&(asset.status==='RETIRED'||agents.some(g=>g.asset_id===asset.id&&!g.revoked_at)))throw Error('Asset already has an active agent or is retired');
  if(!asset){if(assets.some(a=>a.asset_tag===data.asset_tag))throw Error('Asset tag already exists');asset={id:id(),asset_tag:data.asset_tag,name:r.device_name,location:r.location,operating_system:r.operating_system+' '+r.os_version,manufacturer:r.manufacturer,model:r.model,status:'ACTIVE',created_at:now()};assets.unshift(asset)}
  const agent={id:id(),asset_id:asset.id,hostname:r.computer_name,agent_version:r.agent_version,status:'OFFLINE',enrolled_at:now(),last_seen_at:null,revoked_at:null};agents.unshift(agent);
  Object.assign(r,{status:'APPROVED',asset_id:asset.id,agent_id:agent.id,decided_at:now()});return r;
 }
 return r;
}
if(area==='agents'){if(!key)return list(agents,p);if(action==='revoke')return mutate(agents,key,'PATCH',{status:'REVOKED',revoked_at:now()});}
 const arr=area==='users'?users:area==='incidents'?incidents:area==='tasks'?tasks:area==='alerts'?alerts:null;
 if(arr){
 if(!key)return method==='POST'?mutate(arr,'',method,data,area==='incidents'?{status:'OPEN',reported_at:now(),reported_by:'u1'}:area==='tasks'?{status:'PENDING'}:{is_active:true}):list(arr,p);
 const x=arr.find(x=>x.id===key);if(!x)throw Error('Demo record not found');
 if(action){const status=({resolve:'RESOLVED',complete:'COMPLETED',acknowledge:'ACKNOWLEDGED',dismiss:'DISMISSED'} as any)[action];return mutate(arr,key,'PATCH',{...data,status})}
 return method==='PATCH'?mutate(arr,key,method,data):x;
 }
 return {};
}
