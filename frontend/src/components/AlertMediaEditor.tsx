import Feather from "@react-native-vector-icons/feather";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createAudioPlayer, type AudioPlayer } from "expo-audio";
import * as DocumentPicker from "expo-document-picker";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, Text, View } from "react-native";

import { api, BASE, getToken, mediaUrl, type AlertConfig, type MediaItem } from "@/src/api";
import { Button, Card, Chip, PressableScale, SectionLabel, Toggle, useToast } from "@/src/components/ui";
import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";
import { uploadForm } from "@/src/utils/upload";

export const SOUND_PRESETS = [
  { key: "milky", label: "Milky" },
  { key: "bubble", label: "Bubble" },
  { key: "chime", label: "Chime" },
  { key: "coin", label: "Koin" },
  { key: "sparkle", label: "Sparkle" },
  { key: "softbell", label: "Soft Bell" },
  { key: "pop", label: "Pop" },
] as const;

export async function uploadMedia(uri: string, name: string, mimeType?: string): Promise<MediaItem> {
  const token = await getToken();
  const r = await uploadForm(`${BASE}/api/admin/media`, {
    files: { file: { uri, name, mimeType } },
    headers: { Authorization: `Bearer ${token}` },
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Upload gagal");
  return d as MediaItem;
}

export function AlertMediaEditor({ alert, setA }: { alert: AlertConfig; setA: (p: Partial<AlertConfig>) => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const toast = useToast();
  const qc = useQueryClient();
  const images = useQuery({ queryKey: ["media", "image"], queryFn: () => api<MediaItem[]>("/admin/media?kind=image") });
  const audios = useQuery({ queryKey: ["media", "audio"], queryFn: () => api<MediaItem[]>("/admin/media?kind=audio") });
  const [uploading, setUploading] = useState<"image" | "audio" | null>(null);
  const [playing, setPlaying] = useState<string | null>(null);
  const player = useRef<AudioPlayer | null>(null);

  useEffect(() => () => { player.current?.remove(); }, []);

  const play = (key: string, url: string) => {
    try {
      player.current?.remove();
      const p = createAudioPlayer({ uri: url });
      p.volume = alert.volume;
      player.current = p;
      p.play();
      setPlaying(key);
      setTimeout(() => setPlaying((k) => (k === key ? null : k)), 1500);
    } catch {
      toast("Tidak bisa memutar suara", "err");
    }
  };

  const pickImage = async () => {
    const res = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"], allowsEditing: false, quality: 1,
      preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Current,
    });
    if (res.canceled || !res.assets?.[0]) return;
    const a = res.assets[0];
    setUploading("image");
    try {
      const m = await uploadMedia(a.uri, a.fileName || `alert.${(a.mimeType || "image/png").split("/")[1]}`, a.mimeType ?? undefined);
      qc.invalidateQueries({ queryKey: ["media", "image"] });
      setA({ image_id: m.id });
      feedback("success", "success"); toast("Gambar alert diupload — jangan lupa Simpan");
    } catch (e: any) { feedback("error", "error"); toast(e.message, "err"); } finally { setUploading(null); }
  };

  const pickAudio = async () => {
    const res = await DocumentPicker.getDocumentAsync({ type: ["audio/*"], copyToCacheDirectory: true, multiple: false });
    if (res.canceled || !res.assets?.[0]) return;
    const a = res.assets[0];
    setUploading("audio");
    try {
      const m = await uploadMedia(a.uri, a.name || "sound.mp3", a.mimeType ?? undefined);
      qc.invalidateQueries({ queryKey: ["media", "audio"] });
      setA({ sound_source: "custom", sound_id: m.id, sound: true });
      feedback("success", "success"); toast("Suara diupload — jangan lupa Simpan");
    } catch (e: any) { feedback("error", "error"); toast(e.message, "err"); } finally { setUploading(null); }
  };

  const [armed, setArmed] = useState<string | null>(null);
  const armTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const askRemove = (m: MediaItem) => {
    if (armTimer.current) clearTimeout(armTimer.current);
    if (armed === m.id) { setArmed(null); remove(m); return; }
    setArmed(m.id);
    toast("Tekan sekali lagi untuk menghapus", "err");
    armTimer.current = setTimeout(() => setArmed(null), 3000);
  };
  const remove = async (m: MediaItem) => {
    try {
      await api(`/admin/media/${m.id}`, { method: "DELETE" });
      qc.invalidateQueries({ queryKey: ["media", m.kind] });
      qc.invalidateQueries({ queryKey: ["settings"] });
      if (m.kind === "image" && alert.image_id === m.id) setA({ image_id: "" });
      if (m.kind === "audio" && alert.sound_id === m.id) setA({ sound_id: "", sound_source: "preset" });
      feedback("toggle_off", "medium"); toast("File dihapus");
    } catch (e: any) { toast(e.message, "err"); }
  };

  return (
    <>
      <SectionLabel>Gambar / GIF alert</SectionLabel>
      <Card testID="alert-image-card">
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.thumbs}>
          <PressableScale testID="alert-image-none" onPress={() => setA({ image_id: "" })} style={[styles.thumb, !alert.image_id && styles.thumbOn]}>
            <Feather name="slash" size={20} color={colors.muted} />
            <Text style={styles.thumbT}>Tanpa</Text>
          </PressableScale>
          {(images.data ?? []).map((m) => (
            <PressableScale key={m.id} testID={`alert-image-${m.id}`} onPress={() => setA({ image_id: m.id })} style={[styles.thumb, alert.image_id === m.id && styles.thumbOn]}>
              <Image source={{ uri: mediaUrl(m.id) }} style={styles.thumbImg} contentFit="contain" autoplay />
              <Pressable testID={`alert-image-delete-${m.id}`} onPress={() => askRemove(m)} hitSlop={8}
                style={[styles.delDot, armed === m.id && styles.delArmed]}>
                <Feather name={armed === m.id ? "check" : "trash-2"} size={12} color={colors.onSurface} />
              </Pressable>
            </PressableScale>
          ))}
          {images.isLoading && <ActivityIndicator color={colors.onSurface} />}
        </ScrollView>
        <Button label="Upload GIF / PNG / JPG" icon="image" variant="ghost" onPress={pickImage} loading={uploading === "image"} style={{ marginTop: 12 }} testID="alert-image-upload-button" />
        {alert.image_id ? (
          <Stepper label="Ukuran gambar" value={alert.image_size} onChange={(v) => setA({ image_size: v })} />
        ) : null}
        <Text style={styles.hint}>Gambar tampil di atas kotak alert. GIF tetap beranimasi di overlay. Maks 10 MB.</Text>
      </Card>

      <SectionLabel>Suara alert</SectionLabel>
      <Card testID="alert-sound-card">
        <Toggle label="Bunyikan suara" value={alert.sound} onChange={(v) => setA({ sound: v })} testID="alert-sound-toggle" />
        {alert.sound && (
          <>
            <View style={styles.seg}>
              {(["preset", "custom"] as const).map((k) => (
                <PressableScale key={k} testID={`sound-source-${k}`} onPress={() => setA({ sound_source: k })} style={[styles.segItem, alert.sound_source === k && styles.segOn]}>
                  <Text style={[styles.segText, alert.sound_source === k && styles.segTextOn]}>{k === "preset" ? "Bawaan" : "Upload sendiri"}</Text>
                </PressableScale>
              ))}
            </View>
            {alert.sound_source === "preset" ? (
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
                {SOUND_PRESETS.map((p) => (
                  <Chip key={p.key} label={`${playing === p.key ? "♪ " : ""}${p.label}`} active={alert.sound_preset === p.key}
                    onPress={() => { setA({ sound_preset: p.key }); play(p.key, `${BASE}/api/sounds/${p.key}.wav`); }} testID={`sound-preset-${p.key}`} />
                ))}
              </ScrollView>
            ) : (
              <View style={{ gap: 8, marginTop: 12 }}>
                {(audios.data ?? []).length === 0 && !audios.isLoading && <Text style={styles.hint}>Belum ada suara. Upload MP3/WAV/OGG/M4A (maks 5 MB).</Text>}
                {(audios.data ?? []).map((m) => {
                  const on = alert.sound_id === m.id;
                  return (
                    <PressableScale key={m.id} testID={`sound-custom-${m.id}`} onPress={() => setA({ sound_id: m.id })} style={[styles.audioRow, on && styles.audioRowOn]}>
                      <View style={[styles.radio, on && styles.radioOn]} />
                      <Text style={styles.audioName} numberOfLines={1}>{m.name}</Text>
                      <PressableScale testID={`sound-custom-play-${m.id}`} onPress={() => play(m.id, mediaUrl(m.id))} style={styles.iconBtn}>
                        <Feather name={playing === m.id ? "volume-2" : "play"} size={16} color={colors.onSurface} />
                      </PressableScale>
                      <PressableScale testID={`sound-custom-delete-${m.id}`} onPress={() => askRemove(m)} style={styles.iconBtn}>
                        <Feather name={armed === m.id ? "check" : "trash-2"} size={16} color={armed === m.id ? colors.errorText : colors.muted} />
                      </PressableScale>
                    </PressableScale>
                  );
                })}
                <Button label="Upload File Suara" icon="music" variant="ghost" onPress={pickAudio} loading={uploading === "audio"} testID="alert-sound-upload-button" />
              </View>
            )}
            <Stepper label="Volume" value={Math.round(alert.volume * 100)} step={10} min={10} max={100} unit="%" onChange={(v) => setA({ volume: v / 100 })} />
          </>
        )}
      </Card>
    </>
  );
}

