import React from "react";
import Svg, { Circle, Ellipse, Path, Rect, Line, G } from "react-native-svg";

export type SvgArtKey =
  | "onion"
  | "beetroot"
  | "radish"
  | "turnip"
  | "ginger"
  | "turmeric"
  | "garlic"
  | "capsicum"
  | "chilli"
  | "okra"
  | "drumstick"
  | "beans"
  | "gourd"
  | "bitter_gourd"
  | "pumpkin"
  | "cabbage"
  | "cauliflower"
  | "leafy"
  | "yam"
  | "pomegranate"
  | "guava"
  | "papaya"
  | "sapota"
  | "custard_apple"
  | "jackfruit"
  | "dates"
  | "fig"
  | "gooseberry"
  | "rice_bowl"
  | "rice_sack"
  | "dal_pulses"
  | "flour_bag"
  | "oil_bottle"
  | "ghee_jar"
  | "jaggery"
  | "tamarind"
  | "papad"
  | "pickle"
  | "milk_pack"
  | "curd_pot"
  | "paneer"
  | "butter"
  | "samosa_puff"
  | "cashew"
  | "almond"
  | "pistachio"
  | "walnut"
  | "seeds"
  | "cardamom"
  | "cinnamon"
  | "cloves"
  | "masala_bowl"
  | "mutton"
  | "fish"
  | "prawn"
  | "crab"
  | "jasmine"
  | "marigold"
  | "lotus"
  | "garland"
  | "diya"
  | "agarbatti"
  | "camphor"
  | "detergent"
  | "cleaner"
  | "carry_bag"
  | "packing_box"
  | "foil"
  | "water_bottle"
  | "juice"
  | "tea_coffee";

const ART_BG: Record<SvgArtKey, string> = {
  onion: "#F9ECF5",
  beetroot: "#FCEAF2",
  radish: "#F2F7EE",
  turnip: "#F4ECF8",
  ginger: "#FBF3E4",
  turmeric: "#FFF3DC",
  garlic: "#F6F5EE",
  capsicum: "#EAF7EB",
  chilli: "#FDECEC",
  okra: "#ECF7E9",
  drumstick: "#E9F6E8",
  beans: "#EAF7E8",
  gourd: "#EDF7EA",
  bitter_gourd: "#E6F4E8",
  pumpkin: "#FFF2E2",
  cabbage: "#EBF6EB",
  cauliflower: "#F2F7ED",
  leafy: "#E6F5EC",
  yam: "#F6EFE7",
  pomegranate: "#FDEBEF",
  guava: "#EDF8E9",
  papaya: "#FFF3E1",
  sapota: "#F7EFE5",
  custard_apple: "#EEF7EA",
  jackfruit: "#FAF4DF",
  dates: "#F7ECE6",
  fig: "#F4ECF7",
  gooseberry: "#EFF8E7",
  rice_bowl: "#FCF7E8",
  rice_sack: "#F8F1E1",
  dal_pulses: "#FFF6DF",
  flour_bag: "#FBF4E6",
  oil_bottle: "#FFF7DF",
  ghee_jar: "#FFF5D6",
  jaggery: "#F8EDE1",
  tamarind: "#F5ECE4",
  papad: "#FCF4DF",
  pickle: "#FDECE6",
  milk_pack: "#EAF4FF",
  curd_pot: "#F9F3EA",
  paneer: "#F3F8F1",
  butter: "#FFF9DE",
  samosa_puff: "#FDF2E0",
  cashew: "#FCF4E3",
  almond: "#F7ECE1",
  pistachio: "#EDF7EA",
  walnut: "#F5ECE3",
  seeds: "#F3F2E9",
  cardamom: "#EDF7EB",
  cinnamon: "#F6ECE4",
  cloves: "#F3EBE4",
  masala_bowl: "#FDEEE7",
  mutton: "#FCEAEA",
  fish: "#E7F3FC",
  prawn: "#FDEEE8",
  crab: "#FDECE9",
  jasmine: "#F2F8F0",
  marigold: "#FFF2E0",
  lotus: "#FCECF5",
  garland: "#FDF0E8",
  diya: "#FFF4DC",
  agarbatti: "#F6EFFA",
  camphor: "#EFF6FA",
  detergent: "#EBF3FC",
  cleaner: "#EAF6F6",
  carry_bag: "#EEF4EC",
  packing_box: "#F6EFE4",
  foil: "#EEF2F6",
  water_bottle: "#E8F6FE",
  juice: "#FFF1E3",
  tea_coffee: "#F6EFE9",
};

export function artBackground(art: SvgArtKey): string {
  return ART_BG[art] ?? "#F1F7EC";
}

