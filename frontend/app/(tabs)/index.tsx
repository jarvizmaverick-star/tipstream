import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, FlatList, RefreshControl, ScrollView, Text, View } from "react-native";
import Animated, { FadeInDown, LinearTransition } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, rp, rpShort, type Stats, type Tip } from "@/src/api";
import { TipSheet } from "@/src/components/TipSheet";
import { Chip, PressableScale, useToast } from "@/src/components/ui";
import { usesNativeTabs } from "@/src/navigation";
import { feedback, playSound } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";

const FILTERS = [
  { key: "pending", label: "Pending" },
  { key: "waiting", label: "Belum klaim" },
  { key: "approved", label: "Disetujui" },
  { key: "rejected", label: "Ditolak" },
] as const;
type F = (typeof FILTERS)[number]["key"];

export default function Inbox() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomChrome = usesNativeTabs ? insets.bottom : 0;
  const toast = useToast();
  const qc = useQueryClient();
  const [filter, setFilter] = useState<F>("pending");
  const [selected, setSelected] = useState<Tip | null>(null);
  const [busy, setBusy] = useState(false);
  const lastPending = useRef<number | null>(null);

  const tips = useQuery({ queryKey: ["tips", filter], queryFn: () => api<Tip[]>(`/admin/tips?status=${filter}`), refetchInterval: 3000 });
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api<Stats>("/admin/stats"), refetchInterval: 3000 });

  useEffect(() => {
    const p = stats.data?.pending;
    if (p === undefined) return;
    if (lastPending.current !== null && p > lastPending.current) {
      playSound("alert");
      toast("Tip baru menunggu verifikasi");
    }
    lastPending.current = p;
  }, [stats.data?.pending, toast]);

  const moveToPending = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/admin/tips/${selected.id}/move-to-pending`, { method: "POST" });
      feedback("success", "success");
      toast("Dipindahkan ke Kotak Verifikasi");
      setSelected(null);
      qc.invalidateQueries({ queryKey: ["tips"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    } catch (e: any) {
      toast(e.message, "err");
    } finally {
      setBusy(false);
    }
  };

  const decide = async (approve: boolean) => {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/admin/tips/${selected.id}/${approve ? "approve" : "reject"}`, { method: "POST" });
      feedback(approve ? "success" : "toggle_off", approve ? "success" : "medium");
      toast(approve ? (selected.kind === "content" ? "Disetujui — undang email pembeli ke Google Drive" : "Disetujui — alert dikirim ke overlay") : "Ditolak");
      setSelected(null);
      qc.invalidateQueries({ queryKey: ["tips"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    } catch (e: any) {
      toast(e.message, "err");
    } finally {
      setBusy(false);
    }
  };

  const s = stats.data;
  const goalPct = s && s.goal_target ? Math.min(100, (s.goal_current / s.goal_target) * 100) : 0;

  return (
    <View style={styles.root} testID="inbox-screen">
      <View style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <View style={styles.titleRow}>
          <Text style={styles.title}>Kotak Verifikasi</Text>
          <View style={styles.live}><View style={styles.liveDot} /><Text style={styles.liveText}>REALTIME</Text></View>
        </View>
        <View style={styles.stats}>
          <View style={styles.stat} testID="stat-pending"><Text style={styles.statV}>{s?.pending ?? "–"}</Text><Text style={styles.statL}>Pending</Text></View>
          <View style={styles.stat} testID="stat-today"><Text style={styles.statV} numberOfLines={1}>{s ? rpShort(s.today_total) : "–"}</Text><Text style={styles.statL}>Hari ini · {s?.today_count ?? 0} tip</Text></View>
          <View style={styles.stat} testID="stat-goal"><Text style={styles.statV}>{Math.floor(goalPct)}%</Text><Text style={styles.statL}>Goal</Text></View>
        </View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipRow} contentContainerStyle={styles.chipContent}>
          {FILTERS.map((f) => (
            <Chip key={f.key} label={f.label} active={filter === f.key} onPress={() => setFilter(f.key)} testID={`filter-${f.key}`} />
          ))}
        </ScrollView>
      </View>
      {tips.isLoading ? (
        <ActivityIndicator color={colors.onSurface} style={{ marginTop: 48 }} />
      ) : (
        <FlatList
          data={tips.data ?? []}
          keyExtractor={(t) => t.id}
          contentContainerStyle={[styles.list, { paddingBottom: bottomChrome + 24 }]}
          refreshControl={<RefreshControl refreshing={tips.isRefetching && !tips.isLoading && false} onRefresh={() => { tips.refetch(); stats.refetch(); }} tintColor={colors.onSurface} />}
          ListEmptyComponent={
            <View style={styles.empty} testID="inbox-empty">
              <Feather name="inbox" size={40} color={colors.borderStrong} />
              <Text style={styles.emptyT}>{filter === "pending" ? "Belum ada mutasi baru" : filter === "waiting" ? "Tidak ada tip yang belum diklaim" : "Belum ada data"}</Text>
              <Text style={styles.emptyS}>{filter === "waiting" ? "Tip yang QRIS-nya sudah dibuat tapi audiens belum menekan “Saya sudah bayar”. Kalau mutasinya ada, pindahkan ke verifikasi." : "Tip yang diklaim audiens akan muncul di sini secara realtime."}</Text>
            </View>
          }
          renderItem={({ item, index }) => (
            <Animated.View entering={FadeInDown.duration(300).delay(Math.min(index, 6) * 40)} layout={LinearTransition}>
              <PressableScale testID={`tip-card-${item.id}`} onPress={() => setSelected(item)} style={styles.card}>
                <View style={styles.avatar}><Text style={styles.avatarT}>{item.name.slice(0, 1).toUpperCase()}</Text></View>
                <View style={{ flex: 1 }}>
                  <View style={styles.cardTop}>
                    <Text style={styles.name} numberOfLines={1}>{item.name}</Text>
                    <Text style={styles.amount}>{rp(item.total)}</Text>
                  </View>
                  <Text style={styles.msg} numberOfLines={1}>{item.kind === "content" ? `Konten · ${item.content_title} · ${item.email}` : item.message || "Tanpa pesan"}</Text>
                  <Text style={styles.time}>{new Date(item.claimed_at || item.created_at).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })} · kode {item.unique_code}</Text>
                </View>
              </PressableScale>
            </Animated.View>
          )}
        />
      )}
      <TipSheet tip={selected} busy={busy} onClose={() => setSelected(null)} onDecide={decide} onMoveToPending={moveToPending} />
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  header: { paddingHorizontal: 16, backgroundColor: c.surface, borderBottomWidth: 1, borderBottomColor: c.divider },
  titleRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 30, fontWeight: "800", letterSpacing: -0.6 },
  live: { flexDirection: "row", alignItems: "center", gap: 6, borderWidth: 1, borderColor: c.border, borderRadius: 999, paddingHorizontal: 10, height: 28 },
  liveDot: { width: 6, height: 6, borderRadius: 999, backgroundColor: c.brandPrimary },
  liveText: { color: c.muted, fontFamily: fonts.text, fontSize: 10, letterSpacing: 1.4 },
  stats: { flexDirection: "row", gap: 8, marginTop: 16 },
  stat: { flex: 1, backgroundColor: c.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: c.border, padding: 12 },
  statV: { color: c.onSurface, fontFamily: fonts.display, fontSize: 20, fontWeight: "800" },
  statL: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 2 },
  chipRow: { height: 56, flexGrow: 0 },
  chipContent: { gap: 8, alignItems: "center", paddingVertical: 10 },
  list: { padding: 16, gap: 12 },
  card: { flexDirection: "row", gap: 12, backgroundColor: c.surfaceSecondary, borderRadius: 24, borderWidth: 1, borderColor: c.border, padding: 16, alignItems: "center" },
  avatar: { width: 44, height: 44, borderRadius: 999, backgroundColor: c.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  avatarT: { color: c.onSurface, fontFamily: fonts.display, fontSize: 18, fontWeight: "800" },
  cardTop: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  name: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "700", flex: 1 },
  amount: { color: c.onSurface, fontFamily: fonts.display, fontSize: 16, fontWeight: "800" },
  msg: { color: c.onSurfaceTertiary, fontFamily: fonts.text, fontSize: 13, marginTop: 2 },
  time: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 4 },
  empty: { alignItems: "center", paddingTop: 64, paddingHorizontal: 32, gap: 8 },
  emptyT: { color: c.onSurface, fontFamily: fonts.display, fontSize: 18, fontWeight: "700", marginTop: 8 },
  emptyS: { color: c.muted, fontFamily: fonts.text, fontSize: 13, textAlign: "center", lineHeight: 19 },
}));