function Stepper({ label, value, onChange, step = 20, min = 60, max = 600, unit = "px" }: {
  label: string; value: number; onChange: (v: number) => void; step?: number; min?: number; max?: number; unit?: string;
}) {
  const styles = useStyles();
  const { colors } = useTheme();
  const id = label.toLowerCase().replace(/\s+/g, "-");
  return (
    <View style={styles.stepRow}>
      <Text style={styles.stepLabel}>{label}</Text>
      <PressableScale testID={`${id}-minus`} onPress={() => onChange(Math.max(min, value - step))} style={styles.iconBtnLg}><Feather name="minus" size={18} color={colors.onSurface} /></PressableScale>
      <Text style={styles.stepVal} testID={`${id}-value`}>{value}{unit}</Text>
      <PressableScale testID={`${id}-plus`} onPress={() => onChange(Math.min(max, value + step))} style={styles.iconBtnLg}><Feather name="plus" size={18} color={colors.onSurface} /></PressableScale>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  thumbs: { gap: 8 },
  thumb: { width: 72, height: 72, borderRadius: 16, borderWidth: 1, borderColor: c.border, backgroundColor: c.surface, alignItems: "center", justifyContent: "center", overflow: "hidden", flexShrink: 0 },
  thumbOn: { borderColor: c.brandPrimary, borderWidth: 2 },
  thumbImg: { width: 64, height: 64 },
  thumbT: { color: c.muted, fontFamily: fonts.text, fontSize: 11, marginTop: 2 },
  delDot: { position: "absolute", top: 4, right: 4, width: 24, height: 24, borderRadius: 999, backgroundColor: c.scrim, alignItems: "center", justifyContent: "center" },
  delArmed: { backgroundColor: c.error },
  hint: { color: c.muted, fontFamily: fonts.text, fontSize: 12, lineHeight: 17, marginTop: 8 },
  seg: { flexDirection: "row", backgroundColor: c.surface, borderRadius: 999, padding: 4, borderWidth: 1, borderColor: c.border, marginTop: 4 },
  segItem: { flex: 1, height: 44, borderRadius: 999, alignItems: "center", justifyContent: "center" },
  segOn: { backgroundColor: c.brandPrimary },
  segText: { color: c.muted, fontFamily: fonts.display, fontSize: 13, fontWeight: "700" },
  segTextOn: { color: c.onBrandPrimary },
  chips: { gap: 8, paddingVertical: 12 },
  audioRow: { flexDirection: "row", alignItems: "center", gap: 8, borderRadius: 12, borderWidth: 1, borderColor: c.border, paddingLeft: 12, minHeight: 48 },
  audioRowOn: { borderColor: c.brandPrimary },
  radio: { width: 16, height: 16, borderRadius: 999, borderWidth: 1.5, borderColor: c.borderStrong },
  radioOn: { backgroundColor: c.brandPrimary, borderColor: c.brandPrimary },
  audioName: { color: c.onSurface, fontFamily: fonts.text, fontSize: 14, flex: 1 },
  iconBtn: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  iconBtnLg: { width: 44, height: 44, borderRadius: 999, borderWidth: 1, borderColor: c.borderStrong, alignItems: "center", justifyContent: "center" },
  stepRow: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 56 },
  stepLabel: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "600", flex: 1 },
  stepVal: { color: c.onSurface, fontFamily: fonts.display, fontSize: 15, fontWeight: "700", minWidth: 64, textAlign: "center" },
}));
