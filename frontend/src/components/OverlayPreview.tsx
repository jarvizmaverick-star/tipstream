import { Image } from "expo-image";
import { LinearGradient } from "expo-linear-gradient";
import { useEffect } from "react";
import { Text, View } from "react-native";
import Animated, { withDelay, cancelAnimation, FadeIn, FadeOut, SlideInDown, useAnimatedStyle, useSharedValue, withRepeat, withSequence, withTiming, ZoomIn } from "react-native-reanimated";

import type { AlertConfig, GoalConfig, QrConfig } from "@/src/api";
import { mediaUrl, rp } from "@/src/api";
import { fonts, makeStyles } from "@/src/theme";

const safe = (c: string, fb: string) => (/^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(c) ? c : fb);

export function AlertPreview({ cfg, tick }: { cfg: AlertConfig; tick: number }) {
  const styles = useStyles();
  const sample = { name: "Penonton Setia", amount: Math.max(cfg.min_amount, 25000), message: "Semangat live-nya!" };
  const parts = cfg.template.split(/(\{name\}|\{amount\}|\{message\})/g);
  const entering = cfg.animation === "pop" ? ZoomIn.springify().damping(12) : cfg.animation === "slide" ? SlideInDown.duration(400) : FadeIn.duration(400);
  return (
    <Animated.View key={`${tick}-${cfg.animation}`} entering={entering} testID="alert-preview">
    <IdleWrap kind={cfg.idle_anim ?? "none"} tick={tick}>
      {cfg.image_id ? <Image source={{ uri: mediaUrl(cfg.image_id) }} style={{ width: Math.min(64, cfg.image_size * 0.3), height: Math.min(64, cfg.image_size * 0.3) }} contentFit="contain" autoplay testID="alert-preview-image" /> : null}
      <LinearGradient colors={cfg.show_bg === false ? ["transparent", "transparent"] : [safe(cfg.bg_from, "#000000"), safe(cfg.bg_to, "#333333")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
        style={[styles.alert, { borderRadius: Math.min(cfg.radius, 40) * 0.6 }, cfg.show_bg === false && styles.noBg]} testID="alert-preview-box">
        <Text style={[styles.amt, { color: safe(cfg.accent_color, "#FFFFFF") }]}>{rp(sample.amount)}</Text>
        <Text style={[styles.ttl, { color: safe(cfg.text_color, "#FFFFFF") }]}>
          {parts.map((p, i) => p === "{name}" ? <Text key={i} style={{ fontWeight: "800" }}>{sample.name}</Text>
            : p === "{amount}" ? rp(sample.amount) : p === "{message}" ? sample.message : p)}
        </Text>
        {cfg.show_message ? <Text style={[styles.msg, { color: safe(cfg.text_color, "#FFFFFF") }]}>“{sample.message}”</Text> : null}
      </LinearGradient>
    </IdleWrap>
    </Animated.View>
  );
}

function IdleWrap({ kind, tick, children }: { kind: AlertConfig["idle_anim"]; tick: number; children: React.ReactNode }) {
  const v = useSharedValue(0);
  useEffect(() => {
    cancelAnimation(v);
    v.set(0);
    if (kind === "none") return;
    const dur = { float: 1200, pulse: 800, shake: 90, wiggle: 450, bounce: 350, glow: 900, swing: 650 }[kind];
    const seq = kind === "shake"
      ? withSequence(withTiming(1, { duration: dur }), withTiming(-1, { duration: dur }), withTiming(1, { duration: dur }), withTiming(0, { duration: dur }), withTiming(0, { duration: 1200 }))
      : kind === "wiggle" || kind === "swing"
        ? withSequence(withTiming(1, { duration: dur }), withTiming(-1, { duration: dur * 2 }), withTiming(0, { duration: dur }))
        : withSequence(withTiming(1, { duration: dur }), withTiming(0, { duration: dur }));
    v.set(withDelay(450, withRepeat(seq, -1)));
  }, [kind, tick, v]);
  const st = useAnimatedStyle(() => {
    switch (kind) {
      case "float": return { transform: [{ translateY: -6 * v.value }] };
      case "pulse": return { transform: [{ scale: 1 + 0.05 * v.value }] };
      case "bounce": return { transform: [{ translateY: -10 * v.value }] };
      case "shake": return { transform: [{ translateX: 5 * v.value }] };
      case "wiggle": return { transform: [{ rotate: `${2.5 * v.value}deg` }] };
      case "swing": return { transform: [{ rotate: `${3 * v.value}deg` }] };
      case "glow": return { shadowColor: "#FFFFFF", shadowOpacity: 0.8 * v.value, shadowRadius: 14 * v.value, shadowOffset: { width: 0, height: 0 } };
      default: return {};
    }
  });
  return <Animated.View style={[{ alignItems: "center", gap: 6 }, st]} testID="alert-preview-idle">{children}</Animated.View>;
}

export function GoalPreview({ cfg, current, celebrateTick = 0 }: { cfg: GoalConfig; current: number; celebrateTick?: number }) {
  const styles = useStyles();
  const ms = cfg.milestones.filter((m) => m.amount > 0 && m.amount < cfg.target);
  const pct = cfg.target ? Math.min(100, (current / cfg.target) * 100) : 0;
  const txt = safe(cfg.text_color, "#FFFFFF");
  return (
    <LinearGradient testID="goal-preview" colors={[safe(cfg.bg_from, "#000000"), safe(cfg.bg_to, "#262626")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
      style={[styles.goal, { borderRadius: Math.min(cfg.radius, 40) * 0.6 }]}>
      <View style={styles.row}>
        <Text style={[styles.gt, { color: txt }]} numberOfLines={1}>{cfg.title}</Text>
        {cfg.show_percent ? <Text style={[styles.gp, { color: txt }]}>{Math.floor(pct)}%</Text> : null}
      </View>
      <View style={styles.trackWrap}>
        <View style={styles.track}>
          <LinearGradient colors={[safe(cfg.bar_from, "#FFFFFF"), safe(cfg.bar_to, "#888888")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }}
            style={[styles.bar, { width: `${Math.max(pct, 2)}%` }]} />
        </View>
        {ms.map((m, i) => (
          <View key={i} testID={`goal-preview-marker-${i}`}
            style={[styles.mk, { left: `${(m.amount / cfg.target) * 100}%` }, current >= m.amount && { backgroundColor: txt }]} />
        ))}
      </View>
      {ms.length > 0 && (
        <View style={styles.labels}>
          {ms.filter((m, i) => i === 0 || (m.amount - ms[i - 1].amount) / cfg.target >= 0.15).map((m, i) => (
            <Text key={i} numberOfLines={1} style={[styles.lb, { color: txt, left: `${Math.min(80, Math.max(0, (m.amount / cfg.target) * 100 - 10))}%`, opacity: current >= m.amount ? 1 : 0.5 }]}>
              {m.label || rp(m.amount)}
            </Text>
          ))}
        </View>
      )}
      <Text style={[styles.gn, { color: txt }]}>{rp(current)} / {rp(cfg.target)}</Text>
      {celebrateTick > 0 && (
        <Animated.View key={celebrateTick} entering={ZoomIn.springify().damping(12)} exiting={FadeOut} style={styles.banner} testID="goal-preview-celebration">
          <Text style={styles.bannerK}>MILESTONE TERCAPAI</Text>
          <Text style={styles.bannerT}>{ms[0]?.label || "Tes perayaan"}</Text>
        </Animated.View>
      )}
    </LinearGradient>
  );
}

export function QrPreview({ cfg, qrUri }: { cfg: QrConfig; qrUri: string }) {
  const styles = useStyles();
  const y = useSharedValue(0);
  useEffect(() => {
    if (cfg.float_anim) y.set(withRepeat(withSequence(withTiming(-4, { duration: 2000 }), withTiming(0, { duration: 2000 })), -1));
    else { cancelAnimation(y); y.set(withTiming(0, { duration: 200 })); }
  }, [cfg.float_anim, y]);
  const floatStyle = useAnimatedStyle(() => ({ transform: [{ translateY: y.value }] }));
  const txt = safe(cfg.text_color, "#FFFFFF");
  const size = Math.round(Math.min(110, Math.max(48, cfg.size * 0.2)));
  const link = qrUri ? "…/api/tip" : "";
  return (
    <Animated.View style={floatStyle}>
    <LinearGradient testID="qr-preview" colors={[safe(cfg.bg_from, "#000000"), safe(cfg.bg_to, "#2A2A2A")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
      style={[styles.qrBox, { borderRadius: Math.min(cfg.radius, 40) * 0.6 }]}>
      <Text style={[styles.qrT, { color: txt }]} numberOfLines={1}>{cfg.title}</Text>
      <Image source={{ uri: qrUri }} style={{ width: size, height: size, borderRadius: 8 }} contentFit="contain" />
      {cfg.subtitle ? <Text style={[styles.qrS, { color: txt }]} numberOfLines={1}>{cfg.subtitle}</Text> : null}
      {cfg.show_link ? <Text style={[styles.qrS, { color: txt, opacity: 0.55 }]} numberOfLines={1} testID="qr-preview-link">{link}</Text> : null}
    </LinearGradient>
    </Animated.View>
  );
}

const useStyles = makeStyles((c) => ({
  alert: { paddingHorizontal: 20, paddingVertical: 14, alignItems: "center", minWidth: 200, maxWidth: 300, borderWidth: 1, borderColor: c.borderStrong },
  noBg: { borderWidth: 0 },
  amt: { textShadowColor: "rgba(0,0,0,0.75)", textShadowRadius: 8, textShadowOffset: { width: 0, height: 1 }, fontFamily: fonts.display, fontSize: 26, fontWeight: "800" },
  ttl: { textShadowColor: "rgba(0,0,0,0.75)", textShadowRadius: 8, textShadowOffset: { width: 0, height: 1 }, fontFamily: fonts.display, fontSize: 13, marginTop: 4, textAlign: "center" },
  msg: { textShadowColor: "rgba(0,0,0,0.75)", textShadowRadius: 8, textShadowOffset: { width: 0, height: 1 }, fontFamily: fonts.text, fontSize: 11, marginTop: 4, opacity: 0.85, textAlign: "center" },
  goal: { padding: 14, width: 280, borderWidth: 1, borderColor: c.borderStrong },
  row: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  gt: { fontFamily: fonts.display, fontSize: 15, fontWeight: "800", flex: 1 },
  gp: { fontFamily: fonts.display, fontSize: 13, fontWeight: "600" },
  trackWrap: { marginVertical: 8, justifyContent: "center" },
  track: { height: 10, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.12)", overflow: "hidden" },
  mk: { position: "absolute", width: 2, height: 16, borderRadius: 2, marginLeft: -1, backgroundColor: "rgba(255,255,255,0.35)" },
  labels: { height: 14, marginBottom: 4 },
  lb: { position: "absolute", width: "20%", textAlign: "center", fontFamily: fonts.text, fontSize: 8, fontWeight: "600" },
  banner: { position: "absolute", alignSelf: "center", top: 6, backgroundColor: c.surfaceInverse, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 6, alignItems: "center" },
  bannerK: { color: c.onSurfaceInverse, fontFamily: fonts.text, fontSize: 7, letterSpacing: 1.2, opacity: 0.6 },
  bannerT: { color: c.onSurfaceInverse, fontFamily: fonts.display, fontSize: 12, fontWeight: "800" },
  qrBox: { alignItems: "center", padding: 10, borderWidth: 1, borderColor: c.borderStrong, gap: 6 },
  qrT: { fontFamily: fonts.display, fontSize: 13, fontWeight: "800", maxWidth: 160 },
  qrS: { fontFamily: fonts.text, fontSize: 9, opacity: 0.75, maxWidth: 160 },
  bar: { height: "100%", borderRadius: 999 },
  gn: { fontFamily: fonts.text, fontSize: 11, opacity: 0.85 },
}));
