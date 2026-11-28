import { createAudioPlayer, setAudioModeAsync, type AudioPlayer } from "expo-audio";
import * as Haptics from "expo-haptics";
import { Platform } from "react-native";

const SOURCES = {
  toggle_on: require("../assets/sounds/toggle_on.wav"),
  toggle_off: require("../assets/sounds/toggle_off.wav"),
  tap: require("../assets/sounds/tap.wav"),
  alert: require("../assets/sounds/alert.wav"),
  success: require("../assets/sounds/success.wav"),
  error: require("../assets/sounds/error.wav"),
};
export type SoundName = keyof typeof SOURCES;

const players: Partial<Record<SoundName, AudioPlayer>> = {};
let modeSet = false;

export function playSound(name: SoundName) {
  try {
    if (!modeSet) {
      modeSet = true;
      setAudioModeAsync({ playsInSilentMode: true }).catch(() => {});
    }
    let p = players[name];
    if (!p) {
      p = createAudioPlayer(SOURCES[name]);
      p.volume = 0.7;
      players[name] = p;
    }
    p.seekTo(0);
    p.play();
  } catch {}
}

export function haptic(kind: "light" | "medium" | "success" | "error") {
  if (Platform.OS === "web") return;
  if (kind === "success") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
  else if (kind === "error") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
  else Haptics.impactAsync(kind === "light" ? Haptics.ImpactFeedbackStyle.Light : Haptics.ImpactFeedbackStyle.Medium);
}

export function feedback(sound: SoundName, h: "light" | "medium" | "success" | "error" = "light") {
  playSound(sound);
  haptic(h);
}
