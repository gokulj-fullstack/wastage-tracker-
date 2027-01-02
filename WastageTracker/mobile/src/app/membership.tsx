import { Redirect,router,useFocusEffect } from "expo-router";
import { useCallback,useState,useEffect,useRef } from "react";
import { AppState,Linking,Pressable,StyleSheet,Text,View } from "react-native";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { Screen } from "@/components/Screen";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { baseUrl } from "@/lib/api";
import { colors } from "@/theme/tokens";
type Plan={code:"monthly"|"yearly";amount_minor:number;currency:string;period:string;cycles:number};
type Billing={plan_status:string;subscription:{status:string;current_period_end:string|null;plan_code:string}|null};
export default function Membership(){
 const {state,api,refreshIdentity}=useAuth(),[error,setError]=useState(""),[busy,setBusy]=useState(false),[selected,setSelected]=useState<"monthly"|"yearly"|null>(null);
 const checkoutOpened=useRef(false),refreshing=useRef(false);
 const owner=state.status==="ready"&&state.user.role==="owner";
 const scope=state.status==="ready"?state.user.id:0;
 const billing=useQuery({queryKey:[scope,"onboarding-billing"],queryFn:()=>api<Billing>("/billing/"),enabled:owner,retry:false});
 const planList=useQuery({queryKey:[scope,"membership-plans"],queryFn:()=>api<{plans:Plan[];configured:boolean;mode?:"test"|"live"|"unconfigured"}>("/billing/plans/"),enabled:owner,retry:false});
 useFocusEffect(useCallback(()=>{if(owner){void billing.refetch();void planList.refetch();}},[owner,scope]));
 useEffect(()=>{if(!owner)return;const sub=AppState.addEventListener("change",next=>{if(next==="active"&&checkoutOpened.current){checkoutOpened.current=false;void refresh();}});const link=Linking.addEventListener("url",({url})=>{if(url.startsWith("wastagetracker://membership"))void refresh();});return()=>{sub.remove();link.remove();};},[owner,scope]);
 useEffect(()=>{if(owner&&billing.data?.plan_status==="active"&&state.status==="ready"&&state.user.plan_status!=="active")void refreshIdentity().catch(()=>{});},[owner,billing.data?.plan_status]);
 if(state.status!=="ready")return <Redirect href="/"/>;
 if(!owner)return <Redirect href="/add"/>;
 const active=billing.data?.plan_status==="active";
 async function refresh(){if(refreshing.current)return;refreshing.current=true;setBusy(true);setError("");try{await api("/billing/refresh/",{method:"POST",body:{}});await billing.refetch();await refreshIdentity();}catch(e){setError(e instanceof Error?e.message:"Could not refresh membership.");}finally{refreshing.current=false;setBusy(false);}}
 async function website(){setError("");try{checkoutOpened.current=true;await Linking.openURL(baseUrl().replace(/\/api$/,"")+"/subscribe/"+(selected?"?plan="+selected:""));}catch(e){setError("Could not open the checkout website.");}}
 return <Screen><View style={s.body}>
 <Text style={s.kicker}>Wastage Tracker · Step 3 of 3</Text>
 <Text accessibilityRole="header" style={s.title}>{active?"Your membership is active":"Choose your membership"}</Text>
 {planList.data?.mode==="test" ? <Notice message="Test payment mode. Use test payment methods only."/> : null}
 <Text style={s.detail}>{state.user.shop_name} · {billing.data?.plan_status??"Checking status…"}</Text>
 <View style={s.feature}><Text style={s.featureTitle}>Everything your shop needs</Text>{["Purchases and inventory","Daily pricing and counter sales","Wastage, closing stock and reports","Shop owner and staff access"].map(t=><Text key={t} style={s.featureText}>✓  {t}</Text>)}</View>
 {!active&&<>{planList.isPending?<Text style={s.detail}>Loading membership options…</Text>:planList.isError?<Notice message="Membership prices unavailable. Retry when connected."/>:!planList.data?.plans.length?<Notice message="Membership payment is not configured yet. Contact your service provider."/>:planList.data.plans.map(p=><Pressable key={p.code} accessibilityRole="radio" accessibilityState={{selected:p.code===selected}} onPress={()=>setSelected(p.code)} style={[s.plan,p.code===selected&&{borderColor:colors.primary,borderWidth:2,backgroundColor:colors.tint}]}><Text style={s.planTitle}>{p.code===selected?"✓ ":""}{p.code==="monthly"?"Monthly membership":"Yearly membership"}</Text><Text style={s.price}>₹{(p.amount_minor/100).toLocaleString("en-IN")} / {p.code==="monthly"?"month":"year"}</Text><Text style={s.detail}>{p.cycles} scheduled billing cycles · Final terms and payment on the website.</Text></Pressable>)}<Button title="Continue to secure checkout" onPress={()=>void website()} disabled={!planList.data?.plans.some(p=>p.code===selected)&&!billing.data?.subscription}/><Text style={s.detail}>Sign in on the website with the same owner account. Return to the app after checkout. Status refreshes when the app resumes; you can also refresh manually.</Text></>}
 {error ? <Notice message={error}/> : null}<Button title="Manage subscription / invoices" variant="secondary" onPress={()=>router.push("/billing")}/><Button title="Refresh membership status" busy={busy} variant="secondary" onPress={()=>void refresh()}/><Button title={active?"Go to my shop":"Continue to shop"} variant={active?"primary":"secondary"} onPress={()=>router.replace("/dashboard")}/>
 {!active&&<Text style={s.detail}>Production shop transactions require an active membership. Local development may allow testing without payment.</Text>}
 </View></Screen>;
}
const s=StyleSheet.create({body:{gap:14},kicker:{fontSize:14,color:colors.primary,fontWeight:"700"},title:{fontSize:32,color:colors.text,fontWeight:"800",letterSpacing:-.8},detail:{color:colors.muted,lineHeight:21,fontSize:14},feature:{padding:18,borderRadius:20,backgroundColor:colors.primary,gap:8},featureTitle:{color:colors.white,fontSize:19,fontWeight:"700"},featureText:{color:"#E5F0E7",fontSize:15},plan:{backgroundColor:colors.surface,borderColor:colors.border,borderWidth:1,borderRadius:16,padding:16,gap:6},planTitle:{fontSize:18,fontWeight:"700",color:colors.text},price:{fontSize:25,fontWeight:"800",color:colors.primary}});
