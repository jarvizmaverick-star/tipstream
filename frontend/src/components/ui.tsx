import Feather from "@react-native-vector-icons/feather";
import { LinearGradient } from "expo-linear-gradient";
import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleProp, Text, TextInput, TextInputProps, View, ViewStyle } from "react-native";
import Animated, { FadeInUp, FadeOutUp, useAnimatedStyle, useSharedValue, withSpring, withTiming } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { feedback } from "@/src/sound";
import { fonts, makeStyles, useTheme } from "@/src/theme";

const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

export function PressableScale({ children, onPress, style, testID, disabled, sound = "tap" }: {
  children: React.ReactNode; onPress?: () => void; style?: StyleProp<ViewStyle>; testID?: string; disabled?: boolean;
  sound?: "tap" | null;
}) {
  const s = useSharedValue(1);
  const a = useAnimatedStyle(() => ({ transform: [{ scale: s.value }] }));
  return (
    <AnimatedPressable testID={testID} disabled={disabled} style={[style, a, disabled && { opacity: 0.45 }]}
      onPressIn={() => s.set(withTiming(0.96, { duration: 90 }))}
      onPressOut={() => s.set(withSpring(1, { damping: 14, stiffness: 260 }))}
      onPress={() => { if (sound) feedback(sound, "light"); onPress?.(); }}>
      {children}
    </AnimatedPressable>
  );
}

export function Button({ label, onPress, variant = "primary", icon, loading, testID, disabled, style }: {
  label: string; onPress: () => void; variant?: "primary" | "ghost" | "danger"; icon?: string; loading?: boolean;
  testID?: string; disabled?: boolean; style?: StyleProp<ViewStyle>;
}) {
  const styles = useStyles();
  const { colors } = useTheme();
  const fg = variant === "primary" ? colors.onBrandPrimary : colors.onSurface;
  const inner = (
    <View style={styles.btnInner}>
      {loading ? <ActivityIndicator color={fg} /> : icon ? <Feather name={icon as any} size={18} color={fg} /> : null}
      <Text style={[styles.btnText, { color: fg }]}>{label}</Text>
    </View>
  );
  return (
    <PressableScale testID={testID} onPress={onPress} disabled={disabled || loading} style={[styles.btn, style]}>
      {variant === "primary" ? (
        <LinearGradient colors={[colors.gradientFrom, colors.gradientTo]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.btnFill}>{inner}</LinearGradient>
      ) : (
        <View style={[styles.btnFill, variant === "danger" ? styles.btnDanger : styles.btnGhost]}>{inner}</View>
      )}
    </PressableScale>
  );
}

export function Toggle({ value, onChange, label, hint, testID }: { value: boolean; onChange: (v: boolean) => void; label: string; hint?: string; testID?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const x = useSharedValue(value ? 1 : 0);
  useEffect(() => { x.set(withSpring(value ? 1 : 0, { damping: 16, stiffness: 220 })); }, [value, x]);
  const knob = useAnimatedStyle(() => ({ transform: [{ translateX: x.value * 20 }] }));
  return (
    <Pressable testID={testID} style={styles.toggleRow} onPress={() => { feedback(value ? "toggle_off" : "toggle_on", "medium"); onChange(!value); }}>
      <View style={{ flex: 1 }}>
        <Text style={styles.toggleLabel}>{label}</Text>
        {hint ? <Text style={styles.hint}>{hint}</Text> : null}
      </View>
      <View style={[styles.track, { backgroundColor: value ? colors.brandPrimary : colors.surfaceTertiary }]}>
        <Animated.View style={[styles.knob, { backgroundColor: value ? colors.onBrandPrimary : colors.muted }, knob]} />
      </View>
    </Pressable>
  );
}

export function Card({ children, style, testID }: { children: React.ReactNode; style?: StyleProp<ViewStyle>; testID?: string }) {
  const styles = useStyles();
  return <View testID={testID} style={[styles.card, style]}>{children}</View>;
}

export function SectionLabel({ children }: { children: string }) {
  const styles = useStyles();
  return <Text style={styles.sectionLabel}>{children}</Text>;
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput placeholderTextColor={colors.muted} {...props} style={[styles.input, props.multiline && { height: 88, textAlignVertical: "top" }, props.style]} />
    </View>
  );
}

