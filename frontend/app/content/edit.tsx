import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useRef, useState } from "react";
import { Text, View } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, mediaUrl, type Content } from "@/src/api";
import { uploadMedia } from "@/src/components/AlertMediaEditor";
import { Button, Card, Field, PressableScale, SectionLabel, Toggle, useToast } from "@/src/components/ui";
import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";

export default function ContentEdit() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const toast = useToast();
  const qc = useQueryClient();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const list = useQuery({ queryKey: ["contents"], queryFn: () => api<Content[]>("/admin/contents"), enabled: !!id });
  const [f, setF] = useState({ thumbnail_id: "", title: "", caption: "", description: "", price: "", drive_link: "", active: true });
  const [loaded, setLoaded] = useState(!id);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  const delTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const missing = !!id && !!list.data && !list.data.some((x) => x.id === id);
  useEffect(() => {
    const c = list.data?.find((x) => x.id === id);
    if (c && !loaded) {
      setF({ thumbnail_id: c.thumbnail_id, title: c.title, caption: c.caption, description: c.description, price: String(c.price), drive_link: c.drive_link, active: c.active });
      setLoaded(true);
    }
  }, [list.data, id, loaded]);

  const goBack = () => (router.canGoBack() ? router.back() : router.replace("/content"));
  const set = (p: Partial<typeof f>) => setF((prev) => ({ ...prev, ...p }));

  const pickThumb = async () => {
    const res = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.9 });
    if (res.canceled || !res.assets?.[0]) return;
    const a = res.assets[0];
    setUploading(true);
    try {
      const m = await uploadMedia(a.uri, a.fileName || "thumbnail.jpg", a.mimeType ?? undefined);
      set({ thumbnail_id: m.id });
      feedback("success", "success");
    } catch (e: any) { feedback("error", "error"); toast(e.message, "err"); } finally { setUploading(false); }
  };

  const save = async () => {
    const price = +f.price.replace(/\D/g, "");
    if (!f.title.trim()) return toast("Judul wajib diisi", "err");
    if (price < 1000) return toast("Harga minimal Rp 1.000", "err");
    if (!/^https?:\/\//.test(f.drive_link.trim())) return toast("Link Google Drive harus diawali https://", "err");
    setSaving(true);
    try {
      const body = JSON.stringify({ ...f, title: f.title.trim(), caption: f.caption.trim(), description: f.description.trim(), drive_link: f.drive_link.trim(), price });
      await api(id ? `/admin/contents/${id}` : "/admin/contents", { method: id ? "PUT" : "POST", body });
      qc.invalidateQueries({ queryKey: ["contents"] });
      feedback("success", "success");
      toast(id ? "Konten diperbarui" : "Konten ditambahkan");
      goBack();
    } catch (e: any) { toast(e.message, "err"); } finally { setSaving(false); }
  };

  const remove = async () => {
    if (delTimer.current) clearTimeout(delTimer.current);
    if (!confirmDel) { setConfirmDel(true); delTimer.current = setTimeout(() => setConfirmDel(false), 3000); return; }
    try {
      await api(`/admin/contents/${id}`, { method: "DELETE" });
      qc.invalidateQueries({ queryKey: ["contents"] });
      feedback("toggle_off", "medium"); toast("Konten dihapus");
      goBack();
    } catch (e: any) { toast(e.message, "err"); }
  };

  return (
    <View style={styles.root} testID="content-edit-screen">
      <View style={[styles.header, { paddingTop: insets.top + 8 }]}>
        <PressableScale testID="content-edit-back" onPress={() => goBack()} style={styles.back}>
          <Feather name="arrow-left" size={22} color={colors.onSurface} />
        </PressableScale>
        <Text style={styles.title}>{id ? "Edit Konten" : "Konten Baru"}</Text>
      </View>
      <KeyboardAwareScrollView bottomOffset={24} keyboardShouldPersistTaps="handled" contentContainerStyle={[styles.scroll, { paddingBottom: insets.bottom + 24 }]}>
        {list.isError ? <Button label="Gagal memuat — coba lagi" icon="refresh-cw" variant="ghost" onPress={() => list.refetch()} testID="content-retry" /> : missing ? <Text style={styles.hint} testID="content-missing">Konten tidak ditemukan atau sudah dihapus.</Text> : !loaded ? <Text style={styles.hint}>Memuat…</Text> : (
          <>
            <PressableScale testID="content-thumb-button" onPress={pickThumb} style={styles.thumbBox}>
              {f.thumbnail_id ? <Image source={{ uri: mediaUrl(f.thumbnail_id) }} style={styles.thumb} contentFit="cover" testID="content-thumb-image" />
                : <View style={styles.thumbEmpty}><Feather name={uploading ? "loader" : "image"} size={28} color={colors.muted} /><Text style={styles.hint}>{uploading ? "Mengupload…" : "Tap untuk upload thumbnail"}</Text></View>}
            </PressableScale>
            {f.thumbnail_id ? <Button label="Hapus thumbnail" icon="x" variant="ghost" onPress={() => set({ thumbnail_id: "" })} style={{ marginTop: 8 }} testID="content-thumb-remove" /> : null}
            <SectionLabel>Info publik</SectionLabel>
            <Card>
              <Field label="Judul" value={f.title} maxLength={80} onChangeText={(v) => set({ title: v })} testID="content-title-input" />
              <Field label="Caption" value={f.caption} maxLength={140} onChangeText={(v) => set({ caption: v })} testID="content-caption-input" />
              <Field label="Deskripsi" value={f.description} maxLength={2000} multiline onChangeText={(v) => set({ description: v })} testID="content-description-input" />
              <Field label="Harga (Rp)" value={f.price} keyboardType="number-pad" onChangeText={(v) => set({ price: v.replace(/\D/g, "") })} testID="content-price-input" />
              <Toggle label="Tampilkan di halaman publik" value={f.active} onChange={(v) => set({ active: v })} testID="content-active-toggle" />
            </Card>
            <SectionLabel>Rahasia (hanya kamu)</SectionLabel>
            <Card>
              <Field label="Link Google Drive" value={f.drive_link} autoCapitalize="none" autoCorrect={false} keyboardType="url" onChangeText={(v) => set({ drive_link: v })} testID="content-drive-input" />
              <View style={styles.lockRow}><Feather name="lock" size={14} color={colors.muted} /><Text style={styles.hint}>Tidak pernah ditampilkan ke publik. Dipakai saat kamu mengundang email pembeli.</Text></View>
            </Card>
            <Button label="Simpan Konten" icon="save" onPress={save} loading={saving} style={{ marginTop: 24 }} testID="content-save-button" />
            {id ? <Button label={confirmDel ? "Yakin hapus konten?" : "Hapus Konten"} icon="trash-2" variant="danger" onPress={remove} style={{ marginTop: 12 }} testID="content-delete-button" /> : null}
          </>
        )}
      </KeyboardAwareScrollView>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  header: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 8, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: c.divider },
  back: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 24, fontWeight: "800" },
  scroll: { padding: 16 },
  thumbBox: { aspectRatio: 16 / 10, borderRadius: 20, overflow: "hidden", borderWidth: 1, borderColor: c.border, backgroundColor: c.surfaceSecondary },
  thumb: { width: "100%", height: "100%" },
  thumbEmpty: { flex: 1, alignItems: "center", justifyContent: "center", gap: 8 },
  hint: { color: c.muted, fontFamily: fonts.text, fontSize: 12, lineHeight: 17, flexShrink: 1 },
  lockRow: { flexDirection: "row", gap: 6, alignItems: "flex-start" },
}));
