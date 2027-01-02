import { memo } from "react";
import { Image, Text, View } from "react-native";
import type { Category } from "./types";
import { PRODUCT_ICONS } from "./productIconMap";
import {
  ProductSvgArt,
  artBackground,
  matchProductSvgArt,
  type SvgArtKey,
} from "./productSvgArt";

export const ICON_CHOICES = [
  "fruit",
  "citrus",
  "banana",
  "berry",
  "melon",
  "root",
  "tomato",
  "pepper",
  "gourd",
  "leaf",
  "herb",
  "flower",
  "corn",
  "coconut",
  "rice",
  "oil",
  "milk",
  "egg",
  "bread",
  "meat",
  "fish",
  "nut",
  "spice",
  "drink",
  "soap",
  "pack",
] as const;

export type IconKey = (typeof ICON_CHOICES)[number];

export const categoryIcon = (category: Category): IconKey => {
  switch (category) {
    case "fruit":
      return "fruit";
    case "leafy":
      return "leaf";
    case "grain":
      return "rice";
    case "dairy":
      return "milk";
    case "bakery":
      return "bread";
    case "dry_fruit":
      return "nut";
    case "spice":
      return "spice";
    case "meat_fish":
      return "meat";
    case "flower":
      return "flower";
    case "beverage":
      return "drink";
    case "grocery":
      return "oil";
    case "other":
      return "pack";
    default:
      return "root";
  }
};

export function iconForProduct(
  name: string,
  category: Category,
  selected?: string | null,
): IconKey {
  if (selected && ICON_CHOICES.includes(selected as IconKey)) {
    return selected as IconKey;
  }
  const lower = (name || "").trim().toLocaleLowerCase();
  if (PRODUCT_ICONS[lower]) return PRODUCT_ICONS[lower];
  return categoryIcon(category);
}

// Only widely-supported cross-platform emojis (Android 8+, Windows, iOS, Web)
const KEYWORD_EMOJI: [string, string][] = [
  ["tomato", "🍅"],
  ["ketchup", "🍅"],
  ["sweet potato", "🍠"],
  ["potato", "🥔"],
  ["carrot", "🥕"],
  ["brinjal", "🍆"],
  ["eggplant", "🍆"],
  ["cucumber", "🥒"],
  ["mushroom", "🍄"],
  ["corn", "🌽"],
  ["broccoli", "🥦"],
  ["apple", "🍎"],
  ["raw banana", "🍌"],
  ["banana", "🍌"],
  ["orange", "🍊"],
  ["sweet lime", "🍊"],
  ["lemon", "🍋"],
  ["lime", "🍋"],
  ["mango", "🥭"],
  ["watermelon", "🍉"],
  ["muskmelon", "🍈"],
  ["pineapple", "🍍"],
  ["grapes", "🍇"],
  ["raisin", "🍇"],
  ["strawberry", "🍓"],
  ["cherry", "🍒"],
  ["peach", "🍑"],
  ["pear", "🍐"],
  ["kiwi", "🥝"],
  ["avocado", "🥑"],
  ["bun", "🍔"],
  ["coconut", "🥥"],
  ["honey", "🍯"],
  ["salt", "🧂"],
  ["egg", "🥚"],
  ["cheese", "🧀"],
  ["bread", "🍞"],
  ["pav", "🍞"],
  ["doughnut", "🍩"],
  ["ice cream", "🍨"],
  ["brownie", "🍫"],
  ["cake", "🍰"],
  ["pastry", "🍰"],
  ["parotta", "🫓"],
  ["biscuit", "🍪"],
  ["cookie", "🍪"],
  ["rusk", "🍞"],
  ["chocolate", "🍫"],
  ["chicken", "🍗"],
  ["duck", "🍗"],
  ["quail", "🍗"],
  ["squid", "🦑"],
  ["peanut", "🥜"],
  ["hibiscus", "🌺"],
  ["rose", "🌹"],
  ["pooja bell", "🔔"],
  ["bell", "🔔"],
  ["battery", "🔋"],
  ["kolam", "✨"],
  ["noodles", "🍜"],
  ["vermicelli", "🍜"],
  ["pasta", "🍝"],
  ["chips", "🍟"],
  ["jam", "🍓"],
  ["soap", "🧼"],
  ["toothpaste", "🪥"],
  ["toothbrush", "🪥"],
  ["mosquito", "🌀"],
  ["matchbox", "🔥"],
  ["candle", "🕯️"],
];

const KIND_SVG: Partial<Record<IconKey, SvgArtKey>> = {
  pepper: "chilli",
  gourd: "gourd",
  leaf: "leafy",
  herb: "leafy",
  rice: "rice_bowl",
  oil: "oil_bottle",
  milk: "milk_pack",
  fish: "fish",
  nut: "cashew",
  spice: "masala_bowl",
  flower: "jasmine",
  drink: "juice",
  soap: "cleaner",
  pack: "packing_box",
};

