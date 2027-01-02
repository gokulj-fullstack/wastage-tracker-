import { useState } from "react";
import { Image, StyleSheet, Text, View } from "react-native";
import Svg, { Polygon } from "react-native-svg";
import type { Category } from "@/features/catalogue/types";

export type PriceLabelData = {
  id: number;
  name_en: string;
  name_ta?: string;
  category: Category;
  unit: string;
  regular_price?: string;
  selling_price?: string;
  cost_price?: string;
  photo_url?: string | null;
  icon_key?: string;
};

export type LabelTemplateId =
  | "fresh_green"
  | "sunset_gold"
  | "royal_navy"
  | "berry_bold"
  | "modern_slate";

export const LABEL_TEMPLATES: {
  id: LabelTemplateId;
  name: string;
  subtitle: string;
  border: string;
  dark: string;
  curBg: string;
}[] = [
  {
    id: "fresh_green",
    name: "Fresh Classic",
    subtitle: "3-row supermarket grid",
    border: "#14532D",
    dark: "#0D3816",
    curBg: "#CEF59E",
  },
  {
    id: "sunset_gold",
    name: "Sunburst Seal",
    subtitle: "Saffron card + gold price seal",
    border: "#EA580C",
    dark: "#7C2D12",
    curBg: "#FDE047",
  },
  {
    id: "royal_navy",
    name: "Arched Window",
    subtitle: "Arched photo + cobalt banner",
    border: "#1E3A8A",
    dark: "#0F172A",
    curBg: "#1D4ED8",
  },
  {
    id: "berry_bold",
    name: "Festive Plum",
    subtitle: "Full-width centered stage",
    border: "#701A75",
    dark: "#4A044E",
    curBg: "#A7F3D0",
  },
  {
    id: "modern_slate",
    name: "Teal Pillar",
    subtitle: "Minimal card + dark price pillar",
    border: "#0F766E",
    dark: "#115E59",
    curBg: "#115E59",
  },
];

function formatPrice(value: string | number | undefined): string {
  const num = Number(value ?? 0);
  return Number.isFinite(num) ? num.toFixed(2) : "0.00";
}

function SunburstBadge({ size, fill, stroke }: { size: number; fill: string; stroke: string }) {
  const pts: string[] = [];
  const spikes = 18;
  const cx = 50;
  const cy = 50;
  for (let i = 0; i < spikes * 2; i += 1) {
    const r = i % 2 === 0 ? 48 : 40;
    const a = (Math.PI * i) / spikes;
    pts.push(`${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`);
  }
  return (
    <Svg width={size} height={size} viewBox="0 0 100 100" style={StyleSheet.absoluteFill}>
      <Polygon points={pts.join(" ")} fill={fill} stroke={stroke} strokeWidth={2.5} />
    </Svg>
  );
}

function UnitStrip({
  unit,
  color,
  textColor,
  tickBg,
  tickColor = "#FFFFFF",
  compact,
  grid2x2 = false,
}: {
  unit: string;
  color: string;
  textColor?: string;
  tickBg?: string;
  tickColor?: string;
  compact: boolean;
  grid2x2?: boolean;
}) {
  const u = (unit || "kg").toLowerCase();
  const unitChoices: { key: string; label: string }[] = [
    { key: "kg", label: "Per kg" },
    { key: "gram", label: "Per gram" },
    { key: "piece", label: "Per piece" },
    { key: "bunch", label: "Per bunch" },
  ];
  if (!unitChoices.some((c) => c.key === u)) {
    unitChoices.push({ key: u, label: `Per ${unit}` });
  }
  const fg = textColor ?? color;
  const activeBg = tickBg ?? color;
  return (
    <View style={[s.botRow, grid2x2 && s.botGrid]}>
      {unitChoices.map((c) => {
        const checked = c.key === u;
        return (
          <View key={c.key} style={[s.unitItem, grid2x2 && { width: "48%" }]}>
            <View
              style={[
                s.uBox,
                { borderColor: color },
                checked && { backgroundColor: activeBg, borderColor: activeBg },
                compact && s.uBoxCompact,
              ]}
            >
              {checked ? <Text style={[s.uTick, { color: tickColor }, compact && { fontSize: 7 }]}>✓</Text> : null}
            </View>
            <Text style={[s.uLabel, compact && s.uLabelCompact, { color: fg }]} numberOfLines={1}>
              {c.label}
            </Text>
          </View>
        );
      })}
    </View>
  );
}