export function matchProductSvgArt(lowerName: string, category: string): SvgArtKey | null {
  const n = lowerName;
  // Specific vegetables & roots
  if (n.includes("onion") || n.includes("shallot")) return "onion";
  if (n.includes("beetroot")) return "beetroot";
  if (n.includes("radish")) return "radish";
  if (n.includes("turnip") || n.includes("knol")) return "turnip";
  if (n.includes("coriander powder") || n.includes("chilli powder") || n.includes("turmeric powder") || n.includes("sambar powder") || n.includes("rasam powder") || n.includes("masala") || n.includes("asafoetida") || n.includes("perungayam")) return "masala_bowl";
  if (n.includes("seed") || n.includes("makhana") || n.includes("sesame") || n.includes("chia") || n.includes("flax") || n.includes("cumin") || n.includes("mustard") || n.includes("fenugreek") || n.includes("fennel") || n.includes("poppy") || n.includes("carom") || n.includes("pakku") || n.includes("betel nut")) return "seeds";
  if (n.includes("fresh turmeric") || n.includes("turmeric stick") || n.includes("manjal")) return "turmeric";
  if (n.includes("ginger") || n.includes("sukku")) return "ginger";
  if (n.includes("garlic")) return "garlic";
  if (n.includes("capsicum")) return "capsicum";
  if (n.includes("chilli") || n.includes("paprika")) return "chilli";
  if (n.includes("okra")) return "okra";
  if (n.includes("drumstick leaf") || n.includes("drumstick leaves")) return "leafy";
  if (n.includes("drumstick")) return "drumstick";
  if (n.includes("beans") || n.includes("peas") || n.includes("cowpea")) return "beans";
  if (n.includes("bitter gourd")) return "bitter_gourd";
  if (n.includes("ash gourd") || n.includes("bottle gourd") || n.includes("snake gourd") || n.includes("ridge gourd") || n.includes("ivy gourd") || n.includes("zucchini") || n.includes("chow chow")) return "gourd";
  if (n.includes("pumpkin")) return "pumpkin";
  if (n.includes("cauliflower")) return "cauliflower";
  if (n.includes("cabbage")) return "cabbage";
  if (n.includes("yam") || n.includes("taro") || n.includes("tapioca") || n.includes("colocasia") || n.includes("lotus root")) return "yam";
  if (n.includes("coriander leaf") || n.includes("coriander") && !n.includes("seed") && !n.includes("powder")) return "leafy";
  if (n.includes("mint") || n.includes("curry leaves") || n.includes("spinach") || n.includes("keerai") || n.includes("amaranth") || n.includes("greens") || n.includes("lettuce") || n.includes("basil") || n.includes("dill") || n.includes("parsley") || n.includes("kale") || n.includes("tulsi") || n.includes("bilva") || n.includes("neem") || n.includes("arugampul") || n.includes("betel leaf") || n.includes("mango leaf") || n.includes("mango leaves") || n.includes("banana leaf") || n.includes("thoranam") || n.includes("bay leaf") || n.includes("kalpasi")) return "leafy";

  // Fruits lacking reliable emojis
  if (n.includes("pomegranate")) return "pomegranate";
  if (n.includes("guava")) return "guava";
  if (n.includes("papaya")) return "papaya";
  if (n.includes("sapota")) return "sapota";
  if (n.includes("custard apple") || n.includes("wood apple") || n.includes("bael fruit")) return "custard_apple";
  if (n.includes("jackfruit")) return "jackfruit";
  if (n.includes("dates") || n.includes("chuhara")) return "dates";
  if (n.includes("fig") || n.includes("anjeer")) return "fig";
  if (n.includes("gooseberry") || n.includes("jamun")) return "gooseberry";

  // Rice, Dal, Flours & Provisions
  if ((n.includes("rice") || n.includes("dal") || n.includes("atta") || n.includes("sugar") || n.includes("salt") || n.includes("onion") || n.includes("potato") || n.includes("cabbage") || n.includes("tamarind")) && (n.includes("sack") || n.includes("bag") || n.includes("25kg") || n.includes("50kg") || n.includes("5kg"))) {
    return n.includes("atta") || n.includes("flour") ? "flour_bag" : "rice_sack";
  }
  if (n.includes("dal") || n.includes("gram") || n.includes("chickpea") || n.includes("rajma") || n.includes("moong") || n.includes("toor") || n.includes("urad") || n.includes("chana") || n.includes("masoor") || n.includes("kollu") || n.includes("karamani")) return "dal_pulses";
  if (n.includes("rice") || n.includes("samba") || n.includes("kavuni") || n.includes("kattuyanam") || n.includes("poongar") || n.includes("sago") || n.includes("javvarisi") || n.includes("millet") || n.includes("ragi grain") || n.includes("kambu") || n.includes("thinai") || n.includes("varagu") || n.includes("samai")) return "rice_bowl";
  if (n.includes("flour") || n.includes("atta") || n.includes("maida") || n.includes("rava") || n.includes("sooji") || n.includes("besan") || n.includes("poha") || n.includes("aval") || n.includes("oats") || n.includes("wheat") || n.includes("dalia")) return "flour_bag";
  if (n.includes("ghee") || n.includes("diya")) return n.includes("diya") ? "diya" : "ghee_jar";
  if (n.includes("oil") || n.includes("panchadeep")) return "oil_bottle";
  if (n.includes("jaggery") || n.includes("karupatti") || n.includes("brown sugar") || n.includes("kalkandu") || n.includes("sugar candy")) return "jaggery";
  if (n.includes("tamarind")) return "tamarind";
  if (n.includes("appalam") || n.includes("papad") || n.includes("vathal")) return "papad";
  if (n.includes("pickle")) return "pickle";

  // Flowers & Pooja (before dairy so "Paneer Rose" matches rose, not paneer)
  if (n.includes("rose petal") || n.includes("garland") || n.includes("malai") || n.includes("charam") || n.includes("string")) return "garland";
  if (n.includes("rose water")) return "water_bottle";
  if (n.includes("rose") && !n.includes("milk")) return null; // falls through to 🌹 in KEYWORD_EMOJI
  if (n.includes("lotus")) return "lotus";
  if (n.includes("marigold") || n.includes("samanthi") || n.includes("chrysanthemum") || n.includes("sevanthi")) return "marigold";
  if (n.includes("jasmine") || n.includes("malli") || n.includes("mullai") || n.includes("pitchi") || n.includes("kakada") || n.includes("tuberose") || n.includes("sampangi") || n.includes("arali") || n.includes("oleander")) return "jasmine";
  if (n.includes("lamp") || n.includes("vilakku") || n.includes("wick")) return "diya";
  if (n.includes("camphor") || n.includes("karpooram") || n.includes("vibhuti") || n.includes("sacred ash")) return "camphor";
  if (n.includes("agarbatti") || n.includes("incense") || n.includes("sambrani") || n.includes("dhoop") || n.includes("loban") || n.includes("kumkum") || n.includes("sandalwood") || n.includes("homa") || n.includes("havan")) return "agarbatti";

  // Dairy & Bakery
  if (n.includes("paneer") || n.includes("khoya") || n.includes("palkova")) return "paneer";
  if (n.includes("butter") && !n.includes("peanut")) return "butter";
  if (n.includes("curd") || n.includes("buttermilk") || n.includes("lassi")) return "curd_pot";
  if (n.includes("milk") && !n.includes("bread") && !n.includes("biscuit")) return "milk_pack";
  if (n.includes("puff") || n.includes("samosa") || n.includes("cutlet")) return "samosa_puff";

  // Dry fruits & spices
  if (n.includes("cashew")) return "cashew";
  if (n.includes("almond")) return "almond";
  if (n.includes("pistachio")) return "pistachio";
  if (n.includes("walnut")) return "walnut";
  if (n.includes("cardamom")) return "cardamom";
  if (n.includes("cinnamon") || n.includes("cassia") || n.includes("licorice")) return "cinnamon";
  if (n.includes("clove") || n.includes("star anise") || n.includes("nutmeg") || n.includes("mace") || n.includes("pepper")) return "cloves";
  if (n.includes("masala") || n.includes("powder") || n.includes("asafoetida") || n.includes("perungayam")) return "masala_bowl";

  // Meat & Fish
  if (n.includes("mutton") || n.includes("goat") || n.includes("liver") || n.includes("paya") || n.includes("brain")) return "mutton";
  if (n.includes("prawn")) return "prawn";
  if (n.includes("crab")) return "crab";
  if (n.includes("fish") || n.includes("pomfret") || n.includes("sardine") || n.includes("mackerel") || n.includes("anchovy") || n.includes("snapper") || n.includes("barracuda") || n.includes("trevally") || n.includes("tuna") || n.includes("rohu") || n.includes("catla") || n.includes("tilapia") || n.includes("murrel") || n.includes("grouper") || n.includes("shark") || n.includes("stingray") || n.includes("sea bass") || n.includes("karuvadu")) return "fish";

  // Household & Supermarket
  if (n.includes("detergent") || n.includes("washing")) return "detergent";
  if (n.includes("cleaner") || n.includes("dishwash") || n.includes("hand wash") || n.includes("shampoo") || n.includes("face wash")) return "cleaner";
  if (n.includes("carry bag") || n.includes("garbage bag")) return "carry_bag";
  if (n.includes("foil")) return "foil";
  if (n.includes("packing box") || n.includes("gift") || n.includes("crate") || n.includes("carton") || n.includes("case") || n.includes("bundle")) return "packing_box";
  if (n.includes("drinking water") || n.includes("water bottle") || n.includes("soda") || n.includes("rose water")) return "water_bottle";
  if (n.includes("juice") || n.includes("soft drink") || n.includes("cold drink")) return "juice";
  if (n.includes("tea") || n.includes("coffee") || n.includes("malt")) return "tea_coffee";

  // Category fallbacks for completely custom items with no keyword match
  if (category === "grain") return "rice_bowl";
  if (category === "leafy") return "leafy";
  if (category === "spice") return "masala_bowl";
  if (category === "flower") return "jasmine";
  if (category === "dry_fruit") return "cashew";
  return null;
}

