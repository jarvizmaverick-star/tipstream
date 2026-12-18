import Feather from "@react-native-vector-icons/feather";
import { useQuery } from "@tanstack/react-query";
import { Image } from "expo-image";
import { router } from "expo-router";
import { ActivityIndicator, FlatList, RefreshControl, Text, View } from "react-native";
import Animated, { FadeInDown } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, mediaUrl, rp, type Content } from "@/src/api";
import { Button, PressableScale } from "@/src/components/ui";
import { fonts, makeStyles, useTheme } from "@/src/theme";

export default function ContentList() {
  const styles = useStyles();
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  const q = useQuery({ queryKey: ["contents"], queryFn: () => api<Content[]>("/admin/contents") });

  return (
    <View style={styles.root} testID="content-list-screen">
      <View style={[styles.header, { paddingTop: insets.top + 8 }]}>
        <PressableScale testID="content-list-back" onPress={() => router.back()} style={styles.back}>
          <Feather name="arrow-left" size={22} color={colors.onSurface} />
        </PressableScale>
        <Text style={styles.title}>Konten</Text>
      </View>
      {q.isLoading ? <ActivityIndicator color={colors.onSurface} style={{ marginTop: 48 }} /> : (
        <FlatList
          data={q.data ?? []}
          keyExtractor={(c) => c.id}
          contentContainerStyle={[styles.list, { paddingBottom: insets.bottom + 96 }]}
          refreshControl={<RefreshControl refreshing={false} onRefresh={() => q.refetch()} tintColor={colors.onSurface} />}
          ListEmptyComponent={
            <View style={styles.empty} testID="content-list-empty">
              <Feather name="package" size={40} color={colors.borderStrong} />
              <Text style={styles.emptyT}>Belum ada konten</Text>
              <Text style={styles.emptyS}>Tambahkan konten berbayar. Link Google Drive hanya terlihat olehmu.</Text>
            </View>
          }
          renderItem={({ item, index }) => (
            <Animated.View entering={FadeInDown.duration(300).delay(Math.min(index, 6) * 40)}>
              <PressableScale testID={`content-card-${item.id}`} onPress={() => router.push({ pathname: "/content/edit", params: { id: item.id } })} style={styles.card}>
                {item.thumbnail_id ? <Image source={{ uri: mediaUrl(item.thumbnail_id) }} style={styles.thumb} contentFit="cover" />
                  : <View style={[styles.thumb, styles.thumbEmpty]}><Feather name="image" size={20} color={colors.muted} /></View>}
                <View style={{ flex: 1 }}>
                  <Text style={styles.name} numberOfLines={1}>{item.title}</Text>
                  <Text style={styles.cap} numberOfLines={1}>{item.caption || "—"}</Text>
                  <View style={styles.row}>
                    <Text style={styles.price}>{rp(item.price)}</Text>
                    {!item.active && <Text style={styles.off}>Disembunyikan</Text>}
                  </View>
                </View>
                <Feather name="chevron-right" size={20} color={colors.muted} />
              </PressableScale>
            </Animated.View>
          )}
        />
      )}
      <View style={[styles.fab, { bottom: insets.bottom + 16 }]}>
        <Button label="Tambah Konten" icon="plus" onPress={() => router.push("/content/edit")} testID="content-add-button" />
      </View>
    </View>
  );
}

const useStyles = makeStyles((c) => ({
  root: { flex: 1, backgroundColor: c.surface },
  header: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 8, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: c.divider },
  back: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  title: { color: c.onSurface, fontFamily: fonts.display, fontSize: 26, fontWeight: "800" },
  list: { padding: 16, gap: 12 },
  card: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: c.surfaceSecondary, borderRadius: 20, borderWidth: 1, borderColor: c.border, padding: 12 },
  thumb: { width: 64, height: 64, borderRadius: 12 },
  thumbEmpty: { backgroundColor: c.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  name: { color: c.onSurface, fontFamily: fonts.display, fontSize: 16, fontWeight: "800" },
  cap: { color: c.onSurfaceTertiary, fontFamily: fonts.text, fontSize: 13, marginTop: 2 },
  row: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 4 },
  price: { color: c.onSurface, fontFamily: fonts.display, fontSize: 14, fontWeight: "700" },
  off: { color: c.warning, fontFamily: fonts.text, fontSize: 11 },
  empty: { alignItems: "center", paddingTop: 64, paddingHorizontal: 32, gap: 8 },
  emptyT: { color: c.onSurface, fontFamily: fonts.display, fontSize: 18, fontWeight: "700", marginTop: 8 },
  emptyS: { color: c.muted, fontFamily: fonts.text, fontSize: 13, textAlign: "center", lineHeight: 19 },
  fab: { position: "absolute", left: 16, right: 16 },
}));
