import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import * as Clipboard from "expo-clipboard";
import { Image } from "expo-image";
import { useEffect, useState } from "react";
import { ActivityIndicator, ScrollView, Text, TextInput, View } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, BASE, overlayUrl, tipLink, type AlertConfig, type GoalConfig, type Milestone, type QrConfig, type Settings, type Stats } from "@/src/api";
import { AlertPreview, GoalPreview, QrPreview } from "@/src/components/OverlayPreview";
import { Button, Card, Chip, Field, PressableScale, SectionLabel, Toggle, useToast } from "@/src/components/ui";
import { usesNativeTabs } from "@/src/navigation";
import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";

const BG = "https://images.unsplash.com/photo-1635776062360-af423602aff3?crop=entropy&cs=srgb&fm=jpg&q=80&w=900";
const PALETTE = ["#000000", "#0A0A0A", "#1A1A1A", "#333333", "#5C5C5C", "#8A8A8A", "#BDBDBD", "#E8E8E8", "#FFFFFF"];

export default function OverlayEditor() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomChrome = usesNativeTabs ? insets.bottom : 0;
  const toast = useToast();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"alert" | "goal" | "qr">("alert");
  const [alert, setAlert] = useState<AlertConfig | null>(null);
  const [goal, setGoal] = useState<GoalConfig | null>(null);
  const [qr, setQr] = useState<QrConfig | null>(null);
  const [celebrateTick, setCelebrateTick] = useState(0);
  const [tick, setTick] = useState(0);
  const [saving, setSaving] = useState(false);

  const settings = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/admin/settings") });
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api<Stats>("/admin/stats"), refetchInterval: 5000 });

  useEffect(() => {
    if (settings.data && !alert) { setAlert(settings.data.alert); setGoal(settings.data.goal); setQr(settings.data.qr); }
  }, [settings.data, alert]);

  if (!alert || !goal || !qr || !settings.data) {
    return <View style={[styles.root, styles.center]}><ActivityIndicator color={colors.onSurface} /></View>;
  }

  const setA = (p: Partial<AlertConfig>) => setAlert({ ...alert, ...p });
  const setG = (p: Partial<GoalConfig>) => setGoal({ ...goal, ...p });
  const setQ = (p: Partial<QrConfig>) => setQr({ ...qr, ...p });
  const setM = (i: number, p: Partial<Milestone>) => setG({ milestones: goal.milestones.map((m, j) => (j === i ? { ...m, ...p } : m)) });
  const addM = () => {
    const used = new Set(goal.milestones.map((m) => m.amount));
    const step = Math.max(1000, Math.round(goal.target / 10 / 1000) * 1000);
    let amt = step;
    while (used.has(amt) && amt < goal.target) amt += step;
    if (amt >= goal.target) { toast("Tidak ada nominal kosong di bawah target", "err"); return; }
    setG({ milestones: [...goal.milestones, { amount: amt, label: "" }] });
  };
  const qrUri = `${BASE}/api/qr?scale=8&data=${encodeURIComponent(tipLink())}&dark=${encodeURIComponent(/^#[0-9a-f]{6}$/i.test(qr.qr_dark) ? qr.qr_dark : "#000000")}&light=${encodeURIComponent(/^#[0-9a-f]{6}$/i.test(qr.qr_light) ? qr.qr_light : "#FFFFFF")}`;
  const url = overlayUrl(tab, settings.data.overlay_key);

  const save = async () => {
    setSaving(true);
    try {
      const s = await api<Settings>("/admin/settings", { method: "PUT", body: JSON.stringify({ alert, goal, qr }) });
      qc.setQueryData(["settings"], s);
      setGoal(s.goal);
      feedback("success", "success");
      toast("Overlay tersimpan — langsung aktif di live");
    } catch (e: any) { toast(e.message, "err"); } finally { setSaving(false); }
  };
  const copy = async () => { await Clipboard.setStringAsync(url); feedback("success", "success"); toast("URL overlay disalin"); };
  const test = async () => {
    try { await save(); await api("/admin/overlay/test", { method: "POST" }); setTick((t) => t + 1); toast("Tes alert dikirim ke overlay"); }
    catch (e: any) { toast(e.message, "err"); }
  };
  const celebrate = () => { feedback("success", "success"); setCelebrateTick((t) => t + 1); setTimeout(() => setCelebrateTick(0), 2600); };
  const testCelebrate = async () => {
    try { await save(); await api("/admin/goal/test-celebration", { method: "POST" }); celebrate(); toast("Tes perayaan dikirim ke overlay"); }
    catch (e: any) { toast(e.message, "err"); }
  };
  const resetGoal = async () => {
    try { await api("/admin/goal/reset", { method: "POST" }); qc.invalidateQueries({ queryKey: ["stats"] }); feedback("toggle_off", "medium"); toast("Progres goal direset"); }
    catch (e: any) { toast(e.message, "err"); }
  };

  return (
    <View style={styles.root} testID="overlay-screen">
      <View style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <Text style={styles.title}>Overlay</Text>
        <View style={styles.seg}>
          {(["alert", "goal", "qr"] as const).map((k) => (
            <PressableScale key={k} testID={`overlay-tab-${k}`} onPress={() => setTab(k)} style={[styles.segItem, tab === k && styles.segOn]}>
              <Text style={[styles.segText, tab === k && styles.segTextOn]}>{k === "alert" ? "Tip Alert" : k === "goal" ? "Goal" : "QR Code"}</Text>
            </PressableScale>
          ))}
        </View>
        <PressableScale testID="overlay-preview-canvas" onPress={() => (tab === "goal" ? celebrate() : setTick((t) => t + 1))} style={styles.canvas}>
          <Image source={{ uri: BG }} style={styles.canvasBg} contentFit="cover" />
          <View style={styles.liveTag}><Text style={styles.liveTagT}>LIVE PREVIEW</Text></View>
          {tab === "alert" ? <AlertPreview cfg={alert} tick={tick} />
            : tab === "goal" ? <GoalPreview cfg={goal} current={stats.data?.goal_current ?? 0} celebrateTick={celebrateTick} />
            : <QrPreview cfg={qr} qrUri={qrUri} />}
        </PressableScale>
      </View>

      <KeyboardAwareScrollView bottomOffset={24} contentContainerStyle={[styles.scroll, { paddingBottom: bottomChrome + 24 }]} keyboardShouldPersistTaps="handled">
        <Card style={styles.urlCard}>
          <Text style={styles.urlLabel}>URL untuk TikTok Live Studio</Text>
          <Text style={styles.url} numberOfLines={2} testID="overlay-url-text">{url}</Text>
          <Text style={styles.hint}>Live Studio → Add Source → Link → tempel URL. Ukuran 1920×1080, background transparan.</Text>
          <View style={styles.rowGap}>
            <Button label="Salin URL" icon="copy" onPress={copy} style={{ flex: 1 }} testID="overlay-copy-url-button" />
            {tab === "alert"
              ? <Button label="Tes Alert" icon="zap" variant="ghost" onPress={test} style={{ flex: 1 }} testID="overlay-test-alert-button" />
              : tab === "goal" ? <Button label="Reset" icon="rotate-ccw" variant="ghost" onPress={resetGoal} style={{ flex: 1 }} testID="overlay-reset-goal-button" />
              : null}
          </View>
          {tab === "goal" && <Button label="Tes Perayaan Milestone" icon="award" variant="ghost" onPress={testCelebrate} style={{ marginTop: 8 }} testID="overlay-test-celebration-button" />}
        </Card>

        {tab === "qr" ? (
          <>
            <SectionLabel>Teks</SectionLabel>
            <Card>
              <Field label="Judul" value={qr.title} maxLength={40} onChangeText={(v) => setQ({ title: v })} testID="qr-title-input" />
              <Field label="Subjudul" value={qr.subtitle} maxLength={60} onChangeText={(v) => setQ({ subtitle: v })} testID="qr-subtitle-input" />
              <Toggle label="Tampilkan link di bawah QR" value={qr.show_link} onChange={(v) => setQ({ show_link: v })} testID="qr-show-link-toggle" />
              <Toggle label="Animasi melayang" hint="Gerak naik-turun halus agar menarik perhatian" value={qr.float_anim} onChange={(v) => setQ({ float_anim: v })} testID="qr-float-toggle" />
            </Card>
            <SectionLabel>Desain</SectionLabel>
            <Card>
              <Stepper label="Ukuran QR" unit="px" value={qr.size} min={100} max={600} step={20} onChange={(v) => setQ({ size: v })} testID="qr-size" />
              <ColorField label="Gradient awal" value={qr.bg_from} onChange={(v) => setQ({ bg_from: v })} testID="qr-bg-from" />
              <ColorField label="Gradient akhir" value={qr.bg_to} onChange={(v) => setQ({ bg_to: v })} testID="qr-bg-to" />
              <ColorField label="Warna teks" value={qr.text_color} onChange={(v) => setQ({ text_color: v })} testID="qr-text-color" />
              <ColorField label="Warna kotak QR" value={qr.qr_dark} onChange={(v) => setQ({ qr_dark: v })} testID="qr-dark-color" />
              <ColorField label="Latar QR" value={qr.qr_light} onChange={(v) => setQ({ qr_light: v })} testID="qr-light-color" />
              <Stepper label="Sudut" unit="px" value={qr.radius} min={0} max={48} step={4} onChange={(v) => setQ({ radius: v })} testID="qr-radius" />
              <Text style={styles.hint}>Tips: pakai kotak QR gelap di atas latar terang agar mudah di-scan.</Text>
            </Card>
          </>
        ) : tab === "alert" ? (
          <>
            <SectionLabel>Teks & Nominal</SectionLabel>
            <Card>
              <Field label="Template teks ({name}, {amount}, {message})" value={alert.template} onChangeText={(v) => setA({ template: v })} testID="alert-template-input" />
              <Field label="Minimal nominal tampil (Rp)" keyboardType="number-pad" value={String(alert.min_amount)} onChangeText={(v) => setA({ min_amount: +v.replace(/\D/g, "") || 0 })} testID="alert-min-input" />
              <Stepper label="Durasi tampil" unit="detik" value={alert.duration} min={2} max={30} onChange={(v) => setA({ duration: v })} testID="alert-duration" />
              <Toggle label="Tampilkan pesan" value={alert.show_message} onChange={(v) => setA({ show_message: v })} testID="alert-show-message-toggle" />
              <Toggle label="Suara milky alert" hint="Bunyi lembut saat alert muncul" value={alert.sound} onChange={(v) => setA({ sound: v })} testID="alert-sound-toggle" />
            </Card>
            <SectionLabel>Animasi</SectionLabel>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
              {(["pop", "slide", "fade"] as const).map((a) => (
                <Chip key={a} label={a === "pop" ? "Pop" : a === "slide" ? "Slide Up" : "Fade"} active={alert.animation === a} onPress={() => { setA({ animation: a }); setTick((t) => t + 1); }} testID={`alert-anim-${a}`} />
              ))}
            </ScrollView>
            <SectionLabel>Desain</SectionLabel>
            <Card>
              <ColorField label="Gradient awal" value={alert.bg_from} onChange={(v) => setA({ bg_from: v })} testID="alert-bg-from" />
              <ColorField label="Gradient akhir" value={alert.bg_to} onChange={(v) => setA({ bg_to: v })} testID="alert-bg-to" />
              <ColorField label="Warna teks" value={alert.text_color} onChange={(v) => setA({ text_color: v })} testID="alert-text-color" />
              <ColorField label="Warna nominal" value={alert.accent_color} onChange={(v) => setA({ accent_color: v })} testID="alert-accent-color" />
              <Stepper label="Sudut" unit="px" value={alert.radius} min={0} max={48} step={4} onChange={(v) => setA({ radius: v })} testID="alert-radius" />
            </Card>
          </>
        ) : (
          <>
            <SectionLabel>Goal & Milestone</SectionLabel>
            <Card>
              <Field label="Judul goal" value={goal.title} onChangeText={(v) => setG({ title: v })} testID="goal-title-input" />
              <Field label="Target (Rp)" keyboardType="number-pad" value={String(goal.target)} onChangeText={(v) => setG({ target: +v.replace(/\D/g, "") || 0 })} testID="goal-target-input" />
              <Toggle label="Tampilkan persentase" value={goal.show_percent} onChange={(v) => setG({ show_percent: v })} testID="goal-percent-toggle" />
            </Card>
            <SectionLabel>Milestone</SectionLabel>
            <Card>
              {goal.milestones.map((m, i) => (
                <View key={i} style={styles.msRow} testID={`milestone-row-${i}`}>
                  <View style={styles.msNum}><Text style={styles.msNumT}>{i + 1}</Text></View>
                  <TextInput value={m.amount ? String(m.amount) : ""} onChangeText={(v) => setM(i, { amount: +v.replace(/\D/g, "") || 0 })}
                    keyboardType="number-pad" placeholder="Nominal" placeholderTextColor={colors.muted} style={[styles.msInput, { flex: 0.9 }]} testID={`milestone-amount-${i}`} />
                  <TextInput value={m.label} onChangeText={(v) => setM(i, { label: v })} maxLength={40}
                    placeholder="Label (mis. Challenge)" placeholderTextColor={colors.muted} style={[styles.msInput, { flex: 1.3 }]} testID={`milestone-label-${i}`} />
                  <PressableScale testID={`milestone-remove-${i}`} onPress={() => setG({ milestones: goal.milestones.filter((_, j) => j !== i) })} style={styles.msDel}>
                    <Feather name="trash-2" size={16} color={colors.muted} />
                  </PressableScale>
                </View>
              ))}
              {goal.milestones.some((m) => m.amount >= goal.target) && <Text style={styles.warn}>Milestone di atas target akan diabaikan saat disimpan.</Text>}
              {goal.milestones.length < 8 && <Button label="Tambah Milestone" icon="plus" variant="ghost" onPress={addM} testID="milestone-add-button" />}
              <Toggle label="Perayaan otomatis" hint="Confetti + banner saat milestone/goal tercapai" value={goal.celebrate} onChange={(v) => setG({ celebrate: v })} testID="goal-celebrate-toggle" />
              <Toggle label="Suara perayaan" value={goal.sound} onChange={(v) => setG({ sound: v })} testID="goal-sound-toggle" />
            </Card>
            <SectionLabel>Desain</SectionLabel>
            <Card>
              <ColorField label="Gradient awal" value={goal.bg_from} onChange={(v) => setG({ bg_from: v })} testID="goal-bg-from" />
              <ColorField label="Gradient akhir" value={goal.bg_to} onChange={(v) => setG({ bg_to: v })} testID="goal-bg-to" />
              <ColorField label="Bar awal" value={goal.bar_from} onChange={(v) => setG({ bar_from: v })} testID="goal-bar-from" />
              <ColorField label="Bar akhir" value={goal.bar_to} onChange={(v) => setG({ bar_to: v })} testID="goal-bar-to" />
              <ColorField label="Warna teks" value={goal.text_color} onChange={(v) => setG({ text_color: v })} testID="goal-text-color" />
              <Stepper label="Sudut" unit="px" value={goal.radius} min={0} max={48} step={4} onChange={(v) => setG({ radius: v })} testID="goal-radius" />
            </Card>
          </>
        )}
        <Button label="Simpan Overlay" icon="save" onPress={save} loading={saving} style={{ marginTop: 24 }} testID="overlay-save-button" />
      </KeyboardAwareScrollView>
    </View>
  );
}

