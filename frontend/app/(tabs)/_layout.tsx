import Feather from "@react-native-vector-icons/feather";
import { Redirect, Tabs } from "expo-router";
import { NativeTabs } from "expo-router/native-tabs";
import { useEffect, useState } from "react";
import { Platform, View } from "react-native";

import { getToken } from "@/src/api";
import { usesNativeTabs } from "@/src/navigation";
import { colors, fonts } from "@/src/theme";

export default function TabsLayout() {
  const [auth, setAuth] = useState<"checking" | "yes" | "no">("checking");
  useEffect(() => { getToken().then((t) => setAuth(t ? "yes" : "no")); }, []);
  if (auth === "checking") return <View style={{ flex: 1, backgroundColor: colors.surface }} />;
  if (auth === "no") return <Redirect href="/lock" />;
  if (usesNativeTabs) {
    return (
      <NativeTabs tintColor={colors.brandPrimary}>
        <NativeTabs.Trigger name="index">
          <NativeTabs.Trigger.Icon sf="tray.full.fill" />
          <NativeTabs.Trigger.Label>Verifikasi</NativeTabs.Trigger.Label>
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="overlay">
          <NativeTabs.Trigger.Icon sf="sparkles.tv.fill" />
          <NativeTabs.Trigger.Label>Overlay</NativeTabs.Trigger.Label>
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="history">
          <NativeTabs.Trigger.Icon sf="calendar" />
          <NativeTabs.Trigger.Label>Riwayat</NativeTabs.Trigger.Label>
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="settings">
          <NativeTabs.Trigger.Icon sf="gearshape.fill" />
          <NativeTabs.Trigger.Label>Pengaturan</NativeTabs.Trigger.Label>
        </NativeTabs.Trigger>
      </NativeTabs>
    );
  }
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brandPrimary,
        tabBarInactiveTintColor: colors.muted,
        tabBarStyle: { backgroundColor: colors.surfaceSecondary, borderTopColor: colors.border, ...(Platform.OS === "web" ? { height: 64 } : {}) },
        tabBarItemStyle: { alignSelf: "center" },
        tabBarLabelStyle: { fontFamily: fonts.text, fontSize: 11, fontWeight: "600" },
      }}>
      <Tabs.Screen name="index" options={{ title: "Verifikasi", tabBarButtonTestID: "tab-verify", tabBarIcon: ({ color }) => <Feather name="inbox" size={22} color={color} /> }} />
      <Tabs.Screen name="overlay" options={{ title: "Overlay", tabBarButtonTestID: "tab-overlay", tabBarIcon: ({ color }) => <Feather name="monitor" size={22} color={color} /> }} />
      <Tabs.Screen name="history" options={{ title: "Riwayat", tabBarButtonTestID: "tab-history", tabBarIcon: ({ color }) => <Feather name="calendar" size={22} color={color} /> }} />
      <Tabs.Screen name="settings" options={{ title: "Pengaturan", tabBarButtonTestID: "tab-settings", tabBarIcon: ({ color }) => <Feather name="settings" size={22} color={color} /> }} />
    </Tabs>
  );
}