/**
 * Reusable 16:9 price label with 5 genuinely distinct structural layouts & attractive retail palettes.
 */
export function PriceLabel({
  product,
  regularPrice,
  sellingPrice,
  template = "fresh_green",
  compact = false,
}: {
  product: PriceLabelData;
  regularPrice?: string;
  sellingPrice?: string;
  template?: LabelTemplateId;
  compact?: boolean;
}) {
  const [boxWidth, setBoxWidth] = useState(compact ? 300 : 440);
  const borderW = compact ? 1.5 : 2.5;
  const innerW = Math.max(220, boxWidth - borderW * 2);
  const cardH = Math.round((boxWidth * 9) / 16);
  const innerH = Math.max(120, cardH - borderW * 2);
  const k = Math.max(0.58, Math.min(1.25, boxWidth / 440));
  const sc = (v: number) => Math.max(1, Math.round(v * k));

  const reg = formatPrice(
    regularPrice ?? (Number(product.regular_price ?? 0) > 0 ? product.regular_price : product.selling_price),
  );
  const sell = formatPrice(sellingPrice ?? product.selling_price ?? product.regular_price);
  const name = product.name_en.trim();
  const rawNameSize =
    name.length <= 14 ? 22 : name.length <= 24 ? 18 : 15;
  const nameSize = Math.max(11, Math.round(rawNameSize * k));

  const renderPhoto = (style?: object) =>
    product.photo_url ? (
      <Image source={{ uri: product.photo_url }} resizeMode="contain" style={[s.img, style]} />
    ) : null;
  const hasPhoto = !!product.photo_url;

  const onLayoutCard = (e: { nativeEvent: { layout: { width: number } } }) => {
    const w = Math.round(e.nativeEvent.layout.width);
    if (w > 120 && Math.abs(w - boxWidth) > 2) setBoxWidth(w);
  };

  // 2. SUNBURST SEAL (Left Typographic Info + Full-Height Right Golden Starburst Price Emblem)
  if (template === "sunset_gold") {
    const burstSize = Math.round(innerH * 0.78);
    return (
      <View
        onLayout={onLayoutCard}
        style={[
          s.card,
          {
            height: cardH,
            borderWidth: borderW,
            borderColor: "#EA580C",
            borderRadius: sc(16),
            backgroundColor: "#FFFDF5",
            flexDirection: "row",
          },
        ]}
      >
        <View style={[s.sgLeftCol, { height: innerH, padding: sc(10) }]}>
          <View style={s.sgHeadRow}>
            <View style={[s.sgPillTag, { paddingHorizontal: sc(8), paddingVertical: sc(2) }]}>
              <Text style={[s.sgPillTagTxt, { fontSize: Math.max(7, sc(9)) }]}>FRESH PICK</Text>
            </View>
            <Text style={[s.sgRegSmall, { fontSize: Math.max(9, sc(12)) }]}>Reg ₹{reg}</Text>
          </View>

          <View style={[s.sgTitleBlock, { gap: sc(8) }]}>
            {hasPhoto && (
              <View style={[s.sgArtFrame, { width: sc(54), height: sc(54), borderRadius: sc(12) }]}>
                {renderPhoto()}
              </View>
            )}
            <View style={s.nameWrap}>
              <Text
                style={[s.name, { fontSize: nameSize, lineHeight: Math.round(nameSize * 1.12), color: "#7C2D12" }]}
                numberOfLines={2}
              >
                {name}
              </Text>
              {!!product.name_ta && (
                <Text style={[s.tamil, { fontSize: Math.max(8, sc(11)), color: "#C2410C" }]} numberOfLines={1}>
                  {product.name_ta}
                </Text>
              )}
            </View>
          </View>

          <View style={[s.sgUnitBar, { paddingHorizontal: sc(6), paddingVertical: sc(4) }]}>
            <UnitStrip unit={product.unit} color="#C2410C" compact={compact || k < 0.85} grid2x2 />
          </View>
        </View>

        <View style={[s.sgBurstStage, { height: innerH }]}>
          <View style={[s.sgBurstBox, { width: burstSize, height: burstSize }]}>
            <SunburstBadge size={burstSize} fill="#FACC15" stroke="#EA580C" />
            <Text style={[s.sgNowCap, { fontSize: Math.max(7, sc(9)) }]}>CURRENT PRICE</Text>
            <View style={{ flexDirection: "row", alignItems: "baseline", gap: 2, maxWidth: burstSize - 16 }}>
              <Text style={[s.rsBig, { fontSize: Math.max(13, sc(22)), color: "#7C2D12" }]}>₹</Text>
              <Text
                style={[s.curVal, { fontSize: Math.max(18, sc(29)), color: "#7C2D12" }]}
                numberOfLines={1}
                adjustsFontSizeToFit
              >
                {sell}
              </Text>
            </View>
            <View style={[s.sgPerBadge, { paddingHorizontal: sc(8), paddingVertical: sc(2) }]}>
              <Text style={[s.sgPerTxt, { fontSize: Math.max(7, sc(8.5)) }]}>PER {product.unit.toUpperCase()}</Text>
            </View>
          </View>
        </View>
      </View>
    );
  }

  // 3. ARCHED WINDOW (Left Arched Rate/Photo Card + 2x2 Units | Right Stacked Navy Header + Cobalt Price Banner)
  if (template === "royal_navy") {
    const rightHdrH = Math.round(innerH * 0.37);
    const rightMidH = Math.round(innerH * 0.43);
    const rightFootH = innerH - rightHdrH - rightMidH;
    return (
      <View
        onLayout={onLayoutCard}
        style={[
          s.card,
          {
            height: cardH,
            borderWidth: borderW,
            borderColor: "#1E3A8A",
            borderRadius: sc(14),
            backgroundColor: "#FFFFFF",
            flexDirection: "row",
          },
        ]}
      >
        <View style={[s.rnArchCol, { height: innerH, padding: sc(8), gap: sc(5) }]}>
          <View style={[s.rnArchWindow, { borderTopLeftRadius: sc(44), borderTopRightRadius: sc(44) }]}>
            {hasPhoto ? (
              renderPhoto()
            ) : (
              <View style={s.rnArchTypo}>
                <Text style={[s.cap, { fontSize: Math.max(7, sc(9)), color: "#2563EB" }]}>REGULAR</Text>
                <Text style={[s.rnArchPrice, { fontSize: Math.max(13, sc(20)) }]} numberOfLines={1} adjustsFontSizeToFit>
                  ₹{reg}
                </Text>
                <View style={s.rnArchUnitPill}>
                  <Text style={[s.rnArchUnitTxt, { fontSize: Math.max(6.5, sc(8.5)) }]}>
                    PER {product.unit.toUpperCase()}
                  </Text>
                </View>
              </View>
            )}
          </View>
          <View style={s.rnUnitsWrap}>
            <UnitStrip unit={product.unit} color="#1E3A8A" compact={compact || k < 0.85} grid2x2 />
          </View>
        </View>

        <View style={[s.rnRightCol, { height: innerH }]}>
          <View style={[s.rnNavyHeader, { height: rightHdrH, paddingHorizontal: sc(10) }]}>
            <Text style={[s.cap, { fontSize: Math.max(6.5, sc(9)), color: "#7DD3FC" }]}>PRODUCT NAME</Text>
            <Text
              style={[s.name, { fontSize: Math.max(11, nameSize - 1), lineHeight: Math.round(nameSize * 1.08), color: "#FFFFFF" }]}
              numberOfLines={2}
            >
              {name}
            </Text>
            {!!product.name_ta && (
              <Text style={[s.tamil, { fontSize: Math.max(7.5, sc(10)), color: "#BAE6FD" }]} numberOfLines={1}>
                {product.name_ta}
              </Text>
            )}
          </View>

          <View style={[s.rnCobaltMid, { height: rightMidH, paddingHorizontal: sc(12) }]}>
            <View style={s.rnTodayPill}>
              <Text style={[s.rnTodayTxt, { fontSize: Math.max(6.5, sc(8.5)) }]}>TODAY&apos;S RATE</Text>
            </View>
            <View style={s.priceInline}>
              <Text style={[s.rsBig, { fontSize: Math.max(14, sc(24)), color: "#FDE047" }]}>₹</Text>
              <Text
                style={[s.curVal, { fontSize: Math.max(19, sc(32)), color: "#FFFFFF" }]}
                numberOfLines={1}
                adjustsFontSizeToFit
              >
                {sell}
              </Text>
            </View>
          </View>

          <View style={[s.rnRegFooter, { height: rightFootH, paddingHorizontal: sc(10) }]}>
            <Text style={[s.cap, { fontSize: Math.max(6.5, sc(9.5)), color: "#475569" }]}>REGULAR PRICE</Text>
            <Text style={[s.regVal, { fontSize: Math.max(12, sc(19)), color: "#0F172A" }]} numberOfLines={1}>
              ₹ {reg}
            </Text>
          </View>
        </View>
      </View>
    );
  }

  // 4. FESTIVE PLUM POSTER (Full-Width Centered Header + Scalloped Mint Highlight Stage + Bottom Pill Units)
  if (template === "berry_bold") {
    const outerPad = sc(7);
    const sheetH = Math.max(100, innerH - outerPad * 2);
    const sheetPad = sc(8);
    const bodyH = Math.max(84, sheetH - sheetPad * 2);
    const topH = Math.round(bodyH * 0.34);
    const midH = Math.round(bodyH * 0.46);
    const botH = bodyH - topH - midH;
    return (
      <View
        onLayout={onLayoutCard}
        style={[
          s.card,
          {
            height: cardH,
            borderWidth: borderW,
            borderColor: "#4A044E",
            borderRadius: sc(16),
            backgroundColor: "#4A044E",
            padding: outerPad,
          },
        ]}
      >
        <View style={[s.fpCreamSheet, { height: sheetH, borderRadius: sc(10), padding: sheetPad }]}>
          <View style={[s.fpTopRow, { height: topH }]}>
            {hasPhoto && (
              <View style={[s.fpArtBadge, { width: sc(48), height: sc(48), borderRadius: sc(10) }]}>
                {renderPhoto()}
              </View>
            )}
            <View style={s.nameWrap}>
              <Text
                style={[s.name, { fontSize: nameSize, lineHeight: Math.round(nameSize * 1.1), color: "#4A044E" }]}
                numberOfLines={2}
              >
                {name}
              </Text>
              {!!product.name_ta && (
                <Text style={[s.tamil, { fontSize: Math.max(7.5, sc(10.5)), color: "#86198F" }]} numberOfLines={1}>
                  {product.name_ta}
                </Text>
              )}
            </View>
            <View style={[s.fpRegPill, { paddingHorizontal: sc(8), paddingVertical: sc(4) }]}>
              <Text style={[s.fpRegLabel, { fontSize: Math.max(6.5, sc(8)) }]}>REGULAR</Text>
              <Text style={[s.fpRegNum, { fontSize: Math.max(10, sc(14)) }]}>₹{reg}</Text>
            </View>
          </View>

          <View style={[s.fpHighlightBox, { height: midH, borderRadius: sc(14), paddingHorizontal: sc(12) }]}>
            <Text style={[s.cap, { fontSize: Math.max(7, sc(10)), color: "#065F46" }]}>CURRENT PRICE</Text>
            <View style={{ flexDirection: "row", alignItems: "baseline", gap: 3 }}>
              <Text style={[s.rsBig, { fontSize: Math.max(14, sc(24)), color: "#064E3B" }]}>₹</Text>
              <Text
                style={[s.curVal, { fontSize: Math.max(20, sc(32)), color: "#064E3B" }]}
                numberOfLines={1}
                adjustsFontSizeToFit
              >
                {sell}
              </Text>
              <Text style={[s.fpPerTxt, { fontSize: Math.max(8, sc(12)) }]}>/ {product.unit}</Text>
            </View>
          </View>

          <View style={[s.fpBot, { height: botH }]}>
            <UnitStrip unit={product.unit} color="#701A75" compact={compact || k < 0.85} />
          </View>
        </View>
      </View>
    );
  }

  // 5. TEAL PILLAR (Clean Minimal White Left Card + Full-Height Dark Architectural Price Pillar on Right)
  if (template === "modern_slate") {
    const barH = Math.round(innerH * 0.2);
    const centerH = innerH - barH * 2;
    return (
      <View
        onLayout={onLayoutCard}
        style={[
          s.card,
          {
            height: cardH,
            borderWidth: borderW,
            borderColor: "#0F766E",
            borderRadius: sc(12),
            backgroundColor: "#FFFFFF",
            flexDirection: "row",
          },
        ]}
      >
        <View style={[s.msLeftCard, { height: innerH, padding: sc(10) }]}>
          <View style={s.nameWrap}>
            <Text style={[s.cap, { fontSize: Math.max(6.5, sc(9.5)), color: "#0F766E" }]}>ITEM DETAILS</Text>
            <Text
              style={[s.name, { fontSize: nameSize, lineHeight: Math.round(nameSize * 1.12), color: "#0F172A" }]}
              numberOfLines={2}
            >
              {name}
            </Text>
            {!!product.name_ta && (
              <Text style={[s.tamil, { fontSize: Math.max(7.5, sc(10.5)), color: "#334155" }]} numberOfLines={1}>
                {product.name_ta}
              </Text>
            )}
          </View>

          <View style={[s.msMidRow, { gap: sc(6) }]}>
            {hasPhoto && (
              <View style={[s.msArtSquare, { width: sc(44), height: sc(44), borderRadius: sc(8) }]}>
                {renderPhoto()}
              </View>
            )}
            <View style={[s.msRegBox, { paddingHorizontal: sc(8), paddingVertical: sc(4) }]}>
              <Text style={[s.cap, { fontSize: Math.max(6.5, sc(8.5)), color: "#64748B" }]}>REGULAR PRICE</Text>
              <Text style={[s.regVal, { fontSize: Math.max(12, sc(18)), color: "#0F172A" }]} numberOfLines={1}>
                ₹ {reg}
              </Text>
            </View>
          </View>

          <View>
            <UnitStrip unit={product.unit} color="#0F766E" compact={compact || k < 0.85} grid2x2 />
          </View>
        </View>

        <View style={[s.msDarkPillar, { height: innerH }]}>
          <View style={[s.msAccentBar, { height: barH }]}>
            <Text style={[s.msAccentTxt, { fontSize: Math.max(6.5, sc(9)) }]}>CURRENT PRICE</Text>
          </View>
          <View style={[s.msPillarCenter, { height: centerH }]}>
            <View style={{ flexDirection: "row", alignItems: "baseline", gap: 2, maxWidth: "100%" }}>
              <Text style={[s.rsBig, { fontSize: Math.max(14, sc(22)), color: "#5EEAD4" }]}>₹</Text>
              <Text
                style={[s.curVal, { fontSize: Math.max(19, sc(30)), color: "#FFFFFF" }]}
                numberOfLines={1}
                adjustsFontSizeToFit
              >
                {sell}
              </Text>
            </View>
          </View>
          <View style={[s.msPillarFoot, { height: barH }]}>
            <Text style={[s.msPillarUnit, { fontSize: Math.max(7, sc(9.5)) }]}>PER {product.unit.toUpperCase()}</Text>
          </View>
        </View>
      </View>
    );
  }

  // 1. FRESH CLASSIC (Signature Green & #CEF59E 3-Row Supermarket Grid)
  const topH = Math.round(innerH * 0.41);
  const midH = Math.round(innerH * 0.43);
  const botH = innerH - topH - midH;
  const regColW = Math.round(innerW * 0.39);
  const curColW = innerW - regColW;

  return (
    <View
      onLayout={onLayoutCard}
      style={[
        s.card,
        {
          height: cardH,
          borderWidth: borderW,
          borderRadius: sc(12),
        },
      ]}
    >
      <View style={[s.top, { height: topH, paddingHorizontal: sc(12), paddingVertical: sc(4), gap: sc(8) }]}>
        <View style={s.nameWrap}>
          <Text style={[s.cap, { fontSize: Math.max(7, sc(9.5)) }]}>PRODUCT NAME</Text>
          <Text style={[s.name, { fontSize: nameSize, lineHeight: Math.round(nameSize * 1.15) }]} numberOfLines={2}>
            {name}
          </Text>
          {!!product.name_ta && (
            <Text style={[s.tamil, { fontSize: Math.max(8, sc(11)) }]} numberOfLines={1}>
              {product.name_ta}
            </Text>
          )}
          <View style={[s.underline, { marginTop: sc(3) }]} />
        </View>
        {hasPhoto && <View style={{ width: sc(54), height: sc(54), alignItems: "center", justifyContent: "center" }}>{renderPhoto()}</View>}
      </View>

      <View style={[s.mid, { height: midH }]}>
        <View style={[s.regCol, { width: regColW, height: midH, paddingHorizontal: sc(10) }]}>
          <Text style={[s.cap, { fontSize: Math.max(6.5, sc(9)) }]} numberOfLines={1}>
            REGULAR PRICE
          </Text>
          <View style={s.valRow}>
            <Text style={[s.rs, { fontSize: Math.max(11, sc(17)) }]}>₹</Text>
            <Text style={[s.regVal, { fontSize: Math.max(13, sc(20)) }]} numberOfLines={1} adjustsFontSizeToFit>
              {reg}
            </Text>
          </View>
        </View>
        <View style={[s.curCol, { width: curColW, height: midH, paddingHorizontal: sc(12) }]}>
          <Text style={[s.cap, { fontSize: Math.max(7.5, sc(11)) }]} numberOfLines={1}>
            CURRENT PRICE
          </Text>
          <View style={s.valRow}>
            <Text style={[s.rs, s.rsBig, { fontSize: Math.max(15, sc(24)) }]}>₹</Text>
            <Text style={[s.curVal, { fontSize: Math.max(20, sc(32)) }]} numberOfLines={1} adjustsFontSizeToFit>
              {sell}
            </Text>
          </View>
        </View>
      </View>

      <View style={[s.botWrapOuter, { height: botH }]}>
        <UnitStrip unit={product.unit} color={GREEN} compact={compact || k < 0.85} />
      </View>
    </View>
  );
}