export function Chip({ label, active, onPress, testID }: { label: string; active: boolean; onPress: () => void; testID?: string }) {
  const styles = useStyles();
  return (
    <PressableScale testID={testID} onPress={onPress} style={[styles.chip, active && styles.chipOn]}>
      <Text style={[styles.chipText, active && styles.chipTextOn]}>{label}</Text>
    </PressableScale>
  );
}

// ---------- Toast ----------
type ToastT = { id: number; text: string; kind: "ok" | "err" };
const ToastCtx = createContext<(text: string, kind?: "ok" | "err") => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastT | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const insets = useSafeAreaInsets();
  const styles = useStyles();
  const { colors } = useTheme();
  const show = useCallback((text: string, kind: "ok" | "err" = "ok") => {
    if (timer.current) clearTimeout(timer.current);
    setToast({ id: Date.now(), text, kind });
    timer.current = setTimeout(() => setToast(null), 2600);
  }, []);
  return (
    <ToastCtx.Provider value={show}>
      {children}
      {toast && (
        <Animated.View key={toast.id} entering={FadeInUp.duration(250)} exiting={FadeOutUp.duration(200)}
          pointerEvents="none" style={[styles.toast, { top: insets.top + 8 }]} testID="toast-message">
          <Feather name={toast.kind === "ok" ? "check-circle" : "alert-circle"} size={18} color={toast.kind === "ok" ? colors.onSurfaceInverse : colors.error} />
          <Text style={styles.toastText}>{toast.text}</Text>
        </Animated.View>
      )}
    </ToastCtx.Provider>
  );
}

const useStyles = makeStyles((c) => ({
  btn: { borderRadius: 999, overflow: "hidden" },
  btnFill: { minHeight: 52, borderRadius: 999, justifyContent: "center", paddingHorizontal: 24 },
  btnGhost: { borderWidth: 1, borderColor: c.borderStrong, backgroundColor: "transparent" },
  btnDanger: { borderWidth: 1, borderColor: c.error, backgroundColor: "transparent" },
  btnInner: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 },
  btnText: { fontFamily: fonts.display, fontSize: 16, fontWeight: "700", letterSpacing: 0.2 },
  toggleRow: { flexDirection: "row", alignItems: "center", minHeight: 56, gap: 12 },
  toggleLabel: { color: c.onSurface, fontFamily: fonts.text, fontSize: 15, fontWeight: "600" },
  hint: { color: c.muted, fontFamily: fonts.text, fontSize: 12, marginTop: 2 },
  track: { width: 48, height: 28, borderRadius: 999, padding: 3 },
  knob: { width: 22, height: 22, borderRadius: 999 },
  card: { backgroundColor: c.surfaceSecondary, borderRadius: 24, borderWidth: 1, borderColor: c.border, padding: 16 },
  sectionLabel: { color: c.muted, fontFamily: fonts.text, fontSize: 12, letterSpacing: 1.6, textTransform: "uppercase", marginTop: 24, marginBottom: 8 },
  field: { marginBottom: 12 },
  fieldLabel: { color: c.muted, fontFamily: fonts.text, fontSize: 12, marginBottom: 6 },
  input: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.border, borderRadius: 16, color: c.onSurface, fontFamily: fonts.text, fontSize: 15, paddingHorizontal: 16, minHeight: 50, paddingVertical: 12 },
  chip: { height: 36, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, borderColor: c.borderStrong, justifyContent: "center", flexShrink: 0 },
  chipOn: { backgroundColor: c.brandPrimary, borderColor: c.brandPrimary },
  chipText: { color: c.onSurfaceSecondary, fontFamily: fonts.display, fontSize: 14, fontWeight: "600" },
  chipTextOn: { color: c.onBrandPrimary },
  toast: { position: "absolute", left: 16, right: 16, flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: c.surfaceInverse, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 14 },
  toastText: { color: c.onSurfaceInverse, fontFamily: fonts.text, fontSize: 14, fontWeight: "600", flex: 1 },
}));
