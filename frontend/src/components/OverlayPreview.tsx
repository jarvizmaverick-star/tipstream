import { LinearGradient } from "expo-linear-gradient";
import { Text, View } from "react-native";
import Animated, { FadeIn, SlideInDown, ZoomIn } from "react-native-reanimated";

import type { AlertConfig, GoalConfig } from "@/src/api";
import { rp } from "@/src/api";
import { fonts, makeStyles } from "@/src/theme";

const safe = (c: string, fb: string) => (/^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(c) ? c : fb);

export function AlertPreview({ cfg, tick }: { cfg: AlertConfig; tick: number }) {
  const styles = useStyles();
  const sample = { name: "Penonton Setia", amount: Math.max(cfg.min_amount, 25000), message: "Semangat live-nya!" };
  const parts = cfg.template.split(/(\{name\}|\{amount\}|\{message\})/g);
  const entering = cfg.animation === "pop" ? ZoomIn.springify().damping(12) : cfg.animation === "slide" ? SlideInDown.duration(400) : FadeIn.duration(400);
  return (
    <Animated.View key={`${tick}-${cfg.animation}`} entering={entering} testID="alert-preview">
      <LinearGradient colors={[safe(cfg.bg_from, "#000000"), safe(cfg.bg_to, "#333333")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
        style={[styles.alert, { borderRadius: Math.min(cfg.radius, 40) * 0.6 }]}>
        <Text style={[styles.amt, { color: safe(cfg.accent_color, "#FFFFFF") }]}>{rp(sample.amount)}</Text>
        <Text style={[styles.ttl, { color: safe(cfg.text_color, "#FFFFFF") }]}>
          {parts.map((p, i) => p === "{name}" ? <Text key={i} style={{ fontWeight: "800" }}>{sample.name}</Text>
            : p === "{amount}" ? rp(sample.amount) : p === "{message}" ? sample.message : p)}
        </Text>
        {cfg.show_message ? <Text style={[styles.msg, { color: safe(cfg.text_color, "#FFFFFF") }]}>“{sample.message}”</Text> : null}
      </LinearGradient>
    </Animated.View>
  );
}

export function GoalPreview({ cfg, current }: { cfg: GoalConfig; current: number }) {
  const styles = useStyles();
  const pct = cfg.target ? Math.min(100, (current / cfg.target) * 100) : 0;
  const txt = safe(cfg.text_color, "#FFFFFF");
  return (
    <LinearGradient testID="goal-preview" colors={[safe(cfg.bg_from, "#000000"), safe(cfg.bg_to, "#262626")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
      style={[styles.goal, { borderRadius: Math.min(cfg.radius, 40) * 0.6 }]}>
      <View style={styles.row}>
        <Text style={[styles.gt, { color: txt }]} numberOfLines={1}>{cfg.title}</Text>
        {cfg.show_percent ? <Text style={[styles.gp, { color: txt }]}>{Math.floor(pct)}%</Text> : null}
      </View>
      <View style={styles.track}>
        <LinearGradient colors={[safe(cfg.bar_from, "#FFFFFF"), safe(cfg.bar_to, "#888888")]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }}
          style={[styles.bar, { width: `${Math.max(pct, 2)}%` }]} />
      </View>
      <Text style={[styles.gn, { color: txt }]}>{rp(current)} / {rp(cfg.target)}</Text>
    </LinearGradient>
  );
}

const useStyles = makeStyles((c) => ({
  alert: { paddingHorizontal: 20, paddingVertical: 14, alignItems: "center", minWidth: 200, maxWidth: 300, borderWidth: 1, borderColor: c.borderStrong },
  amt: { fontFamily: fonts.display, fontSize: 26, fontWeight: "800" },
  ttl: { fontFamily: fonts.display, fontSize: 13, marginTop: 4, textAlign: "center" },
  msg: { fontFamily: fonts.text, fontSize: 11, marginTop: 4, opacity: 0.85, textAlign: "center" },
  goal: { padding: 14, width: 280, borderWidth: 1, borderColor: c.borderStrong },
  row: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  gt: { fontFamily: fonts.display, fontSize: 15, fontWeight: "800", flex: 1 },
  gp: { fontFamily: fonts.display, fontSize: 13, fontWeight: "600" },
  track: { height: 10, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.12)", marginVertical: 8, overflow: "hidden" },
  bar: { height: "100%", borderRadius: 999 },
  gn: { fontFamily: fonts.text, fontSize: 11, opacity: 0.85 },
}));
