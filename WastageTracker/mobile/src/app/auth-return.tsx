import { router } from "expo-router";
import { Screen } from "@/components/Screen";
import { Button } from "@/components/Button";
import { View,Text } from "react-native";
import { colors } from "@/theme/tokens";
export default function AuthReturn(){return <Screen><View style={{gap:16}}><Text style={{fontSize:28,fontWeight:"800",color:colors.text}}>Return to Wastage Tracker</Text><Text style={{color:colors.muted}}>If you verified your email or reset your password on the website, sign in with your account. This link does not verify your identity by itself.</Text><Button title="Go to sign in" onPress={()=>router.replace("/login")}/></View></Screen>;}