export function ProductSvgArt({ art, size }: { art: SvgArtKey; size: number }) {
  const s = Math.max(18, Math.round(size * 0.78));
  switch (art) {
    case "onion":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 10c-2 6-16 14-16 29 0 11 7 18 16 18s16-7 16-18c0-15-14-23-16-29z" fill="#A63477" />
          <Path d="M32 15c-7 7-9 17-9 25 0 8 4 14 9 16M32 15c7 7 9 17 9 25 0 8-4 14-9 16" stroke="#DD7AB6" strokeWidth="2" fill="none" />
          <Line x1="29" y1="57" x2="27" y2="61" stroke="#8C6D46" strokeWidth="2" />
          <Line x1="35" y1="57" x2="37" y2="61" stroke="#8C6D46" strokeWidth="2" />
        </Svg>
      );
    case "beetroot":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 23c-4-9-11-12-14-7M32 23V9M32 23c4-9 11-12 14-7" stroke="#2E7D32" strokeWidth="3.5" strokeLinecap="round" fill="none" />
          <Path d="M32 22c-11 0-17 9-15 18 2 9 9 14 15 18 6-4 13-9 15-18 2-9-4-18-15-18z" fill="#8B1549" />
          <Ellipse cx="26" cy="34" rx="3.5" ry="6" fill="#C84B81" opacity={0.45} />
        </Svg>
      );
    case "radish":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 20c-5-8-12-10-13-4M32 20V7M32 20c5-8 12-10 13-4" stroke="#2E7D32" strokeWidth="3.5" strokeLinecap="round" fill="none" />
          <Path d="M21 24c0-3 22-3 22 0 0 13-7 27-11 35-4-8-11-22-11-35z" fill="#F8F8F4" stroke="#CBD5C0" strokeWidth="2" />
        </Svg>
      );
    case "turnip":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 20c-5-7-11-9-12-4M32 20V8M32 20c5-7 11-9 12-4" stroke="#2E7D32" strokeWidth="3.5" strokeLinecap="round" fill="none" />
          <Circle cx="32" cy="37" r="16" fill="#F6F2EA" stroke="#D1C7B7" strokeWidth="2" />
          <Path d="M17 33c3-9 27-9 30 0-7 4-23 4-30 0z" fill="#9C4D9E" />
        </Svg>
      );
    case "ginger":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M15 41c-3-6 2-12 8-11l4-9c2-5 9-5 11 0l3 5c5-4 12 0 10 7-1 5-6 8-11 8-2 5-8 8-15 6-5 2-9-1-10-6z" fill="#D5A66B" stroke="#9C713E" strokeWidth="2" />
          <Line x1="25" y1="34" x2="31" y2="35" stroke="#9C713E" strokeWidth="1.8" strokeLinecap="round" />
          <Line x1="37" y1="37" x2="43" y2="36" stroke="#9C713E" strokeWidth="1.8" strokeLinecap="round" />
        </Svg>
      );
    case "turmeric":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M14 42c-2-6 4-11 10-9l7-11c3-5 10-3 10 3l5 3c5-1 8 5 4 10-4 6-14 11-26 10-6 0-9-2-10-6z" fill="#E68A1E" stroke="#A65E09" strokeWidth="2" />
          <Line x1="25" y1="37" x2="35" y2="35" stroke="#A65E09" strokeWidth="1.8" />
        </Svg>
      );
    case "garlic":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 10c-2 8-17 15-17 29 0 9 7 15 17 15s17-6 17-15c0-14-15-21-17-29z" fill="#F7F4EA" stroke="#CEC7B4" strokeWidth="2" />
          <Path d="M32 16c-5 8-6 24-2 37M32 16c5 8 6 24 2 37" stroke="#D5CEBA" strokeWidth="1.8" fill="none" />
        </Svg>
      );
    case "capsicum":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 14c1-4 5-6 8-5" stroke="#1B5E20" strokeWidth="3.5" strokeLinecap="round" fill="none" />
          <Path d="M17 28c0-9 10-12 15-9 5-3 15 0 15 9 0 13-5 24-11 25-2 0-3-1-4-1s-2 1-4 1c-6-1-11-12-11-25z" fill="#2E9D44" />
          <Ellipse cx="24" cy="30" rx="3" ry="8" fill="#63C675" opacity={0.45} />
        </Svg>
      );
    case "chilli":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M40 16c8 4 8 20-4 32-8 8-16 10-20 7 7-6 11-16 13-28 1-7 5-13 11-11z" fill="#2E9D44" />
          <Path d="M39 16c2-5 6-7 9-6" stroke="#145A23" strokeWidth="3" strokeLinecap="round" fill="none" />
        </Svg>
      );
    case "okra":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M16 48c10-16 24-30 33-34 4-1 7 2 5 6-5 11-18 24-32 32-4 2-8-1-6-4z" fill="#3E9E47" stroke="#226B29" strokeWidth="2" />
          <Path d="M26 39l14-14" stroke="#7ED484" strokeWidth="2" strokeLinecap="round" />
        </Svg>
      );
    case "drumstick":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Line x1="14" y1="50" x2="50" y2="14" stroke="#2E7D32" strokeWidth="6" strokeLinecap="round" />
          <Line x1="20" y1="54" x2="54" y2="20" stroke="#43A047" strokeWidth="5" strokeLinecap="round" />
        </Svg>
      );
    case "beans":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M13 44c8-15 24-26 38-28 4 0 5 5 1 8-10 10-22 21-34 25-4 1-7-2-5-5z" fill="#43A047" stroke="#1E6B24" strokeWidth="1.8" />
          <Circle cx="26" cy="39" r="3.2" fill="#A5E887" />
          <Circle cx="35" cy="33" r="3.2" fill="#A5E887" />
          <Circle cx="44" cy="27" r="3" fill="#A5E887" />
        </Svg>
      );
    case "gourd":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M25 14c0-3 14-3 14 0l2 14c3 8 2 22-9 25-11-3-12-17-9-25l2-14z" fill="#9BD178" stroke="#488233" strokeWidth="2" />
          <Line x1="32" y1="9" x2="32" y2="14" stroke="#2E6B24" strokeWidth="3" strokeLinecap="round" />
        </Svg>
      );
    case "bitter_gourd":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="34" rx="12" ry="22" transform="rotate(-24 32 34)" fill="#2D7E36" stroke="#18521E" strokeWidth="2" />
          <Circle cx="28" cy="28" r="2.2" fill="#5BB865" />
          <Circle cx="35" cy="36" r="2.2" fill="#5BB865" />
          <Circle cx="30" cy="43" r="2.2" fill="#5BB865" />
        </Svg>
      );
    case "pumpkin":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 20c0-6 4-9 8-9" stroke="#2E7D32" strokeWidth="4" strokeLinecap="round" fill="none" />
          <Ellipse cx="32" cy="37" rx="21" ry="16" fill="#E66C0E" />
          <Ellipse cx="32" cy="37" rx="11" ry="16" fill="#F68B24" />
        </Svg>
      );
    case "cabbage":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="32" cy="34" r="20" fill="#6BBF59" stroke="#2E7D32" strokeWidth="2" />
          <Path d="M18 30c8-8 20-8 28 0M20 42c8-5 16-5 24 0" stroke="#2E7D32" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        </Svg>
      );
    case "cauliflower":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M14 38c0 11 8 16 18 16s18-5 18-16c-6 4-30 4-36 0z" fill="#3B8E3F" />
          <Circle cx="24" cy="30" r="9" fill="#FAF8EE" stroke="#DDD7C2" strokeWidth="1.5" />
          <Circle cx="40" cy="30" r="9" fill="#FAF8EE" stroke="#DDD7C2" strokeWidth="1.5" />
          <Circle cx="32" cy="23" r="10" fill="#FFFFFF" stroke="#DDD7C2" strokeWidth="1.5" />
          <Circle cx="32" cy="34" r="9" fill="#FAF8EE" />
        </Svg>
      );
    case "leafy":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M24 46C12 36 12 20 26 14c7 11 7 24-2 32z" fill="#46A649" />
          <Path d="M36 48C26 36 28 18 46 14c4 13 1 27-10 34z" fill="#2E8B3D" />
          <Line x1="25" y1="45" x2="31" y2="56" stroke="#1E5C26" strokeWidth="3" strokeLinecap="round" />
          <Line x1="35" y1="46" x2="31" y2="56" stroke="#1E5C26" strokeWidth="3" strokeLinecap="round" />
        </Svg>
      );
    case "yam":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="34" rx="20" ry="15" transform="rotate(-12 32 34)" fill="#8E6241" stroke="#5E3D24" strokeWidth="2" />
          <Circle cx="24" cy="31" r="2" fill="#5E3D24" />
          <Circle cx="38" cy="38" r="2" fill="#5E3D24" />
        </Svg>
      );
    case "pomegranate":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M26 16l6-6 6 6" fill="#C62828" />
          <Circle cx="32" cy="36" r="18" fill="#C62828" />
          <Circle cx="37" cy="39" r="8" fill="#FCE4EC" />
          <Circle cx="35" cy="37" r="2" fill="#B71C1C" />
          <Circle cx="40" cy="41" r="2" fill="#B71C1C" />
          <Circle cx="35" cy="42" r="1.8" fill="#B71C1C" />
        </Svg>
      );
    case "guava":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="30" cy="35" r="17" fill="#68B847" />
          <Circle cx="40" cy="40" r="11" fill="#F48FB1" stroke="#68B847" strokeWidth="3" />
          <Circle cx="38" cy="39" r="1.4" fill="#FCE4EC" />
          <Circle cx="42" cy="41" r="1.4" fill="#FCE4EC" />
        </Svg>
      );
    case "papaya":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="27" cy="34" rx="12" ry="19" transform="rotate(-12 27 34)" fill="#F59E0B" />
          <Ellipse cx="40" cy="36" rx="10" ry="16" fill="#FB8C00" stroke="#FFE082" strokeWidth="2.5" />
          <Circle cx="40" cy="34" r="2" fill="#212121" />
          <Circle cx="39" cy="39" r="2" fill="#212121" />
        </Svg>
      );
    case "sapota":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="34" rx="17" ry="15" fill="#9E6B43" stroke="#6E4728" strokeWidth="2" />
          <Path d="M32 19v-5" stroke="#4E342E" strokeWidth="3" strokeLinecap="round" />
        </Svg>
      );
    case "custard_apple":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="32" cy="35" r="18" fill="#66A84E" stroke="#3B7028" strokeWidth="2" />
          <Circle cx="25" cy="30" r="5" fill="#7AC05F" stroke="#3B7028" strokeWidth="1.2" />
          <Circle cx="37" cy="30" r="5" fill="#7AC05F" stroke="#3B7028" strokeWidth="1.2" />
          <Circle cx="31" cy="40" r="5.5" fill="#7AC05F" stroke="#3B7028" strokeWidth="1.2" />
        </Svg>
      );
    case "jackfruit":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="35" rx="17" ry="20" fill="#8EAD34" stroke="#5B7319" strokeWidth="2" />
          <Circle cx="27" cy="28" r="2" fill="#C4DF69" />
          <Circle cx="36" cy="32" r="2" fill="#C4DF69" />
          <Circle cx="29" cy="40" r="2" fill="#C4DF69" />
        </Svg>
      );
    case "dates":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="25" cy="36" rx="9" ry="14" transform="rotate(-18 25 36)" fill="#5D331E" />
          <Ellipse cx="39" cy="32" rx="9" ry="14" transform="rotate(14 39 32)" fill="#754127" />
        </Svg>
      );
    case "fig":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 14c5 8 15 14 15 24 0 9-7 15-15 15s-15-6-15-15c0-10 10-16 15-24z" fill="#6E3562" />
          <Circle cx="32" cy="40" r="7" fill="#E87A90" />
        </Svg>
      );
    case "gooseberry":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="26" cy="36" r="13" fill="#8BC34A" stroke="#558B2F" strokeWidth="1.8" />
          <Circle cx="41" cy="31" r="11" fill="#9CCC65" stroke="#558B2F" strokeWidth="1.8" />
        </Svg>
      );
    case "rice_bowl":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M14 34c0-11 36-11 36 0z" fill="#FFFFFF" stroke="#D7CEB8" strokeWidth="2" />
          <Path d="M12 34h40c0 12-9 20-20 20s-20-8-20-20z" fill="#2E6B47" />
          <Ellipse cx="27" cy="29" rx="2.2" ry="1.2" fill="#E0D8C3" />
          <Ellipse cx="35" cy="28" rx="2.2" ry="1.2" fill="#E0D8C3" />
        </Svg>
      );
    case "rice_sack":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M22 16l4-5h12l4 5z" fill="#D2B48C" stroke="#8C6B3F" strokeWidth="2" />
          <Rect x="16" y="18" width="32" height="36" rx="8" fill="#E6CFA8" stroke="#8C6B3F" strokeWidth="2.2" />
          <Line x1="22" y1="30" x2="42" y2="30" stroke="#8C6B3F" strokeWidth="2" />
          <Line x1="22" y1="38" x2="42" y2="38" stroke="#8C6B3F" strokeWidth="2" />
        </Svg>
      );
    case "dal_pulses":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M14 34h36c0 12-8 19-18 19s-18-7-18-19z" fill="#5D4037" />
          <Circle cx="24" cy="31" r="4.5" fill="#FBC02D" />
          <Circle cx="32" cy="29" r="4.5" fill="#FFA000" />
          <Circle cx="40" cy="31" r="4.5" fill="#FBC02D" />
          <Circle cx="28" cy="25" r="4" fill="#FFD54F" />
          <Circle cx="36" cy="25" r="4" fill="#FFB300" />
        </Svg>
      );
    case "flour_bag":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="18" y="15" width="28" height="38" rx="6" fill="#F7EAD2" stroke="#A67C52" strokeWidth="2.2" />
          <Circle cx="32" cy="35" r="8" fill="#E8C680" />
          <Path d="M32 29v12M28 33l4-4 4 4" stroke="#8D6E48" strokeWidth="2" fill="none" strokeLinecap="round" />
        </Svg>
      );
    case "oil_bottle":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="26" y="10" width="12" height="7" rx="2" fill="#D84315" />
          <Path d="M26 17h12l6 10v22a6 6 0 0 1-6 6H26a6 6 0 0 1-6-6V27z" fill="#FFD54F" stroke="#E09100" strokeWidth="2" />
          <Ellipse cx="32" cy="38" rx="6" ry="9" fill="#FFB300" />
        </Svg>
      );
    case "ghee_jar":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="20" y="14" width="24" height="7" rx="3" fill="#B7791F" />
          <Rect x="16" y="21" width="32" height="31" rx="8" fill="#FDE047" stroke="#CA8A04" strokeWidth="2" />
          <Rect x="21" y="30" width="22" height="12" rx="3" fill="#FEF9C3" />
        </Svg>
      );
    case "jaggery":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M18 44l4-24h20l4 24z" fill="#9C5623" stroke="#6E3912" strokeWidth="2" />
          <Path d="M22 20c0-4 20-4 20 0" fill="#B56A33" />
        </Svg>
      );
    case "tamarind":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M18 42c-2-10 8-22 22-24 6-1 10 4 6 9-6 8-14 17-22 19-4 1-6-1-6-4z" fill="#7D4927" stroke="#4E2B14" strokeWidth="2" />
        </Svg>
      );
    case "papad":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="32" cy="34" r="20" fill="#F6DC93" stroke="#C89F45" strokeWidth="2" />
          <Circle cx="26" cy="29" r="1.5" fill="#B08430" />
          <Circle cx="37" cy="31" r="1.5" fill="#B08430" />
          <Circle cx="30" cy="40" r="1.5" fill="#B08430" />
          <Circle cx="38" cy="41" r="1.5" fill="#B08430" />
        </Svg>
      );
    case "pickle":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="21" y="13" width="22" height="7" rx="3" fill="#B71C1C" />
          <Rect x="17" y="20" width="30" height="32" rx="7" fill="#E65100" stroke="#BF360C" strokeWidth="2" />
          <Rect x="21" y="30" width="22" height="12" rx="3" fill="#FFF3E0" />
        </Svg>
      );
    case "milk_pack":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="18" y="14" width="28" height="38" rx="6" fill="#E3F2FD" stroke="#1E88E5" strokeWidth="2.2" />
          <Rect x="21" y="25" width="22" height="14" rx="3" fill="#FFFFFF" />
          <Circle cx="32" cy="32" r="4" fill="#1E88E5" />
        </Svg>
      );
    case "curd_pot":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M18 28h28c2 12-4 24-14 24s-16-12-14-24z" fill="#C67648" stroke="#8C4B27" strokeWidth="2" />
          <Ellipse cx="32" cy="27" rx="14" ry="5" fill="#FFFFFF" stroke="#E0E0E0" strokeWidth="1.5" />
        </Svg>
      );
    case "paneer":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="14" y="26" width="22" height="20" rx="4" fill="#FFFFFF" stroke="#D5DDD0" strokeWidth="2" />
          <Rect x="30" y="18" width="20" height="18" rx="4" fill="#FAF8F0" stroke="#D5DDD0" strokeWidth="2" />
        </Svg>
      );
    case "butter":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M12 40h40v8H12z" fill="#E2E8F0" />
          <Rect x="18" y="24" width="28" height="16" rx="4" fill="#FDE047" stroke="#EAB308" strokeWidth="2" />
        </Svg>
      );
    case "samosa_puff":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 14L52 48H12z" fill="#E8A54B" stroke="#B67322" strokeWidth="2.2" strokeLinejoin="round" />
        </Svg>
      );
    case "cashew":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M34 16c-12 0-18 10-16 20 2 10 12 16 20 12 5-3 5-10-1-12-5-2-7-6-4-11 3-4 5-9 1-9z" fill="#F2D7A5" stroke="#BA9250" strokeWidth="2" />
        </Svg>
      );
    case "almond":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M26 16c8 6 12 16 10 26-2 7-12 9-17 3-6-7-3-21 7-29z" fill="#A06236" />
          <Path d="M40 20c8 6 11 15 9 24-2 6-10 8-14 3-5-6-2-19 5-27z" fill="#BC7745" />
        </Svg>
      );
    case "pistachio":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="34" rx="14" ry="18" fill="#E6D8B8" stroke="#A69674" strokeWidth="2" />
          <Ellipse cx="32" cy="34" rx="7" ry="14" fill="#8BC34A" />
        </Svg>
      );
    case "walnut":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="34" rx="18" ry="16" fill="#A67449" stroke="#6E4826" strokeWidth="2" />
          <Line x1="32" y1="18" x2="32" y2="50" stroke="#6E4826" strokeWidth="2" />
        </Svg>
      );
    case "seeds":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="24" cy="30" rx="5" ry="9" transform="rotate(-20 24 30)" fill="#C5B082" stroke="#8C784E" strokeWidth="1.5" />
          <Ellipse cx="40" cy="28" rx="5" ry="9" transform="rotate(20 40 28)" fill="#5E6E52" />
          <Ellipse cx="32" cy="42" rx="5" ry="9" fill="#9E7E57" />
        </Svg>
      );
    case "cardamom":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="26" cy="34" rx="8" ry="14" transform="rotate(-24 26 34)" fill="#88B95B" stroke="#4D782A" strokeWidth="1.8" />
          <Ellipse cx="40" cy="32" rx="7" ry="13" transform="rotate(22 40 32)" fill="#9ECC6E" stroke="#4D782A" strokeWidth="1.8" />
        </Svg>
      );
    case "cinnamon":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="16" y="24" width="32" height="10" rx="5" transform="rotate(-18 32 29)" fill="#9E5631" stroke="#6E3519" strokeWidth="1.8" />
          <Rect x="18" y="34" width="32" height="10" rx="5" transform="rotate(14 34 39)" fill="#B86B43" stroke="#6E3519" strokeWidth="1.8" />
        </Svg>
      );
    case "cloves":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Line x1="22" y1="46" x2="31" y2="24" stroke="#5D3A24" strokeWidth="5" strokeLinecap="round" />
          <Circle cx="32" cy="22" r="5" fill="#7B4B2E" />
          <Line x1="36" y1="48" x2="43" y2="28" stroke="#5D3A24" strokeWidth="5" strokeLinecap="round" />
          <Circle cx="44" cy="26" r="5" fill="#7B4B2E" />
        </Svg>
      );
    case "masala_bowl":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M16 32c6-12 26-12 32 0z" fill="#E65100" />
          <Path d="M14 32h36c0 12-8 19-18 19s-18-7-18-19z" fill="#37474F" />
        </Svg>
      );
    case "mutton":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M16 34c0-11 10-18 22-16 8 1 13 8 11 16-3 10-13 15-22 15-7 0-11-6-11-15z" fill="#C62828" stroke="#8E0000" strokeWidth="2" />
          <Circle cx="36" cy="30" r="4.5" fill="#FFEBEE" />
        </Svg>
      );
    case "fish":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M12 32c10-14 28-14 38 0-10 14-28 14-38 0z" fill="#42A5F5" stroke="#1565C0" strokeWidth="2" />
          <Path d="M48 32l10-9v18z" fill="#1E88E5" />
          <Circle cx="21" cy="30" r="2.5" fill="#FFFFFF" />
        </Svg>
      );
    case "prawn":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M42 20c8 4 10 16 2 24-7 7-18 7-24 2l4-6c5 3 11 2 14-3 3-5 1-11-5-13l9-4z" fill="#FF7043" stroke="#D84315" strokeWidth="1.8" />
          <Circle cx="44" cy="24" r="2" fill="#212121" />
        </Svg>
      );
    case "crab":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Ellipse cx="32" cy="37" rx="15" ry="11" fill="#E53935" />
          <Path d="M19 29c-5-6-3-12 2-13M45 29c5-6 3-12-2-13" stroke="#C62828" strokeWidth="4" strokeLinecap="round" fill="none" />
          <Line x1="17" y1="38" x2="10" y2="42" stroke="#C62828" strokeWidth="3" strokeLinecap="round" />
          <Line x1="47" y1="38" x2="54" y2="42" stroke="#C62828" strokeWidth="3" strokeLinecap="round" />
        </Svg>
      );
    case "jasmine":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <G>
            <Circle cx="32" cy="18" r="7" fill="#FFFFFF" stroke="#C5D9C2" strokeWidth="1.5" />
            <Circle cx="44" cy="28" r="7" fill="#FFFFFF" stroke="#C5D9C2" strokeWidth="1.5" />
            <Circle cx="40" cy="42" r="7" fill="#FFFFFF" stroke="#C5D9C2" strokeWidth="1.5" />
            <Circle cx="24" cy="42" r="7" fill="#FFFFFF" stroke="#C5D9C2" strokeWidth="1.5" />
            <Circle cx="20" cy="28" r="7" fill="#FFFFFF" stroke="#C5D9C2" strokeWidth="1.5" />
            <Circle cx="32" cy="32" r="6" fill="#A5D6A7" />
          </G>
        </Svg>
      );
    case "marigold":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Circle cx="32" cy="32" r="19" fill="#FB8C00" />
          <Circle cx="32" cy="32" r="13" fill="#FFA726" stroke="#EF6C00" strokeWidth="2" />
          <Circle cx="32" cy="32" r="6" fill="#FFD54F" />
        </Svg>
      );
    case "lotus":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 14c8 10 8 24 0 32-8-8-8-22 0-32z" fill="#EC407A" />
          <Path d="M18 24c9 5 13 15 11 24-9-3-13-13-11-24z" fill="#F48FB1" />
          <Path d="M46 24c-9 5-13 15-11 24 9-3 13-13 11-24z" fill="#F48FB1" />
          <Path d="M16 48h32" stroke="#2E7D32" strokeWidth="3.5" strokeLinecap="round" />
        </Svg>
      );
    case "garland":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M18 14c0 24 6 36 14 36s14-12 14-36" stroke="#FB8C00" strokeWidth="9" strokeLinecap="round" fill="none" />
          <Path d="M18 14c0 24 6 36 14 36s14-12 14-36" stroke="#FCE4EC" strokeWidth="4" strokeDasharray="4 6" fill="none" />
          <Circle cx="32" cy="50" r="5" fill="#E53935" />
        </Svg>
      );
    case "diya":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M32 12c5 7 5 13 0 17-5-4-5-10 0-17z" fill="#FF9800" />
          <Path d="M32 17c2.5 4 2.5 8 0 10-2.5-2-2.5-6 0-10z" fill="#FFEB3B" />
          <Path d="M16 34h32c0 10-7 16-16 16s-16-6-16-16z" fill="#D97706" stroke="#92400E" strokeWidth="2" />
        </Svg>
      );
    case "agarbatti":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Line x1="18" y1="50" x2="36" y2="20" stroke="#6D4C41" strokeWidth="3.5" strokeLinecap="round" />
          <Line x1="28" y1="52" x2="44" y2="22" stroke="#8D6E63" strokeWidth="3.5" strokeLinecap="round" />
          <Circle cx="36" cy="20" r="3" fill="#FF5722" />
          <Circle cx="44" cy="22" r="3" fill="#FF5722" />
        </Svg>
      );
    case "camphor":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="16" y="30" width="18" height="14" rx="4" fill="#FFFFFF" stroke="#B0BEC5" strokeWidth="2" />
          <Rect x="29" y="22" width="18" height="14" rx="4" fill="#F8FAFC" stroke="#B0BEC5" strokeWidth="2" />
        </Svg>
      );
    case "detergent":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="16" y="14" width="32" height="38" rx="6" fill="#2563EB" />
          <Circle cx="32" cy="34" r="9" fill="#FFFFFF" />
          <Circle cx="32" cy="34" r="5" fill="#60A5FA" />
        </Svg>
      );
    case "cleaner":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="26" y="10" width="12" height="7" rx="2" fill="#0D9488" />
          <Rect x="20" y="17" width="24" height="36" rx="7" fill="#5EEAD4" stroke="#0F766E" strokeWidth="2" />
          <Rect x="24" y="27" width="16" height="12" rx="3" fill="#FFFFFF" />
        </Svg>
      );
    case "carry_bag":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M24 20c0-6 16-6 16 0" stroke="#1E7E48" strokeWidth="3" fill="none" />
          <Rect x="16" y="20" width="32" height="32" rx="5" fill="#52B788" stroke="#1B4332" strokeWidth="2" />
        </Svg>
      );
    case "packing_box":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="14" y="18" width="36" height="32" rx="4" fill="#D4A373" stroke="#8C5E35" strokeWidth="2" />
          <Line x1="14" y1="28" x2="50" y2="28" stroke="#8C5E35" strokeWidth="2" />
          <Rect x="28" y="18" width="8" height="16" fill="#FAEDCD" />
        </Svg>
      );
    case "foil":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="12" y="24" width="40" height="16" rx="6" fill="#CBD5E1" stroke="#64748B" strokeWidth="2" />
          <Circle cx="46" cy="32" r="7" fill="#94A3B8" />
        </Svg>
      );
    case "water_bottle":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="27" y="10" width="10" height="6" rx="2" fill="#0284C7" />
          <Rect x="22" y="16" width="20" height="38" rx="6" fill="#BAE6FD" stroke="#0284C7" strokeWidth="2" />
          <Rect x="22" y="30" width="20" height="10" fill="#38BDF8" />
        </Svg>
      );
    case "juice":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Rect x="20" y="18" width="24" height="34" rx="4" fill="#FB923C" stroke="#C2410C" strokeWidth="2" />
          <Line x1="36" y1="18" x2="42" y2="10" stroke="#16A34A" strokeWidth="3" strokeLinecap="round" />
          <Circle cx="32" cy="35" r="6" fill="#FDE047" />
        </Svg>
      );
    case "tea_coffee":
      return (
        <Svg width={s} height={s} viewBox="0 0 64 64">
          <Path d="M16 26h26v14c0 8-6 13-13 13s-13-5-13-13z" fill="#6F4E37" stroke="#4A3222" strokeWidth="2" />
          <Path d="M42 29h4a4 4 0 0 1 0 9h-4" stroke="#4A3222" strokeWidth="2.5" fill="none" />
          <Line x1="25" y1="14" x2="25" y2="21" stroke="#A1887F" strokeWidth="2.5" strokeLinecap="round" />
          <Line x1="33" y1="14" x2="33" y2="21" stroke="#A1887F" strokeWidth="2.5" strokeLinecap="round" />
        </Svg>
      );
  }
}
