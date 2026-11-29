import Feather from "@react-native-vector-icons/feather";
import { useState } from "react";
import { Modal, Pressable, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { rp, type Tip } from "@/src/api";
import { Button } from "@/src/components/ui";
import { fonts, makeStyles, useTheme } from "@/src/theme";

export function TipSheet({ tip, onClose, onDecide, busy, onMoveToPending, onDelete }: {
  tip: Tip | null; onClose: () => void; onDecide: (approve: boolean) => void; busy: boolean; onMoveToPending?: () => void;
  onDelete?: () => void;
}) {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const [confirmReject, setConfirmReject] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [lastId, setLastId] = useState<string | null>(null);
  if ((tip?.id ?? null) !== lastId) { setLastId(tip?.id ?? null); setConfirmReject(false); setConfirmDelete(false); }
  return (
    <Modal visible={!!tip} transparent animationType="fade" onRequestClose={onClose} statusBarTranslucent>
      <Pressable style={styles.scrim} onPress={onClose} testID="tip-sheet-backdrop" />
      {tip && (
        <View style={[styles.sheet, { paddingBottom: insets.bottom + 16 }]} testID="tip-sheet">
          <View style={styles.handle} />
          <Text style={styles.kicker}>TRANSFER DIHARAPKAN (CEK MUTASI)</Text>
          <Text style={styles.total} testID="tip-sheet-total">{rp(tip.total)}</Text>
          <View style={styles.codeRow}>
            <Feather name="hash" size={14} color={colors.muted} />
            <Text style={styles.code}>Tip {rp(tip.amount)} + kode unik {tip.unique_code}</Text>
          </View>
          <View style={styles.box}>
            <Row label="Pengirim" value={tip.name} />
            <Row label={tip.claimed_at ? "Waktu klaim" : "QRIS dibuat"} value={wibLabel(tip.claimed_at || tip.created_at)} />
            <Row label="Status" value={STATUS[tip.status]} />
            {tip.message ? <Text style={styles.msg}>“{tip.message}”</Text> : null}
          </View>
          {tip.status === "waiting" && onMoveToPending ? (
            <View style={styles.actions}>
              <Button label={confirmReject ? "Yakin tolak?" : "Tolak"} variant="danger" icon="x" onPress={() => (confirmReject ? onDecide(false) : setConfirmReject(true))} disabled={busy} style={{ flex: 1 }} testID="tip-reject-button" />
              <Button label="Pindah ke Verifikasi" icon="inbox" onPress={onMoveToPending} loading={busy} style={{ flex: 1.6 }} testID="tip-move-to-pending-button" />
            </View>
          ) : tip.status === "pending" || tip.status === "waiting" ? (
            <View style={styles.actions}>
              <Button label={confirmReject ? "Yakin tolak?" : "Tolak"} variant="danger" icon="x" onPress={() => (confirmReject ? onDecide(false) : setConfirmReject(true))} disabled={busy} style={{ flex: 1 }} testID="tip-reject-button" />
              <Button label="Setujui" icon="check" onPress={() => onDecide(true)} loading={busy} style={{ flex: 1.4 }} testID="tip-approve-button" />
            </View>
          ) : onDelete ? (
            <View style={styles.actions}>
              <Button label="Tutup" variant="ghost" onPress={onClose} style={{ flex: 1 }} testID="tip-sheet-close" />
              <Button label={confirmDelete ? "Yakin hapus?" : "Hapus"} variant="danger" icon="trash-2" loading={busy}
                onPress={() => (confirmDelete ? onDelete() : setConfirmDelete(true))} style={{ flex: 1.2 }} testID="tip-delete-button" />
            </View>
          ) : (
            <Button label="Tutup" variant="ghost" onPress={onClose} testID="tip-sheet-close" />
          )}
        </View>
      )}
    </Modal>
  );
}

const STATUS = { waiting: "Belum bayar", pending: "Menunggu verifikasi", approved: "Berhasil", rejected: "Ditolak" } as const;

const BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
function wibLabel(iso: string) {
  const d = new Date(Date.parse(iso) + 7 * 3600 * 1000);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getUTCDate()} ${BLN[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${p(d.getUTCHours())}.${p(d.getUTCMinutes())} WIB`;
}

function Row({ label, value }: { label: string; value: string }) {
  const styles = useStyles();
  return (
    <View style={styles.row}>
      <Text style={styles.rl}>{label}</Text>
      <Text style={styles.rv} numberOfLines={1}>{value}</Text>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  scrim: { flex: 1, backgroundColor: c.scrim },
  sheet: { position: "absolute", left: 0, right: 0, bottom: 0, backgroundColor: c.surfaceSecondary, borderTopLeftRadius: 24, borderTopRightRadius: 24, borderWidth: 1, borderColor: c.border, paddingHorizontal: 24, paddingTop: 12 },
  handle: { width: 40, height: 4, borderRadius: 999, backgroundColor: c.borderStrong, alignSelf: "center", marginBottom: 16 },
  kicker: { color: c.muted, fontFamily: fonts.text, fontSize: 11, letterSpacing: 1.6 },
  total: { color: c.onSurface, fontFamily: fonts.display, fontSize: 40, fontWeight: "800", marginTop: 4, letterSpacing: -0.8 },
  codeRow: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 4 },
  code: { color: c.muted, fontFamily: fonts.text, fontSize: 13 },
  box: { backgroundColor: c.surface, borderRadius: 16, borderWidth: 1, borderColor: c.border, padding: 16, marginTop: 16, gap: 10 },
  row: { flexDirection: "row", justifyContent: "space-between", gap: 12 },
  rl: { color: c.muted, fontFamily: fonts.text, fontSize: 13 },
  rv: { color: c.onSurface, fontFamily: fonts.text, fontSize: 14, fontWeight: "600", flexShrink: 1 },
  msg: { color: c.onSurfaceSecondary, fontFamily: fonts.text, fontSize: 14, lineHeight: 20, marginTop: 4 },
  actions: { flexDirection: "row", gap: 12, marginTop: 24 },
}));
