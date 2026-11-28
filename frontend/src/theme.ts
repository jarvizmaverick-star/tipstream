// Design tokens (dark B&W). Keys match design_guidelines.json "color" block.
import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "light" | "dark";

const dark = {
  surface: "#050505",
  onSurface: "#F2F2F2",
  surfaceSecondary: "#171717",
  onSurfaceSecondary: "#EAEAEA",
  surfaceTertiary: "#262626",
  onSurfaceTertiary: "#D4D4D4",
  surfaceInverse: "#E8E8E8",
  onSurfaceInverse: "#0A0A0A",
  muted: "#808080",

  brand: "#FFFFFF",
  onBrand: "#0A0A0A",
  brandPrimary: "#FFFFFF",
  onBrandPrimary: "#000000",
  brandSecondary: "#333333",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#1A1A1A",
  onBrandTertiary: "#FFFFFF",

  success: "#66806A",
  onSuccess: "#F2F2F2",
  warning: "#A39171",
  onWarning: "#1A1A1A",
  error: "#8C5A5A",
  onError: "#F2F2F2",
  info: "#4A4A4A",
  onInfo: "#F2F2F2",

  border: "#262626",
  borderStrong: "#404040",
  divider: "#1A1A1A",

  errorText: "#D9A3A3",
  scrim: "rgba(0,0,0,0.6)",
  glass: "rgba(23,23,23,0.78)",
  gradientFrom: "#FFFFFF",
  gradientTo: "#BDBDBD",
};

export type ThemeColors = typeof dark;

export const defaultScheme = "dark" satisfies ColorScheme;

export const themes: { light?: ThemeColors; dark: ThemeColors } = { dark };

export const colors = dark;

export const fonts = { display: "Outfit", text: "PlusJakartaSans" };

export function setColorScheme(scheme: ColorScheme | null) {
  Appearance.setColorScheme?.(scheme ?? "unspecified");
}

setColorScheme?.(defaultScheme);

export function useTheme(): { scheme: ColorScheme; colors: ThemeColors } {
  useColorScheme();
  return { scheme: "dark", colors: dark };
}

export function makeStyles<T extends StyleSheet.NamedStyles<T> | StyleSheet.NamedStyles<any>>(
  factory: (colors: ThemeColors) => T & StyleSheet.NamedStyles<any>,
): () => T {
  return function useStyles(): T {
    const { colors } = useTheme();
    return useMemo(() => StyleSheet.create(factory(colors)), [colors]);
  };
}