const KIND_EMOJI: Record<IconKey, string> = {
  tomato: "🍅",
  fruit: "🍎",
  citrus: "🍊",
  banana: "🍌",
  berry: "🍇",
  melon: "🍉",
  root: "🥔",
  pepper: "🌶️",
  gourd: "🥒",
  leaf: "🥬",
  herb: "🌿",
  flower: "🌸",
  corn: "🌽",
  coconut: "🥥",
  rice: "🍚",
  oil: "🍯",
  milk: "🥛",
  egg: "🥚",
  bread: "🍞",
  meat: "🍗",
  fish: "🐟",
  nut: "🥜",
  spice: "🌶️",
  drink: "🥤",
  soap: "🧼",
  pack: "📦",
};

const KIND_BG: Record<IconKey, string> = {
  tomato: "#FDECEB",
  fruit: "#FDECEF",
  citrus: "#FFF3E0",
  banana: "#FFF9DC",
  berry: "#F4EBFA",
  melon: "#EAF6E7",
  root: "#FBF1E6",
  pepper: "#FDECEA",
  gourd: "#ECF7E8",
  leaf: "#E9F6EE",
  herb: "#E7F5EE",
  flower: "#FCECF5",
  corn: "#FFF8DC",
  coconut: "#F4EDE7",
  rice: "#FCF6E3",
  oil: "#FFF6DE",
  milk: "#EAF4FF",
  egg: "#FFF8EB",
  bread: "#FBF0E2",
  meat: "#FCEAEA",
  fish: "#E7F3FB",
  nut: "#F6EFE7",
  spice: "#FDF0E6",
  drink: "#E8F6FA",
  soap: "#EDF7F6",
  pack: "#F0F2EC",
};

type ResolvedArt =
  | { kind: "svg"; art: SvgArtKey; bg: string }
  | { kind: "emoji"; emoji: string; bg: string };

export function resolveProductVisual(
  name: string,
  category: Category,
  selected?: string | null,
  preferIconKey = false,
): ResolvedArt {
  const lower = (name || "").trim().toLocaleLowerCase();
  const groupKind = iconForProduct(name, category, selected);
  const groupBg = KIND_BG[groupKind] ?? "#F1F7EC";

  if (preferIconKey && selected && ICON_CHOICES.includes(selected as IconKey)) {
    const k = selected as IconKey;
    const svg = KIND_SVG[k];
    if (svg) return { kind: "svg", art: svg, bg: artBackground(svg) };
    return { kind: "emoji", emoji: KIND_EMOJI[k], bg: KIND_BG[k] };
  }

  // 1. Specific emoji match first when product has a universally clean emoji
  // (skip generic fruit/nut/flower catches before checking exact SVG fruits/flowers like pomegranate, cashew, rose, lotus)
  const svgArt = matchProductSvgArt(lower, category);
  if (svgArt) {
    return { kind: "svg", art: svgArt, bg: artBackground(svgArt) };
  }

  for (const [kw, em] of KEYWORD_EMOJI) {
    if (lower.includes(kw)) return { kind: "emoji", emoji: em, bg: groupBg };
  }

  // 2. Fallback to explicit icon_key or category art
  const fallbackSvg = KIND_SVG[groupKind];
  if (fallbackSvg) {
    return { kind: "svg", art: fallbackSvg, bg: artBackground(fallbackSvg) };
  }
  return { kind: "emoji", emoji: KIND_EMOJI[groupKind] ?? "📦", bg: groupBg };
}

export function emojiForProduct(
  name: string,
  category: Category,
  selected?: string | null,
): { emoji: string; bg: string } {
  const vis = resolveProductVisual(name, category, selected);
  if (vis.kind === "emoji") return { emoji: vis.emoji, bg: vis.bg };
  const kind = iconForProduct(name, category, selected);
  return { emoji: KIND_EMOJI[kind] ?? "📦", bg: vis.bg };
}

export const ProductIcon = memo(function ProductIcon({
  name,
  category,
  iconKey,
  photoUrl,
  preferIconKey = false,
  size = 64,
}: {
  name: string;
  category: Category;
  iconKey?: string | null;
  photoUrl?: string | null;
  preferIconKey?: boolean;
  size?: number;
}) {
  const radius = Math.round(size / 4);
  if (photoUrl) {
    return (
      <View
        accessible
        accessibilityLabel={`${name} image`}
        style={{
          width: size,
          height: size,
          borderRadius: radius,
          backgroundColor: "#F1F7EC",
          overflow: "hidden",
          borderWidth: 1,
          borderColor: "#DCE7D6",
        }}
      >
        <Image
          source={{ uri: photoUrl }}
          resizeMode="cover"
          style={{ width: size, height: size }}
        />
      </View>
    );
  }

  const visual = resolveProductVisual(name, category, iconKey, preferIconKey);
  const fontSize = Math.max(16, Math.round(size * 0.56));
  return (
    <View
      accessible
      accessibilityLabel={`${name} icon`}
      style={{
        width: size,
        height: size,
        borderRadius: radius,
        backgroundColor: visual.bg,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      {visual.kind === "svg" ? (
        <ProductSvgArt art={visual.art} size={size} />
      ) : (
        <Text style={{ fontSize, lineHeight: Math.round(fontSize * 1.15) }}>
          {visual.emoji}
        </Text>
      )}
    </View>
  );
});
