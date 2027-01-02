import { useState, useRef, useEffect, useCallback } from "react";
import { Redirect, router, useLocalSearchParams, useFocusEffect } from "expo-router";
import { Modal, Pressable, View, Platform, Share } from "react-native";
import * as Crypto from "expo-crypto";
import * as DocumentPicker from "expo-document-picker";
import * as FileSystem from "expo-file-system/legacy";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/features/auth/AuthProvider";
import { useShop } from "@/features/catalogue/queries";
import { Page, Card, Heading, Muted, Chips, SectionNav, LinkText, rupee, errorMessage, todayISO, Photo, confirmAction } from "@/components/Toolkit";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { CameraCapture } from "@/components/CameraCapture";
import { BarcodeScannerModal } from "@/components/BarcodeScannerModal";
import { BulkLabelPrint } from "@/components/BulkLabelPrint";
import { PRODUCT_UNITS, isWholeUnit, tierUnitPrice } from "@/features/catalogue/types";
import { isBarcodeFirstShop, isRepackShop } from "@/features/industries/industryData";
import { ItemPicker } from "@/features/catalogue/ItemPicker";
import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { colors } from "@/theme/tokens";
import { optimizeProof } from "@/features/wastage/optimizeProof";
import ScaleOcr from "../../../modules/scale-ocr";
import { printHtml, shareCsv } from "@/features/retail/print";
import type {Product,Supplier,Customer,Category,Stock,Row,Document,Device,Job,Report,RestockList,MarginWarning,Quotation} from "@/features/retail/types";
type List<T>={results:T[];next:string|null};
const sections=["Inventory","Returns","Suppliers","Sales"];
const allSections=["Inventory","Returns","Sales","Suppliers","Expenses","Devices","Reports"];
const sectionLabels:Record<string,string>={Inventory:"Stock",Returns:"Return",Suppliers:"Suppliers",Sales:"EOD Sync"};
type SupplierLedger={supplier:Supplier;balance_due:string;oldest_due_days:number;bills:{id:string;date:string;total:string;paid:string;returned:string;balance_due:string;items:string}[];statement_html:string};
export default function Retail(){
 const {state,api}=useAuth();
 const shop=useShop();
 const params=useLocalSearchParams<{section?:string;mode?:string}>();
 const qc=useQueryClient();
 const [section,setSection]=useState(allSections.includes(params.section??"")?params.section!:"Inventory"),[busy,setBusy]=useState(false),[message,setMessage]=useState(""),[error,setError]=useState("");
 const [restock,setRestock]=useState<RestockList|null>(null);
 const [supFilter,setSupFilter]=useState<"all"|"due"|"overdue">("all");
 const [payingSup,setPayingSup]=useState<Supplier|null>(null);
 const [supPayAmt,setSupPayAmt]=useState("");
 const [supPayMethod,setSupPayMethod]=useState<"cash"|"upi"|"bank"|"card">("cash");
 const [supPayRef,setSupPayRef]=useState("");
 const supPayUuid=useRef<string|null>(null);
 const [supLedger,setSupLedger]=useState<SupplierLedger|null>(null);
 const [supGst,setSupGst]=useState("");
 const [supTerms,setSupTerms]=useState("0");
 const [supNotes,setSupNotes]=useState("");
 const [poMode,setPoMode]=useState(false);
 const [showBillExtras,setShowBillExtras]=useState(false);
 const [showCustomerPick,setShowCustomerPick]=useState(false);
 const [showSupplierForm,setShowSupplierForm]=useState(false);
 const [heldCarts,setHeldCarts]=useState<Quotation[]>([]);
 const [discMode,setDiscMode]=useState<"rs"|"pct">("rs");
 const [discountAmt,setDiscountAmt]=useState("");
 const [extraCharge,setExtraCharge]=useState("");
 const [billNotes,setBillNotes]=useState("");
 const [autoRoundOff,setAutoRoundOff]=useState(false);
 const [splitPay,setSplitPay]=useState(false);
 const [splitCash,setSplitCash]=useState("");
 const [splitUpi,setSplitUpi]=useState("");
 const [cashTendered,setCashTendered]=useState("");
 const [redeemPoints,setRedeemPoints]=useState("");
 const [useAdvance,setUseAdvance]=useState(false);
 const [expType,setExpType]=useState<"expense"|"bank_deposit"|"owner_draw">("expense");
 const [expCat,setExpCat]=useState("general");
 const [expRecurring,setExpRecurring]=useState(false);
 const [scanOpen,setScanOpen]=useState<"sale"|"stock"|"purchase"|"return"|null>(null);
 const [retDisposition,setRetDisposition]=useState<"restock"|"waste">("restock");
 const [retRefundMethod,setRetRefundMethod]=useState<"cash"|"upi"|"none">("cash");
 const [retWastageType,setRetWastageType]=useState("");
 const [retNote,setRetNote]=useState("");
 const [wastageTypes,setWastageTypes]=useState<{id:number;name:string}[]>([]);
 const [returnDocs,setReturnDocs]=useState<(Document & {disposition?:string;refund_method?:string})[]>([]);
 const [scanInput,setScanInput]=useState("");
 const [showBarcodeRow,setShowBarcodeRow]=useState(false);
 const [partialPaid,setPartialPaid]=useState("");
 const [lastSaleDoc,setLastSaleDoc]=useState<Document|null>(null);
 const [billSearch,setBillSearch]=useState("");
 const [returnDoc,setReturnDoc]=useState<Document|null>(null);
 const [returnQtys,setReturnQtys]=useState<Record<number,string>>({});
 const [collectDoc,setCollectDoc]=useState<Document|null>(null);
 const [collectAmt,setCollectAmt]=useState("");
 const [collectMethod,setCollectMethod]=useState<"cash"|"upi"|"card"|"bank">("cash");
 const [showPurchaseBill,setShowPurchaseBill]=useState(false);
 const [purPayMethod,setPurPayMethod]=useState<"none"|"cash"|"upi"|"bank">("none");
 const [purPaid,setPurPaid]=useState("");
 const [purRows,setPurRows]=useState<Row[]>([]);
 const [marginWarnings,setMarginWarnings]=useState<MarginWarning[]>([]);
 const [warningPrices,setWarningPrices]=useState<Record<number,string>>({});
 const [quotations,setQuotations]=useState<Quotation[]>([]);
 const [lastQuote,setLastQuote]=useState<Quotation|null>(null);
 const [quoteGuestName,setQuoteGuestName]=useState("");
 const [convertingQuote,setConvertingQuote]=useState<Quotation|null>(null);
 const [quoteConvertPay,setQuoteConvertPay]=useState<"cash"|"upi"|"card"|"none">("cash");
 const [pickerOpen,setPickerOpen]=useState(false),[pickerTarget,setPickerTarget]=useState<"stock"|"single"|"convSrc"|"convDst">("stock"),[showStockTools,setShowStockTools]=useState(false),[showRepackTool,setShowRepackTool]=useState(false),[showLabels,setShowLabels]=useState(false);
 const [stockDrafts,setStockDrafts]=useState<{id:string;item_id:number;name:string;category:Product["category"];icon_key?:string;photo_url?:string|null;unit:string;mode:"add"|"remove";qty:string;buyPrice:string;regularPrice:string;discountPrice:string;expiry:string;removeType:"correction"|"waste";reason:string;wastageTypeId:string}[]>([]);
 const [posMode,setPosMode]=useState<"native"|"api"|"agent"|"file">(params.mode==="native"?"native":"file");
 const [posDevice,setPosDevice]=useState("");
 const [posName,setPosName]=useState("");
 const [salesPasteOpen,setSalesPasteOpen]=useState(false);
 const [salesPasteCsv,setSalesPasteCsv]=useState("");
 const [salesReports,setSalesReports]=useState<{id:string;device_id:number;day__date:string;status:string;reason:string}[]>([]);
 const [products,setProducts]=useState<Product[]>([]),[suppliers,setSuppliers]=useState<Supplier[]>([]),[customers,setCustomers]=useState<Customer[]>([]),[categories,setCategories]=useState<Category[]>([]),[stock,setStock]=useState<Stock[]>([]),[docs,setDocs]=useState<Document[]>([]),[devices,setDevices]=useState<Device[]>([]),[jobs,setJobs]=useState<Job[]>([]),[report,setReport]=useState<Report|null>(null);
 const [customerId,setCustomerId]=useState("");
 const [history,setHistory]=useState<{id:number;item_id?:number;name?:string;category?:Product["category"];icon_key?:string;kind?:string;quantity?:string;purchase_price?:string;selling_price?:string;created_at:string}[]>([]);
 const [expenses,setExpenses]=useState<{id:string;description:string;amount:string;method?:string;entry_type?:string;category?:string;is_recurring?:boolean}[]>([]);
 const [salePayMethod,setSalePayMethod]=useState<"cash"|"upi"|"card"|"none">("cash");
 const [expMethod,setExpMethod]=useState<"cash"|"upi"|"bank">("cash");
 const [name,setName]=useState(""),[phone,setPhone]=useState(""),[email,setEmail]=useState(""),[address,setAddress]=useState(""),[supplier,setSupplier]=useState(""),[editingSupplier,setEditingSupplier]=useState<number|null>(null);
 const [product,setProduct]=useState(""),[search,setSearch]=useState(""),[quantity,setQuantity]=useState(""),[expiry,setExpiry]=useState(""),[price,setPrice]=useState(""),[rows,setRows]=useState<Row[]>([]),[number,setNumber]=useState(""),[original,setOriginal]=useState(""),[kind,setKind]=useState(params.section==="Sales"?"sale":"purchase");
 const [code,setCode]=useState(""),[barcode,setBarcode]=useState(""),[selling,setSelling]=useState(""),[purchase,setPurchase]=useState(""),[category,setCategory]=useState(""),[reason,setReason]=useState("");
 const [payments,setPayments]=useState<{id:string;document:string;amount:string;method:string;created_at:string}[]>([]),[amount,setAmount]=useState(""),[paymentDoc,setPaymentDoc]=useState(""),[method,setMethod]=useState("cash"),[camera,setCamera]=useState(false),[photo,setPhoto]=useState(""),[ocr,setOcr]=useState(""),[photoInvoice,setPhotoInvoice]=useState("");
 const [manufacturer,setManufacturer]=useState(""),[model,setModel]=useState(""),[transport,setTransport]=useState("file"),[auto,setAuto]=useState(false),[token,setToken]=useState("");
 const [csvInput,setCsvInput]=useState(""),[importPreview,setImportPreview]=useState<{digest:string;changes:{code:string;old_name:string;old_price:string;name:string;price:string}[]}|null>(null);
 const [from,setFrom]=useState(todayISO().slice(0,8)+"01"),[to,setTo]=useState(todayISO()),[width,setWidth]=useState(shop.data?.personalization?.default_receipt_width==="58"?"58":"80"),[listLimit,setListLimit]=useState(5);
 const widthSynced=useRef(false);
 useEffect(()=>{if(!widthSynced.current&&shop.data?.personalization?.default_receipt_width){widthSynced.current=true;setWidth(shop.data.personalization.default_receipt_width==="58"?"58":"80");}},[shop.data?.personalization?.default_receipt_width]);
 const [convSrc,setConvSrc]=useState(""),[convDst,setConvDst]=useState(""),[convQty,setConvQty]=useState(""),[convUnit,setConvUnit]=useState("kg");
 const [quickSupplier,setQuickSupplier]=useState(false),[fresh,setFresh]=useState(false),[newSupplier,setNewSupplier]=useState("");
 const owner=state.status==="ready" && state.user.role==="owner";
 const userId=state.status==="ready"?state.user.id:undefined;
 const pers=shop.data?.personalization??(state.status==="ready"?state.user.personalization:undefined);
 const barcodeFirst=isBarcodeFirstShop(state.status==="ready"?state.user.shop_types:undefined,pers);
 const repackFirst=isRepackShop(state.status==="ready"?state.user.shop_types:undefined,pers);
 const busyRef=useRef(false);
 const ids=useRef<Record<string,string>>({});
 const id=(key:string)=>ids.current[key]??(ids.current[key]=Crypto.randomUUID());
 const done=(key:string)=>{delete ids.current[key];};
 const call=<T,>(path:string,body?:object,method:"POST"|"PATCH"="POST")=>api<T>("/retail/"+path,body?{method,body}:undefined,userId);
 async function list<T>(path:string):Promise<T[]>{
   const result:T[]=[];let next:string|null=path;let pages=0;
   while(next&&pages++<100){const page:List<T>=await call<List<T>>(next);result.push(...page.results);next=page.next?path.split("?")[0]+"?"+page.next.split("?")[1]:null;}
   return result;
 }
 async function refresh(){
   setFresh(false);
   if(section==="Inventory"){
    const [p,st]=await Promise.all([api<Product[]>("/items/",undefined,userId),list<Stock>("stock/")]);
    setProducts(p);setStock(st);setFresh(true);
    void Promise.all([list<Supplier>("suppliers/"),list<Category>("categories/"),api<{id:number;name:string}[]>("/types/",undefined,userId)]).then(([s,c,wtList])=>{setSuppliers(s);setCategories(c);setWastageTypes(wtList);if(!retWastageType&&wtList.length){const def=wtList.find(t=>t.name.toLowerCase().includes("return")||t.name.toLowerCase().includes("press"))??wtList[0];setRetWastageType(String(def.id));}}).catch(()=>{});
    return;
   }
   const [p,s,c]=await Promise.all([api<Product[]>("/items/",undefined,userId),list<Supplier>("suppliers/"),list<Category>("categories/")]);
   setProducts(p);setSuppliers(s);setCategories(c);
   if(section==="Sales"){
    const [devs,custs,srs,docPage,quotePage,heldPage,wtList]=await Promise.all([list<Device>("devices/"),list<Customer>("customers/"),call<{id:string;device_id:number;day__date:string;status:string;reason:string}[]>("sales-reports/"),call<List<Document>>("documents/?page_size=25"),call<List<Quotation>>("quotations/?status=open&page_size=25"),call<List<Quotation>>("quotations/?status=held&page_size=25"),api<{id:number;name:string}[]>("/types/",undefined,userId)]);
    setDevices(devs);setCustomers(custs);setDocs(docPage.results);setQuotations(quotePage.results);setHeldCarts(heldPage.results);setWastageTypes(wtList);
    if(!retWastageType&&wtList.length){const def=wtList.find(t=>t.name.toLowerCase().includes("return")||t.name.toLowerCase().includes("press"))??wtList[0];setRetWastageType(String(def.id));}
    const enabledDev=devs.find(d=>d.sales_enabled);
    if(!posDevice&&devs.length)setPosDevice(String((enabledDev??devs[0]).id));
    setSalesReports(srs);
   }
   if(section==="Returns"){
    const [retPage,wtList,custs]=await Promise.all([call<{results:(Document & {disposition?:string;refund_method?:string})[]}>("returns/"),api<{id:number;name:string}[]>("/types/",undefined,userId),list<Customer>("customers/")]);
    setReturnDocs(retPage.results);setWastageTypes(wtList);setCustomers(custs);
    if(!retWastageType&&wtList.length){const def=wtList.find(t=>t.name.toLowerCase().includes("return")||t.name.toLowerCase().includes("press"))??wtList[0];setRetWastageType(String(def.id));}
   }
   if(section==="Suppliers"){
    const [sups,rst,docPage,poPage]=await Promise.all([list<Supplier>("suppliers/"),call<RestockList>("restock-list/"),call<List<Document>>("documents/?kind=purchase&page_size=25"),call<List<Quotation>>("quotations/?order_kind=purchase&status=open&page_size=25")]);
    setSuppliers(sups);setRestock(rst);setDocs(docPage.results);setQuotations(poPage.results);
   }
   if(section==="Expenses")setExpenses(await list("expenses/"));
   if(section==="Devices"){setDevices(await list<Device>("devices/"));setJobs(await list<Job>("jobs/"));}
   if(section==="Reports")setReport(await call<Report>(`reports/?date_from=${encodeURIComponent(from)}&date_to=${encodeURIComponent(to)}`));
   setFresh(true);
 }
 async function silentRefresh(){
   if(busyRef.current)return;
   try{
    const [p,s,c]=await Promise.all([api<Product[]>("/items/",undefined,userId),list<Supplier>("suppliers/"),list<Category>("categories/")]);
    setProducts(p);setSuppliers(s);setCategories(c);
    if(section==="Inventory")setStock(await list<Stock>("stock/"));
    if(section==="Returns"){
     const [retPage,wtList,custs]=await Promise.all([call<{results:(Document & {disposition?:string;refund_method?:string})[]}>("returns/"),api<{id:number;name:string}[]>("/types/",undefined,userId),list<Customer>("customers/")]);
     setReturnDocs(retPage.results);setWastageTypes(wtList);setCustomers(custs);
    }
   if(section==="Sales"){
     const [devs,custs,srs,docPage,quotePage]=await Promise.all([list<Device>("devices/"),list<Customer>("customers/"),call<{id:string;device_id:number;day__date:string;status:string;reason:string}[]>("sales-reports/"),call<List<Document>>("documents/?page_size=25"),call<List<Quotation>>("quotations/?status=open&page_size=25")]);
     setDevices(devs);setCustomers(custs);setDocs(docPage.results);setQuotations(quotePage.results);
     const enabledDev=devs.find(d=>d.sales_enabled);
     if(!posDevice&&devs.length)setPosDevice(String((enabledDev??devs[0]).id));
     setSalesReports(srs);
    }
   }catch{}
 }
 async function run(fn:()=>Promise<void>,success?:string){
   if(busyRef.current)return;busyRef.current=true;setBusy(true);setError("");setMessage("");
   try{await fn();if(success)setMessage(success);}catch(e){setError(errorMessage(e));}finally{busyRef.current=false;setBusy(false);}
 }
 useEffect(()=>{if(params.mode==="native")setPosMode("native");if(params.section&&allSections.includes(params.section)&&params.section!==section){if(rows.length||photo||ocr){setError("Finish the current invoice or remove draft lines and photo before switching tools.");return;}switchSection(params.section);}},[params.section,params.mode]);
 useFocusEffect(useCallback(()=>{
  if(!owner)return;
  void run(refresh);
  const timer=setInterval(()=>{void silentRefresh();},10000);
  return ()=>clearInterval(timer);
 },[section,owner,userId]));
 useFocusEffect(useCallback(()=>{
  return ()=>{
   setPickerOpen(false);
   setShowStockTools(false);
   setError("");
   setMessage("");
   setPosMode("file");
   setSection("Inventory");
   router.setParams({section:undefined,mode:undefined});
  };
 },[]));
 if(!owner)return <Redirect href="/add"/>;
 function switchSection(v:string){
   if(busyRef.current||v===section)return;
   if(rows.length||photo||ocr){setError("Finish the invoice or remove its draft lines and photo before switching tools.");return;}
   setFresh(false);setSection(v);router.setParams({section:v});setKind(v==="Sales"?"sale":"purchase");setRows([]);setPurRows([]);setOriginal("");setProduct("");setSupplier("");setName("");setEditingSupplier(null);setPhone("");setEmail("");setAddress("");setAmount("");setQuantity("");setPrice("");setExpiry("");setNumber("");setSearch("");setPaymentDoc("");setMessage("");setError("");setListLimit(5);setHistory([]);setToken("");setQuickSupplier(false);setLastSaleDoc(null);setLastQuote(null);setQuoteGuestName("");setConvertingQuote(null);setPartialPaid("");setPurPaid("");setReturnDoc(null);setCollectDoc(null);setPayingSup(null);setSupLedger(null);setPhoto("");setShowPurchaseBill(false);setMarginWarnings([]);setWarningPrices({});setRetDisposition("restock");setRetRefundMethod("cash");setRetNote("");setShowCustomerPick(false);
 }
 const selected=products.find(p=>String(p.id)===product);
 const docKind=section==="Sales"?(kind==="sale_return"?"sale_return":"sale"):(kind==="purchase_return"?"purchase_return":"purchase");
 const isReturn=docKind.endsWith("_return");
 const quickQtys=(u:string)=>{
   if(u==="kg"||u==="litre")return [{value:"0.25",label:"¼"},{value:"0.5",label:"½"},{value:"0.75",label:"¾"},{value:"1",label:"1"},{value:"2",label:"2"},{value:"5",label:"5"}];
   if(u==="gram"||u==="ml")return [{value:"100",label:"100"},{value:"250",label:"250"},{value:"500",label:"500"}];
   return [{value:"1",label:"1"},{value:"2",label:"2"},{value:"5",label:"5"},{value:"10",label:"10"}];
 };
 const field=(label:string,value:string,set:(v:string)=>void,numeric=false)=><Field label={label} value={value} onChangeText={set} keyboardType={numeric?"decimal-pad":"default"} editable={!busy}/>;
 const chooseProduct=(v:string)=>{
   setProduct(v);const p=products.find(x=>String(x.id)===v);
   if(p){setPrice(section==="Sales"||section==="Returns"?p.selling_price:p.cost_price);setCode(p.code);setBarcode(p.barcode);setSelling(p.selling_price);setPurchase(p.cost_price);setCategory(String(p.retail_category??"")); }
 };
 const handleScan=async(rawCode:string,target:"sale"|"stock"|"purchase"|"return")=>{
   const q=rawCode.trim();
   setScanOpen(null);
   if(!q)return;
   setError("");setMessage("");
   const ql=q.toLowerCase();
   let matched=products.find(p=>p.is_active&&(String(p.barcode??"").toLowerCase()===ql||String(p.code??"").toLowerCase()===ql))
     ??products.find(p=>p.is_active&&p.name_en.toLowerCase()===ql);
   if(!matched){
     try{
       matched=await api<Product>(`/items/lookup/?q=${encodeURIComponent(q)}`,undefined,userId);
     }catch{
       setError(`No product matches barcode or code "${q}". Set its barcode under All products.`);
       return;
     }
   }
   setScanInput("");
   if(target==="sale"){
     if(!(Number(matched.selling_price)>0)){
       chooseProduct(String(matched.id));
       setError(`Set a sell price for ${matched.name_en} before adding to bill.`);
       return;
     }
     const existingIdx=rows.findIndex(r=>r.item_id===matched!.id);
     if(existingIdx>=0){
       const nextQtyNum=Number(rows[existingIdx].quantity)+1;
       const nextQty=String(nextQtyNum);
       const tier=tierUnitPrice(matched!,nextQtyNum);
       setRows(rows.map((r,i)=>i===existingIdx?{...r,quantity:nextQty,price:tier.price}:r));
       setMessage(`Added +1 ${matched.name_en} (qty ${nextQty}${tier.tierLabel?` · Bulk ${rupee(tier.price)}`:""}).`);
     }else{
       const tier=tierUnitPrice(matched!,1);
       setRows([...rows,{item_id:matched.id,quantity:"1",price:tier.price}]);
       setMessage(`Added ${matched.name_en} (1 ${matched.unit} × ${rupee(tier.price)}).`);
     }
   }else if(target==="purchase"){
     const costVal=Number(matched.cost_price)>0?matched.cost_price:"0";
     const existingIdx=purRows.findIndex(r=>r.item_id===matched!.id);
     if(existingIdx>=0){
       const nextQty=String(Number(purRows[existingIdx].quantity)+1);
       setPurRows(purRows.map((r,i)=>i===existingIdx?{...r,quantity:nextQty}:r));
       setMessage(`Purchase bill: +1 ${matched.name_en} (qty ${nextQty}).`);
     }else{
       setPurRows([...purRows,{item_id:matched.id,quantity:"1",price:costVal}]);
       setMessage(`Added ${matched.name_en} to supplier purchase bill.`);
     }
   }else if(target==="return"){
     chooseProduct(String(matched.id));
     setQuantity("1");
     setMessage(`Selected ${matched.name_en} for customer return.`);
   }else{
     const existingIdx=stockDrafts.findIndex(d=>d.item_id===matched!.id);
     if(existingIdx>=0){
       const cur=Number(stockDrafts[existingIdx].qty||"0");
       const nextQty=String((Number.isFinite(cur)?cur:0)+1);
       setStockDrafts(prev=>prev.map((d,i)=>i===existingIdx?{...d,qty:nextQty}:d));
       setMessage(`Stock draft: +1 ${matched.name_en} (qty ${nextQty}).`);
     }else{
       const regVal=Number(matched.regular_price??0)>0?String(matched.regular_price):(Number(matched.selling_price??0)>0?String(matched.selling_price):"");
       const discVal=Number(matched.selling_price??0)>0?String(matched.selling_price):"";
       setStockDrafts(prev=>[...prev,{id:Crypto.randomUUID(),item_id:matched!.id,name:matched!.name_en,category:matched!.category,icon_key:matched!.icon_key,photo_url:matched!.photo_url,unit:matched!.unit,mode:"add",qty:"1",buyPrice:Number(matched!.cost_price)>0?matched!.cost_price:"",regularPrice:regVal,discountPrice:discVal,expiry:"",removeType:"correction",reason:"",wastageTypeId:retWastageType}]);
       setMessage(`Added ${matched.name_en} to stock intake.`);
     }
   }
 };
 const productPicker=(()=>{const q=search.trim().toLowerCase();const matches=q?products.filter(p=>[p.name_en,p.code,p.barcode].some(x=>String(x??"").toLowerCase().includes(q))).slice(0,8):[];const rateLabel=(p:Product)=>(section==="Sales"||section==="Returns")?`Sell ${rupee(p.selling_price)}`:`Buy ${rupee(p.cost_price)}`;return <><Button title={selected?`Selected: ${selected.name_en} (tap to change)`:"+ Pick product"} variant="secondary" onPress={()=>{setPickerTarget("single");setPickerOpen(true);}}/><Field label="Or search by name" value={search} onChangeText={setSearch} placeholder="Type product name..."/>{q?(matches.length?<View style={{gap:6}}>{matches.map(p=>{const isSel=String(p.id)===product;return <Pressable key={p.id} accessibilityRole="button" onPress={()=>{chooseProduct(String(p.id));setSearch("");}} style={{flexDirection:"row",alignItems:"center",gap:10,padding:10,borderRadius:12,borderWidth:isSel?2:1,borderColor:isSel?colors.primary:colors.border,backgroundColor:isSel?colors.tint:colors.surface}}><ProductIcon name={p.name_en} category={p.category} iconKey={p.icon_key} photoUrl={p.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{p.name_en}</Heading><Muted>{p.code?`${p.code} · `:""}{p.unit} · {rateLabel(p)}</Muted></View><Muted>{isSel?"Picked ✓":"Pick ›"}</Muted></Pressable>;})}</View>:<Muted>No item found for &quot;{search}&quot;.</Muted>):null}{!!selected && <View style={{flexDirection:"row",alignItems:"center",gap:10,paddingVertical:2}}><ProductIcon name={selected.name_en} category={selected.category} iconKey={selected.icon_key} photoUrl={selected.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{selected.name_en} · {selected.unit}</Heading></View></View>}</>;})();
 const supplierPicker=<Chips value={supplier} onChange={setSupplier} options={[{value:"",label:"None"},...suppliers.filter(s=>s.active).map(s=>({value:String(s.id),label:s.name}))]}/>;
 const action=(title:string,fn:()=>Promise<void>,success?:string,disabled=false,compact=false)=><Button title={title} compact={compact} busy={busy} disabled={disabled||!fresh} onPress={()=>void run(fn,success)}/>;
 const printDoc=(doc:Document)=>run(async()=>{const p=await call<{html:string}>(`documents/${doc.id}/printout/?width=${width}`);await printHtml(p.html);},"Print dialog sent; printer completion is not verified.");
 async function uploadPhoto(invoice:string,uri:string){
   const form=new FormData();
   if(Platform.OS==="web"){const blob=await (await fetch(uri)).blob();form.append("photo",blob,"invoice.jpg");}
   else form.append("photo",{uri,name:"invoice.jpg",type:"image/jpeg"} as unknown as Blob);
   await call(`documents/${invoice}/photo/`,form);
 }
 return <Page title="Stock &amp; Sell" back right={<LinkText onPress={()=>void run(refresh)}>{busy?"Syncing...":"Refresh"}</LinkText>}>
 <SectionNav value={section} onChange={switchSection} options={sections.map(v=>({value:v,label:sectionLabels[v]??v}))}/>
 {!!error&&<Notice message={error}/>}
 {!!message&&<Card><Muted>{message}</Muted></Card>}
 {marginWarnings.length>0 && <Card>
  <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}>
   <Heading>Cost-Shock Margin Alert ({marginWarnings.length})</Heading>
   <LinkText onPress={()=>setMarginWarnings([])}>Dismiss</LinkText>
  </View>
  <Muted>Buy cost went up! These item(s) now sell below cost or under 5% margin — update selling price before selling.</Muted>
  {marginWarnings.map(w=>{const nextP=warningPrices[w.item_id]??w.suggested_price;return <View key={w.item_id} style={{gap:6,paddingTop:8}}>
   <Heading>{w.name} ({w.status==="below_cost"?"SELLING AT LOSS":`${w.margin_pct}% margin`})</Heading>
   <Muted>Buy {rupee(w.cost_price)} · Current sell {rupee(w.selling_price)} / {w.unit}</Muted>
   <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
    <View style={{flex:1}}><Field label={`New sell price (₹, suggested ${w.suggested_price})`} value={nextP} onChangeText={v=>setWarningPrices(p=>({...p,[w.item_id]:v}))} keyboardType="decimal-pad" editable={!busy}/></View>
    <View style={{minWidth:108,flexShrink:0}}><Button title="Fix Price" disabled={busy||!nextP.trim()||!(Number(nextP)>0)} onPress={()=>void run(async()=>{
     await api(`/items/${w.item_id}/`,{method:"PATCH",body:{selling_price:nextP.trim()}},userId);
     setMarginWarnings(prev=>prev.filter(x=>x.item_id!==w.item_id));
     await refresh();void qc.invalidateQueries();
    },`Updated ${w.name} selling price to ₹${nextP.trim()}!`)}/></View>
   </View>
  </View>;})}
 </Card>}
 {collectDoc && <Card>
  <Heading>{collectDoc.kind==="purchase"?"Pay Supplier Bill":"Collect Due"} · #{collectDoc.id.slice(0,8)}</Heading>
  <Muted>{collectDoc.kind==="purchase"?(collectDoc.supplier_name||"Supplier"):(collectDoc.customer_name||"Customer")} · Balance due {rupee(Math.max(0,Number(collectDoc.total)-Number(collectDoc.paid)-Number(collectDoc.returned)))}</Muted>
  {field(collectDoc.kind==="purchase"?"Amount paid (₹)":"Amount received (₹)",collectAmt,setCollectAmt,true)}
  <Chips value={collectMethod} onChange={v=>setCollectMethod(v as "cash"|"upi"|"card"|"bank")} options={[{value:"cash",label:"Cash Drawer"},{value:"upi",label:"UPI / GPay"},{value:"card",label:"Card"},{value:"bank",label:"Bank"}]}/>
  <View style={{flexDirection:"row",gap:8}}>
   <View style={{flex:1}}>{action("Save Payment",async()=>{const dueNow=Math.max(0,Number(collectDoc.total)-Number(collectDoc.paid)-Number(collectDoc.returned));const amt=Number(collectAmt);if(!Number.isFinite(amt)||amt<=0||amt>dueNow+0.001)throw new Error(`Enter amount up to ₹${dueNow.toFixed(2)}.`);await call("payments/",{id:Crypto.randomUUID(),document_id:collectDoc.id,amount:collectAmt.trim(),method:collectMethod});setCollectDoc(null);setCollectAmt("");await refresh();void qc.invalidateQueries();},"Payment recorded!")}</View>
   <View style={{flex:1}}><Button title="Cancel" variant="secondary" onPress={()=>setCollectDoc(null)}/></View>
  </View>
 </Card>}
 {returnDoc && <Card>
  <Heading>{returnDoc.kind==="purchase"?"Supplier Return":"Customer Return"} · #{returnDoc.id.slice(0,8)}</Heading>
  <Muted>Enter return quantity for items {returnDoc.kind==="purchase"?"sent back to supplier":"brought back by customer"}. Leave 0 to keep.</Muted>
  {returnDoc.kind!=="purchase" && <>
   <Chips value={retDisposition} onChange={v=>setRetDisposition(v as "restock"|"waste")} options={[{value:"restock",label:"Restock (+ Stock)"},{value:"waste",label:"Waste (+ Waste)"}]}/>
   {retDisposition==="waste" && wastageTypes.length>0 && <Chips value={retWastageType} onChange={setRetWastageType} options={wastageTypes.map(wt=>({value:String(wt.id),label:wt.name}))}/>}
   <Chips value={retRefundMethod} onChange={v=>setRetRefundMethod(v as "cash"|"upi"|"none")} options={[{value:"cash",label:"Cash Refund"},{value:"upi",label:"UPI Refund"},{value:"none",label:"Credit / No Cash"}]}/>
  </>}
  {returnDoc.lines.map(l=><Field key={l.item_id} label={`${l.name} (${returnDoc.kind==="purchase"?"bought":"sold"} ${l.quantity} ${l.unit} @ ${rupee(l.price)})`} value={returnQtys[l.item_id]??"0"} onChangeText={v=>setReturnQtys(prev=>({...prev,[l.item_id]:v}))} keyboardType="decimal-pad" editable={!busy}/>)}
  <View style={{flexDirection:"row",gap:8}}>
   <View style={{flex:1}}>{action("Save Return",async()=>{
    const retLines=returnDoc.lines.map(l=>({item_id:l.item_id,quantity:(returnQtys[l.item_id]??"0").trim(),price:l.price})).filter(x=>x.quantity&&Number.isFinite(Number(x.quantity))&&Number(x.quantity)>0);
    if(!retLines.length)throw new Error("Enter return quantity > 0 for at least one item.");
    if(returnDoc.kind==="purchase"){
     await call("documents/",{id:Crypto.randomUUID(),kind:"purchase_return",original_id:returnDoc.id,lines:retLines});
    }else if(retDisposition==="waste"){
     for(const line of retLines){
      await call("returns/",{id:Crypto.randomUUID(),item_id:line.item_id,quantity:line.quantity,disposition:"waste",refund_price:line.price,refund_method:retRefundMethod,original_id:returnDoc.id,...(retWastageType?{wastage_type_id:Number(retWastageType)}:{})});
     }
    }else{
     await call("documents/",{id:Crypto.randomUUID(),kind:"sale_return",original_id:returnDoc.id,lines:retLines});
    }
    setReturnDoc(null);setReturnQtys({});await refresh();void qc.invalidateQueries();
   },returnDoc.kind==="purchase"?"Supplier return saved and stock adjusted!":(retDisposition==="waste"?"Return saved as Waste (stock unchanged)!":"Return saved and stock restored!"))}</View>
   <View style={{flex:1}}><Button title="Cancel" variant="secondary" onPress={()=>{setReturnDoc(null);setReturnQtys({});}}/></View>
  </View>
 </Card>}
 {section==="Sales"&&<>
 <Card>
  <Heading>End-of-Day Billing Software Sync</Heading>
  <Muted>Most shops already bill on a desktop POS at the counter. Update leftover stock here at day end via Excel/CSV or PC Sync (custom vendor connectors will be wired in the future once your billing machine format is connected), or switch to In-App Bill for future mobile billing.</Muted>
  <SectionNav value={posMode} onChange={v=>setPosMode(v as "native"|"api"|"agent"|"file")} options={[{value:"file",label:"Excel/CSV"},{value:"agent",label:"PC Sync"},{value:"api",label:"API"},{value:"native",label:"In-App"}]}/>
  {posMode==="file"&&<Muted>Upload your billing software&apos;s end-of-day CSV or Excel (.xlsx) sales summary to deduct sold items from stock.</Muted>}
  {posMode==="agent"&&<Muted>Automatically push end-of-day sales files from your billing PC folder.</Muted>}
  {posMode==="api"&&<Muted>Reserved for direct API integration with your billing software once connected in the future.</Muted>}
  {posMode==="native"&&<Muted>Optional in-app customer billing mode (preserved for future counter billing).</Muted>}
  {posMode!=="native"&&<Button title="Or enter closing stock directly in Daily → Close Day" variant="secondary" onPress={()=>router.push({pathname:"/daily",params:{step:"close"}})}/>}
 </Card>
 {posMode!=="native"&&(()=>{
  const istDay=(iso:string)=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(iso));
  const todayManualSales=docs.filter(d=>d.kind==="sale"&&d.source==="manual"&&!d.voided&&istDay(d.created_at)===todayISO());
  const stagedToday=salesReports.find(sr=>sr.status==="staged"&&sr.day__date===todayISO());
  if(!todayManualSales.length)return null;
  const manTotal=todayManualSales.reduce((s,d)=>s+Number(d.total||0),0);
  return <Card>
   <Heading>Today has {todayManualSales.length} manual app bill(s) ({rupee(manTotal)})</Heading>
   <Muted>Void cancels mistaken or test app bills and restores their stock &amp; dues cleanly. Machine files cannot mix with active manual bills on the same day, so stock is never deducted twice.</Muted>
   <View style={{flexDirection:"row",gap:8}}>
    <View style={{flex:1}}><Button title={`Void Bills (${todayManualSales.length})${stagedToday?" & Apply EOD":""}`} onPress={()=>confirmAction("Void today's manual app bills?",`This cancels ${todayManualSales.length} manual bill(s) (${rupee(manTotal)}) and restores their stock/dues${stagedToday?", then applies your uploaded EOD file cleanly":""}.`,"Yes, Void",()=>void run(async()=>{
     for(const d of todayManualSales){
      await call(`documents/${d.id}/void/`,{reason:"Cleared before EOD billing sync"});
     }
     if(stagedToday){
      const detail=await call<{preview_digest:string;errors:string[]}>(`sales-reports/${stagedToday.id}/`);
      if(!detail.errors?.length){
       await call(`sales-reports/${stagedToday.id}/`,{preview_digest:detail.preview_digest});
      }
     }
     await refresh();void qc.invalidateQueries();
    },stagedToday?"Manual bills voided & EOD sales applied to stock!":"Manual bills voided cleanly — ready for EOD upload!"),true)}/></View>
    <View style={{flex:1}}><Button title="View Bills" variant="secondary" onPress={()=>setPosMode("native")}/></View>
   </View>
  </Card>;
 })()}
 {posMode==="native"?(()=>{
  const canBill=fresh&&!!selected&&!!quantity.trim()&&Number.isFinite(Number(quantity))&&Number(quantity)>0&&(!isWholeUnit(selected.unit)||Number.isInteger(Number(quantity)))&&!!price.trim()&&Number.isFinite(Number(price))&&Number(price)>=0;
  const pendingLine=canBill&&!rows.some(r=>r.item_id===selected!.id)?[{item_id:selected!.id,quantity,price}]:[];
  const billLines=rows.length?rows:pendingLine;
  const subTotal=billLines.reduce((sum,r)=>sum+Number(r.quantity)*Number(r.price),0);
  const rawDisc=Math.max(0,Number(discountAmt||"0")||0);
  const discVal=discMode==="pct"?Number((subTotal*Math.min(100,rawDisc)/100).toFixed(2)):rawDisc;
  const extraVal=Math.max(0,Number(extraCharge||"0")||0);
  const preRound=Math.max(0,subTotal-discVal+extraVal);
  const roundDiff=autoRoundOff?Math.round(preRound)-preRound:0;
  const finalTotal=Math.max(0,preRound+roundDiff);
  const pickedCust=customers.find(c=>String(c.id)===customerId);
  const changeDue=salePayMethod==="cash"&&!splitPay&&Number(cashTendered||"0")>finalTotal?Number(cashTendered)-finalTotal:0;
  const buildBillShare=(doc:Document)=>`Bill #${doc.id.slice(0,8)}\n${doc.lines.map(l=>`${l.name}: ${l.quantity} ${l.unit} x ${rupee(l.price)} = ${rupee(l.total)}`).join("\n")}\nTotal: ${rupee(doc.total)} | Paid: ${rupee(doc.paid)}${Number(doc.total)-Number(doc.paid)>0?`\nBalance Due: ${rupee(Number(doc.total)-Number(doc.paid))}`:""}`;
  return <><Card>
  {heldCarts.length>0 && <View style={{gap:6,marginBottom:8}}>
   <Heading>Parked / Held Carts ({heldCarts.length})</Heading>
   <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
    {heldCarts.map(hc=><Button key={hc.id} title={`Resume ${hc.customer_display} (${rupee(hc.total)})`} variant="secondary" onPress={()=>{
     setRows(hc.lines.map(l=>({item_id:l.item_id,quantity:l.quantity,price:l.price})));
     if(hc.customer_id)setCustomerId(String(hc.customer_id));
     if(hc.notes)setBillNotes(hc.notes);
     void call(`quotations/${hc.id}/cancel/`,{}).then(()=>refresh()).catch(()=>{});
     setMessage(`Resumed parked cart for ${hc.customer_display}.`);
    }}/>)}
   </View>
  </View>}
  <Heading>1. Make a Customer Bill</Heading>
  <Muted>Pick items, select Cash / UPI / Credit, and tap Save Sale Bill. Stock updates automatically.</Muted>
  {(barcodeFirst || showBarcodeRow) && (
   <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
    <View style={{flex:1}}><Field label="Scan barcode / SKU + Enter" value={scanInput} onChangeText={setScanInput} placeholder="Scan or type code" returnKeyType="search" onSubmitEditing={()=>void handleScan(scanInput,"sale")}/></View>
    <View style={{minWidth:88,flexShrink:0}}><Button title="Scan" variant="secondary" onPress={()=>setScanOpen("sale")}/></View>
   </View>
  )}
  {productPicker}
  {!barcodeFirst && (
   <View style={{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",alignItems:"center",gap:8}}>
    <LinkText onPress={()=>setScanOpen("sale")}>Scan packaged item barcode</LinkText>
    <LinkText onPress={()=>setShowBarcodeRow(v=>!v)}>{showBarcodeRow?"Hide code box":"Type SKU / barcode"}</LinkText>
   </View>
  )}
  {!!selected && !!(selected.price_tiers?.length) && <>
   <Muted>Wholesale slabs (tap to select qty &amp; rate):</Muted>
   <Chips
    value={quantity}
    onChange={v=>{
     setQuantity(v);
     const t=tierUnitPrice(selected,Number(v));
     setPrice(t.price);
    }}
    options={[
     {value:"1",label:`1+ (${rupee(selected.selling_price)})`},
     ...selected.price_tiers.map(t=>({value:t.min_quantity,label:`${t.min_quantity}+ ${rupee(t.unit_price)}${t.label?` (${t.label})`:""}`}))
    ]}
   />
  </>}
  <Field label="How many" value={quantity} onChangeText={v=>{
   setQuantity(v);
   if(selected && v.trim() && Number.isFinite(Number(v)) && Number(v)>0){
    const t=tierUnitPrice(selected,Number(v));
    setPrice(t.price);
   }
  }} keyboardType="decimal-pad" editable={!busy}/>
  {!!selected && <Chips
   value={quantity}
   onChange={v=>{
    setQuantity(v);
    const t=tierUnitPrice(selected,Number(v));
    setPrice(t.price);
   }}
   options={quickQtys(selected.unit).map(q=>({value:q.value,label:`${q.label} ${selected.unit}`}))}
  />}
  {field("Sell price for 1 (₹)",price,setPrice,true)}
  <Button title="+ Add another item" variant="secondary" disabled={!canBill||busy} onPress={()=>{if(!selected)return;setError("");if(rows.some(r=>r.item_id===selected.id)){setError("This item is already added.");return;}setRows([...rows,{item_id:selected.id,quantity,price}]);setQuantity("");}}/>
  {rows.map(r=>{const rp=products.find(p=>p.id===r.item_id);return <Card key={r.item_id}><View style={{flexDirection:"row",alignItems:"center",gap:10}}><ProductIcon name={rp?.name_en??String(r.item_id)} category={rp?.category??"vegetable"} iconKey={rp?.icon_key} photoUrl={rp?.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{rp?.name_en??r.item_id}</Heading><Muted>{r.quantity} × {rupee(r.price)}</Muted></View><Button title="Remove" variant="secondary" compact onPress={()=>setRows(rows.filter(x=>x.item_id!==r.item_id))}/></View></Card>;})}
  <Heading>
   Total {rupee(finalTotal)}{discVal>0?` (after ${rupee(discVal)} off)`:""}{extraVal>0?` (+${rupee(extraVal)})`:""}
  </Heading>
  <LinkText onPress={()=>setShowBillExtras(v=>!v)}>
   {showBillExtras?"Hide discount, delivery & note":((discVal>0||extraVal>0||billNotes.trim()||autoRoundOff)?"Edit discount, delivery or note":"+ Add discount, delivery charge, or note")}
  </LinkText>
  {showBillExtras && <>
   <Chips value={discMode} onChange={v=>{setDiscMode(v as "rs"|"pct");setDiscountAmt("");}} options={[{value:"rs",label:"Flat Discount (₹)"},{value:"pct",label:"Percent Discount (%)"}]}/>
   <View style={{flexDirection:"row",gap:8}}>
    <View style={{flex:1}}>{field(discMode==="pct"?"Discount (%)":"Discount (₹)",discountAmt,setDiscountAmt,true)}</View>
    <View style={{flex:1}}>{field("Delivery / Packing (₹)",extraCharge,setExtraCharge,true)}</View>
   </View>
   {field("Bill note / vehicle / remarks (optional)",billNotes,setBillNotes)}
   <Chips value={autoRoundOff?"yes":"no"} onChange={v=>setAutoRoundOff(v==="yes")} options={[{value:"no",label:"Exact ₹"},{value:"yes",label:`Round off (${roundDiff>=0?"+":""}${roundDiff.toFixed(2)})`}]}/>
  </>}
  <Muted>Step 2: How did customer pay?</Muted>
  <Chips value={splitPay?"split":salePayMethod} onChange={v=>{if(v==="split"){setSplitPay(true);}else{setSplitPay(false);setSalePayMethod(v as "cash"|"upi"|"card"|"none");if(v==="none")setShowCustomerPick(true);}}} options={[{value:"cash",label:"Cash"},{value:"upi",label:"UPI / GPay"},{value:"card",label:"Card"},{value:"split",label:"Cash + UPI"},{value:"none",label:"Credit"}]}/>
  {splitPay && <View style={{flexDirection:"row",gap:8}}>
   <View style={{flex:1}}>{field("Cash part (₹)",splitCash,setSplitCash,true)}</View>
   <View style={{flex:1}}>{field("UPI part (₹)",splitUpi,setSplitUpi,true)}</View>
  </View>}
  {!splitPay && salePayMethod==="cash" && <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
   <View style={{flex:1}}>{field("Cash given by customer (₹, for change)",cashTendered,setCashTendered,true)}</View>
   <View style={{minWidth:94,flexShrink:0}}><Button title="Exact ₹" variant="secondary" onPress={()=>setCashTendered(finalTotal.toFixed(2))}/></View>
  </View>}
  {changeDue>0 && <Heading>Return Change: {rupee(changeDue)}</Heading>}
  {(showCustomerPick || salePayMethod==="none" || !!customerId) ? <>
   <View style={{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",alignItems:"center",gap:8}}>
    <View style={{flex:1,minWidth:0}}><Muted>{!splitPay&&salePayMethod==="none"?"Pick customer for credit bill:":"Customer (optional, for loyalty or credit):"}</Muted></View>
    {!customerId && salePayMethod!=="none" && <LinkText onPress={()=>setShowCustomerPick(false)}>Hide</LinkText>}
   </View>
   <Chips value={customerId} onChange={v=>{setCustomerId(v);if(!v){setPartialPaid("");setRedeemPoints("");setUseAdvance(false);}else setQuoteGuestName("");}} options={[{value:"",label:"Walk-in customer"},...customers.filter(c=>c.active).map(c=>({value:String(c.id),label:c.name+(c.credit_blocked?" [FROZEN]":Number(c.balance_due??0)>0?` (Due ${rupee(c.balance_due??0)})`:"")}))]}/>
   {!!pickedCust?.credit_blocked && <Notice message="Credit is frozen for this customer — collect full cash/UPI."/>}
   {!!pickedCust && ((pickedCust.loyalty_points??0)>0 || Number(pickedCust.advance_balance??0)>0) && <Card>
    <Muted>{pickedCust.name}: {(pickedCust.loyalty_points??0)} pts · Advance {rupee(pickedCust.advance_balance??0)}</Muted>
    {(pickedCust.loyalty_points??0)>0 && field(`Redeem points (max ${pickedCust.loyalty_points})`,redeemPoints,setRedeemPoints,true)}
    {Number(pickedCust.advance_balance??0)>0 && <Chips value={useAdvance?"yes":"no"} onChange={v=>setUseAdvance(v==="yes")} options={[{value:"no",label:"Keep advance"},{value:"yes",label:`Use advance (${rupee(pickedCust.advance_balance??0)})`}]}/>}
   </Card>}
   {!customerId && field("Walk-in name for Estimate / Hold (optional)",quoteGuestName,setQuoteGuestName)}
   {!!customerId && <Button title="Repeat Customer's Last Bill" variant="secondary" busy={busy} onPress={()=>void run(async()=>{
    const lb=await call<{found:boolean;date?:string;lines:{item_id:number;name:string;quantity:string;price:string;price_changed:boolean}[];skipped_inactive:number}>(`customers/${customerId}/last-bill/`);
    if(!lb.found||!lb.lines.length)throw new Error("No active past bills found for this customer yet.");
    setRows(lb.lines.map(l=>({item_id:l.item_id,quantity:l.quantity,price:l.price})));
    const changedCount=lb.lines.filter(l=>l.price_changed).length;
    setMessage(`Loaded ${lb.lines.length} item(s) from ${lb.date} bill using today's live prices${changedCount?` (${changedCount} updated to current rate)`:""}.`);
   })}/>}
   {!!customerId && !splitPay && salePayMethod!=="none" && field("Paid now (₹, leave blank for full bill — rest due)",partialPaid,setPartialPaid,true)}
  </> : <LinkText onPress={()=>setShowCustomerPick(true)}>+ Pick saved customer (Loyalty / Repeat last bill)</LinkText>}
  {discVal+(Number(redeemPoints||"0")||0)>subTotal && <Notice message="Discount plus redeemed points cannot exceed bill subtotal."/>}
  <View style={{gap:8}}>
   {action("Save Sale Bill",async()=>{
    if(!billLines.length)throw new Error("Pick an item and enter quantity first.");
    const splitList=[];
    if(splitPay){
     if(Number(splitCash||"0")>0)splitList.push({method:"cash",amount:splitCash.trim()});
     if(Number(splitUpi||"0")>0)splitList.push({method:"upi",amount:splitUpi.trim()});
     if(!splitList.length)throw new Error("Enter Cash and/or UPI split amounts.");
    }
    const hasPartial=!!customerId&&!splitPay&&salePayMethod!=="none"&&partialPaid.trim().length>0;
    if(hasPartial&&(!Number.isFinite(Number(partialPaid))||Number(partialPaid)<0||Number(partialPaid)>finalTotal+0.01))throw new Error("Paid now must be between ₹0 and net bill total.");
    const posted=await call<Document>("documents/",{
     id:id("sale"),
     kind:"sale",
     paid_method:splitPay?"cash":salePayMethod,
     ...(splitPay?{payments:splitList}:{}),
     ...(discMode==="pct"&&rawDisc>0?{discount_pct:Math.min(100,rawDisc).toFixed(2)}:(discVal>0?{discount_amount:discVal.toFixed(2)}:{})),
     ...(extraVal>0?{extra_charge:extraVal.toFixed(2)}:{}),
     ...(autoRoundOff?{round_off:roundDiff.toFixed(2)}:{}),
     ...(billNotes.trim()?{notes:billNotes.trim()}:{}),
     ...(customerId?{customer_id:Number(customerId)}:{}),
     ...(Number(redeemPoints||"0")>0?{redeem_points:Number.parseInt(redeemPoints,10)}:{}),
     ...(useAdvance?{use_advance:true}:{}),
     ...(hasPartial?{paid_amount:partialPaid.trim()}:{}),
     lines:billLines
    });
    done("sale");setLastSaleDoc(posted);setRows([]);setQuantity("");setProduct("");setCustomerId("");setPartialPaid("");setQuoteGuestName("");setDiscountAmt("");setExtraCharge("");setBillNotes("");setAutoRoundOff(false);setSplitPay(false);setSplitCash("");setSplitUpi("");setCashTendered("");setRedeemPoints("");setUseAdvance(false);
    setMessage("Sale saved: "+posted.id.slice(0,8)+(salePayMethod==="none"&&!splitPay?" (Credit due)":` (${splitPay?"SPLIT":salePayMethod.toUpperCase()})`));
    await refresh();void qc.invalidateQueries();
   },undefined,!billLines.length)}
   <View style={{flexDirection:"row",gap:8}}>
    <View style={{flex:1}}><Button title="Hold Cart" variant="secondary" busy={busy} disabled={!fresh||!billLines.length} onPress={()=>void run(async()=>{
     if(!billLines.length)throw new Error("Add items to hold cart.");
     await call<Quotation>("quotations/",{id:id("hold"),status:"held",notes:billNotes.trim(),...(customerId?{customer_id:Number(customerId)}:{customer_name:quoteGuestName.trim()||"Walk-in"}),lines:billLines});
     done("hold");setRows([]);setQuantity("");setProduct("");setCustomerId("");setQuoteGuestName("");setBillNotes("");await refresh();
    },"Cart parked — resume anytime!")}/></View>
    <View style={{flex:1}}><Button title="Make Estimate" variant="secondary" busy={busy} disabled={!fresh||!billLines.length} onPress={()=>void run(async()=>{if(!billLines.length)throw new Error("Add items to create an estimate.");const q=await call<Quotation>("quotations/",{id:id("quote"),...(customerId?{customer_id:Number(customerId)}:{customer_name:quoteGuestName.trim()}),lines:billLines});done("quote");setLastQuote(q);setRows([]);setQuantity("");setProduct("");setCustomerId("");setQuoteGuestName("");await refresh();},"Estimate saved (stock unchanged)!")}/></View>
   </View>
  </View>
 </Card>
 {!!lastQuote && <Card>
  <Heading>Estimate Ready · #{lastQuote.id.slice(0,8)}</Heading>
  <Muted>{lastQuote.customer_display} · Estimated Total {rupee(lastQuote.total)} (Stock unchanged)</Muted>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
   <Button title="Share WhatsApp / Text" compact onPress={()=>{void Share.share({message:lastQuote.whatsapp_text});}}/>
   <Button title="Print Estimate" variant="secondary" compact busy={busy} onPress={()=>void run(async()=>{const r=await call<{html:string}>(`quotations/${lastQuote.id}/printout/?width=${width}`);await printHtml(r.html);},"Print dialog sent.")}/>
   <Button title="Dismiss" variant="secondary" compact onPress={()=>setLastQuote(null)}/>
  </View>
 </Card>}
 {!!convertingQuote && <Card>
  <Heading>Convert Estimate #{convertingQuote.id.slice(0,8)} to Sale Bill</Heading>
  <Muted>{convertingQuote.customer_display} · Total {rupee(convertingQuote.total)}</Muted>
  <Chips value={quoteConvertPay} onChange={v=>setQuoteConvertPay(v as "cash"|"upi"|"card"|"none")} options={[{value:"cash",label:"Cash"},{value:"upi",label:"UPI / GPay"},{value:"card",label:"Card"},{value:"none",label:"Credit (Due)"}]}/>
  <View style={{flexDirection:"row",gap:8}}>
   <View style={{flex:1}}>{action("Create Sale Bill",async()=>{
    const res=await call<{document:Document}>(`quotations/${convertingQuote.id}/convert/`,{document_id:Crypto.randomUUID(),paid_method:quoteConvertPay});
    setConvertingQuote(null);setLastSaleDoc(res.document);
    await refresh();void qc.invalidateQueries();
   },"Estimate converted to sale bill and stock deducted!")}</View>
   <View style={{flex:1}}><Button title="Cancel" variant="secondary" onPress={()=>setConvertingQuote(null)}/></View>
  </View>
 </Card>}
 {quotations.length>0 && <>
  <Heading>Open Estimates &amp; Orders ({quotations.length})</Heading>
  {quotations.slice(0,listLimit).map(q=><Card key={q.id}>
   <Heading>Quote #{q.id.slice(0,8)} · {q.customer_display}</Heading>
   <Muted>{new Date(q.created_at).toLocaleString()} · {q.lines.map(l=>`${l.name} (${l.quantity} ${l.unit})`).join(", ")}</Muted>
   <Heading>{rupee(q.total)}</Heading>
   <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
    <Button title="Convert to Bill" compact onPress={()=>{setConvertingQuote(q);setQuoteConvertPay(q.customer_id?"none":"cash");}}/>
    <Button title="Share" variant="secondary" compact onPress={()=>{void Share.share({message:q.whatsapp_text});}}/>
    <Button title="Print" variant="secondary" compact onPress={()=>void run(async()=>{const r=await call<{html:string}>(`quotations/${q.id}/printout/?width=${width}`);await printHtml(r.html);},"Print dialog sent.")}/>
    {action("Cancel",async()=>{await call(`quotations/${q.id}/cancel/`,{});await refresh();},"Estimate cancelled.",false,true)}
   </View>
  </Card>)}
 </>}
 {!!lastSaleDoc && <Card>
  <Heading>Receipt Ready · #{lastSaleDoc.id.slice(0,8)}</Heading>
  <Muted>Total {rupee(lastSaleDoc.total)} · Paid {rupee(lastSaleDoc.paid)}{Number(lastSaleDoc.total)-Number(lastSaleDoc.paid)>0?` · Balance due ${rupee(Number(lastSaleDoc.total)-Number(lastSaleDoc.paid))}`:""}{(lastSaleDoc.points_earned??0)>0?` · +${lastSaleDoc.points_earned} loyalty pts`:""}</Muted>
  <Chips value={width} onChange={setWidth} options={[{value:"58",label:"58mm roll"},{value:"80",label:"80mm roll"}]}/>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
   <Button title="Print Receipt" compact busy={busy} onPress={()=>void printDoc(lastSaleDoc)}/>
   <Button title="Share Bill" variant="secondary" compact onPress={()=>{const msg=`Bill #${lastSaleDoc.id.slice(0,8)}\n${lastSaleDoc.lines.map(l=>`${l.name}: ${l.quantity} ${l.unit} x ${rupee(l.price)} = ${rupee(l.total)}`).join("\n")}\nTotal: ${rupee(lastSaleDoc.total)} | Paid: ${rupee(lastSaleDoc.paid)}`;void Share.share({message:msg});}}/>
   <Button title="Dismiss" variant="secondary" compact onPress={()=>setLastSaleDoc(null)}/>
  </View>
 </Card>}
 <Card>
  <Heading>Recent Bills &amp; Returns</Heading>
  <Field label="Search bills" value={billSearch} onChangeText={setBillSearch} placeholder="Customer, bill #, or item name"/>
  <Chips value={width} onChange={setWidth} options={[{value:"58",label:"58mm receipt"},{value:"80",label:"80mm receipt"}]}/>
 </Card>
 {(()=>{
  const bq=billSearch.trim().toLowerCase();
  const visibleBills=docs.filter(d=>d.kind==="sale"||d.kind==="sale_return").filter(d=>!bq||d.id.toLowerCase().includes(bq)||(d.customer_name??"").toLowerCase().includes(bq)||d.lines.some(l=>l.name.toLowerCase().includes(bq)));
  if(!visibleBills.length)return <Muted>No sales bills found yet.</Muted>;
  return visibleBills.slice(0,listLimit).map(d=>{
   const due=Math.max(0,Number(d.total)-Number(d.paid)-Number(d.returned));
   const isSaleReturn=d.kind==="sale_return";
   return <Card key={d.id}>
    <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
     <View style={{flex:1,minWidth:0}}>
      <Heading>{isSaleReturn?"Return":"Sale"} #{d.id.slice(0,8)} · {d.customer_name||"Walk-in"}</Heading>
      <Muted>{new Date(d.created_at).toLocaleString()} · {d.lines.map(l=>`${l.name} (${l.quantity})`).join(", ")}</Muted>
      <Muted>Total {rupee(d.total)}{!isSaleReturn?` · Paid ${rupee(d.paid)}`:""}{Number(d.returned)>0?` · Returned ${rupee(d.returned)}`:""}{!isSaleReturn&&due>0?` · Due ${rupee(due)}`:""}</Muted>
     </View>
    </View>
    <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
     <Button title="Print Receipt" variant="secondary" compact onPress={()=>void printDoc(d)}/>
     <Button title="Share" variant="secondary" compact onPress={()=>{const msg=`Bill #${d.id.slice(0,8)}\n${d.lines.map(l=>`${l.name}: ${l.quantity} ${l.unit} x ${rupee(l.price)} = ${rupee(l.total)}`).join("\n")}\nTotal: ${rupee(d.total)} | Paid: ${rupee(d.paid)}`;void Share.share({message:msg});}}/>
     {!isSaleReturn&&!d.voided&&due>0 && <Button title="Collect Due" compact onPress={()=>{setCollectDoc(d);setCollectAmt(due.toFixed(2));setCollectMethod("cash");}}/>}
     {!isSaleReturn&&!d.voided&&Number(d.total)-Number(d.returned)>0 && <Button title="Return Items" variant="secondary" compact onPress={()=>{const init:Record<number,string>={};d.lines.forEach(l=>{init[l.item_id]="0";});setReturnQtys(init);setReturnDoc(d);}}/>}
     {!isSaleReturn&&!d.voided && <Button title="Void" variant="secondary" compact onPress={()=>confirmAction("Void this sale bill?","Stock batches, loyalty points, and customer balances from this open-day bill will be reversed.","Void Bill",()=>void run(async()=>{await call(`documents/${d.id}/void/`,{reason:"Voided from counter"});await refresh();void qc.invalidateQueries();},"Bill voided cleanly."),true)}/>}
    </View>
   </Card>;
  });
 })()}</>;})() : <>
 <Card>
  <Heading>1. Pick or add POS machine</Heading>
  {devices.filter(d=>d.sales_enabled).length>0?<Chips value={posDevice} onChange={setPosDevice} options={devices.filter(d=>d.sales_enabled).map(d=>({value:String(d.id),label:`${d.name} (#${d.id})`}))}/>:<Muted>{devices.length?"None of your machines have EOD sales enabled yet — enable one below or add a new counter.":"No POS machine added yet. Add one below."}</Muted>}
  {devices.some(d=>!d.sales_enabled) && <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
   {devices.filter(d=>!d.sales_enabled).map(d=><Button key={d.id} title={`Enable ${d.name} (#${d.id})`} variant="secondary" onPress={()=>void run(async()=>{await call(`devices/${d.id}/`,{sales_enabled:true},"PATCH");setPosDevice(String(d.id));await refresh();},"Counter enabled for EOD sales!")}/>)}
  </View>}
  {field("New POS name (e.g. Main Counter)",posName,setPosName)}
  {action("Add POS machine",async()=>{const created=await call<Device>("devices/",{name:posName.trim(),manufacturer:"POS",model:posMode.toUpperCase(),transport:posMode==="api"?"internet":"computer_usb",sales_enabled:true,auto_sync:true,adapter:"generic_csv"});setPosDevice(String(created.id));setPosName("");await refresh();},"POS machine added!",!posName.trim())}
 </Card>
 {posMode==="api"&&<Card>
  <Heading>2. API Integration</Heading>
  <Muted>Send daily sales JSON to POST /api/retail/agent/{posDevice||"<id>"}/sales/ with header Authorization: Device &lt;token&gt;.</Muted>
  {action("Generate API token",async()=>{const r=await call<{token:string}>(`devices/${posDevice}/provision/`,{});setToken(r.token);},"API token ready!",!posDevice)}
  {!!token&&<Field label="One-time API token" value={token} editable={false} selectTextOnFocus/>}
 </Card>}
 {posMode==="agent"&&<Card>
  <Heading>2. Local Sync Agent</Heading>
  <Muted>Run scripts/retail-sync-agent.py on your billing PC (--sales-folder or --sqlite-db) to sync automatically.</Muted>
  {action("Generate agent token",async()=>{const r=await call<{token:string}>(`devices/${posDevice}/provision/`,{});setToken(r.token);},"Agent token ready!",!posDevice)}
  {!!token&&<Field label="One-time agent token" value={token} editable={false} selectTextOnFocus/>}
 </Card>}
 {posMode==="file"&&(()=>{
  const stageAndApplySales=async(payload:{date:string;csv:string}|FormData)=>{
   type StagedResp={id:string;status:string;preview_digest:string;errors:string[];rows:{code:string;name:string|null;sold_quantity:string}[]};
   const staged=await call<StagedResp>(`devices/${posDevice}/sales-report/`,payload);
   if(staged.status==="applied"){
    await refresh();void qc.invalidateQueries();
    setMessage("These billing-machine sales are already saved to stock.");
    return;
   }
   if(staged.errors?.length){
    await refresh();
    throw new Error(staged.errors[0]);
   }
   await call(`sales-reports/${staged.id}/`,{preview_digest:staged.preview_digest});
   await refresh();void qc.invalidateQueries();
   setMessage(`Stock updated! Deducted ${staged.rows.length} item(s) from today's sales.`);
  };
  return <Card>
  <Heading>2. CSV / Excel Import</Heading>
  <Muted>Pick a .csv or .xlsx sales file for {todayISO()} (or paste CSV text). Clean files deduct stock immediately in 1 step.</Muted>
  {action("Choose CSV / Excel file",async()=>{
   const res=await DocumentPicker.getDocumentAsync({type:["text/csv","text/comma-separated-values","text/plain","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","application/vnd.ms-excel","*/*"],copyToCacheDirectory:true});
   if(res.canceled)return;
   const asset=res.assets[0];
   const fileName=asset.name||"sales.csv";
   const isCsv=fileName.toLowerCase().endsWith(".csv")||String(asset.mimeType||"").toLowerCase().includes("csv");
   if(Platform.OS!=="web"&&isCsv){
    try{
     const text=await FileSystem.readAsStringAsync(asset.uri);
     await stageAndApplySales({date:todayISO(),csv:text});
     return;
    }catch{}
   }
   const form=new FormData();
   form.append("date",todayISO());
   if(Platform.OS==="web"){
    form.append("file",asset.file??await(await fetch(asset.uri)).blob(),fileName);
   }else{
    const mime=asset.mimeType||(fileName.toLowerCase().endsWith(".xlsx")?"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":"text/csv");
    form.append("file",{uri:asset.uri,name:fileName,type:mime} as unknown as Blob);
   }
   await stageAndApplySales(form);
  },undefined,!posDevice)}
  <LinkText onPress={()=>setSalesPasteOpen(v=>!v)}>{salesPasteOpen?"Hide paste CSV box":"Or paste sales CSV text directly"}</LinkText>
  {salesPasteOpen && <>
   <Field label="Paste CSV rows" multiline value={salesPasteCsv} onChangeText={setSalesPasteCsv} placeholder={"code,sold_quantity,sales_revenue\nVEG01,2.500,90.00"}/>
   {action("Upload & Update Stock",async()=>{
    await stageAndApplySales({date:todayISO(),csv:salesPasteCsv});
    setSalesPasteCsv("");setSalesPasteOpen(false);
   },undefined,!posDevice||!salesPasteCsv.trim())}
  </>}
 </Card>;})()}
 <Heading>Received POS sales ({salesReports.length})</Heading>
 {salesReports.length===0&&<Muted>No POS sales received yet.</Muted>}
 {salesReports.slice(0,listLimit).map(sr=><Card key={sr.id}>
  <Heading>{devices.find(d=>d.id===sr.device_id)?.name??`POS #${sr.device_id}`} · {sr.day__date}</Heading>
  <Muted>Status: {sr.status==="applied"?"Saved to stock":sr.status==="staged"?"Waiting to save":sr.status==="voided"?"Undone (stock restored)":sr.status}</Muted>
  {sr.status==="staged"&&<View style={{flexDirection:"row",gap:8}}>
   <View style={{flex:1}}>{action("Save to stock",async()=>{
    const detail=await call<{preview_digest:string;errors:string[]}>(`sales-reports/${sr.id}/`);
    if(detail.errors?.length)throw new Error(detail.errors[0]);
    await call(`sales-reports/${sr.id}/`,{preview_digest:detail.preview_digest});
    await refresh();void qc.invalidateQueries();
   },"Sales saved and stock updated!")}</View>
   <View style={{flex:1}}><Button title="Discard" variant="secondary" busy={busy} onPress={()=>void run(async()=>{await call(`sales-reports/${sr.id}/reject/`,{reason:"Discarded by owner"});await refresh();},"Staged file discarded.")}/></View>
  </View>}
  {sr.status==="applied"&&<Button title="Undo (Restore Stock)" variant="secondary" busy={busy} onPress={()=>confirmAction("Undo this sales upload?",`Stock deducted by ${sr.day__date} billing file will be restored and its POS sale reversed.`,"Yes, Undo",()=>void run(async()=>{
   await call(`sales-reports/${sr.id}/void/`,{reason:"Undone by owner"});
   await refresh();void qc.invalidateQueries();
  },"Sales upload undone and stock restored!"),true)}/>}
 </Card>)}
 </>}
 </>}
 {section==="Returns"&&<>
  <Card>
   <Heading>1. Customer Return (Restock or Waste)</Heading>
   <Muted>Customer brought an item back? Pick Restock if it is still good to sell, or Waste if it is spoiled or damaged.</Muted>
   {(barcodeFirst || showBarcodeRow) ? (
    <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
     <View style={{flex:1}}><Field label="Scan barcode / SKU + Enter" value={scanInput} onChangeText={setScanInput} placeholder="Scan or type code" returnKeyType="search" onSubmitEditing={()=>void handleScan(scanInput,"return")}/></View>
     <View style={{minWidth:88,flexShrink:0}}><Button title="Scan" variant="secondary" onPress={()=>setScanOpen("return")}/></View>
    </View>
   ) : (
    <View style={{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",alignItems:"center",gap:8}}>
     <LinkText onPress={()=>setScanOpen("return")}>Scan packaged item barcode</LinkText>
     <LinkText onPress={()=>setShowBarcodeRow(v=>!v)}>{showBarcodeRow?"Hide code box":"Type SKU / barcode"}</LinkText>
    </View>
   )}
   {productPicker}
   <Field label={selected?`Returned quantity (${selected.unit})`:"Returned quantity"} value={quantity} onChangeText={setQuantity} keyboardType="decimal-pad" editable={!busy}/>
   {!!selected && <Chips value={quantity} onChange={setQuantity} options={quickQtys(selected.unit).map(q=>({value:q.value,label:`${q.label} ${selected.unit}`}))}/>}
   {!!selected && !!quantity.trim() && isWholeUnit(selected.unit) && !Number.isInteger(Number(quantity)) && (
    <Notice message={`${selected.unit} must be a whole number (e.g. 1, 2).`}/>
   )}
   <Muted>Step 2: What happens to this returned item?</Muted>
   <Chips
    value={retDisposition}
    onChange={v=>setRetDisposition(v as "restock"|"waste")}
    options={[
     {value:"restock",label:"Restock (+ Add to Stock)"},
     {value:"waste",label:"Waste (+ Add to Waste)"},
    ]}
   />
   <Muted>
    {retDisposition==="restock"
     ?"Good item: returned quantity is added back to shelf stock."
     :"Spoiled / damaged: shelf stock stays unchanged, and its cost is added to Today's Waste."}
   </Muted>
   {retDisposition==="waste" && <>
    <Muted>Waste reason</Muted>
    {wastageTypes.length>0
     ?<Chips value={retWastageType} onChange={setRetWastageType} options={wastageTypes.map(wt=>({value:String(wt.id),label:wt.name}))}/>
     :<Muted>Default return spoilage reason will be used.</Muted>}
   </>}
   {field(selected?`Refund rate for 1 ${selected.unit} (₹)`:"Refund rate for 1 (₹)",price,setPrice,true)}
   {!!selected && !!quantity.trim() && Number.isFinite(Number(quantity)) && Number(quantity)>0 && (
    <Heading>Refund Total: {rupee(Number(quantity)*Number((price.trim()||selected.selling_price)||0))}</Heading>
   )}
   <Muted>Step 3: How did you refund the customer?</Muted>
   <Chips
    value={retRefundMethod}
    onChange={v=>setRetRefundMethod(v as "cash"|"upi"|"none")}
    options={[
     {value:"cash",label:"Cash Refund"},
     {value:"upi",label:"UPI / GPay Refund"},
     {value:"none",label:"Exchange / Credit (No Cash)"},
    ]}
   />
   <LinkText onPress={()=>setShowCustomerPick(v=>!v)}>
    {showCustomerPick?"Hide customer & note":(customerId||retNote.trim()?"Edit customer or note":"+ Optional: Link customer or add note")}
   </LinkText>
   {showCustomerPick && <>
    <Muted>Customer (optional)</Muted>
    <Chips value={customerId} onChange={setCustomerId} options={[{value:"",label:"Walk-in customer"},...customers.filter(c=>c.active).map(c=>({value:String(c.id),label:c.name}))]}/>
    {field("Return note / reason (optional)",retNote,setRetNote)}
   </>}
   {action(retDisposition==="waste"?"Save Return as Waste":"Save Return & Restock",async()=>{
    if(!selected)throw new Error("Pick the returned product first.");
    const qty=Number(quantity);
    if(!quantity.trim()||!Number.isFinite(qty)||qty<=0)throw new Error("Enter a returned quantity greater than 0.");
    if(isWholeUnit(selected.unit)&&!Number.isInteger(qty))throw new Error(`${selected.unit} must be a whole number.`);
    const unitRate=price.trim()?Number(price):Number(selected.selling_price);
    if(!Number.isFinite(unitRate)||unitRate<0)throw new Error("Refund rate must be ₹0 or more.");
    await call("returns/",{
     id:id("cust_return"),
     item_id:selected.id,
     quantity:quantity.trim(),
     disposition:retDisposition,
     refund_price:unitRate.toFixed(2),
     refund_method:retRefundMethod,
     ...(retDisposition==="waste"&&retWastageType?{wastage_type_id:Number(retWastageType)}:{}),
     ...(customerId?{customer_id:Number(customerId)}:{}),
     ...(retNote.trim()?{notes:retNote.trim()}:{}),
    });
    done("cust_return");
    setQuantity("");
    setRetNote("");
    await refresh();
    void qc.invalidateQueries();
   },retDisposition==="waste"?"Customer return saved to Waste!":"Customer return added back to Stock!",!selected||!quantity.trim()||!(Number(quantity)>0)||(isWholeUnit(selected.unit)&&!Number.isInteger(Number(quantity))))}
  </Card>
  <Heading>Recent Customer Returns ({returnDocs.length})</Heading>
  {returnDocs.length===0 && <Muted>No customer returns logged yet.</Muted>}
  {returnDocs.slice(0,listLimit).map(d=>{
   const disp=d.disposition==="waste"?"Waste":"Restock";
   const rm=d.refund_method==="upi"?"UPI":d.refund_method==="none"?"No cash":"Cash";
   return <Card key={d.id}>
    <Heading>{d.lines[0]?.name??"Returned item"} ({d.lines[0]?.quantity} {d.lines[0]?.unit}) · {disp}</Heading>
    <Muted>{new Date(d.created_at).toLocaleString()} · Refund {rupee(d.total)} ({rm}){d.customer_name?` · ${d.customer_name}`:""}{d.voided?" · VOIDED":""}</Muted>
    {!!d.notes && <Muted>{d.notes}</Muted>}
    {!d.voided && <Button title="Void Return" variant="secondary" busy={busy} onPress={()=>confirmAction("Void this return?","Reverses the stock or waste entry and refund for this return.","Yes, Void",()=>void run(async()=>{
     await call(`documents/${d.id}/void/`,{reason:"Voided customer return"});
     await refresh();
     void qc.invalidateQueries();
    },"Return voided!"),true)}/>}
   </Card>;
  })}
 </>}
 {section==="Inventory"&&<>
 <Card>
  <Heading>1. Add or Update Stock</Heading>
  <Muted>Use this when morning stock arrives or to adjust damaged stock. Pick items, type how many, then tap Save.</Muted>
  <Button title={stockDrafts.length?`+ Pick more products (${stockDrafts.length} picked)`:"+ Pick products"} onPress={()=>{setPickerTarget("stock");setPickerOpen(true);}}/>
  {barcodeFirst ? (
   <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
    <View style={{flex:1}}><Field label="Quick scan barcode / SKU" value={scanInput} onChangeText={setScanInput} placeholder="Scan or type code" returnKeyType="search" onSubmitEditing={()=>void handleScan(scanInput,"stock")}/></View>
    <View style={{minWidth:88,flexShrink:0}}><Button title="Scan" variant="secondary" onPress={()=>setScanOpen("stock")}/></View>
   </View>
  ) : (
   <LinkText onPress={()=>setScanOpen("stock")}>Or scan packaged barcode</LinkText>
  )}
  {stockDrafts.map((d,idx)=><Card key={d.item_id}>
   <View style={{flexDirection:"row",alignItems:"center",gap:12}}>
    <ProductIcon name={d.name} category={d.category} iconKey={d.icon_key} photoUrl={d.photo_url} size={44}/>
    <View style={{flex:1,minWidth:0}}><Heading>{d.name}</Heading><Muted>{d.unit}</Muted></View>
    <LinkText onPress={()=>setStockDrafts(prev=>prev.filter(x=>x.item_id!==d.item_id))}>Remove</LinkText>
   </View>
   <Chips value={d.mode} onChange={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,mode:v as "add"|"remove"}:x))} options={[{value:"add",label:"+ Add"},{value:"remove",label:"- Remove"}]}/>
   <Field label={d.mode==="add"?`Add how many (${d.unit})`:`Remove how many (${d.unit})`} value={d.qty} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,qty:v}:x))} keyboardType="decimal-pad" editable={!busy}/>
   {d.mode==="add"&&<>
    <Field label={`Buy price for 1 ${d.unit} (₹, optional)`} value={d.buyPrice} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,buyPrice:v}:x))} keyboardType="decimal-pad" editable={!busy}/>
    <Field label={`Regular rate for 1 ${d.unit} (₹, optional)`} value={d.regularPrice} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,regularPrice:v}:x))} keyboardType="decimal-pad" editable={!busy}/>
    <Field label={`Discount / Sell price for 1 ${d.unit} (₹, optional)`} value={d.discountPrice} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,discountPrice:v}:x))} keyboardType="decimal-pad" editable={!busy}/>
    <Field label="Expiry date (YYYY-MM-DD, optional)" value={d.expiry} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,expiry:v}:x))} placeholder="2027-01-15" editable={!busy}/>
   </>}
   {d.mode==="remove"&&<>
    <Muted>Why are you removing stock?</Muted>
    <Chips value={d.removeType} onChange={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,removeType:v as "correction"|"waste"}:x))} options={[{value:"correction",label:"Correction (Typo / Count)"},{value:"waste",label:"Spoiled / Waste (+ Add to Waste)"}]}/>
    <Muted>{d.removeType==="waste"?"Deducts from shelf stock AND logs the loss in Today's Waste & Profit reports.":"Deducts from shelf stock as a count correction only (does NOT add to Waste)."}</Muted>
    {d.removeType==="waste" ? <>
     <Muted>Waste reason</Muted>
     {wastageTypes.length>0
      ?<Chips value={d.wastageTypeId||retWastageType} onChange={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,wastageTypeId:v}:x))} options={wastageTypes.map(wt=>({value:String(wt.id),label:wt.name}))}/>
      :<Muted>Default spoilage reason will be used.</Muted>}
    </> : (
     <Field label="Reason for correction (required)" value={d.reason} onChangeText={v=>setStockDrafts(prev=>prev.map((x,i)=>i===idx?{...x,reason:v}:x))} placeholder="e.g. Typo in morning entry" editable={!busy}/>
    )}
   </>}
  </Card>)}
  {stockDrafts.length>0 && action(`Save all stock (${stockDrafts.filter(d=>d.qty.trim()&&Number.isFinite(Number(d.qty))&&Number(d.qty)>0).length})`,async()=>{
   const valid=stockDrafts.filter(d=>d.qty.trim()&&Number.isFinite(Number(d.qty))&&Number(d.qty)>0);
   if(!valid.length)throw new Error("Type a number greater than 0 for at least one item.");
   for(const d of valid){
    if(d.mode==="remove"&&d.removeType==="correction"&&!d.reason.trim()){
     throw new Error(`Enter a reason for removing ${d.name} (or switch to Spoiled / Waste).`);
    }
   }
   const collectedWarnings:MarginWarning[]=[];
   for(const d of valid){
    const signed=d.mode==="remove"?String(-Math.abs(Number(d.qty))):String(Math.abs(Number(d.qty)));
    const hasPrice=d.mode==="add"&&d.buyPrice.trim()&&Number.isFinite(Number(d.buyPrice))&&Number(d.buyPrice)>=0;
    const hasExp=d.mode==="add"&&d.expiry.trim().length>0;
    const wtId=d.wastageTypeId||retWastageType;
    const wtName=wastageTypes.find(w=>String(w.id)===wtId)?.name??"Spoiled / Waste";
    const adjRes=await call<Stock & {margin_warnings?:MarginWarning[]}>("stock/adjust/",{
     id:d.id,
     item_id:d.item_id,
     quantity:signed,
     reason:d.mode==="add"?"Added stock":(d.removeType==="waste"?wtName:d.reason.trim()),
     ...(d.mode==="remove"?{disposition:d.removeType}:{}),
     ...(d.mode==="remove"&&d.removeType==="waste"&&wtId?{wastage_type_id:Number(wtId)}:{}),
     ...(hasPrice?{unit_cost:d.buyPrice.trim()}:{}),
     ...(hasExp?{expiry:d.expiry.trim()}:{}),
    });
    if(adjRes.margin_warnings?.length)collectedWarnings.push(...adjRes.margin_warnings);
    if(d.mode==="add"){
     const regOk=d.regularPrice.trim()&&Number.isFinite(Number(d.regularPrice))&&Number(d.regularPrice)>=0;
     const discOk=d.discountPrice.trim()&&Number.isFinite(Number(d.discountPrice))&&Number(d.discountPrice)>=0;
     if(regOk||discOk){
      await api(`/items/${d.item_id}/`,{method:"PATCH",body:{...(regOk?{regular_price:d.regularPrice.trim()}:{}),...(discOk?{selling_price:d.discountPrice.trim()}:{})}},userId);
     }
    }
   }
   if(collectedWarnings.length)setMarginWarnings(collectedWarnings);
   setStockDrafts([]);
   await refresh();void qc.invalidateQueries();
  },"Stock saved!",!stockDrafts.some(d=>d.qty.trim()&&Number.isFinite(Number(d.qty))&&Number(d.qty)>0))}
 </Card>
 <Heading>2. Stock Left in Shop ({stock.length})</Heading>{stock.length===0&&<Muted>No stock added yet. Tap + Pick products above.</Muted>}{stock.slice(0,listLimit).map(st=>{const prod=products.find(p=>p.id===st.item_id);return <Card key={st.item_id}><View style={{flexDirection:"row",alignItems:"center",gap:12}}><ProductIcon name={st.name} category={prod?.category??st.category??"vegetable"} iconKey={prod?.icon_key??st.icon_key} photoUrl={prod?.photo_url??st.photo_url} size={44}/><View style={{flex:1,minWidth:0}}><Heading>{st.name}</Heading><Muted>{st.quantity} {st.unit} left · Avg buy {rupee(st.average_cost)}</Muted></View></View></Card>;})}
 <Button title="3. Print A4 Price Labels" variant="secondary" onPress={()=>setShowLabels(true)}/>
 <Button title={showStockTools?"Hide extra stock tools":(repackFirst?"More stock tools (pack/split, quick edit, history)":"More stock tools (quick edit, history)")} variant="secondary" onPress={()=>setShowStockTools(x=>!x)}/>
 {showStockTools && <>
 <Card><Heading>Quick edit product price or barcode</Heading><Muted>Change an item&apos;s buy price, selling price, or barcode, or open All Products.</Muted><Button title="Open all products" variant="secondary" onPress={()=>router.push("/items")}/>{productPicker}{!!selected && <>{field("Buy price (₹)",purchase,setPurchase,true)}{field("Sell price (₹)",selling,setSelling,true)}{field("Item code (optional)",code,setCode)}{field("Barcode (optional)",barcode,setBarcode)}<Chips value={category} onChange={setCategory} options={[{value:"",label:"No group"},...categories.map(c=>({value:String(c.id),label:c.name}))]}/>{action("Save item",async()=>{await api(`/items/${selected.id}/`,{method:"PATCH",body:{code,barcode,cost_price:purchase,selling_price:selling,retail_category:category?Number(category):null}},userId);await refresh();void qc.invalidateQueries();},"Item saved.")}{action("Print price label",async()=>{const r=await call<{html:string}>(`labels/${selected.id}/`);await printHtml(r.html);},"Sent to printer.")}</>}</Card>
 <Card><Heading>Make a new group</Heading>{field("Group name",name,setName)}{action("Save group",async()=>{await call("categories/",{name});setName("");await refresh();},"Group saved.")}</Card>
 {(repackFirst || showRepackTool) ? <Card>
  <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
   <View style={{flex:1,minWidth:0}}><Heading>Pack or split stock</Heading></View>
   {!repackFirst && <LinkText onPress={()=>setShowRepackTool(false)}>Hide</LinkText>}
  </View>
  <Muted>Example: unpack 1 rice sack into 25 kg loose stock, or convert kg to gram.</Muted>
  {(()=>{const srcP=products.find(x=>String(x.id)===convSrc);const dstP=products.find(x=>String(x.id)===convDst);return <>
   <Button title={srcP?`Source: ${srcP.name_en} (${srcP.unit})`:"Pick source product"} variant="secondary" onPress={()=>{setPickerTarget("convSrc");setPickerOpen(true);}}/>
   {!!srcP?.base_unit && Number(srcP.conversion_factor??0)>0 && <Muted>Configured rule: 1 {srcP.unit} = {srcP.conversion_factor} {srcP.base_unit}</Muted>}
   {field("Quantity to convert / unpack",convQty,setConvQty,true)}
   <Muted>Target unit</Muted>
   <Chips value={convUnit} onChange={setConvUnit} options={PRODUCT_UNITS}/>
   <Button title={dstP?`Move stock into: ${dstP.name_en} (${dstP.unit})`:"Pick target product (optional — calculate only)"} variant="secondary" onPress={()=>{setPickerTarget("convDst");setPickerOpen(true);}}/>
   {!!convDst && <Button title="Clear target (calculate only)" variant="secondary" onPress={()=>setConvDst("")}/>}
  </>;})()}
  {action("Convert / Repack stock",async()=>{
   if(!convSrc||!convQty.trim()||!(Number(convQty)>0))throw new Error("Pick a source item and enter quantity > 0.");
   const res=await call<{source_item:string;source_quantity:string;source_unit:string;converted_quantity:string;target_unit:string;repacked:boolean}>("stock/convert/",{
    id:Crypto.randomUUID(),
    source_item_id:Number(convSrc),
    quantity:convQty.trim(),
    target_unit:convUnit,
    ...(convDst?{target_item_id:Number(convDst)}:{})
   });
   setConvQty("");
   await refresh();void qc.invalidateQueries();
   setMessage(res.repacked?`Repacked ${res.source_quantity} ${res.source_unit} of ${res.source_item} into ${res.converted_quantity} ${res.target_unit}.`:`Converted: ${res.source_quantity} ${res.source_unit} = ${res.converted_quantity} ${res.target_unit}.`);
  },undefined,!convSrc||!convQty.trim())}
 </Card> : <LinkText onPress={()=>setShowRepackTool(true)}>+ Unpack / split bulk sack or box stock</LinkText>}
 <View style={{flexDirection:"row",gap:8}}><View style={{flex:1}}>{action("Stock moves",async()=>setHistory(await list("movements/")))}</View><View style={{flex:1}}>{action("Price changes",async()=>setHistory(await list("prices/")))}</View></View>{history.slice(0,listLimit).map(h=>{const hp=products.find(p=>p.name_en===h.name||p.id===h.item_id);return <Card key={h.id}><View style={{flexDirection:"row",alignItems:"center",gap:10}}><ProductIcon name={h.name??"Product"} category={hp?.category??h.category??"vegetable"} iconKey={hp?.icon_key??h.icon_key} photoUrl={hp?.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{h.name??"Price change"} {h.kind??""}</Heading><Muted>{h.quantity??`${rupee(h.purchase_price??0)} buy · ${rupee(h.selling_price??0)} sell`} · {new Date(h.created_at).toLocaleString()}</Muted></View></View></Card>;})}
 </>}
 </>}
 {section==="Suppliers"&&<>
  <Card>
   <Heading>Wholesalers &amp; Purchase Bills</Heading>
   <Muted>Record goods bought from wholesalers, reorder low-stock items, and pay supplier credit balances.</Muted>
   <Heading>Total to pay suppliers: {rupee(suppliers.reduce((s,x)=>s+Number(x.balance_due??0),0))}</Heading>
   <Muted>{suppliers.filter(s=>Number(s.balance_due??0)>0).length} supplier(s) with open bills · Overdue {rupee(suppliers.reduce((s,x)=>s+Number(x.overdue_amount??0),0))}</Muted>
   <Chips value={supFilter} onChange={v=>setSupFilter(v as "all"|"due"|"overdue")} options={[{value:"all",label:"All Suppliers"},{value:"due",label:"Due > ₹0"},{value:"overdue",label:"Overdue"}]}/>
   <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
    <Button title={showPurchaseBill&&!poMode?"Hide Purchase Form":"+ Record Purchase Bill"} onPress={()=>{setPoMode(false);setShowPurchaseBill(x=>poMode?true:!x);}}/>
    <Button title={showPurchaseBill&&poMode?"Hide PO Form":"+ Create Purchase Order (PO)"} variant="secondary" onPress={()=>{setPoMode(true);setShowPurchaseBill(x=>!poMode?true:!x);}}/>
    <Button title="Export Suppliers CSV" variant="secondary" onPress={()=>void run(async()=>{const res=await call<{csv:string}>("export/?kind=suppliers");await shareCsv(res.csv,"suppliers");},"Supplier CSV ready.")}/>
   </View>
  </Card>
  {showPurchaseBill && (()=>{
   const canLine=fresh&&!!selected&&!!quantity.trim()&&Number.isFinite(Number(quantity))&&Number(quantity)>0&&(!isWholeUnit(selected.unit)||Number.isInteger(Number(quantity)))&&!!price.trim()&&Number.isFinite(Number(price))&&Number(price)>=0;
   const pendingLine=canLine&&!purRows.some(r=>r.item_id===selected!.id)?[{item_id:selected!.id,quantity,price,...(expiry.trim()?{expiry:expiry.trim()}:{})}]:[];
   const purLines=purRows.length?purRows:pendingLine;
   const purTotal=purLines.reduce((s,r)=>s+Number(r.quantity)*Number(r.price),0);
   return <Card>
    <Heading>{poMode?"Create Supplier Purchase Order (PO)":"Record Supplier Purchase Bill"}</Heading>
    <Muted>{poMode?"Prepare a PO to WhatsApp/print to supplier without changing stock yet — convert to Purchase Bill once goods arrive.":"Pick supplier, add items received, choose credit or paid, and optionally snap the bill photo."}</Muted>
    <Muted>Supplier (required):</Muted>
    {supplierPicker}
    {!poMode && field("Supplier invoice # (optional)",number,setNumber)}
    {barcodeFirst && (
     <View style={{flexDirection:"row",gap:8,alignItems:"flex-end"}}>
      <View style={{flex:1}}><Field label="Scan barcode / SKU" value={scanInput} onChangeText={setScanInput} placeholder="Scan or type code" returnKeyType="search" onSubmitEditing={()=>void handleScan(scanInput,"purchase")}/></View>
      <View style={{minWidth:88,flexShrink:0}}><Button title="Scan" variant="secondary" onPress={()=>setScanOpen("purchase")}/></View>
     </View>
    )}
    {productPicker}
    {!barcodeFirst && <LinkText onPress={()=>setScanOpen("purchase")}>Scan packaged item barcode</LinkText>}
    {field("Qty ordered / received",quantity,setQuantity,true)}
    {field("Buy rate for 1 (₹)",price,setPrice,true)}
    {!poMode && <Field label="Expiry date (YYYY-MM-DD, optional)" value={expiry} onChangeText={setExpiry} placeholder="2027-01-15" editable={!busy}/>}
    <Button title="+ Add item" variant="secondary" disabled={!canLine||busy} onPress={()=>{if(!selected)return;setError("");if(purRows.some(r=>r.item_id===selected.id)){setError("This item is already added.");return;}setPurRows([...purRows,{item_id:selected.id,quantity,price,...(!poMode&&expiry.trim()?{expiry:expiry.trim()}:{})}]);setQuantity("");setExpiry("");}}/>
    {purRows.map(r=>{const rp=products.find(p=>p.id===r.item_id);return <Card key={r.item_id}><View style={{flexDirection:"row",alignItems:"center",gap:10}}><ProductIcon name={rp?.name_en??String(r.item_id)} category={rp?.category??"vegetable"} iconKey={rp?.icon_key} photoUrl={rp?.photo_url} size={36}/><View style={{flex:1,minWidth:0}}><Heading>{rp?.name_en??r.item_id}</Heading><Muted>{r.quantity} × {rupee(r.price)}{r.expiry?` · Exp ${r.expiry}`:""}</Muted></View><Button title="Remove" variant="secondary" compact onPress={()=>setPurRows(purRows.filter(x=>x.item_id!==r.item_id))}/></View></Card>;})}
    <Heading>Total {rupee(purTotal)}</Heading>
    {poMode ? action("Save & Share PO",async()=>{
     if(!supplier)throw new Error("Pick a supplier first.");
     if(!purLines.length)throw new Error("Add at least one item.");
     const po=await call<Quotation>("quotations/",{id:id("po"),order_kind:"purchase",supplier_id:Number(supplier),lines:purLines});
     done("po");setPurRows([]);setQuantity("");setProduct("");setShowPurchaseBill(false);
     await refresh();setMessage(`Purchase Order #${po.id.slice(0,8)} saved!`);
    },"PO saved!",!supplier||!purLines.length) : <>
     <Muted>Payment method</Muted>
     <Chips value={purPayMethod} onChange={v=>{setPurPayMethod(v as "none"|"cash"|"upi"|"bank");if(v==="none")setPurPaid("");}} options={[{value:"none",label:"Credit (Due)"},{value:"cash",label:"Cash Drawer"},{value:"upi",label:"UPI / GPay"},{value:"bank",label:"Bank"}]}/>
     {purPayMethod!=="none" && field("Paid now (₹, leave blank for full bill)",purPaid,setPurPaid,true)}
     <View style={{flexDirection:"row",gap:8,alignItems:"center"}}>
      <View style={{flex:1}}><Button title={photo?"Retake Bill Photo":"Snap Bill Photo (optional)"} variant="secondary" onPress={()=>setCamera(true)}/></View>
      {!!photo && <Button title="Remove Photo" variant="secondary" compact onPress={()=>setPhoto("")}/>}
     </View>
     {!!photo && <Photo uri={photo} label="Supplier invoice photo" style={{height:140,borderRadius:12}}/>}
     {action("Save Purchase Bill",async()=>{
      if(!supplier)throw new Error("Pick a supplier first.");
      if(!purLines.length)throw new Error("Add at least one item.");
      const hasPart=purPayMethod!=="none"&&purPaid.trim().length>0;
      if(hasPart&&(!Number.isFinite(Number(purPaid))||Number(purPaid)<0||Number(purPaid)>purTotal))throw new Error("Paid now must be between ₹0 and bill total.");
      const posted=await call<Document>("documents/",{id:id("purchase"),kind:"purchase",supplier_id:Number(supplier),number:number.trim(),paid_method:purPayMethod,...(hasPart?{paid_amount:purPaid.trim()}:{}),lines:purLines});
      if(photo)await uploadPhoto(posted.id,photo);
      if(posted.margin_warnings?.length)setMarginWarnings(posted.margin_warnings);
      done("purchase");setPurRows([]);setQuantity("");setProduct("");setExpiry("");setNumber("");setPurPaid("");setPhoto("");setShowPurchaseBill(false);
      await refresh();void qc.invalidateQueries();
     },"Purchase bill saved and stock updated!",!supplier||!purLines.length)}
    </>}
   </Card>;
  })()}
  {!!payingSup && <Card>
   <Heading>Pay {payingSup.name}</Heading>
   <Muted>Open payable balance: {rupee(payingSup.balance_due??0)}</Muted>
   {field("Pay amount (₹)",supPayAmt,setSupPayAmt,true)}
   <Chips value={supPayMethod} onChange={v=>setSupPayMethod(v as "cash"|"upi"|"bank"|"card")} options={[{value:"cash",label:"Cash Drawer"},{value:"upi",label:"UPI / GPay"},{value:"bank",label:"Bank"},{value:"card",label:"Card"}]}/>
   {field("Note / Ref (optional)",supPayRef,setSupPayRef)}
   <View style={{flexDirection:"row",gap:8}}>
    <View style={{flex:1}}>{action("Confirm Payment",async()=>{
     const amt=Number(supPayAmt);
     if(!Number.isFinite(amt)||amt<=0)throw new Error("Enter a valid payment amount.");
     if(!supPayUuid.current)supPayUuid.current=Crypto.randomUUID();
     const res=await call<{paid:string;remaining_due:string}>(`suppliers/${payingSup.id}/pay/`,{id:supPayUuid.current,amount:supPayAmt.trim(),method:supPayMethod,reference:supPayRef.trim()});
     supPayUuid.current=null;setPayingSup(null);setSupPayAmt("");setSupPayRef("");
     await refresh();void qc.invalidateQueries();
     setMessage(`Paid ${rupee(res.paid)} to ${payingSup.name}. Remaining due: ${rupee(res.remaining_due)}.`);
    })}</View>
    <View style={{flex:1}}><Button title="Cancel" variant="secondary" onPress={()=>{supPayUuid.current=null;setPayingSup(null);}}/></View>
   </View>
  </Card>}
  {!!supLedger && <Card>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
    <View style={{flex:1,minWidth:0}}><Heading>{supLedger.supplier.name} · Ledger</Heading></View>
    <LinkText onPress={()=>setSupLedger(null)}>Close</LinkText>
   </View>
   <Muted>Payable due: {rupee(supLedger.balance_due)}{supLedger.oldest_due_days>0?` · Oldest ${supLedger.oldest_due_days}d`:""}</Muted>
   <Button title="Print Statement" variant="secondary" onPress={()=>{void printHtml(supLedger.statement_html);}}/>
   {supLedger.bills.slice(0,10).map(b=><Muted key={b.id}>{b.date} · Bill {rupee(b.total)} · Paid {rupee(b.paid)} · Due {rupee(b.balance_due)}</Muted>)}
  </Card>}
  <Card>
   <Heading>Low-stock restock list ({restock?.count??0})</Heading>
   <Muted>Estimated restock budget: {rupee(restock?.total_estimated_cost??0)}</Muted>
   {restock && restock.items.length>0 ? <>
    {restock.items.slice(0,12).map(r=><View key={r.item_id} style={{flexDirection:"row",alignItems:"center",gap:10,paddingVertical:4}}>
     <ProductIcon name={r.name} category={r.category} iconKey={r.icon_key} photoUrl={r.photo_url} size={34}/>
     <View style={{flex:1,minWidth:0}}>
      <Heading>{r.name}</Heading>
      <Muted>Stock {r.current_qty} / min {r.min_stock_threshold} {r.unit} · Order {r.recommended_qty} {r.unit} (~{rupee(r.estimated_cost)})</Muted>
      {!!r.last_supplier_name && <Muted>Last supplier: {r.last_supplier_name}</Muted>}
     </View>
    </View>)}
    <Button title="Share Order (WhatsApp / Text)" onPress={()=>{void Share.share({message:restock.whatsapp_text});}}/>
    <Button title="Load into Stock Intake" variant="secondary" onPress={()=>{
     setStockDrafts(restock.items.map(r=>({id:Crypto.randomUUID(),item_id:r.item_id,name:r.name,category:r.category,icon_key:r.icon_key,photo_url:r.photo_url,unit:r.unit,mode:"add",qty:r.recommended_qty,buyPrice:r.unit_cost,regularPrice:"",discountPrice:"",expiry:"",removeType:"correction",reason:"",wastageTypeId:retWastageType})));
     switchSection("Inventory");
     setMessage(`Loaded ${restock.items.length} low-stock item(s) into Stock Intake.`);
    }}/>
   </> : <Muted>All active products with minimum thresholds are stocked cleanly.</Muted>}
  </Card>
  {quotations.filter(q=>q.order_kind==="purchase").length>0 && <>
   <Heading>Open Purchase Orders ({quotations.filter(q=>q.order_kind==="purchase").length})</Heading>
   {quotations.filter(q=>q.order_kind==="purchase").slice(0,listLimit).map(po=><Card key={po.id}>
    <Heading>PO #{po.id.slice(0,8)} · {po.supplier_name||po.customer_display}</Heading>
    <Muted>{po.lines.map(l=>`${l.name} (${l.quantity} ${l.unit})`).join(", ")} · Est {rupee(po.total)}</Muted>
    <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
     {action("Receive & Convert to Bill",async()=>{
      await call(`quotations/${po.id}/convert/`,{document_id:Crypto.randomUUID(),paid_method:"none"});
      await refresh();void qc.invalidateQueries();
     },"PO converted into stock & Purchase Bill!",false,true)}
     <Button title="Share PO" variant="secondary" compact onPress={()=>{void Share.share({message:po.whatsapp_text});}}/>
     <Button title="Print PO" variant="secondary" compact onPress={()=>void run(async()=>{const r=await call<{html:string}>(`quotations/${po.id}/printout/?width=${width}`);await printHtml(r.html);},"Print dialog sent.")}/>
     {action("Cancel",async()=>{await call(`quotations/${po.id}/cancel/`,{});await refresh();},undefined,false,true)}
    </View>
   </Card>)}
  </>}
  {(showSupplierForm || editingSupplier!==null) ? <Card>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}>
    <Heading>{editingSupplier?"Edit supplier":"New supplier"}</Heading>
    <LinkText onPress={()=>{setShowSupplierForm(false);setEditingSupplier(null);setName("");setPhone("");setEmail("");setAddress("");setSupGst("");setSupTerms("0");setSupNotes("");}}>Cancel</LinkText>
   </View>
   {field("Supplier name",name,setName)}{field("Phone",phone,setPhone)}{field("Email",email,setEmail)}{field("Address",address,setAddress)}{field("GSTIN (optional)",supGst,setSupGst)}{field("Payment terms (days, e.g. 15)",supTerms,setSupTerms,true)}{field("Notes (optional)",supNotes,setSupNotes)}{action("Save supplier",async()=>{await call(editingSupplier?`suppliers/${editingSupplier}/`:"suppliers/",{name,phone,email,address,gst_number:supGst.trim(),payment_terms_days:Number.parseInt(supTerms||"0",10)||0,notes:supNotes.trim()},editingSupplier?"PATCH":"POST");setName("");setPhone("");setEmail("");setAddress("");setSupGst("");setSupTerms("0");setSupNotes("");setEditingSupplier(null);setShowSupplierForm(false);await refresh();},"Supplier saved.")}
  </Card> : <Button title="+ Add New Supplier" variant="secondary" onPress={()=>setShowSupplierForm(true)}/>}
  {suppliers.filter(s=>supFilter==="all"||(supFilter==="due"&&Number(s.balance_due??0)>0)||(supFilter==="overdue"&&Number(s.overdue_amount??0)>0)).slice(0,listLimit).map(s=><Card key={s.id}>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",gap:8}}>
    <View style={{flex:1,minWidth:0}}><Heading>{s.name}</Heading><Muted>{s.phone||"No phone"} · {s.active?"Active":"Inactive"}{s.gst_number?` · GST ${s.gst_number}`:""}{(s.payment_terms_days??0)>0?` · ${s.payment_terms_days}d terms`:""}{s.open_invoices?` · ${s.open_invoices} open bill(s)`:""}</Muted>{Number(s.overdue_amount??0)>0 && <Muted>OVERDUE: {rupee(s.overdue_amount??0)}</Muted>}</View>
    {Number(s.balance_due??0)>0 && <Heading>{rupee(s.balance_due??0)}</Heading>}
   </View>
   <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
    {Number(s.balance_due??0)>0 && <Button title="Pay Due" compact onPress={()=>{supPayUuid.current=Crypto.randomUUID();setPayingSup(s);setSupPayAmt(String(s.balance_due??""));setSupPayMethod("cash");setSupPayRef("");}}/>}
    <Button title="Statement" variant="secondary" compact onPress={()=>void run(async()=>{setSupLedger(await call<SupplierLedger>(`suppliers/${s.id}/ledger/`));})}/>
    <Button title="Edit" variant="secondary" compact onPress={()=>{setEditingSupplier(s.id);setName(s.name);setPhone(s.phone);setEmail(s.email);setAddress(s.address);setSupGst(s.gst_number??"");setSupTerms(String(s.payment_terms_days??0));setSupNotes(s.notes??"");}}/>
    {action(s.active?"Deactivate":"Activate",async()=>{await call(`suppliers/${s.id}/`,{active:!s.active},"PATCH");await refresh();},undefined,false,true)}
   </View>
  </Card>)}
  {docs.filter(d=>d.kind==="purchase").length>0 && <>
   <Heading>Recent Purchase Bills</Heading>
   {docs.filter(d=>d.kind==="purchase").slice(0,listLimit).map(d=>{
    const due=Math.max(0,Number(d.total)-Number(d.paid)-Number(d.returned));
    return <Card key={d.id}>
     <Heading>{d.supplier_name||"Supplier"} · {d.number||"#"+d.id.slice(0,8)}</Heading>
     <Muted>{new Date(d.created_at).toLocaleString()} · {d.lines.map(l=>`${l.name} (${l.quantity})`).join(", ")}</Muted>
     <Muted>Total {rupee(d.total)} · Paid {rupee(d.paid)}{Number(d.returned)>0?` · Returned ${rupee(d.returned)}`:""}{due>0?` · Due ${rupee(due)}`:""}{d.photo_url?" · Photo attached":""}</Muted>
     <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
      <Button title="Print Bill" variant="secondary" compact onPress={()=>void printDoc(d)}/>
      <Button title="Duplicate Bill" variant="secondary" compact onPress={()=>{if(d.supplier_id)setSupplier(String(d.supplier_id));setPurRows(d.lines.map(l=>({item_id:l.item_id,quantity:l.quantity,price:l.price})));setPoMode(false);setShowPurchaseBill(true);setMessage("Loaded items from past purchase bill — edit & save.");}}/>
      {!d.voided&&due>0 && <Button title="Pay Due" compact onPress={()=>{setCollectDoc(d);setCollectAmt(due.toFixed(2));setCollectMethod("cash");}}/>}
      {!d.voided&&Number(d.total)-Number(d.returned)>0 && <Button title="Return Items" variant="secondary" compact onPress={()=>{const init:Record<number,string>={};d.lines.forEach(l=>{init[l.item_id]="0";});setReturnQtys(init);setReturnDoc(d);}}/>}
     </View>
    </Card>;
   })}
  </>}
 </>}
 {section==="Expenses"&&<><Card>
  <Heading>Shop spend &amp; cash transfers</Heading>
  <Muted>Log operating expenses, bank cash deposits, or owner cash withdrawals cleanly without distorting profit.</Muted>
  <Chips value={expType} onChange={v=>setExpType(v as "expense"|"bank_deposit"|"owner_draw")} options={[{value:"expense",label:"Shop Expense"},{value:"bank_deposit",label:"Bank Deposit"},{value:"owner_draw",label:"Owner Draw"}]}/>
  {expType==="expense" && <Chips value={expCat} onChange={setExpCat} options={[{value:"general",label:"General"},{value:"rent",label:"Rent"},{value:"wages",label:"Staff Wages"},{value:"electricity",label:"Electricity"},{value:"packing",label:"Packing/Bags"},{value:"transport",label:"Transport"},{value:"maintenance",label:"Repairs"},{value:"marketing",label:"Marketing"}]}/>}
  {field(expType==="expense"?"What did you pay for?":"Transfer / reference note",name,setName)}
  {field("Amount (₹)",amount,setAmount,true)}
  <Muted>Paid from</Muted>
  <Chips value={expMethod} onChange={v=>setExpMethod(v as "cash"|"upi"|"bank")} options={[{value:"cash",label:"Cash Drawer"},{value:"upi",label:"UPI / GPay"},{value:"bank",label:"Bank / Card"}]}/>
  {expType==="expense" && <Chips value={expRecurring?"yes":"no"} onChange={v=>setExpRecurring(v==="yes")} options={[{value:"no",label:"One-time"},{value:"yes",label:"Save as recurring"}]}/>}
  {supplierPicker}
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
   {action("Save entry",async()=>{await call("expenses/",{id:id("expense"),entry_type:expType,category:expType==="expense"?expCat:"general",is_recurring:expRecurring,description:name||(expType==="bank_deposit"?"Bank cash deposit":"Owner draw"),amount,method:expMethod,...(supplier?{supplier_id:Number(supplier)}:{})});done("expense");setName("");setAmount("");setExpRecurring(false);await refresh();},"Saved!")}
   <Button title="Export Spend CSV" variant="secondary" onPress={()=>void run(async()=>{const res=await call<{csv:string}>("export/?kind=expenses");await shareCsv(res.csv,"expenses");},"Expenses CSV ready.")}/>
  </View>
 </Card>
 {expenses.filter(e=>e.is_recurring).length>0 && <Card>
  <Heading>Recurring templates (1-tap reuse)</Heading>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:8}}>
   {expenses.filter(e=>e.is_recurring).slice(0,6).map(e=><Button key={e.id} title={`${e.description} (${rupee(e.amount)})`} variant="secondary" onPress={()=>{setExpType("expense");setExpCat(e.category||"general");setName(e.description);setAmount(String(e.amount));}}/>)}
  </View>
 </Card>}
 {expenses.slice(0,listLimit).map(e=><Card key={e.id}><Heading>{e.description}</Heading><Muted>{rupee(e.amount)} · {(e.method??"cash").toUpperCase()}{e.entry_type&&e.entry_type!=="expense"?` · ${e.entry_type.replace("_"," ").toUpperCase()}`:e.category?` · ${e.category}`:""}{e.is_recurring?" · Recurring":""}</Muted></Card>)}</>}
 {section==="Devices"&&<><Card><Heading>Import catalogue CSV</Heading><Muted>Paste code,name,price CSV from a compatible export. Existing explicit codes only; preview changes before applying. Does not confirm a device.</Muted><Field label="CSV content" multiline value={csvInput} onChangeText={v=>{setCsvInput(v);setImportPreview(null);}}/>{action("Preview import",async()=>setImportPreview(await call("catalogue-import/",{csv:csvInput})))}{!!importPreview && <>{importPreview.changes.slice(0,30).map(c=><Muted key={c.code}>{c.code}: {c.old_name} ({rupee(c.old_price)}) → {c.name} ({rupee(c.price)})</Muted>)}<Muted>{importPreview.changes.length} rows total.</Muted>{action("Confirm catalogue changes",async()=>{await call("catalogue-import/",{csv:csvInput,confirm:true,expected:importPreview.digest});setImportPreview(null);setCsvInput("");await refresh();void qc.invalidateQueries();},"Catalogue updated; device status unchanged.")}</>}</Card><Card><Heading>Register device</Heading><Muted>Generic CSV and computer agent only. USB and manufacturer API compatibility require a tested adapter. File export is not device confirmation.</Muted>{field("Device name",name,setName)}{field("Manufacturer",manufacturer,setManufacturer)}{field("Model",model,setModel)}<Chips value={transport} onChange={setTransport} options={["file","computer_usb","direct_usb","internet"].map(v=>({value:v,label:v}))}/><Button title={auto?"Automatic catalogue jobs: on":"Automatic catalogue jobs: off"} variant="secondary" onPress={()=>setAuto(!auto)}/>{action("Register device",async()=>{await call("devices/",{name,manufacturer,model,transport,auto_sync:auto,adapter:"generic_csv"});setName("");await refresh();},"Device registered, not verified.")}</Card>{devices.slice(0,listLimit).map(d=><Card key={d.id}><Heading>{d.name} · {d.model}</Heading><Muted>{d.last_seen?`Agent last seen ${new Date(d.last_seen).toLocaleString()}`:"No agent heartbeat"} · Device #{d.id}</Muted>{action("Generate agent credential",async()=>{const r=await call<{token:string}>(`devices/${d.id}/provision/`,{});setToken(r.token);},"Copy the one-time token securely. Old credentials are revoked.")}{action("Queue catalogue sync",async()=>{await call(`devices/${d.id}/sync/`,{});await refresh();},"Queued; awaiting device confirmation.")}</Card>)}{!!token&&<Field label="One-time device token" value={token} editable={false} selectTextOnFocus/>}{jobs.slice(0,listLimit).map(j=><Card key={j.id}><Heading>{j.status} · Device {j.device}</Heading><Muted>{j.detail||`Attempts: ${j.attempts}`}</Muted>{action("Export generic CSV",async()=>{const r=await call<{csv:string}>(`jobs/${j.id}/export/`);await shareCsv(r.csv,j.id);},"File shared; device not confirmed.")}{["failed","exported","conflict","awaiting_confirmation"].includes(j.status)&&action("Retry job",async()=>{await call(`jobs/${j.id}/retry/`,{});await refresh();})}</Card>)}</>}
 {section==="Reports"&&<><Card><Heading>Report period</Heading>{field("From (YYYY-MM-DD)",from,setFrom)}{field("To (YYYY-MM-DD)",to,setTo)}{action("Run reports",refresh)}</Card>{!!report && <><Card><Heading>Retail summary</Heading>{["purchase","sale","purchase_return","sale_return"].map(k=><Muted key={k}>{k.replace("_"," ")} · {rupee(report.totals[k]??0)}</Muted>)}<Muted>Expenses · {rupee(report.expenses)}</Muted><Muted>Wastage · {rupee(report.wastage)}</Muted><Heading>Current stock value {rupee(report.stock_value)}</Heading></Card><Heading>Product gross profit</Heading>{report.product_profit.slice(0,listLimit).map((p,i)=><Card key={i}><Heading>{p.name} · {rupee(p.gross_profit)}</Heading><Muted>Revenue {rupee(p.revenue)} · COGS {rupee(p.cogs)}</Muted></Card>)}<Heading>Supplier report</Heading>{report.supplier_totals.slice(0,listLimit).map((s,i)=><Card key={i}><Heading>{s.supplier__name}</Heading><Muted>{s.kind} · {rupee(s.total)}</Muted></Card>)}</>}</>}
 {section!=="Sales" && <Button title="Show more records" variant="secondary" onPress={()=>setListLimit(x=>x+30)}/>}
 <Modal visible={pickerOpen} animationType="slide" onRequestClose={()=>setPickerOpen(false)}>
  <Page title={pickerTarget==="stock"?`Pick products (${stockDrafts.length})`:pickerTarget==="convSrc"?"Pick source product":pickerTarget==="convDst"?"Pick target product":"Pick an item"} scroll={false} right={<Button title={pickerTarget==="stock"?"Done":"Close"} variant="secondary" onPress={()=>setPickerOpen(false)}/>}>
   <ItemPicker
    selectedIds={pickerTarget==="stock"?stockDrafts.map(d=>d.item_id):[]}
    onSelect={it=>{
    if(pickerTarget==="stock"){
     const regVal=Number(it.regular_price??0)>0?String(it.regular_price):(Number(it.selling_price??0)>0?String(it.selling_price):"");
     const discVal=Number(it.selling_price??0)>0?String(it.selling_price):"";
     setStockDrafts(prev=>prev.some(x=>x.item_id===it.id)?prev.filter(x=>x.item_id!==it.id):[...prev,{id:Crypto.randomUUID(),item_id:it.id,name:it.name_en,category:it.category,icon_key:it.icon_key,photo_url:it.photo_url,unit:it.unit,mode:"add",qty:"",buyPrice:Number(it.cost_price)>0?it.cost_price:"",regularPrice:regVal,discountPrice:discVal,expiry:"",removeType:"correction",reason:"",wastageTypeId:retWastageType}]);
    }else if(pickerTarget==="convSrc"){
     setConvSrc(String(it.id));
     if(it.base_unit)setConvUnit(it.base_unit);
     setPickerOpen(false);
    }else if(pickerTarget==="convDst"){
     if(String(it.id)!==convSrc)setConvDst(String(it.id));
     setPickerOpen(false);
    }else{
     chooseProduct(String(it.id));setPickerOpen(false);
    }
   }}/>
  </Page>
 </Modal>
 <BulkLabelPrint visible={showLabels} products={products} onClose={()=>setShowLabels(false)}/>
 <BarcodeScannerModal
  visible={scanOpen!==null}
  title={scanOpen==="sale"?"Scan Item to Bill":scanOpen==="purchase"?"Scan Item for Purchase":scanOpen==="return"?"Scan Returned Item":"Scan Item to Restock"}
  onScan={val=>{if(scanOpen)void handleScan(val,scanOpen);}}
  onClose={()=>setScanOpen(null)}
 />
 <Modal visible={camera} animationType="slide" onRequestClose={()=>setCamera(false)}>
  <CameraCapture
   scale={false}
   onCapture={cap=>{
    setCamera(false);
    void optimizeProof(cap.picture.uri,cap.picture.width,cap.picture.height)
     .then(uri=>setPhoto(uri))
     .catch(()=>setError("Could not process invoice photo."));
   }}
   onCancel={()=>setCamera(false)}
  />
 </Modal>
 </Page>;
}