function ColorField({ label, value, onChange, testID }: { label: string; value: string; onChange: (v: string) => void; testID: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return (
    <View style={styles.colorField}>
      <View style={styles.colorTop}>
        <Text style={styles.fieldLabel}>{label}</Text>
        <View style={styles.hexWrap}>
          <View style={[styles.swatchBig, { backgroundColor: /^#[0-9a-f]{6}$/i.test(value) ? value : colors.surface }]} />
          <TextInput value={value} onChangeText={(v) => onChange(v.startsWith("#") ? v : "#" + v)} maxLength={7} autoCapitalize="characters"
            style={styles.hex} testID={`${testID}-input`} placeholderTextColor={colors.muted} />
        </View>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        {PALETTE.map((p) => (
          <PressableScale key={p} testID={`${testID}-swatch-${p.slice(1)}`} onPress={() => onChange(p)}
            style={[styles.swatch, { backgroundColor: p }, value.toUpperCase() === p && styles.swatchOn]}>{null}</PressableScale>
        ))}
      </ScrollView>
    </View>
  );
}

function Stepper({ label, unit, value, min, max, step = 1, onChange, testID }: {
  label: string; unit: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void; testID: string;
}) {
  const styles = useStyles();
  const { colors } = useTheme();
  return (
    <View style={styles.stepRow}>
      <Text style={styles.stepLabel}>{label}</Text>
      <PressableScale testID={`${testID}-minus`} onPress={() => onChange(Math.max(min, value - step))} style={styles.stepBtn}><Feather name="minus" size={18} color={colors.onSurface} /></PressableScale>
      <Text style={styles.stepVal} testID={`${testID}-value`}>{value} {unit}</Text>
      <PressableScale testID={`${testID}-plus`} onPress={() => onChange(Math.min(max, value + step))} style={styles.stepBtn}><Feather name="plus" size={18} color={colors.onSurface} /></PressableScale>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  center: { alignItems: "center", justifyContent: "center" },
  header: { paddingHorizontal: 16, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: c.divider },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 30, fontWeight: "800", letterSpacing: -0.6 },
  seg: { flexDirection: "row", backgroundColor: c.surfaceSecondary, borderRadius: 999, padding: 4, marginTop: 12, borderWidth: 1, borderColor: c.border },
  segItem: { flex: 1, height: 36, borderRadius: 999, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: c.brandPrimary },
  segText: { color: c.muted, fontFamily: fonts.display, fontSize: 14, fontWeight: "700" },
  segTextOn: { color: c.onBrandPrimary },
  canvas: { marginTop: 12, aspectRatio: 2, borderRadius: 16, overflow: "hidden", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: c.border },
  canvasBg: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0, opacity: 0.55 },
  liveTag: { position: "absolute", top: 8, left: 8, backgroundColor: c.scrim, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 4 },
  liveTagT: { color: c.onSurface, fontFamily: fonts.text, fontSize: 9, letterSpacing: 1.4 },
  scroll: { padding: 16 },
  urlCard: { gap: 6 },
  urlLabel: { color: c.muted, fontFamily: fonts.text, fontSize: 12 },
  url: { color: c.onSurface, fontFamily: fonts.text, fontSize: 13, fontWeight: "600" },
  hint: { color: c.muted, fontFamily: fonts.text, fontSize: 12, lineHeight: 17 },
  rowGap: { flexDirection: "row", gap: 8, marginTop: 8 },
  chips: { gap: 8 },
  fieldLabel: { color: c.muted, fontFamily: fonts.text, fontSize: 12 },
  colorField: { marginBottom: 16, gap: 8 },
  colorTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  hexWrap: { flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: c.surface, borderRadius: 999, borderWidth: 1, borderColor: c.border, paddingLeft: 6, paddingRight: 12, height: 36 },
  swatchBig: { width: 24, height: 24, borderRadius: 999, borderWidth: 1, borderColor: c.borderStrong },
  hex: { color: c.onSurface, fontFamily: fonts.text, fontSize: 13, width: 72, paddingVertical: 0 },
  swatch: { width: 44, height: 44, borderRadius: 999, borderWidth: 1, borderColor: c.borderStrong },
  swatchOn: { borderWidth: 2.5, borderColor: c.muted },
  msRow: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 12 },
  msNum: { width: 28, height: 28, borderRadius: 999, backgroundColor: c.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  msNumT: { color: c.onSurface, fontFamily: fonts.display, fontSize: 13, fontWeight: "700" },
  msInput: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.border, borderRadius: 12, color: c.onSurface, fontFamily: fonts.text, fontSize: 14, paddingHorizontal: 12, height: 44, minWidth: 0 },
  msDel: { width: 44, height: 44, borderRadius: 999, alignItems: "center", justifyContent: "center" },
  warn: { color: c.warning, fontFamily: fonts.text, fontSize: 12, marginBottom: 12 },
  stepRow: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 56 },
  stepLabel: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "600", flex: 1 },
  stepBtn: { width: 44, height: 44, borderRadius: 999, borderWidth: 1, borderColor: c.borderStrong, alignItems: "center", justifyContent: "center" },
  stepVal: { color: c.onSurface, fontFamily: fonts.display, fontSize: 15, fontWeight: "700", minWidth: 72, textAlign: "center" },
}));
