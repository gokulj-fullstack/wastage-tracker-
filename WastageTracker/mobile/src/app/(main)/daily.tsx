import { useState, useRef, useCallback, useEffect } from "react";
import { View, Text, Platform, Pressable, Share, StyleSheet } from "react-native";
import { Redirect, router, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useQueryClient } from "@tanstack/react-query";
import * as Crypto from "expo-crypto";
import * as DocumentPicker from "expo-document-picker";
import * as FileSystem from "expo-file-system/legacy";
import { useSync } from "@/features/offline/SyncProvider";
import { useAuth } from "@/features/auth/AuthProvider";
import { Page, Card, Heading, Muted, Chips, SectionNav, Loading, LinkText, rupee, errorMessage, confirmAction, todayISO } from "@/components/Toolkit";
import { Button } from "@/components/Button";
import { Field } from "@/components/Field";
import { Notice } from "@/components/Notice";
import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { BulkLabelPrint } from "@/components/BulkLabelPrint";
import { colors } from "@/theme/tokens";
import { downloadLabelsPdf, shareCsv } from "@/features/retail/print";
import type { Product, Device } from "@/features/retail/types";
type DailyRow={item_id:number;name:string;unit:string;opening:string;purchased:string;sold:string;wastage:string;returns:string;adjustments:string;expected:string;value:string;physical?:string;difference?:string;reason?:string};
type CashDrawer={opening_cash:string;cash_sales:string;upi_sales:string;card_bank_sales:string;cash_purchases:string;upi_purchases:string;cash_expenses:string;upi_expenses:string;expected_cash:string;actual_cash:string|null;cash_difference:string|null;cash_note?:string};
type Day={day:number|null;date:string;status:"open"|"closed";rows:DailyRow[];digest:string;totals:Record<string,string>;missing_devices:{id:number;name:string}[];financials:Record<string,string>;cash_drawer?:CashDrawer;closing_stock?:Record<string,{quantity:string;value:string}>;audit?:{action:string;reason:string;created_at:string}[]};
type SalesRow={code:string;name:string|null;item_id:number|null;sold_quantity:string;sales_revenue:string;returned_quantity:string;refund:string;restocked_quantity:string;stock:string;expected:string;warning:string};
type SalesPreview={id:string;device_id:number;date:string;status:string;preview_digest:string;rows:SalesRow[];errors:string[];sales:string;refund:string;discount:string};
type SalesSummary={id:string;device_id:number;day__date:string;status:string;reason:string};
type Batch={id:number;item_id:number;item__name_en:string;acquired:string;expiry:string|null;source:string;remaining:string;cost:string};
type DaySummary={id:number;date:string;status:string};
type ScheduledPriceRow={id:number;item_id:number;item_name:string;unit:string;effective_date:string;effective_time?:string;cost_price:string|null;regular_price:string|null;selling_price:string};
function offsetISO(days:number){
 const d=new Date();
 d.setDate(d.getDate()+days);
 return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
}
const TIME_PRESETS=[
 {value:"06:00",label:"6:00 AM"},
 {value:"07:00",label:"7:00 AM"},
 {value:"08:00",label:"8:00 AM"},
 {value:"09:00",label:"9:00 AM"},
 {value:"12:00",label:"12:00 PM"},
 {value:"18:00",label:"6:00 PM"},
 {value:"21:00",label:"9:00 PM"},
];
type Step="overview"|"prices"|"sales"|"batches"|"close"|"history";
const steps:{value:Step;label:string}[]=[{value:"overview",label:"Today"},{value:"prices",label:"Prices"},{value:"sales",label:"Billing Sync"},{value:"close",label:"Close Day"}];
export default function Daily(){
 const {state,api}=useAuth(),qc=useQueryClient();
 const {pending:offlinePending,syncing}=useSync();
 const params=useLocalSearchParams<{step?:Step}>();
 const owner=state.status==="ready"&&state.user.role==="owner",uid=state.status==="ready"?state.user.id:undefined;
 const [step,setStep]=useState<Step>(steps.some(s=>s.value===params.step)?params.step!:"overview"),[day,setDay]=useState<Day|null>(null),[products,setProducts]=useState<Product[]>([]),[devices,setDevices]=useState<Device[]>([]),[reports,setReports]=useState<SalesSummary[]>([]),[batches,setBatches]=useState<Batch[]>([]),[history,setHistory]=useState<DaySummary[]>([]),[historic,setHistoric]=useState<Day|null>(null);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[message,setMessage]=useState(""),[search,setSearch]=useState(""),[limit,setLimit]=useState(20);
 const [openingCashInput,setOpeningCashInput]=useState(""),[actualCash,setActualCash]=useState(""),[cashNote,setCashNote]=useState("");
 const [showQuickSpend,setShowQuickSpend]=useState(false),[spendDesc,setSpendDesc]=useState(""),[spendAmt,setSpendAmt]=useState(""),[spendMethod,setSpendMethod]=useState<"cash"|"upi">("cash");
 const spendUuid=useRef<string|null>(null);
 const [prices,setPrices]=useState<Record<number,string>>({}),[regularPrices,setRegularPrices]=useState<Record<number,string>>({}),[costPrices,setCostPrices]=useState<Record<number,string>>({}),[scheduleMode,setScheduleMode]=useState<"today"|"future">("today"),[effectiveDate,setEffectiveDate]=useState(offsetISO(1)),[effectiveTime,setEffectiveTime]=useState("06:00"),[showScheduled,setShowScheduled]=useState(true),[scheduledPrices,setScheduledPrices]=useState<ScheduledPriceRow[]>([]),[showLabels,setShowLabels]=useState(false),[showCloseStock,setShowCloseStock]=useState(false),[skip,setSkip]=useState(""),[reopen,setReopen]=useState("");
 const [device,setDevice]=useState(""),[csv,setCsv]=useState(""),[preview,setPreview]=useState<SalesPreview|null>(null),[reject,setReject]=useState(""),[plu,setPlu]=useState(""),[mappingItem,setMappingItem]=useState(""),[batchExpiry,setBatchExpiry]=useState<Record<number,string>>({});
 const pending=useRef(false);
 const digestRef=useRef<string|null>(null), priceBase=useRef<Record<number,string>>({});
 const [loaded,setLoaded]=useState(false),[fresh,setFresh]=useState(false),[saleTab,setSaleTab]=useState("import"),[paste,setPaste]=useState(false);
 useEffect(()=>{if(params.step&&steps.some(s=>s.value===params.step)){setStep(params.step);setSearch("");setLimit(20);}},[params.step]);
 const call=<T,>(path:string,body?:object,method:"POST"|"PATCH"="POST")=>api<T>("/retail/"+path,body?{body,method}:undefined,uid);
 async function run(fn:()=>Promise<void>,ok?:string){
   if(pending.current)return;pending.current=true;setBusy(true);setError("");setMessage("");
   try{await fn();if(ok)setMessage(ok);}catch(e){setError(errorMessage(e));}finally{pending.current=false;setBusy(false);}
 }
 async function refresh(){
   setFresh(false);
   const [d,p,sp]=await Promise.all([call<Day>("day/"),api<Product[]>("/items/",undefined,uid),call<ScheduledPriceRow[]>("scheduled-prices/")]);
   const nextDigest=d.day==null?null:String(d.day)+":"+d.digest;
   if(digestRef.current!==null&&digestRef.current!==nextDigest){
      setSkip("");setMessage("Stock updated for today — closing figures refreshed automatically.");
   }
   digestRef.current=nextDigest;
   setDay(d);if(d.cash_drawer)setOpeningCashInput(d.cash_drawer.opening_cash);setProducts(p);setScheduledPrices(sp);setLoaded(true);setFresh(true);
   void Promise.all([call<SalesSummary[]>("sales-reports/"),call<Batch[]>("batches/"),call<DaySummary[]>("days/"),call<{results:Device[]}>("devices/?page=1&page_size=100")])
    .then(([r,b,h,devRes])=>{
     setReports(r);setBatches(b);setHistory(h);setDevices(devRes.results);
     if(!device){const firstEnabled=devRes.results.find(x=>x.sales_enabled);if(firstEnabled)setDevice(String(firstEnabled.id));}
    }).catch(()=>{});
 }
 useFocusEffect(useCallback(()=>{
  if(owner)void run(refresh);
  return ()=>{setStep("overview");setSearch("");setError("");setMessage("");router.setParams({step:undefined});};
 },[owner,uid]));
 if(!owner)return <Redirect href="/add"/>;
 const selected=day?.day!=null,open=selected&&day?.status==="open";
 const filtered=products.filter(p=>[p.name_en,p.code,p.barcode].some(x=>String(x??"").toLowerCase().includes(search.toLowerCase())));
 const rows=day?.rows??[];
 const dirty=products.filter(p=>{
  const discChanged=prices[p.id]!==undefined&&Number(prices[p.id])!==Number(priceBase.current[p.id]??p.selling_price);
  const regVal=Number(p.regular_price??0)>0?String(p.regular_price):p.selling_price;
  const regChanged=regularPrices[p.id]!==undefined&&Number(regularPrices[p.id])!==Number(regVal);
  const costChanged=costPrices[p.id]!==undefined&&Number(costPrices[p.id])!==Number(p.cost_price);
  return discChanged||regChanged||costChanged;
 });
 const priceConflict=dirty.some(p=>priceBase.current[p.id]!==undefined&&Number(priceBase.current[p.id])!==Number(p.selling_price));
 const closeRows=rows.filter(r=>r.name.toLowerCase().includes(search.toLowerCase()));
 const btn=(title:string,fn:()=>Promise<void>,ok?:string,disabled=false)=><Button title={title} busy={busy} disabled={disabled} onPress={()=>void run(fn,ok)}/>;
 const navigate=(s:Step)=>{setStep(s);router.setParams({step:s});setSearch("");setLimit(20);setError("");setMessage("");};
 const showPreview=async(id:string)=>{const r=await call<SalesPreview>(`sales-reports/${id}/`);setPreview(r);setDevice(String(r.device_id));setReject("");setSaleTab("review");};
 const salesList=reports.filter(r=>!selected||r.day__date===day?.date);
 async function finishSalesUpload(staged:SalesPreview){
   if(staged.status==="staged"&&!staged.errors.length){
    const applied=await call<SalesPreview>(`sales-reports/${staged.id}/`,{preview_digest:staged.preview_digest});
    setPreview(applied);setCsv("");setSaleTab("review");await refresh();void qc.invalidateQueries();
    setMessage(`Sales uploaded & stock updated automatically (${applied.rows.length} item(s)). Tap Undo below anytime to reverse.`);
    return;
   }
   setPreview(staged);setCsv("");setSaleTab("review");await refresh();
 }
 async function importFile(){
   if(!device||!open||!day)throw new Error("Open the business day and select a sales-enabled counter.");
   const result=await DocumentPicker.getDocumentAsync({type:["text/csv","text/comma-separated-values","application/vnd.ms-excel","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","text/plain","*/*"],copyToCacheDirectory:true});
   if(result.canceled)return;
   const asset=result.assets[0];
   const fileName=asset.name||"sales.csv";
   const isCsv=fileName.toLowerCase().endsWith(".csv")||String(asset.mimeType||"").toLowerCase().includes("csv");
   let staged:SalesPreview|null=null;
   if(Platform.OS!=="web"&&isCsv){
    try{
     const text=await FileSystem.readAsStringAsync(asset.uri);
     staged=await call<SalesPreview>(`devices/${device}/sales-report/`,{date:day.date,csv:text});
    }catch{}
   }
   if(!staged){
    const form=new FormData();form.append("date",day.date);
    if(Platform.OS==="web"){
     form.append("file",asset.file??await(await fetch(asset.uri)).blob(),fileName);
    }else{
     const mime=asset.mimeType||(fileName.toLowerCase().endsWith(".xlsx")?"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":"text/csv");
     form.append("file",{uri:asset.uri,name:fileName,type:mime} as unknown as Blob);
    }
    staged=await call<SalesPreview>(`devices/${device}/sales-report/`,form);
   }
   await finishSalesUpload(staged);
 }
 if(!loaded)return <Page title="Daily" back>{busy?<Loading/>:error?<><Notice message={error}/><Button title="Retry loading" onPress={()=>void run(refresh)}/></>:<Loading/>}</Page>;
 return <Page title="Daily" back right={<LinkText onPress={()=>void run(refresh)}>{busy?"Syncing...":"Refresh"}</LinkText>}>
 <SectionNav value={step} onChange={v=>navigate(v as Step)} options={steps}/>
 <Card><View style={s.titleRow}><View style={{flex:1}}><Muted>Date</Muted><Heading>{selected?day?.date:todayISO()}</Heading></View><Muted>{open?"Open & Active":selected&&day?.status==="closed"?"Closed today":"Starting…"}</Muted></View>
 {!open&&!(selected&&day?.date===todayISO()&&day.status==="closed")&&<>
  <Field label="Opening cash in drawer (₹, optional)" value={openingCashInput} onChangeText={setOpeningCashInput} keyboardType="decimal-pad" placeholder="0.00"/>
  {btn("Start today",async()=>{
   const oc=openingCashInput.trim();
   if(oc&&(!Number.isFinite(Number(oc))||Number(oc)<0))throw new Error("Enter opening cash 0 or more.");
   setDay(await call<Day>("day/",oc?{opening_cash:oc}:{}));setActualCash("");setCashNote("");await refresh();
  },"Today is ready!",!fresh||!!selected&&day?.date===todayISO()&&day.status==="closed")}
 </>}
 </Card>
 {!!error&&<Notice message={error}/>}
 {!!message&&<Card><Muted>{message}</Muted></Card>}
 {!!busy && <Muted>Saving…</Muted>}
 {step==="overview"&&<>
 <Card><Heading>Today&apos;s quick actions</Heading>
 {([{label:"Set today's prices",detail:"Update regular & discount prices",onPress:()=>navigate("prices")},{label:"Sync billing machine (EOD)",detail:"Deduct today's sold stock from your billing PC",onPress:()=>navigate("sales")},{label:"Add waste",detail:"Note any spoiled items",onPress:()=>router.navigate("/add")},{label:"Close day",detail:"Carry forward calculated stock & cash box",onPress:()=>navigate("close")}]).map((item,i)=><Pressable key={item.label} style={s.flow} accessibilityRole="button" onPress={item.onPress}><View style={s.step}><Text style={s.stepText}>{i+1}</Text></View><View style={{flex:1,gap:3}}><Heading>{item.label}</Heading><Muted>{item.detail}</Muted></View><Text style={{color:colors.primary,fontSize:22}}>›</Text></Pressable>)}
 </Card>
 {!!selected && <><Card><Heading>Today&apos;s summary</Heading><View style={s.grid}><View style={s.tile}><Muted>Sales</Muted><Heading>{rupee(day?.financials?.net_sales??0)}</Heading></View><View style={s.tile}><Muted>Profit</Muted><Heading>{rupee(day?.financials?.gross_profit??0)}</Heading></View><View style={s.tile}><Muted>Waste</Muted><Heading>{rupee(day?.financials?.wastage_cost??0)}</Heading></View><View style={s.tile}><Muted>Net estimate</Muted><Heading>{rupee(day?.financials?.operating_estimate_after_variance??day?.financials?.operating_estimate??0)}</Heading></View></View></Card>
 {!!day?.cash_drawer && <Card>
  <Heading>Cash &amp; UPI drawer</Heading>
  <View style={s.grid}>
   <View style={s.tile}><Muted>Opening cash</Muted><Heading>{rupee(day.cash_drawer.opening_cash)}</Heading></View>
   <View style={s.tile}><Muted>Cash sales</Muted><Heading>{rupee(day.cash_drawer.cash_sales)}</Heading></View>
   <View style={s.tile}><Muted>UPI &amp; Card</Muted><Heading>{rupee(Number(day.cash_drawer.upi_sales)+Number(day.cash_drawer.card_bank_sales))}</Heading></View>
   <View style={s.tile}><Muted>Expected cash</Muted><Heading>{rupee(day.cash_drawer.expected_cash)}</Heading></View>
  </View>
  <Muted>Cash paid out: Spend {rupee(day.cash_drawer.cash_expenses)} · Purchases {rupee(day.cash_drawer.cash_purchases)}</Muted>
  {open && <>
   <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
    <View style={{flex:1}}><Field label="Edit opening cash (₹)" value={openingCashInput} onChangeText={setOpeningCashInput} keyboardType="decimal-pad"/></View>
    <View style={{minWidth:88,flexShrink:0}}><Button title="Save" variant="secondary" busy={busy} onPress={()=>void run(async()=>{
     const oc=openingCashInput.trim();
     if(!oc||!Number.isFinite(Number(oc))||Number(oc)<0)throw new Error("Enter opening cash 0 or more.");
     setDay(await call<Day>("day/",{opening_cash:oc},"PATCH"));await refresh();
    },"Opening cash updated.")}/></View>
   </View>
   <Button title={showQuickSpend?"Hide quick spend":"+ Quick cash / UPI spend"} variant="secondary" onPress={()=>{if(!showQuickSpend)spendUuid.current=Crypto.randomUUID();setShowQuickSpend(x=>!x);}}/>
   {showQuickSpend && <View style={{gap:8,paddingTop:4}}>
    <Field label="What did you pay for? (e.g. Auto, Ice, Tea)" value={spendDesc} onChangeText={setSpendDesc}/>
    <Field label="Spend amount (₹)" value={spendAmt} onChangeText={setSpendAmt} keyboardType="decimal-pad"/>
    <Chips value={spendMethod} onChange={v=>setSpendMethod(v as "cash"|"upi")} options={[{value:"cash",label:"Cash Drawer"},{value:"upi",label:"UPI / GPay"}]}/>
    <Button title="Save spend" busy={busy} onPress={()=>void run(async()=>{
     if(!spendDesc.trim())throw new Error("Enter what you paid for.");
     const n=Number(spendAmt);
     if(!Number.isFinite(n)||n<=0)throw new Error("Enter amount greater than 0.");
     if(!spendUuid.current)spendUuid.current=Crypto.randomUUID();
     await call("expenses/",{id:spendUuid.current,description:spendDesc.trim(),amount:spendAmt.trim(),method:spendMethod});
     spendUuid.current=null;setSpendDesc("");setSpendAmt("");setShowQuickSpend(false);
     await refresh();void qc.invalidateQueries();
    },"Spend saved and drawer updated!")}/>
   </View>}
  </>}
 </Card>}
 <Card><Heading>{rows.length} items tracked today</Heading><View style={{flexDirection:"row",gap:8}}><View style={{flex:1}}><Button title="Expiry dates" variant="secondary" onPress={()=>navigate("batches")}/></View><View style={{flex:1}}><Button title="Past days" variant="secondary" onPress={()=>navigate("history")}/></View></View></Card></>}
 </>}
 {step==="prices"&&(()=>{
  const badPrice=dirty.some(p=>{const disc=prices[p.id]??p.selling_price;const reg=regularPrices[p.id]??(Number(p.regular_price??0)>0?String(p.regular_price):p.selling_price);const cost=costPrices[p.id]??p.cost_price;return !String(disc).trim()||!Number.isFinite(Number(disc))||Number(disc)<0||!String(reg).trim()||!Number.isFinite(Number(reg))||Number(reg)<0||!String(cost).trim()||!Number.isFinite(Number(cost))||Number(cost)<0;});
  const saveAction=()=>{
   if(scheduleMode==="future"){
    if(!/^\d{4}-\d{2}-\d{2}$/.test(effectiveDate)||effectiveDate<todayISO()){
     throw new Error("Pick today or a future date (YYYY-MM-DD).");
    }
    if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(effectiveTime)){
     throw new Error("Enter a valid time in HH:MM (e.g. 06:00 or 18:30).");
    }
   }
   return call<{changed:number;scheduled?:number;effective_date?:string;effective_time?:string;queued_jobs:string[]}>("bulk-prices/",{
    ...(scheduleMode==="future"?{effective_date:effectiveDate,effective_time:effectiveTime}:{}),
    rows:dirty.map(p=>{
     const curReg=Number(p.regular_price??0)>0?String(p.regular_price):p.selling_price;
     const nextReg=regularPrices[p.id]??curReg;
     const nextDisc=prices[p.id]??p.selling_price;
     const nextCost=costPrices[p.id]??p.cost_price;
     return {item_id:p.id,expected:priceBase.current[p.id]??p.selling_price,price:nextDisc,regular_price:nextReg,cost_price:nextCost};
    }),
    queue_sync:true,
   }).then(async r=>{
    priceBase.current={};setPrices({});setRegularPrices({});setCostPrices({});
    await refresh();void qc.invalidateQueries();
    setMessage(r.scheduled?`Scheduled ${r.scheduled} item(s) for ${r.effective_date} at ${r.effective_time??effectiveTime}!`:`${r.changed} price(s) updated in stock, labels & reports!`);
   });
  };
  return <>
  <Card>
   <Heading>Price updates</Heading>
   <Muted>Change today&apos;s market prices immediately or schedule tomorrow&apos;s opening rates.</Muted>
   <SectionNav value={scheduleMode} onChange={v=>{setScheduleMode(v as "today"|"future");if(v==="future"&&effectiveDate<todayISO())setEffectiveDate(offsetISO(1));}} options={[{value:"today",label:"Update Now"},{value:"future",label:"Schedule Date & Time"}]}/>
   {scheduleMode==="future"&&<>
    <Muted>Pick date</Muted>
    <Chips value={effectiveDate} onChange={setEffectiveDate} options={[{value:offsetISO(0),label:`Today (${offsetISO(0)})`},{value:offsetISO(1),label:`Tomorrow (${offsetISO(1)})`},{value:offsetISO(2),label:`In 2 days (${offsetISO(2)})`}]}/>
    <Muted>Pick time (24h or preset)</Muted>
    <Chips value={effectiveTime} onChange={setEffectiveTime} options={TIME_PRESETS}/>
    <View style={{flexDirection:"row",gap:8}}>
     <View style={{flex:1}}><Field label="Date (YYYY-MM-DD)" value={effectiveDate} onChangeText={setEffectiveDate} placeholder={offsetISO(1)}/></View>
     <View style={{flex:1}}><Field label="Time (HH:MM)" value={effectiveTime} onChangeText={setEffectiveTime} placeholder="06:00"/></View>
    </View>
   </>}
   {scheduleMode==="today"&&!!priceConflict && <Notice message="A price changed on another phone. Tap Reset and check again."/>}
   <View style={{flexDirection:"row",gap:8,alignItems:"center"}}>
    <View style={{flex:1}}>
     {btn(scheduleMode==="future"?`Schedule (${dirty.length})`:`Save now (${dirty.length})`,saveAction,undefined,!fresh||(scheduleMode==="today"&&(!open||priceConflict))||!dirty.length||badPrice)}
    </View>
    <View style={{flex:1}}>
     <Button title="Print Labels" variant="secondary" onPress={()=>setShowLabels(true)}/>
    </View>
   </View>
   <View style={{flexDirection:"row",gap:8,alignItems:"center"}}>
    <View style={{flex:1}}>
     <Button title="Share Rate List" variant="secondary" busy={busy} onPress={()=>void run(async()=>{
      const rb=await call<{count:number;whatsapp_text:string}>("rate-board/");
      if(!rb.count)throw new Error("Set prices > ₹0 for at least one product first.");
      await Share.share({message:rb.whatsapp_text});
     })}/>
    </View>
    <View style={{flex:1}}>
     <Button title="Print Rate Board" variant="secondary" busy={busy} onPress={()=>void run(async()=>{
      const rb=await call<{count:number;html:string;date:string}>("rate-board/");
      if(!rb.count)throw new Error("Set prices > ₹0 for at least one product first.");
      await downloadLabelsPdf(rb.html,`rate-board-${rb.date}.pdf`);
     })}/>
    </View>
   </View>
   {(Object.keys(prices).length>0||Object.keys(regularPrices).length>0||Object.keys(costPrices).length>0)&&<Button title="Reset edits" variant="secondary" onPress={()=>{priceBase.current={};setPrices({});setRegularPrices({});setCostPrices({});}}/>}
  </Card>

  {scheduledPrices.length>0 && <Card>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}>
    <Heading>Scheduled ({scheduledPrices.length})</Heading>
    <Button title={showScheduled?"Hide":"Show"} variant="secondary" onPress={()=>setShowScheduled(x=>!x)}/>
   </View>
   {showScheduled && scheduledPrices.map(sp=>{const prod=products.find(x=>x.id===sp.item_id);return <View key={sp.id} style={s.reportRow}>
    <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
     <ProductIcon name={sp.item_name} category={prod?.category??"vegetable"} iconKey={prod?.icon_key} photoUrl={prod?.photo_url} size={34}/>
     <View style={{flex:1}}>
      <Heading>{sp.item_name}</Heading>
      <Muted>{sp.effective_date} at {sp.effective_time??"00:00"}</Muted>
      <Muted>{sp.cost_price!==null?`Buy ${rupee(sp.cost_price)} · `:""}{sp.regular_price!==null?`Reg ${rupee(sp.regular_price)} · `:""}Sell {rupee(sp.selling_price)}/{sp.unit}</Muted>
     </View>
     <Button title="Cancel" variant="secondary" onPress={()=>void run(async()=>{await api(`/retail/scheduled-prices/${sp.id}/`,{method:"DELETE"},uid);await refresh();},"Scheduled price cancelled.")}/>
    </View>
   </View>;})}
  </Card>}

  <Card>
   <Heading>Edit item prices ({filtered.length})</Heading>
   <Muted>Type new rates in any row, then tap Save now above. MRP / Reg shows crossed out on shelf price tags.</Muted>
   <Field label="Search item" value={search} placeholder="Type name..." onChangeText={setSearch}/>
   {filtered.slice(0,limit).map(p=>{
    const curReg=Number(p.regular_price??0)>0?String(p.regular_price):p.selling_price;
    const costShown=costPrices[p.id]??p.cost_price;
    const regShown=regularPrices[p.id]??curReg;
    const discShown=prices[p.id]??p.selling_price;
    return <View key={p.id} style={s.compactPriceRow}>
     <View style={{flexDirection:"row",alignItems:"center",gap:8}}>
      <ProductIcon name={p.name_en} category={p.category} iconKey={p.icon_key} photoUrl={p.photo_url} size={32}/>
      <View style={{flex:1}}>
       <Heading>{p.name_en} ({p.unit})</Heading>
       <Muted>Now: Buy {rupee(p.cost_price)} · MRP {rupee(curReg)} · Sell {rupee(p.selling_price)}</Muted>
      </View>
     </View>
     <View style={{flexDirection:"row",gap:6}}>
      <View style={{flex:1}}><Field label="Buy cost ₹" value={costShown} keyboardType="decimal-pad" onChangeText={v=>setCostPrices(x=>({...x,[p.id]:v}))}/></View>
      <View style={{flex:1}}><Field label="MRP / Reg ₹" value={regShown} keyboardType="decimal-pad" onChangeText={v=>setRegularPrices(x=>({...x,[p.id]:v}))}/></View>
      <View style={{flex:1}}><Field label="Sell ₹" value={discShown} keyboardType="decimal-pad" onChangeText={v=>{if(priceBase.current[p.id]===undefined)priceBase.current[p.id]=p.selling_price;setPrices(x=>({...x,[p.id]:v}));}}/></View>
     </View>
    </View>;
   })}
   {filtered.length>limit&&<Button title="Show more items" variant="secondary" onPress={()=>setLimit(x=>x+30)}/>}
  </Card>
  </>;
 })()}
 {step==="sales"&&<>
 <Card>
  <Heading>End-of-Day Stock Sync from Billing Machine</Heading>
  <Muted>Upload your billing machine&apos;s end-of-day sales summary (CSV/Excel) or connect a PC sync agent to automatically reduce stock at day end. Direct connector integration for your specific billing software will be implemented in the future once its export format is known.</Muted>
 </Card>
 <SectionNav value={saleTab} onChange={setSaleTab} options={[{value:"import",label:"Upload EOD File"},{value:"review",label:"Review & Apply"},{value:"settings",label:"Counters"}]}/>
 {saleTab==="settings"&&<Card><Heading>Billing machines</Heading><Muted>Turn on machines that send daily sales files.</Muted>{devices.map(d=><View key={d.id} style={{gap:6}}><Heading>{d.name}</Heading><Muted>{d.sales_enabled?"On for daily sales":"Off"}</Muted>{btn(d.sales_enabled?"Turn off":"Turn on",async()=>{await call(`devices/${d.id}/`,{sales_enabled:!d.sales_enabled},"PATCH");await refresh();})}</View>)}<Button title="Manage billing machines in Stock → Sell" variant="secondary" onPress={()=>router.push({pathname:"/retail",params:{section:"Sales"}})}/></Card>}
 {saleTab==="import"&&<Card><Heading>Add today&apos;s sales file</Heading><Chips value={device} onChange={v=>{setDevice(v);setPreview(null);}} options={devices.filter(d=>d.sales_enabled).map(d=>({value:String(d.id),label:d.name}))}/><Muted>Pick your billing machine, then choose the sales file (Excel or CSV).</Muted>
 {btn("Pick sales file",importFile,undefined,!fresh||!open||!device)}
 {(!open||!device)&&<Muted>{!open?"Tap \"Start today's calculations\" at the top first.":"Add or pick a billing machine first (tap Counters tab or go to Stock → Sell)."}</Muted>}
 <Button title={paste?"Hide text box":"Paste sales text instead"} variant="secondary" onPress={()=>setPaste(x=>!x)}/>{!!paste && <><Field label="Paste sales here" multiline value={csv} onChangeText={setCsv} placeholder="code,sold_quantity,sales_revenue"/>
 {btn("Upload & Update Stock",async()=>{if(!day) return;await finishSalesUpload(await call<SalesPreview>(`devices/${device}/sales-report/`,{date:day.date,csv}));},undefined,!fresh||!open||!device||!csv.trim())}</>}
 {!devices.some(d=>d.sales_enabled)&&<Muted>No billing machine is turned on yet. Open Counters tab first.</Muted>}</Card>}
 {(saleTab==="settings"||(saleTab==="review"&&preview?.status==="staged"&&preview.errors.length>0))&&<Card><Heading>Match item code</Heading><Muted>Link a machine code to an item in your shop.</Muted><Field label="Machine code" value={plu} onChangeText={setPlu}/><Field label="Find item" value={search} onChangeText={setSearch}/><Chips value={mappingItem} onChange={setMappingItem} options={filtered.slice(0,12).map(p=>({value:String(p.id),label:p.name_en}))}/>
 {btn("Save link",async()=>{await call(`devices/${device}/mapping/`,{plu,item_id:Number(mappingItem)});setPlu("");if(preview&&String(preview.device_id)===device)await showPreview(preview.id);},"Saved!",!device||!plu.trim()||!mappingItem)}
 </Card>}
 {saleTab==="review"&&<><Heading>Saved sales files</Heading>{salesList.length===0&&<Muted>No sales file added today yet.</Muted>}{salesList.map(r=><Card key={r.id}><Heading>{devices.find(d=>d.id===r.device_id)?.name??`Counter ${r.device_id}`}</Heading><Muted>{r.day__date} · {r.status==="applied"?"Saved to stock":r.status==="voided"?"Undone (stock restored)":r.status}</Muted><View style={{flexDirection:"row",gap:8}}><View style={{flex:1}}><Button title="Open" variant="secondary" onPress={()=>void run(()=>showPreview(r.id))}/></View>{r.status==="applied"&&open&&r.day__date===day?.date&&<View style={{flex:1}}><Button title="Undo" variant="secondary" busy={busy} onPress={()=>confirmAction("Undo this sales upload?","Stock deducted by this file will be restored cleanly.","Yes, Undo",()=>void run(async()=>{await call(`sales-reports/${r.id}/void/`,{reason:"Undone by owner"});setPreview(null);await refresh();void qc.invalidateQueries();},"Sales upload undone and stock restored!"),true)}/></View>}</View></Card>)}
 {!!preview && <Card><Heading>Sales · {preview.status==="applied"?"Saved to stock":preview.status==="voided"?"Undone":preview.status}</Heading><Muted>{preview.date} · Total {rupee(preview.sales)} · Refund {rupee(preview.refund)}</Muted>{preview.errors.map((e,i)=><Notice key={i} message={e}/>)}
 {preview.rows.slice(0,limit).map(r=>{const rp=products.find(p=>p.id===r.item_id||p.name_en===r.name);return <View key={r.code} style={s.reportRow}><View style={{flexDirection:"row",alignItems:"center",gap:8}}><ProductIcon name={r.name??r.code} category={rp?.category??"vegetable"} iconKey={rp?.icon_key} photoUrl={rp?.photo_url} size={30}/><View style={{flex:1,minWidth:0}}><Heading>{r.name??r.code}</Heading><Muted>Sold {r.sold_quantity} · {rupee(r.sales_revenue)} · Left {r.expected}</Muted></View></View>{!!r.warning&&<Notice message={r.warning}/>}</View>;})}
 {preview.rows.length>limit&&<Button title="Show more" variant="secondary" onPress={()=>setLimit(x=>x+50)}/>}
 {preview.status==="applied"&&open&&preview.date===day?.date&&<><Field label="Reason for undo (optional)" value={reject} onChangeText={setReject} placeholder="Undone by owner"/><Button title="Undo (Restore Stock)" variant="secondary" disabled={busy} onPress={()=>confirmAction("Undo this sales upload?","Its stock deductions and sales totals will be reversed.","Yes, Undo",()=>void run(async()=>{await call(`sales-reports/${preview.id}/void/`,{reason:reject.trim()||"Undone by owner"});setPreview(null);setReject("");await refresh();void qc.invalidateQueries();},"Sales upload undone and stock restored!"),true)}/></>}
 {preview.status==="staged"&&<>{btn("Save sales to shop",async()=>{setPreview(await call<SalesPreview>(`sales-reports/${preview.id}/`,{preview_digest:preview.preview_digest}));await refresh();void qc.invalidateQueries();},"Sales saved! Stock updated.",!fresh||!open||preview.date!==day?.date||!!preview.errors.length)}
 <Field label="Why reject?" value={reject} onChangeText={setReject}/>{btn("Reject",async()=>{await call(`sales-reports/${preview.id}/reject/`,{reason:reject});setPreview(null);setReject("");await refresh();},"Rejected.",!reject.trim())}</>}
 </Card>}</>}
 </>}
 {step==="batches"&&<><Card><Heading>Expiry & batches</Heading><Muted>Check which stock should be sold first.</Muted><Field label="Find item" value={search} onChangeText={setSearch}/></Card>
 {batches.filter(b=>b.item__name_en.toLowerCase().includes(search.toLowerCase())).slice(0,limit).map(b=>{const bp=products.find(p=>p.id===b.item_id);return <Card key={b.id}><View style={{flexDirection:"row",alignItems:"center",gap:10}}><ProductIcon name={b.item__name_en} category={bp?.category??"vegetable"} iconKey={bp?.icon_key} photoUrl={bp?.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{b.item__name_en} · {b.remaining}</Heading><Muted>Got {b.acquired} · Cost {rupee(b.cost)}</Muted></View></View>{b.expiry&&b.expiry<=todayISO()&&<Notice message="Check freshness — expiry date reached!"/>}<Field label="Expiry date (YYYY-MM-DD)" value={batchExpiry[b.id]??b.expiry??""} onChangeText={v=>setBatchExpiry(x=>({...x,[b.id]:v}))}/>{btn("Save date",async()=>{await call("batches/",{id:b.id,expiry:batchExpiry[b.id]||null},"PATCH");await refresh();},"Date saved.",batchExpiry[b.id]===undefined)}</Card>;})}
 {batches.length>limit&&<Button title="Show more" variant="secondary" onPress={()=>setLimit(x=>x+30)}/>}</>}
 {step==="close"&&<>
 <Card><Heading>Close today&apos;s day</Heading><Muted>Closing stock is calculated automatically from opening stock + purchases − CSV/Excel sales − waste ({rows.length} item(s) tracked). No manual counting needed.</Muted>
 {!!open && <>
  {!!offlinePending.length&&<Notice message="Upload saved items in More before closing."/>}
  <Button title={showCloseStock?`Hide calculated closing stock (${rows.length})`:`View calculated closing stock (${rows.length})`} variant="secondary" onPress={()=>setShowCloseStock(v=>!v)}/>
  {showCloseStock && <>
   <Field label="Find item" value={search} placeholder="Search item name..." onChangeText={v=>{setSearch(v);setLimit(20);}}/>
   {closeRows.slice(0,limit).map(r=>{const cp=products.find(p=>p.id===r.item_id);return <View key={r.item_id} style={s.reportRow}>
    <View style={{flexDirection:"row",alignItems:"center",gap:8}}>
     <ProductIcon name={r.name} category={cp?.category??"vegetable"} iconKey={cp?.icon_key} photoUrl={cp?.photo_url} size={32}/>
     <View style={{flex:1,minWidth:0}}>
      <Heading>{r.name}: {r.expected} {r.unit} left</Heading>
      <Muted>Open {r.opening} · +Buy {r.purchased} · −Sold {r.sold} · −Waste {r.wastage}</Muted>
     </View>
    </View>
   </View>;})}
   {closeRows.length>limit&&<Button title="Show more items" variant="secondary" onPress={()=>setLimit(x=>x+40)}/>}
  </>}
  {!!day?.missing_devices?.length&&<>
   <Notice message={`Billing machine EOD file not uploaded yet for: ${day.missing_devices.map(d=>d.name).join(", ")}`}/>
   <Button title="Upload EOD File in Billing Sync" variant="secondary" onPress={()=>navigate("sales")}/>
   <Field label="Or note why closing without EOD file" value={skip} onChangeText={setSkip} placeholder="e.g. Zero counter sales today"/>
  </>}
  {!!day?.cash_drawer && <View style={s.cashCloseBox}>
   <Heading>Cash drawer summary</Heading>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
    <View style={{flex:1,minWidth:0}}>
     <Muted>Expected cash in drawer: {rupee(day.cash_drawer.expected_cash)}</Muted>
     <Muted>UPI &amp; Card collected: {rupee(Number(day.cash_drawer.upi_sales)+Number(day.cash_drawer.card_bank_sales))}</Muted>
    </View>
    <Button title="Matches ✓" variant="secondary" compact onPress={()=>{if(day.cash_drawer){setActualCash(day.cash_drawer.expected_cash);setCashNote("");}}}/>
   </View>
   <Field label="Actual cash counted in drawer (₹, optional)" value={actualCash} onChangeText={setActualCash} keyboardType="decimal-pad" placeholder={day.cash_drawer.expected_cash}/>
   {!!actualCash.trim() && Number.isFinite(Number(actualCash)) && (
    Number(actualCash)===Number(day.cash_drawer.expected_cash)
     ? <Muted>Cash matches expected ✓</Muted>
     : <>
        <Notice message={`Cash difference: ${Number(actualCash)-Number(day.cash_drawer.expected_cash)>=0?"+":""}${rupee(Number(actualCash)-Number(day.cash_drawer.expected_cash))}`}/>
        <Field label="Note for cash difference (optional)" value={cashNote} onChangeText={setCashNote}/>
       </>
   )}
  </View>}
  {(()=>{const badCash=!!actualCash.trim()&&(!Number.isFinite(Number(actualCash))||Number(actualCash)<0);return <Button title="Finish & close day" disabled={!fresh||!!offlinePending.length||syncing||badCash||!!(day?.missing_devices?.length&&!skip.trim())||busy} onPress={()=>confirmAction("Close today?","Calculated closing stock and cash drawer will carry forward to tomorrow.","Yes, close",()=>void run(async()=>{if(!day)return;setDay(await call<Day>(`days/${day.day}/close/`,{counts:rows.map(r=>({item_id:r.item_id,physical:r.expected,reason:""})),expected:day.digest,skip_reason:skip,...(actualCash.trim()?{actual_cash:actualCash.trim(),cash_note:cashNote}:{})}));setSkip("");setActualCash("");setCashNote("");await refresh();},"Day closed cleanly!"))}/>;})()}
 </>}
 {selected&&day?.status==="closed"&&(()=>{const shareClosing=()=>Share.share({message:`Daily Closing Summary — ${state.status==="ready"?state.user.shop_name:"My Shop"} (${day.date})\nSales: ${rupee(day.financials?.net_sales??0)}\nGross Profit: ${rupee(day.financials?.gross_profit??0)}\nWaste: ${rupee(day.financials?.wastage_cost??0)}\nExpenses: ${rupee(day.financials?.expenses??0)}${day.cash_drawer?`\nExpected Cash: ${rupee(day.cash_drawer.expected_cash)}\nCounted Cash: ${day.cash_drawer.actual_cash!==null?rupee(day.cash_drawer.actual_cash):"—"}\nUPI/Card: ${rupee(Number(day.cash_drawer.upi_sales)+Number(day.cash_drawer.card_bank_sales))}`:""}\nTracked Items: ${rows.length}`});return <><Heading>Closed · {day.date}</Heading><View style={{flexDirection:"row",gap:8}}><View style={{flex:1}}>{btn("Download today's file",async()=>{const r=await call<{csv:string}>(`days/${day.day}/export/`);await shareCsv(r.csv,day.date,"closing");})}</View><View style={{flex:1}}><Button title="Share Summary" variant="secondary" onPress={()=>{void shareClosing();}}/></View></View>{!!day.cash_drawer&&<Card><Heading>Cash &amp; UPI drawer</Heading><Muted>Expected {rupee(day.cash_drawer.expected_cash)} · Counted {day.cash_drawer.actual_cash!==null?rupee(day.cash_drawer.actual_cash):"—"}{day.cash_drawer.cash_difference!==null?` · Diff ${rupee(day.cash_drawer.cash_difference)}`:""}</Muted><Muted>UPI &amp; Card {rupee(Number(day.cash_drawer.upi_sales)+Number(day.cash_drawer.card_bank_sales))}</Muted></Card>}{rows.slice(0,limit).map(r=>{const cp=products.find(p=>p.id===r.item_id);return <View key={r.item_id} style={{flexDirection:"row",alignItems:"center",gap:8}}><ProductIcon name={r.name} category={cp?.category??"vegetable"} iconKey={cp?.icon_key} photoUrl={cp?.photo_url} size={26}/><View style={{flex:1,minWidth:0}}><Muted>{r.name}: {r.physical} {r.unit}</Muted></View></View>;})}<Field label="Why reopen today?" value={reopen} onChangeText={setReopen}/>{btn("Reopen today",async()=>{await call(`days/${day.day}/reopen/`,{reason:reopen});setReopen("");await refresh();},"Day reopened.",!reopen.trim())}</>;})()}
 </Card></>}
 {step==="history"&&<><Card><Heading>Past days</Heading>{history.map(h=><Pressable key={h.id} style={s.flow} onPress={()=>void run(async()=>setHistoric(await call<Day>(`days/${h.id}/`)))}><View style={{flex:1}}><Heading>{h.date}</Heading><Muted>{h.status}</Muted></View><Text style={{color:colors.primary}}>Open ›</Text></Pressable>)}</Card>{!!historic && <Card><Heading>{historic.date} · {historic.status}</Heading>{historic.status==="closed"&&btn("Download file",async()=>{const r=await call<{csv:string}>(`days/${historic.day}/export/`);await shareCsv(r.csv,historic.date,"closing");})}<Muted>Sales {rupee(historic.financials?.net_sales??0)} · Profit {rupee(historic.financials?.gross_profit??0)}</Muted>{historic.rows.slice(0,limit).map(r=>{const hp=products.find(p=>p.id===r.item_id);return <View key={r.item_id} style={{flexDirection:"row",alignItems:"center",gap:8}}><ProductIcon name={r.name} category={hp?.category??"vegetable"} iconKey={hp?.icon_key} photoUrl={hp?.photo_url} size={26}/><View style={{flex:1,minWidth:0}}><Muted>{r.name}: {r.opening} → {r.physical??r.expected} {r.unit}</Muted></View></View>;})}</Card>}</>}
 <BulkLabelPrint visible={showLabels} products={products} onClose={()=>setShowLabels(false)}/>
 </Page>;
}
const s=StyleSheet.create({titleRow:{flexDirection:"row",alignItems:"center",gap:10},status:{fontWeight:"800",fontSize:15},flow:{flexDirection:"row",alignItems:"center",gap:12,borderBottomColor:colors.border,borderBottomWidth:1,paddingVertical:12},step:{width:36,height:36,borderRadius:18,backgroundColor:colors.tint,alignItems:"center",justifyContent:"center"},stepText:{fontWeight:"800",color:colors.primary},grid:{flexDirection:"row",flexWrap:"wrap",gap:9},tile:{width:"47%",backgroundColor:colors.tint,padding:12,borderRadius:12,gap:5},productRow:{flexDirection:"row",gap:10,alignItems:"flex-start",borderBottomWidth:1,borderBottomColor:colors.border,paddingVertical:12},compactPriceRow:{borderBottomWidth:1,borderBottomColor:colors.border,paddingVertical:10,gap:8},reportRow:{borderBottomWidth:1,borderBottomColor:colors.border,paddingVertical:10,gap:7},cashCloseBox:{backgroundColor:colors.tint,borderRadius:12,padding:12,gap:8,borderWidth:1,borderColor:colors.border}});
