import { router,useLocalSearchParams } from "expo-router";
import { useState,useRef } from "react";
import { View,Text } from "react-native";
import { Screen } from "@/components/Screen";
import { Field } from "@/components/Field";
import { Button } from "@/components/Button";
import { Notice } from "@/components/Notice";
import { request } from "@/lib/api";
import { colors } from "@/theme/tokens";
export default function ForgotPassword(){
 const params=useLocalSearchParams<{email?:string}>(),[email,setEmail]=useState(typeof params.email==="string"?params.email:""),[message,setMessage]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false),lock=useRef(false);
 async function send(){if(lock.current)return;lock.current=true;setBusy(true);setError("");try{const v=await request<{detail:string}>("/auth/forgot-password/",{method:"POST",body:{email:email.trim()}});setMessage(v.detail);}catch(e){setError(e instanceof Error?e.message:"Request failed.");}finally{lock.current=false;setBusy(false);}}
 return <Screen><View style={{gap:16}}><Text style={{fontSize:30,fontWeight:"800",color:colors.text}}>Reset your password</Text><Text style={{fontSize:16,color:colors.muted}}>Enter your account email. Open the reset link to choose a new password.</Text><Field label="Email address" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none"/>{message?<Notice message={message}/>:null}{error?<Notice message={error}/>:null}<Button title="Send reset link" busy={busy} disabled={!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())} onPress={()=>void send()}/><Button title="Back to sign in" variant="secondary" onPress={()=>router.replace("/login")}/></View></Screen>;
}