const GREEN = "#14532D";
const DARK = "#0D3816";
const LIGHT_GREEN = "#CEF59E";

const s = StyleSheet.create({
  card: {
    width: "100%",
    aspectRatio: 16 / 9,
    borderWidth: 2.5,
    borderColor: GREEN,
    borderRadius: 12,
    backgroundColor: "#FFFFFF",
    overflow: "hidden",
  },
  cardCompact: { borderWidth: 1.5, borderRadius: 8 },
  nameWrap: { flex: 1, minWidth: 0, justifyContent: "center" },
  cap: { fontSize: 10, fontWeight: "900", color: GREEN, letterSpacing: 0.4 },
  capCompact: { fontSize: 6.5 },
  curCap: { fontSize: 12 },
  curCapCompact: { fontSize: 7.5 },
  name: { fontWeight: "900", color: DARK, marginTop: 1 },
  tamil: { fontSize: 11, fontWeight: "700", color: "#355E3B", marginTop: 1 },
  tamilCompact: { fontSize: 7.5 },
  priceInline: { flexDirection: "row", alignItems: "baseline", gap: 3, marginTop: 2 },
  rs: { fontSize: 18, fontWeight: "900", color: GREEN },
  rsCompact: { fontSize: 11 },
  rsBig: { fontSize: 24, fontWeight: "900", color: GREEN },
  rsBigCompact: { fontSize: 15 },
  regVal: { fontSize: 21, fontWeight: "800", color: GREEN, flexShrink: 1 },
  regValCompact: { fontSize: 13 },
  curVal: { fontSize: 32, fontWeight: "900", color: DARK, flexShrink: 1 },
  curValCompact: { fontSize: 20 },
  img: { width: "100%", height: "100%", borderRadius: 6 },
  botRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-around",
  },
  botGrid: {
    flexWrap: "wrap",
    justifyContent: "space-between",
    rowGap: 3,
  },
  unitItem: { flexDirection: "row", alignItems: "center", gap: 4 },
  uBox: {
    width: 13,
    height: 13,
    borderWidth: 1.5,
    borderColor: GREEN,
    borderRadius: 3,
    alignItems: "center",
    justifyContent: "center",
  },
  uBoxCompact: { width: 9, height: 9, borderWidth: 1 },
  uTick: { color: "#FFFFFF", fontSize: 9, fontWeight: "900" },
  uLabel: { fontSize: 10, fontWeight: "800", color: GREEN },
  uLabelCompact: { fontSize: 7 },

  // 1. Fresh Classic
  top: {
    flex: 42,
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 14,
    paddingVertical: 6,
    gap: 10,
    borderBottomWidth: 1.5,
    borderBottomColor: GREEN,
  },
  topCompact: { paddingHorizontal: 8, paddingVertical: 4, gap: 6, borderBottomWidth: 1 },
  underline: { height: 1.5, backgroundColor: GREEN, marginTop: 4, width: "100%" },
  art: { width: 64, height: 64, alignItems: "center", justifyContent: "center" },
  artCompact: { width: 44, height: 44 },
  mid: {
    flex: 43,
    flexDirection: "row",
    borderBottomWidth: 1.5,
    borderBottomColor: GREEN,
  },
  regCol: {
    width: "38%",
    paddingHorizontal: 12,
    justifyContent: "center",
    borderRightWidth: 1.5,
    borderRightColor: GREEN,
    backgroundColor: "#FFFFFF",
  },
  curCol: {
    width: "62%",
    paddingHorizontal: 14,
    justifyContent: "center",
    backgroundColor: LIGHT_GREEN,
  },
  colCompact: { paddingHorizontal: 7 },
  valRow: {
    flexDirection: "row",
    alignItems: "baseline",
    gap: 4,
    marginTop: 3,
    borderBottomWidth: 1.5,
    borderBottomColor: GREEN,
    paddingBottom: 2,
  },
  botWrapOuter: {
    flex: 15,
    justifyContent: "center",
    backgroundColor: "#FFFFFF",
    paddingHorizontal: 6,
  },

  // 2. Sunburst Seal (Left Info + Right Starburst Seal)
  sgLeftCol: {
    width: "56%",
    padding: 12,
    justifyContent: "space-between",
  },
  sgHeadRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  sgPillTag: {
    backgroundColor: "#EA580C",
    borderRadius: 999,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  sgPillTagTxt: { color: "#FFFFFF", fontSize: 9, fontWeight: "900", letterSpacing: 0.4 },
  sgRegSmall: { fontSize: 12, fontWeight: "800", color: "#9A3412" },
  sgTitleBlock: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  sgArtFrame: {
    width: 62,
    height: 62,
    borderRadius: 14,
    backgroundColor: "#FFF7ED",
    borderWidth: 1.5,
    borderColor: "#FDBA74",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  sgUnitBar: {
    backgroundColor: "#FFF7ED",
    borderRadius: 8,
    paddingHorizontal: 8,
    paddingVertical: 5,
    borderWidth: 1,
    borderColor: "#FED7AA",
  },
  sgBurstStage: {
    flex: 1,
    backgroundColor: "#FFF7ED",
    borderLeftWidth: 1.5,
    borderLeftColor: "#FDBA74",
    alignItems: "center",
    justifyContent: "center",
  },
  sgBurstBox: {
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
  },
  sgNowCap: { fontSize: 9, fontWeight: "900", color: "#9A3412", letterSpacing: 0.3 },
  sgPerBadge: {
    backgroundColor: "#7C2D12",
    borderRadius: 999,
    paddingHorizontal: 9,
    paddingVertical: 2,
    marginTop: 2,
  },
  sgPerTxt: { color: "#FEF08A", fontSize: 8.5, fontWeight: "900" },

  // 3. Arched Window
  rnArchCol: {
    width: "38%",
    backgroundColor: "#EFF6FF",
    borderRightWidth: 1.5,
    borderRightColor: "#BFDBFE",
    padding: 10,
    justifyContent: "space-between",
    gap: 6,
  },
  rnArchWindow: {
    flex: 1,
    backgroundColor: "#FFFFFF",
    borderWidth: 2,
    borderColor: "#2563EB",
    borderTopLeftRadius: 48,
    borderTopRightRadius: 48,
    borderBottomLeftRadius: 10,
    borderBottomRightRadius: 10,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  rnArchTypo: { alignItems: "center", justifyContent: "center", gap: 4, padding: 4 },
  rnArchPrice: { fontSize: 22, fontWeight: "900", color: "#0F172A" },
  rnArchUnitPill: { backgroundColor: "#1D4ED8", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  rnArchUnitTxt: { color: "#FFFFFF", fontSize: 8.5, fontWeight: "900" },
  rnUnitsWrap: { paddingTop: 2 },
  rnRightCol: { flex: 1 },
  rnNavyHeader: {
    flex: 38,
    backgroundColor: "#0F172A",
    paddingHorizontal: 12,
    justifyContent: "center",
  },
  rnCobaltMid: {
    flex: 42,
    backgroundColor: "#1D4ED8",
    paddingHorizontal: 14,
    justifyContent: "center",
  },
  rnTodayPill: {
    alignSelf: "flex-start",
    backgroundColor: "#FDE047",
    borderRadius: 4,
    paddingHorizontal: 7,
    paddingVertical: 1.5,
  },
  rnTodayTxt: { color: "#0F172A", fontSize: 8.5, fontWeight: "900" },
  rnRegFooter: {
    flex: 20,
    backgroundColor: "#FFFFFF",
    paddingHorizontal: 12,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },

  // 4. Festive Plum Poster (Full-Width Centered Stage)
  fpCreamSheet: {
    flex: 1,
    backgroundColor: "#FFFBF5",
    borderRadius: 10,
    padding: 10,
    justifyContent: "space-between",
    gap: 6,
  },
  fpTopRow: {
    flex: 34,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  fpArtBadge: {
    width: 52,
    height: 52,
    borderRadius: 12,
    backgroundColor: "#FDF4FF",
    borderWidth: 1.5,
    borderColor: "#E879F9",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  fpRegPill: {
    backgroundColor: "#FFE4E6",
    borderWidth: 1.5,
    borderColor: "#E11D48",
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 5,
    alignItems: "center",
  },
  fpRegLabel: { fontSize: 8, fontWeight: "900", color: "#9F1239" },
  fpRegNum: { fontSize: 15, fontWeight: "900", color: "#881337" },
  fpHighlightBox: {
    flex: 48,
    backgroundColor: "#A7F3D0",
    borderWidth: 2,
    borderStyle: "dashed",
    borderColor: "#059669",
    borderRadius: 18,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 14,
  },
  fpPerTxt: { fontSize: 13, fontWeight: "800", color: "#065F46", marginLeft: 4 },
  fpBot: { flex: 18, justifyContent: "center" },

  // 5. Teal Pillar
  msLeftCard: {
    width: "57%",
    padding: 12,
    justifyContent: "space-between",
  },
  msTopBlock: { flex: 38, justifyContent: "center" },
  msMidRow: {
    flex: 38,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  msArtSquare: {
    width: 52,
    height: 52,
    borderRadius: 10,
    backgroundColor: "#F0FDFA",
    borderWidth: 1.5,
    borderColor: "#99F6E4",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  msRegBox: {
    flex: 1,
    backgroundColor: "#F8FAFC",
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  msBotWrap: { flex: 24, justifyContent: "flex-end" },
  msDarkPillar: {
    flex: 1,
    backgroundColor: "#115E59",
  },
  msAccentBar: {
    flex: 20,
    backgroundColor: "#5EEAD4",
    alignItems: "center",
    justifyContent: "center",
  },
  msAccentTxt: { color: "#0F172A", fontSize: 9.5, fontWeight: "900", letterSpacing: 0.4 },
  msPillarCenter: {
    flex: 60,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 6,
  },
  msPillarFoot: {
    flex: 20,
    backgroundColor: "#0F172A",
    alignItems: "center",
    justifyContent: "center",
  },
  msPillarUnit: { color: "#5EEAD4", fontSize: 10, fontWeight: "900", letterSpacing: 0.5 },
});
