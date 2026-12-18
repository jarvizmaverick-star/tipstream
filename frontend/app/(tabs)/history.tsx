import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ActivityIndicator, FlatList, RefreshControl, ScrollView, Text, View } from "react-native";
import Animated, { FadeInDown } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, rp, rpShort, type MonthDetail, type MonthRow, type Tip } from "@/src/api";
import { TipSheet } from "@/src/components/TipSheet";
import { Chip, PressableScale, useToast } from "@/src/components/ui";
import { feedback } from "@/src/sound";
import { usesNativeTabs } from "@/src/navigation";
import { fonts, makeStyles, useTheme } from "@/src/theme";

const MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];
const monthName = (m: string) => { const [y, mm] = m.split("-"); return `${MONTHS[+mm - 1]} ${y}`; };
const wib = (iso: string) => new Date(Date.parse(iso) + 7 * 3600 * 1000);
const shortMonth = (m: string) => { const [y, mm] = m.split("-"); return `${MONTHS[+mm - 1].slice(0, 3)} ${y.slice(2)}`; };

export default function History() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomChrome = usesNativeTabs ? insets.bottom : 0;
  const [month, setMonth] = useState<string | null>(null);
  const [status, setStatus] = useState<"approved" | "rejected">("approved");
  const [selected, setSelected] = useState<Tip | null>(null);

  const [deleting, setDeleting] = useState(false);
  const toast = useToast();
  const qc = useQueryClient();
  const removeTip = async () => {
    if (!selected) return;
    setDeleting(true);
    try {
      await api(`/admin/tips/${selected.id}`, { method: "DELETE" });
      feedback("toggle_off", "medium");
      toast("Transaksi dihapus dari riwayat");
      setSelected(null);
      qc.invalidateQueries({ queryKey: ["history"] });
      qc.invalidateQueries({ queryKey: ["history-months"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
      qc.invalidateQueries({ queryKey: ["tips"] });
    } catch (e: any) {
      toast(e.message, "err");
      qc.invalidateQueries({ queryKey: ["history"] });
      qc.invalidateQueries({ queryKey: ["history-months"] });
    } finally {
      setDeleting(false);
    }
  };
  const months = useQuery({ queryKey: ["history-months"], queryFn: () => api<MonthRow[]>("/admin/history/months"), refetchInterval: 15000 });
  const active = month ?? months.data?.[0]?.month ?? null;
  const detail = useQuery({
    queryKey: ["history", active, status], enabled: !!active,
    queryFn: () => api<MonthDetail>(`/admin/history?month=${active}&status=${status}`),
  });

  useEffect(() => { if (month && months.data && !months.data.some((m) => m.month === month)) setMonth(null); }, [months.data, month]);

  const d = detail.data;
  const row = months.data?.find((m) => m.month === active);

  return (
    <View style={styles.root} testID="history-screen">
      <View style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <Text style={styles.title}>Riwayat</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.monthRow} contentContainerStyle={styles.monthContent}>
          {(months.data ?? []).map((m) => (
            <PressableScale key={m.month} testID={`month-${m.month}`} onPress={() => setMonth(m.month)} style={[styles.monthCol, m.month === active && styles.monthColOn]}>
              <Text style={[styles.monthLabel, m.month === active && styles.monthOnText]}>{shortMonth(m.month)}</Text>
              <Text style={[styles.monthTotal, m.month === active && styles.monthOnText]} numberOfLines={1}>{rpShort(m.total)}</Text>
              <Text style={[styles.monthCount, m.month === active && styles.monthOnMuted]}>{m.count} tip</Text>
            </PressableScale>
          ))}
        </ScrollView>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipRow} contentContainerStyle={styles.chipContent}>
          <Chip label="Berhasil" active={status === "approved"} onPress={() => setStatus("approved")} testID="history-filter-approved" />
          <Chip label={`Ditolak${row ? ` · ${row.rejected}` : ""}`} active={status === "rejected"} onPress={() => setStatus("rejected")} testID="history-filter-rejected" />
        </ScrollView>
      </View>

      {months.isLoading || (active && detail.isLoading) ? (
        <ActivityIndicator color={colors.onSurface} style={{ marginTop: 48 }} />
      ) : !active ? (
        <View style={styles.empty} testID="history-empty">
          <Feather name="calendar" size={40} color={colors.borderStrong} />
          <Text style={styles.emptyT}>Belum ada transaksi</Text>
          <Text style={styles.emptyS}>Tip yang sudah kamu verifikasi akan dikelompokkan per bulan di sini.</Text>
        </View>
      ) : (
        <FlatList
          data={d?.tips ?? []}
          keyExtractor={(t) => t.id}
          contentContainerStyle={[styles.list, { paddingBottom: bottomChrome + 24 }]}
          refreshControl={<RefreshControl refreshing={false} onRefresh={() => { months.refetch(); detail.refetch(); }} tintColor={colors.onSurface} />}
          ListHeaderComponent={d ? (
            <View style={styles.summary} testID="history-summary">
              <Text style={styles.sumKicker}>{monthName(d.month).toUpperCase()} · {status === "approved" ? "BERHASIL" : "DITOLAK"}</Text>
              <Text style={styles.sumTotal} testID="history-month-total">{rp(d.total)}</Text>
              <View style={styles.sumRow}>
                <View style={styles.sumItem}><Text style={styles.sumV}>{d.count}</Text><Text style={styles.sumL}>Transaksi</Text></View>
                <View style={styles.sumItem}><Text style={styles.sumV} numberOfLines={1}>{rpShort(d.average)}</Text><Text style={styles.sumL}>Rata-rata</Text></View>
                <View style={[styles.sumItem, { flex: 1.4 }]}><Text style={styles.sumV} numberOfLines={1}>{d.top_supporter?.name ?? "–"}</Text><Text style={styles.sumL}>Top supporter</Text></View>
              </View>
            </View>
          ) : null}
          ListEmptyComponent={<Text style={[styles.emptyS, { marginTop: 24 }]}>Tidak ada transaksi {status === "approved" ? "berhasil" : "ditolak"} bulan ini.</Text>}
          renderItem={({ item, index }) => (
            <Animated.View entering={FadeInDown.duration(300).delay(Math.min(index, 6) * 40)}>
              <PressableScale testID={`history-item-${item.id}`} onPress={() => setSelected(item)} style={styles.item}>
                <View style={styles.dateBox}>
                  <Text style={styles.dateD}>{wib(item.created_at).getUTCDate()}</Text>
                  <Text style={styles.dateM}>{MONTHS[wib(item.created_at).getUTCMonth()].slice(0, 3)}</Text>
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={styles.name} numberOfLines={1}>{item.name}</Text>
                  <Text style={styles.msg} numberOfLines={1}>{item.kind === "content" ? `Konten · ${item.content_title} · ${item.email}` : item.message || "Tanpa pesan"}</Text>
                </View>
                <View style={{ alignItems: "flex-end" }}>
                  <Text style={styles.amount}>{rp(item.amount)}</Text>
                  <Text style={styles.time}>{String(wib(item.created_at).getUTCHours()).padStart(2, "0")}.{String(wib(item.created_at).getUTCMinutes()).padStart(2, "0")} WIB</Text>
                </View>
              </PressableScale>
            </Animated.View>
          )}
        />
      )}
      <TipSheet tip={selected} busy={deleting} onClose={() => setSelected(null)} onDecide={() => setSelected(null)} onDelete={removeTip} />
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  header: { paddingHorizontal: 16, backgroundColor: c.surface, borderBottomWidth: 1, borderBottomColor: c.divider },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 30, fontWeight: "800", letterSpacing: -0.6 },
  monthRow: { flexGrow: 0, marginTop: 12 },
  monthContent: { gap: 8 },
  monthCol: { width: 104, flexShrink: 0, borderRadius: 16, borderWidth: 1, borderColor: c.border, backgroundColor: c.surfaceSecondary, padding: 12 },
  monthColOn: { backgroundColor: c.brandPrimary, borderColor: c.brandPrimary },
  monthLabel: { color: c.muted, fontFamily: fonts.text, fontSize: 12, fontWeight: "600" },
  monthTotal: { color: c.onSurface, fontFamily: fonts.display, fontSize: 17, fontWeight: "800", marginTop: 4 },
  monthCount: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 2 },
  monthOnText: { color: c.onBrandPrimary },
  monthOnMuted: { color: c.onBrandPrimary, opacity: 0.6 },
  chipRow: { height: 56, flexGrow: 0 },
  chipContent: { gap: 8, alignItems: "center", paddingVertical: 10 },
  list: { padding: 16, gap: 10 },
  summary: { backgroundColor: c.surfaceSecondary, borderRadius: 24, borderWidth: 1, borderColor: c.border, padding: 16, marginBottom: 8 },
  sumKicker: { color: c.muted, fontFamily: fonts.text, fontSize: 11, letterSpacing: 1.4 },
  sumTotal: { color: c.onSurface, fontFamily: fonts.display, fontSize: 34, fontWeight: "800", marginTop: 4, letterSpacing: -0.6 },
  sumRow: { flexDirection: "row", gap: 8, marginTop: 12 },
  sumItem: { flex: 1, backgroundColor: c.surface, borderRadius: 12, padding: 10 },
  sumV: { color: c.onSurface, fontFamily: fonts.display, fontSize: 15, fontWeight: "700" },
  sumL: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 2 },
  item: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: c.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: c.border, padding: 12 },
  dateBox: { width: 44, height: 44, borderRadius: 12, backgroundColor: c.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  dateD: { color: c.onSurface, fontFamily: fonts.display, fontSize: 16, fontWeight: "800", lineHeight: 18 },
  dateM: { color: c.muted, fontFamily: fonts.text, fontSize: 10 },
  name: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "700" },
  msg: { color: c.onSurfaceTertiary, fontFamily: fonts.text, fontSize: 12, marginTop: 2 },
  amount: { color: c.onSurface, fontFamily: fonts.display, fontSize: 15, fontWeight: "800" },
  time: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 2 },
  empty: { alignItems: "center", paddingTop: 64, paddingHorizontal: 32, gap: 8 },
  emptyT: { color: c.onSurface, fontFamily: fonts.display, fontSize: 18, fontWeight: "700", marginTop: 8 },
  emptyS: { color: c.muted, fontFamily: fonts.text, fontSize: 13, textAlign: "center", lineHeight: 19 },
}));
