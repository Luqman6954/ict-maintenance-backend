import { demoRequest } from './demo';
const BASE=(import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/,'');
type Tokens={access_token:string;refresh_token:string;expires_in:number};
let tokens:Tokens|null=null;
let expiry=0, pending:Promise<void>|null=null;
let demo=false, invalidSession=()=>{};
export function setInvalidSession(fn:()=>void){invalidSession=fn}
export function setDemo(value:boolean){demo=value;tokens=null;expiry=0;spec=null}
export function isDemo(){return demo}
export function setTokens(value:Tokens|null){tokens=value;expiry=value?Date.now()+value.expires_in*1000:0}
export class ApiError extends Error{status:number;body:any;constructor(status:number,body:any){super(typeof body?.detail==='string'?body.detail:Array.isArray(body?.detail)?body.detail.map((x:any)=>[x.loc?.slice(1).join('.'),x.msg].filter(Boolean).join(': ')).join('; '):body?.message||('Request failed ('+status+')'));this.status=status;this.body=body}}
async function raw(path:string,method='GET',body?:any,token?:string){
  const headers:Record<string,string>={Accept:'application/json'};
  if(body!==undefined)headers['Content-Type']='application/json';
  if(token)headers.Authorization='Bearer '+token;
  let response:Response;
  try{response=await fetch(BASE+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});}
  catch{throw new Error('Could not reach the backend. Check your connection and try again.')}
  const txt=await response.text();let data:any=null;try{data=txt?JSON.parse(txt):null}catch{if(response.ok)throw new Error('Backend returned an unexpected response. Please retry shortly.');data={detail:txt.slice(0,180)}}
  if(!response.ok)throw new ApiError(response.status,data);
  return data;
}
async function refresh(){
  if(pending)return pending;
  pending=(async()=>{try{if(!tokens)throw new Error('Session ended');setTokens(await raw('/api/v1/auth/refresh','POST',{refresh_token:tokens.refresh_token}))}catch(e){setTokens(null);invalidSession();throw e}finally{pending=null}})();
  return pending;
}
export async function api(path:string,method='GET',body?:any){
  if(demo)return demoRequest(path,method,body);
  const publicRoute=path==='/api/v1/auth/login'||path==='/health'||path==='/openapi.json';
  if(!publicRoute&&tokens&&Date.now()>expiry-15000)await refresh();
  const used=tokens?.access_token;
  try{return await raw(path,method,body,publicRoute?undefined:used)}
  catch(e){if(e instanceof ApiError&&e.status===401&&!publicRoute&&tokens){if(tokens.access_token===used)await refresh();return raw(path,method,body,tokens?.access_token)}throw e}
}
export const v=(path:string)=>'/api/v1'+path;
export function query(params:Record<string,any>){const p=new URLSearchParams();Object.entries(params).forEach(([k,val])=>{if(val!==''&&val!==null&&val!==undefined)p.set(k,String(val))});return p.size?'?'+p:''}
export const rows=(d:any):any[]=>Array.isArray(d)?d:Array.isArray(d?.items)?d.items:[];
export async function login(email:string,password:string){setDemo(false);setTokens(await api(v('/auth/login'),'POST',{email,password}));try{return await api(v('/auth/me'))}catch(e){setTokens(null);throw e}}
export async function logout(){try{if(!demo&&tokens)await api(v('/auth/logout'),'POST')}finally{setTokens(null);setDemo(false)}}
let spec:any;
export async function requestFields(path:string,method='post'){
  try{spec ||= await api('/openapi.json');let s=spec.paths?.[v(path)]?.[method]?.requestBody?.content?.['application/json']?.schema;if(s?.$ref)s=spec.components.schemas[s.$ref.split('/').pop()];return Object.keys(s?.properties||{})}catch{return []}
}

export async function submitKnown(path:string,contractPath:string,method:string,body:any){
 const fields=await requestFields(contractPath,method.toLowerCase());
 return api(path,method,fields.length?Object.fromEntries(Object.entries(body).filter(([key])=>fields.includes(key))):body);
}
