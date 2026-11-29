import { useState } from "react";
import { Modal, Pressable, Text, View } from "react-native";
import ColorPicker, { BrightnessSlider, Panel3, Preview } from "reanimated-color-picker";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Button } from "@/src/components/ui";
import { feedback } from "@/src/sound";
import { fonts, makeStyles } from "@/src/theme";

export function ColorWheelSheet({ visible, value, label, onClose, onPick, testID }: {
  visible: boolean; value: string; label: string; onClose: () => void; onPick: (hex: string) => void; testID: string;
}) {
  const styles = useStyles();
  const insets = useSafeAreaInsets();
  const start = /^#[0-9a-f]{6}$/i.test(value) ? value : "#FFFFFF";
  const [hex, setHex] = useState(start);
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose} statusBarTranslucent onShow={() => setHex(start)}>
      <Pressable style={styles.scrim} onPress={onClose} testID={`${testID}-wheel-backdrop`} />
      <View style={[styles.sheet, { paddingBottom: insets.bottom + 16 }]} testID={`${testID}-wheel-sheet`}>
        <View style={styles.handle} />
        <View style={styles.head}>
          <Text style={styles.title}>{label}</Text>
          <Text style={styles.hex} testID={`${testID}-wheel-hex`}>{hex.toUpperCase()}</Text>
        </View>
        <ColorPicker value={start} onChangeJS={(c) => setHex(c.hex.slice(0, 7))} style={styles.picker} boundedThumb>
          <Panel3 style={styles.wheel} centerChannel="saturation" thumbSize={28} />
          <BrightnessSlider style={styles.slider} thumbSize={28} />
          <Preview hideInitialColor={false} hideText style={styles.preview} />
        </ColorPicker>
        <Text style={styles.tip}>Putar roda untuk warna, geser slider untuk terang/gelap.</Text>
        <View style={styles.actions}>
          <Button label="Batal" variant="ghost" onPress={onClose} style={{ flex: 1 }} testID={`${testID}-wheel-cancel`} />
          <Button label="Pakai Warna" icon="check" onPress={() => { feedback("success", "success"); onPick(hex.toUpperCase()); onClose(); }} style={{ flex: 1.4 }} testID={`${testID}-wheel-apply`} />
        </View>
      </View>
    </Modal>
  );
}

const useStyles = makeStyles((c) => ({
  scrim: { flex: 1, backgroundColor: c.scrim },
  sheet: { position: "absolute", left: 0, right: 0, bottom: 0, backgroundColor: c.surfaceSecondary, borderTopLeftRadius: 24, borderTopRightRadius: 24, borderWidth: 1, borderColor: c.border, paddingHorizontal: 24, paddingTop: 12 },
  handle: { width: 40, height: 4, borderRadius: 999, backgroundColor: c.borderStrong, alignSelf: "center", marginBottom: 16 },
  head: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 20, fontWeight: "800" },
  hex: { color: c.muted, fontFamily: fonts.display, fontSize: 15, fontWeight: "700" },
  picker: { gap: 16, alignItems: "center" },
  wheel: { width: 240, alignSelf: "center" },
  slider: { width: "100%", height: 28, borderRadius: 999 },
  preview: { width: "100%", height: 36, borderRadius: 12 },
  tip: { color: c.muted, fontFamily: fonts.text, fontSize: 12, textAlign: "center", marginTop: 12 },
  actions: { flexDirection: "row", gap: 12, marginTop: 20 },
}));
