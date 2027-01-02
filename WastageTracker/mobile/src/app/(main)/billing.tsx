import { Redirect,router,useFocusEffect } from "expo-router";
import { useCallback,useState,useRef } from "react";
import { Linking } from "react-native";
import { useQuery,useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useSync } from "@/features/offline/SyncProvider";
import { Page,Card,Heading,Value,Muted,Loading,errorMessage,Chips,rupee } from "@/components/Toolkit";
import { Notice } from "@/components/Notice";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
type Billing={plan_status:string;subscription:{status:string;current_period_end:string|null;plan_code:string}|null};
type Invoice={id:string;status:string;amount_minor:number;amount_paid_minor:number;currency:string;created_at:number;url:string|null};
type Invoices={subscriptions:{id:number;plan_code:string;status:string}[];subscription:number|null;invoices:Invoice[];next_offset:number|null};
export default function Billing(){
 const {state,api,refreshIdentity}=useAuth(),{scope}=useSync(),qc=useQueryClient();
 const owner=state.status==="ready"&&state.user.role==="owner";
 const [action,setAction]=useState<"cancel"|"pause"|"resume"|null>(null),[password,setPassword]=useState(""),[error,setError]=useState(""),[message,setMessage]=useState(""),[busy,setBusy]=useState(false),[sub,setSub]=useState(""),[offset,setOffset]=useState(0),[showInvoices,setShowInvoices]=useState(false);
 const lock=useRef(false);
 const query=useQuery({queryKey:[scope,"billing"],queryFn:()=>api<Billing>("/billing/"),enabled:owner,retry:false});
 const invoices=useQuery({queryKey:[scope,"membership-invoices",sub,offset],queryFn:()=>api<Invoices>("/billing/invoices/?offset="+offset+(sub?"&subscription="+sub:"")),enabled:owner&&showInvoices,retry:false});
 useFocusEffect(useCallback(()=>{if(owner)void query.refetch();},[owner,scope]));
 if(!owner)return <Redirect href="/add"/>;
 async function run(fn:()=>Promise<void>){if(lock.current)return;lock.current=true;setBusy(true);setError("");setMessage("");try{await fn();}catch(e){setError(errorMessage(e));}finally{lock.current=false;setBusy(false);}}
 async function updated(){await query.refetch();await refreshIdentity();void qc.invalidateQueries();}
 const status=query.data?.subscription?.status;
 return <Page title="Membership" back>
 {query.isPending?<Loading/>:query.isError?<><Notice message={errorMessage(query.error)}/><Button title="Retry" onPress={()=>void query.refetch()}/></>:<Card><Muted>Shop membership status</Muted><Value>{query.data?.plan_status??"Unknown"}</Value><Heading>{query.data?.subscription?.plan_code||"Membership plan"}</Heading><Muted>Current period ends: {query.data?.subscription?.current_period_end?new Date(query.data.subscription.current_period_end).toLocaleDateString("en-IN"):"Not available"}</Muted><Button title="View membership options" onPress={()=>router.push("/membership")}/><Button title="Refresh provider status" variant="secondary" busy={busy} onPress={()=>void run(async()=>{await api("/billing/refresh/",{method:"POST",body:{}});await updated();})}/></Card>}
 {status&&["active","created","authenticated","pending","halted","paused"].includes(status)?<Card><Heading>Manage subscription</Heading><Muted>Changes are processed by the payment provider. Immediate cancellation or pause may stop access and does not automatically refund previous payments.</Muted>
 {action?<><Heading>Confirm {action}</Heading><Field label="Current password" value={password} onChangeText={setPassword} password/><Button title={"Confirm "+action+" now"} busy={busy} disabled={!password} onPress={()=>void run(async()=>{const r=await api<{status:string}>("/billing/manage/",{method:"POST",body:{action,password,confirm:true}});setAction(null);setPassword("");setMessage("Provider status: "+r.status);await updated();})}/><Button title="Go back" variant="secondary" onPress={()=>{setAction(null);setPassword("");}}/></>:<>{status==="active"?<Button title="Pause membership" variant="secondary" onPress={()=>setAction("pause")}/>:null}{status==="paused"?<Button title="Resume membership" variant="secondary" onPress={()=>setAction("resume")}/>:null}<Button title="Cancel membership immediately" variant="secondary" onPress={()=>setAction("cancel")}/></>}
 <Muted>To change a payment method, contact your membership provider. No card details are collected in the app.</Muted></Card>:null}
 {message?<Notice message={message}/>:null}{error?<Notice message={error}/>:null}
 <Card><Heading>Invoice history</Heading><Button title={showInvoices?"Hide invoices":"Load invoices"} variant="secondary" onPress={()=>setShowInvoices(v=>!v)}/>{showInvoices?<>{invoices.isPending?<Loading/>:invoices.isError?<><Notice message={errorMessage(invoices.error)}/><Button title="Retry invoices" variant="secondary" onPress={()=>void invoices.refetch()}/></>:<>
 <Chips options={(invoices.data?.subscriptions??[]).map(s=>({value:String(s.id),label:(s.plan_code||"Legacy")+" · "+s.status}))} value={sub||String(invoices.data?.subscription??"")} onChange={v=>{setSub(v);setOffset(0);}}/>
 {!invoices.data?.invoices.length?<Muted>No verified invoices returned.</Muted>:invoices.data.invoices.map(i=><Card key={i.id}><Heading>{i.currency==="INR"?rupee(i.amount_minor/100):String(i.amount_minor/100)+" "+i.currency} · {i.status}</Heading><Muted>{i.created_at?new Date(i.created_at*1000).toLocaleDateString("en-IN"):"Date unavailable"} · {i.id}</Muted>{i.url?<Button title="Open provider invoice" variant="secondary" onPress={()=>void Linking.openURL(i.url!).catch(()=>setError("Could not open invoice."))}/>:null}</Card>)}
 {offset>0?<Button title="Previous invoices" variant="secondary" onPress={()=>setOffset(x=>Math.max(0,x-20))}/>:null}{invoices.data?.next_offset!=null?<Button title="Next invoices" variant="secondary" onPress={()=>setOffset(invoices.data!.next_offset!)}/>:null}</>}</>:null}</Card>
 </Page>;
}
