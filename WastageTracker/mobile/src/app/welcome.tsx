import { Redirect, router } from "expo-router";
import { StyleSheet, Text, View } from "react-native";
import { Button } from "@/components/Button";
import { Screen } from "@/components/Screen";
import { ProductIcon } from "@/features/catalogue/ProductIcon";
import { useAuth } from "@/features/auth/AuthProvider";
import { colors } from "@/theme/tokens";

export default function Welcome(){
 const {state}=useAuth();
 if(state.status!=="signedOut")return <Redirect href="/"/>;
 return <Screen>
  <View style={s.brand}><View style={s.mark}><Text style={s.markText}>S</Text></View><Text style={s.brandText}>My Shop App</Text></View>
  <View style={s.hero}>
   <View style={s.icons}><ProductIcon name="Tomato" category="vegetable" size={50}/><ProductIcon name="Banana" category="fruit" size={50}/><ProductIcon name="Carrot" category="vegetable" size={50}/></View>
   <Text accessibilityRole="header" style={s.title}>Easy app for your shop.</Text>
   <Text style={s.desc}>Everything in one place — simple to read, fast to tap.</Text>
  </View>
  <View style={s.items}>{[
   ["▦","Stock","Items you buy and what is left"],
   ["☀","Daily","Set prices, sales and close the day"],
   ["+","Waste","Note spoiled items and money lost"],
   ["▥","Reports","See profit, spend and totals"]
  ].map(([icon,title,detail])=><View key={title} style={s.item}><View style={s.iconBox}><Text style={s.check}>{icon}</Text></View><View style={{flex:1}}><Text style={s.itemTitle}>{title}</Text><Text style={s.detail}>{detail}</Text></View></View>)}</View>
  <View style={{gap:12}}><Button title="Sign in" onPress={()=>router.push("/login")}/><Button title="Start new shop" variant="secondary" onPress={()=>router.push("/signup")}/><Text style={s.foot}>Use your shop email and password to open your shop.</Text></View>
 </Screen>;
}
const s=StyleSheet.create({
 brand:{flexDirection:"row",alignItems:"center",gap:12,marginBottom:22},
 mark:{width:42,height:42,borderRadius:12,backgroundColor:colors.primary,justifyContent:"center",alignItems:"center"},
 markText:{color:colors.white,fontWeight:"800",fontSize:24},brandText:{fontWeight:"800",fontSize:19,color:colors.text},
 hero:{backgroundColor:colors.primary,borderRadius:24,padding:22,gap:12},icons:{flexDirection:"row",gap:8},title:{fontSize:32,lineHeight:37,fontWeight:"800",color:colors.white,letterSpacing:-0.8},desc:{fontSize:16,lineHeight:23,color:"#E4F0E4"},
 items:{gap:12,marginVertical:20},item:{flexDirection:"row",gap:12,alignItems:"center",backgroundColor:colors.surface,borderWidth:1,borderColor:colors.border,borderRadius:16,padding:12},iconBox:{width:44,height:44,borderRadius:12,backgroundColor:colors.tint,alignItems:"center",justifyContent:"center"},check:{color:colors.primary,fontSize:20,fontWeight:"800"},itemTitle:{color:colors.text,fontWeight:"700",fontSize:17},detail:{color:colors.muted,fontSize:14,lineHeight:19,marginTop:2},foot:{textAlign:"center",color:colors.muted,fontSize:13,lineHeight:19}
});
