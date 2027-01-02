import * as Print from "expo-print";
import * as Sharing from "expo-sharing";
import * as FileSystem from "expo-file-system/legacy";
import { Platform } from "react-native";
export async function printHtml(html:string) {
  if(Platform.OS==="web"&&typeof document!=="undefined"){
    const frame=document.createElement("iframe");
    frame.style.position="fixed";frame.style.right="0";frame.style.bottom="0";frame.style.width="0";frame.style.height="0";frame.style.border="0";
    document.body.appendChild(frame);
    const win=frame.contentWindow;
    const doc=win?.document;
    if(doc&&win){
      doc.open();doc.write(html);doc.close();
      const imgs=Array.from(doc.images);
      const waitImages=Promise.all(imgs.map(img=>img.complete?Promise.resolve():new Promise<void>(res=>{img.onload=()=>res();img.onerror=()=>res();})));
      const waitFonts=(doc as Document & {fonts?:{ready:Promise<unknown>}}).fonts?.ready ?? Promise.resolve();
      await Promise.all([waitImages,waitFonts]);
      setTimeout(()=>{win.focus();win.print();setTimeout(()=>frame.remove(),2000);},80);
      return;
    }
    frame.remove();
  }
  await Print.printAsync({html});
}
export async function downloadLabelsPdf(html:string,filename="price-labels-a4.pdf"){
  if(Platform.OS==="web"){
    await printHtml(html);
    return;
  }
  const {uri}=await Print.printToFileAsync({html,width:595,height:842});
  const dest=(FileSystem.cacheDirectory??"")+filename;
  try{
    if(FileSystem.cacheDirectory){
      await FileSystem.copyAsync({from:uri,to:dest});
      if(await Sharing.isAvailableAsync()){
        await Sharing.shareAsync(dest,{mimeType:"application/pdf",UTI:"com.adobe.pdf",dialogTitle:filename});
        return;
      }
    }
    await Print.printAsync({html});
  }catch{
    await Print.printAsync({html});
  }finally{
    await FileSystem.deleteAsync(dest,{idempotent:true}).catch(()=>{});
    await FileSystem.deleteAsync(uri,{idempotent:true}).catch(()=>{});
  }
}
export async function shareCsv(csv:string,id:string,prefix="catalogue") {
  if(Platform.OS==="web"){
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));
    const a=document.createElement("a");a.href=url;a.download=`${prefix}-${id}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return;
  }
  const path=FileSystem.cacheDirectory+`${prefix}-${id}.csv`;
  await FileSystem.writeAsStringAsync(path,csv);
  try {if(!await Sharing.isAvailableAsync())throw new Error("Sharing unavailable.");await Sharing.shareAsync(path,{mimeType:"text/csv"});}
  finally{await FileSystem.deleteAsync(path,{idempotent:true});}
}
