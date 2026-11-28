import Feather from "@react-native-vector-icons/feather";
import { Image } from "expo-image";
import { LinearGradient } from "expo-linear-gradient";
import { router } from "expo-router";
import { useEffect, useState } from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import Animated, { FadeIn, FadeInDown, useAnimatedStyle, useSharedValue, withSequence, withTiming } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, getToken, setToken } from "@/src/api";
import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";

const BG = "https://images.unsplash.com/photo-1693648793394-0b76b7eb042e?crop=entropy&cs=srgb&fm=jpg&q=85&w=1200";
const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "del"];

export default function PinScreen() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const [pin, setPin] = useState("");
  const [checking, setChecking] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const shake = useSharedValue(0);
  const shakeStyle = useAnimatedStyle(() => ({ transform: [{ translateX: shake.value }] }));

  useEffect(() => {
    (async () => {
      const t = await getToken();
      if (t) {
        try { await api("/auth/me"); router.replace("/(tabs)"); return; } catch {}
      }
      setChecking(false);
    })();
  }, []);

  const submit = async (code: string) => {
    setBusy(true);
    try {
      const r = await api<{ access_token: string }>("/auth/login", { method: "POST", body: JSON.stringify({ pin: code }) });
      await setToken(r.access_token);
      feedback("success", "success");
      router.replace("/(tabs)");
    } catch (e: any) {
      feedback("error", "error");
      setError(e.message || "PIN salah");
      shake.set(withSequence(...[-12, 12, -8, 8, -4, 0].map((v) => withTiming(v, { duration: 50 }))));
      setPin("");
    } finally {
      setBusy(false);
    }
  };

  const press = (k: string) => {
    if (busy || !k) return;
    feedback("tap", "light");
    setError("");
    if (k === "del") return setPin((p) => p.slice(0, -1));
    const next = (pin + k).slice(0, 6);
    setPin(next);
    if (next.length === 6) submit(next);
  };

  return (
    <View style={styles.root} testID="pin-screen">
      <Image source={{ uri: BG }} style={styles.bg} contentFit="cover" transition={300} />
      <LinearGradient colors={["rgba(5,5,5,0.35)", "rgba(5,5,5,0.85)", colors.surface]} style={styles.bg} />
      <View style={[styles.content, { paddingTop: insets.top + 48, paddingBottom: insets.bottom + 24 }]}>
        <Animated.View entering={FadeInDown.duration(400)}>
          <Text style={styles.kicker}>TIPSTREAM · ADMIN</Text>
          <Text style={styles.title}>Masukkan{"\n"}kode akses.</Text>
        </Animated.View>
        <Animated.View style={[styles.dots, shakeStyle]} testID="pin-dots">
          {checking || busy ? <ActivityIndicator color={colors.onSurface} /> :
            Array.from({ length: 6 }).map((_, i) => (
              <View key={i} style={[styles.dot, i < pin.length && styles.dotOn]} />
            ))}
        </Animated.View>
        <Text style={styles.error} testID="pin-error">{error}</Text>
        <Animated.View entering={FadeIn.duration(400).delay(100)} style={styles.pad}>
          {KEYS.map((k, i) => (
            <Pressable key={i} testID={k ? `pin-key-${k}` : undefined} onPress={() => press(k)} disabled={!k}
              style={({ pressed }) => [styles.key, !k && styles.keyEmpty, pressed && k && styles.keyPressed]}>
              {k === "del" ? <Feather name="delete" size={24} color={colors.onSurface} /> : <Text style={styles.keyText}>{k}</Text>}
            </Pressable>
          ))}
        </Animated.View>
      </View>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  bg: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0 },
  content: { flex: 1, paddingHorizontal: 24, justifyContent: "space-between" },
  kicker: { color: c.muted, fontFamily: fonts.text, fontSize: 12, letterSpacing: 2.4 },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 40, fontWeight: "800", lineHeight: 44, marginTop: 12, letterSpacing: -0.8 },
  dots: { flexDirection: "row", justifyContent: "center", gap: 16, height: 24, alignItems: "center", marginTop: 32 },
  dot: { width: 14, height: 14, borderRadius: 999, borderWidth: 1.5, borderColor: c.borderStrong },
  dotOn: { backgroundColor: c.brandPrimary, borderColor: c.brandPrimary },
  error: { color: c.errorText, textAlign: "center", fontFamily: fonts.text, fontSize: 13, height: 20, marginTop: 8 },
  pad: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", rowGap: 12, maxWidth: 340, width: "100%", alignSelf: "center" },
  key: { width: "30%", aspectRatio: 1.35, borderRadius: 24, backgroundColor: c.glass, borderWidth: 1, borderColor: c.border, alignItems: "center", justifyContent: "center" },
  keyEmpty: { backgroundColor: "transparent", borderColor: "transparent" },
  keyPressed: { backgroundColor: c.surfaceTertiary },
  keyText: { color: c.onSurface, fontFamily: fonts.display, fontSize: 30, fontWeight: "700" },
}));
