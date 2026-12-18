import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import * as Clipboard from "expo-clipboard";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import { router } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Share, Text, View } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, BASE, clearToken, getToken, tipLink, type Links, type MessageConfig, type Settings } from "@/src/api";
import { Button, Card, Field, SectionLabel, Toggle, useToast } from "@/src/components/ui";
import { usesNativeTabs } from "@/src/navigation";
import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";
import { uploadForm } from "@/src/utils/upload";

export default function SettingsScreen() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const bottomChrome = usesNativeTabs ? insets.bottom : 0;
  const toast = useToast();
  const qc = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/admin/settings") });
  const [name, setName] = useState("");
  const [greeting, setGreeting] = useState("");
  const [minAmount, setMinAmount] = useState("");
  const [presets, setPresets] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [curPin, setCurPin] = useState("");
  const [newPin, setNewPin] = useState("");
  const [savingPin, setSavingPin] = useState(false);
  const [msg, setMsg] = useState<MessageConfig | null>(null);
  const [blocked, setBlocked] = useState("");
  const [savingMsg, setSavingMsg] = useState(false);
  const [qrisError, setQrisError] = useState("");
  const [showManual, setShowManual] = useState(false);
  const [qrisText, setQrisText] = useState("");
  const [savingQrisText, setSavingQrisText] = useState(false);

  useEffect(() => {
    const s = settings.data;
    if (!s) return;
    setName(s.creator_name); setGreeting(s.greeting); setMinAmount(String(s.min_amount)); setPresets(s.presets.join(", "));
    setMsg(s.message); setBlocked(s.message.blocked_words.join(", "));
  }, [settings.data]);

  const saveMessage = async () => {
    if (!msg) return;
    setSavingMsg(true);
    try {
      const s = await api<Settings>("/admin/settings", { method: "PUT", body: JSON.stringify({
        message: { ...msg, label: msg.label.trim() || "Pesan", blocked_words: blocked.split(",").map((w) => w.trim()).filter(Boolean) },
      }) });
      qc.setQueryData(["settings"], s);
      feedback("success", "success"); toast("Pengaturan pesan tersimpan");
    } catch (e: any) { toast(e.message, "err"); } finally { setSavingMsg(false); }
  };

  const links = useQuery({ queryKey: ["links", settings.data?.overlay_key], queryFn: () => api<Links>("/admin/links"), enabled: !!settings.data });
  const link = links.data?.tip_url ?? tipLink();

  const saveProfile = async () => {
    setSavingProfile(true);
    try {
      const s = await api<Settings>("/admin/settings", { method: "PUT", body: JSON.stringify({
        creator_name: name.trim(), greeting: greeting.trim(), min_amount: +minAmount || 1000,
        presets: presets.split(/[,\s]+/).map((x) => +x.replace(/\D/g, "")).filter(Boolean),
      }) });
      qc.setQueryData(["settings"], s);
      feedback("success", "success"); toast("Profil tersimpan");
    } catch (e: any) { toast(e.message, "err"); } finally { setSavingProfile(false); }
  };

  const pickQris = async () => {
    const res = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"], quality: 0.9,
      preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
    });
    if (res.canceled || !res.assets?.[0]) return;
    const a = res.assets[0];
    setUploading(true);
    try {
      const token = await getToken();
      const r = await uploadForm(`${BASE}/api/admin/qris`, {
        files: { image: { uri: a.uri, name: a.fileName || "qris.jpg", mimeType: a.mimeType || "image/jpeg" } },
        headers: { Authorization: `Bearer ${token}` },
      });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Gagal membaca QRIS");
      qc.setQueryData(["settings"], d);
      setQrisError(""); setShowManual(false);
      feedback("success", "success"); toast("QRIS valid & tersimpan");
    } catch (e: any) { feedback("error", "error"); setQrisError(e.message); setShowManual(true); toast(e.message, "err"); } finally { setUploading(false); }
  };

  const saveQrisText = async () => {
    if (!qrisText.trim()) return toast("Tempel kode QRIS dulu", "err");
    setSavingQrisText(true);
    try {
      const s = await api<Settings>("/admin/qris/text", { method: "POST", body: JSON.stringify({ payload: qrisText }) });
      qc.setQueryData(["settings"], s);
      setQrisText(""); setQrisError(""); setShowManual(false);
      feedback("success", "success"); toast("QRIS valid & tersimpan");
    } catch (e: any) { feedback("error", "error"); setQrisError(e.message); toast(e.message, "err"); } finally { setSavingQrisText(false); }
  };

  const changePin = async () => {
    if (!/^\d{6}$/.test(curPin) || !/^\d{6}$/.test(newPin)) return toast("PIN harus 6 digit angka", "err");
    setSavingPin(true);
    try {
      await api("/auth/change-pin", { method: "POST", body: JSON.stringify({ current_pin: curPin, new_pin: newPin }) });
      setCurPin(""); setNewPin(""); feedback("success", "success"); toast("PIN berhasil diganti");
    } catch (e: any) { toast(e.message, "err"); } finally { setSavingPin(false); }
  };

  const rotateKey = async () => {
    try { const s = await api<Settings>("/admin/overlay/rotate-key", { method: "POST" }); qc.setQueryData(["settings"], s); toast("Key overlay baru dibuat — update URL di Live Studio"); }
    catch (e: any) { toast(e.message, "err"); }
  };

  const logout = async () => { await clearToken(); qc.clear(); feedback("toggle_off", "medium"); router.replace("/lock"); };

  if (!settings.data || !msg) return <View style={[styles.root, styles.center]}><ActivityIndicator color={colors.onSurface} /></View>;
  const s = settings.data;

  return (
    <View style={styles.root} testID="settings-screen">
      <View style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <Text style={styles.title}>Pengaturan</Text>
      </View>
      <KeyboardAwareScrollView bottomOffset={24} keyboardShouldPersistTaps="handled" contentContainerStyle={[styles.scroll, { paddingBottom: bottomChrome + 24 }]}>
        <SectionLabel>Bagikan halaman tip</SectionLabel>
        <Card style={styles.shareCard} testID="share-card">
          <View style={styles.qrBox}>
            <Image source={{ uri: `${BASE}/api/qr?data=${encodeURIComponent(link)}&scale=10` }} style={styles.qr} contentFit="contain" testID="tip-link-qr" />
          </View>
          <Text style={styles.link} numberOfLines={2} testID="tip-link-text">{link}</Text>
          {links.data ? (
            <View style={[styles.statusPill, links.data.is_preview && styles.statusWarn]} testID="tip-link-status">
              <Feather name={links.data.is_preview ? "alert-triangle" : "check-circle"} size={14} color={links.data.is_preview ? colors.warning : colors.onSuccess} />
              <Text style={styles.statusT}>{links.data.is_preview ? "Link preview — bisa mati. Bagikan link dari app yang sudah di-Publish." : "Aktif 24/7 di server · tidak butuh app/Expo Go menyala"}</Text>
            </View>
          ) : null}
          <Text style={styles.hint}>Tampilkan QR ini di live atau bagikan link ke audiens. Halaman tip berdiri sendiri: audiens tetap bisa kirim tip walau kamu tidak sedang live atau aplikasi ditutup. Tip masuk ke Kotak Verifikasi dan bisa kamu cek nanti.</Text>
          <View style={styles.row}>
            <Button label="Salin Link" icon="copy" onPress={async () => { await Clipboard.setStringAsync(link); feedback("success", "success"); toast("Link tipping disalin"); }} style={{ flex: 1 }} testID="copy-tip-link-button" />
            <Button label="Bagikan" icon="share-2" variant="ghost" onPress={() => Share.share({ message: `Kirim tip untuk ${s.creator_name}: ${link}` })} style={{ flex: 1 }} testID="share-tip-link-button" />
          </View>
        </Card>

        <SectionLabel>Konten berbayar</SectionLabel>
        <Card testID="content-settings-card">
          <Text style={styles.hint}>Jual konten (thumbnail, judul, caption, deskripsi, harga). Pembeli bayar via QRIS, lalu kamu undang email-nya ke Google Drive.</Text>
          {links.data ? <Text style={[styles.link, { textAlign: "left" }]} selectable testID="content-link-text">{links.data.content_url}</Text> : null}
          <View style={styles.row}>
            <Button label="Kelola" icon="package" onPress={() => router.push("/content")} style={{ flex: 1 }} testID="manage-content-button" />
            <Button label="Salin Link" icon="copy" variant="ghost" onPress={async () => { if (!links.data) return; await Clipboard.setStringAsync(links.data.content_url); feedback("success", "success"); toast("Link konten disalin"); }} style={{ flex: 1 }} testID="copy-content-link-button" />
          </View>
        </Card>

        <SectionLabel>QRIS pembayaran</SectionLabel>
        <Card testID="qris-card">
          <View style={styles.qrisRow}>
            <View style={[styles.qrisIcon, s.qris_payload ? styles.qrisOk : null]}>
              <Feather name={s.qris_payload ? "check" : "alert-triangle"} size={20} color={s.qris_payload ? colors.onSuccess : colors.warning} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.qrisTitle} testID="qris-status">{s.qris_payload ? s.qris_merchant || "QRIS aktif" : "QRIS belum diatur"}</Text>
              <Text style={styles.hint}>{s.qris_payload ? "Nominal otomatis dimasukkan ke QRIS kamu (dinamis)." : "Upload gambar QRIS statis kamu agar audiens bisa bayar."}</Text>
            </View>
          </View>
          <Button label={s.qris_payload ? "Ganti Gambar QRIS" : "Upload Gambar QRIS"} icon="upload" variant={s.qris_payload ? "ghost" : "primary"} onPress={pickQris} loading={uploading} style={{ marginTop: 16 }} testID="upload-qris-button" />
          {qrisError ? (
            <View style={styles.qrisErr} testID="qris-error">
              <Feather name="alert-circle" size={16} color={colors.errorText} />
              <Text style={styles.qrisErrT}>{qrisError}</Text>
            </View>
          ) : null}
          <Text style={[styles.hint, { marginTop: 12 }]}>Tips: pakai screenshot QRIS dari aplikasi merchant (GoPay/ShopeePay/DANA/bank), pastikan QR tidak terpotong.</Text>
          <Pressable onPress={() => setShowManual((v) => !v)} style={styles.manualToggle} testID="qris-manual-toggle">
            <Text style={styles.manualToggleT}>{showManual ? "Sembunyikan input manual" : "Gagal baca gambar? Tempel kode QRIS manual"}</Text>
          </Pressable>
          {showManual && (
            <View>
              <Field label="Kode QRIS (diawali 000201…)" value={qrisText} onChangeText={setQrisText} multiline autoCapitalize="none" autoCorrect={false} testID="qris-text-input" />
              <Text style={[styles.hint, { marginBottom: 12 }]}>Dapatkan kodenya dengan scan QRIS memakai aplikasi pemindai QR biasa, lalu salin teksnya.</Text>
              <Button label="Simpan Kode QRIS" icon="check" onPress={saveQrisText} loading={savingQrisText} testID="save-qris-text-button" />
            </View>
          )}
        </Card>

        <SectionLabel>Profil creator</SectionLabel>
        <Card>
          <Field label="Nama creator" value={name} onChangeText={setName} maxLength={40} testID="creator-name-input" />
          <Field label="Sapaan di halaman tip" value={greeting} onChangeText={setGreeting} maxLength={160} multiline testID="greeting-input" />
          <Field label="Minimal tip (Rp)" value={minAmount} onChangeText={(v) => setMinAmount(v.replace(/\D/g, ""))} keyboardType="number-pad" testID="min-amount-input" />
          <Field label="Pilihan nominal (pisahkan koma)" value={presets} onChangeText={setPresets} keyboardType="numbers-and-punctuation" testID="presets-input" />
          <Button label="Simpan Profil" icon="save" onPress={saveProfile} loading={savingProfile} testID="save-profile-button" />
        </Card>

        <SectionLabel>Pesan kustom</SectionLabel>
        <Card testID="message-settings-card">
          <Toggle label="Izinkan pesan kustom" hint="Pesan tampil bersama tip alert setelah diverifikasi" value={msg.enabled} onChange={(v) => setMsg({ ...msg, enabled: v })} testID="message-enabled-toggle" />
          {msg.enabled && (
            <View style={{ marginTop: 12 }}>
              <Field label="Label kolom pesan" value={msg.label} maxLength={40} onChangeText={(v) => setMsg({ ...msg, label: v })} testID="message-label-input" />
              <Field label="Placeholder" value={msg.placeholder} maxLength={80} onChangeText={(v) => setMsg({ ...msg, placeholder: v })} testID="message-placeholder-input" />
              <View style={styles.stepRow}>
                <Text style={styles.stepLabel}>Panjang maksimal</Text>
                <Button label="−" variant="ghost" onPress={() => setMsg({ ...msg, max_length: Math.max(20, msg.max_length - 10) })} style={styles.stepBtn} testID="message-max-minus" />
                <Text style={styles.stepVal} testID="message-max-value">{msg.max_length}</Text>
                <Button label="+" variant="ghost" onPress={() => setMsg({ ...msg, max_length: Math.min(300, msg.max_length + 10) })} style={styles.stepBtn} testID="message-max-plus" />
              </View>
              <Field label="Minimal tip untuk kirim pesan (Rp, 0 = semua)" value={String(msg.min_amount)} keyboardType="number-pad"
                onChangeText={(v) => setMsg({ ...msg, min_amount: +v.replace(/\D/g, "") || 0 })} testID="message-min-input" />
              <Field label="Kata terlarang (pisahkan koma, otomatis disensor ****)" value={blocked} onChangeText={setBlocked} autoCapitalize="none" testID="message-blocked-input" />
            </View>
          )}
          <Text style={[styles.hint, { marginBottom: 12 }]}>Atur tampil/tidaknya pesan di overlay lewat tab Overlay → Tip Alert → “Tampilkan pesan”.</Text>
          <Button label="Simpan Pengaturan Pesan" icon="message-square" onPress={saveMessage} loading={savingMsg} testID="save-message-button" />
        </Card>

        <SectionLabel>Keamanan</SectionLabel>
        <Card>
          <Field label="PIN lama" value={curPin} onChangeText={(v) => setCurPin(v.replace(/\D/g, ""))} keyboardType="number-pad" maxLength={6} secureTextEntry testID="current-pin-input" />
          <Field label="PIN baru (6 digit)" value={newPin} onChangeText={(v) => setNewPin(v.replace(/\D/g, ""))} keyboardType="number-pad" maxLength={6} secureTextEntry testID="new-pin-input" />
          <Button label="Ganti PIN" icon="lock" onPress={changePin} loading={savingPin} testID="change-pin-button" />
          <Button label="Buat ulang key overlay" icon="refresh-cw" variant="ghost" onPress={rotateKey} style={{ marginTop: 12 }} testID="rotate-overlay-key-button" />
        </Card>

        <Button label="Kunci Admin" icon="log-out" variant="danger" onPress={logout} style={{ marginTop: 24 }} testID="logout-button" />
      </KeyboardAwareScrollView>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  center: { alignItems: "center", justifyContent: "center" },
  header: { paddingHorizontal: 16, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: c.divider },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 30, fontWeight: "800", letterSpacing: -0.6 },
  scroll: { paddingHorizontal: 16 },
  shareCard: { alignItems: "center", gap: 8 },
  qrBox: { backgroundColor: c.surfaceInverse, borderRadius: 16, padding: 8 },
  qr: { width: 180, height: 180 },
  link: { color: c.onSurface, fontFamily: fonts.text, fontSize: 13, fontWeight: "600", textAlign: "center", marginTop: 8 },
  hint: { color: c.muted, fontFamily: fonts.text, fontSize: 12, lineHeight: 17 },
  row: { flexDirection: "row", gap: 8, marginTop: 8, alignSelf: "stretch" },
  qrisRow: { flexDirection: "row", gap: 12, alignItems: "center" },
  qrisIcon: { width: 44, height: 44, borderRadius: 999, backgroundColor: c.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  qrisOk: { backgroundColor: c.success },
  statusPill: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: c.surface, borderRadius: 999, borderWidth: 1, borderColor: c.success, paddingHorizontal: 12, paddingVertical: 6 },
  statusWarn: { borderColor: c.warning, borderRadius: 12 },
  statusT: { color: c.onSurfaceSecondary, fontFamily: fonts.text, fontSize: 12, flexShrink: 1 },
  qrisErr: { flexDirection: "row", gap: 8, alignItems: "flex-start", marginTop: 12, backgroundColor: c.surface, borderRadius: 12, borderWidth: 1, borderColor: c.error, padding: 12 },
  qrisErrT: { color: c.errorText, fontFamily: fonts.text, fontSize: 13, flex: 1, lineHeight: 18 },
  manualToggle: { minHeight: 44, justifyContent: "center" },
  manualToggleT: { color: c.onSurface, fontFamily: fonts.text, fontSize: 13, fontWeight: "600", textDecorationLine: "underline" },
  qrisTitle: { color: c.onSurface, fontFamily: fonts.display, fontSize: 16, fontWeight: "700" },
  stepRow: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 56, marginBottom: 8 },
  stepLabel: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "600", flex: 1 },
  stepBtn: { width: 52 },
  stepVal: { color: c.onSurface, fontFamily: fonts.display, fontSize: 16, fontWeight: "700", minWidth: 40, textAlign: "center" },
}));
