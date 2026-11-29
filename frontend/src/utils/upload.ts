// Multipart upload that works in BOTH runtimes. Use this for every file upload; never
// build the FormData part yourself.
//
//   import { uploadForm } from "@/src/utils/upload";
//   const res = await uploadForm(`${BACKEND_URL}/api/photos`, {
//     fields: { caption },
//     files: { image: { uri: asset.uri, name: "photo.jpg", mimeType: asset.mimeType } },
//   });
//
// Why: on a phone the global fetch is `expo/fetch` (SDK 54+), which rejects the old RN
// `{ uri, name, type }` part with "Unsupported FormDataPart implementation". The web
// preview accepts that shape, so the bug only shows on a device. Never set Content-Type:
// the runtime adds the multipart boundary. No extra dependency: `expo/fetch` reads
// `file://` on iOS and Android itself (React Native's own fetch cannot on Android).

import { Platform } from "react-native";
import { fetch as expoFetch } from "expo/fetch";

export type LocalFile = {
  uri: string; // asset.uri from expo-image-picker / expo-document-picker / expo-audio
  name?: string; // "photo.jpg"; last path segment of uri when omitted
  mimeType?: string; // asset.mimeType, e.g. "image/jpeg"
};

export type UploadOptions = {
  files: Record<string, LocalFile>; // form field name -> file
  fields?: Record<string, string>;
  method?: "POST" | "PUT";
  headers?: Record<string, string>; // auth only; never Content-Type
  signal?: AbortSignal;
};

export function fileNameFor(file: LocalFile): string {
  return file.name || file.uri.split("?")[0].split("/").pop() || "file";
}

// Turn a local file into a part that the current runtime's fetch can serialise.
export async function toFormDataPart(file: LocalFile): Promise<Blob> {
  if (Platform.OS === "web") {
    // blob:/data: URL from the browser picker; the browser fetch reads it fine.
    const blob = await (await fetch(file.uri)).blob();
    const type = file.mimeType || blob.type;
    return type && type !== blob.type ? new Blob([blob], { type }) : blob;
  }
  // Native: read the local file through expo/fetch (never the RN fetch) and append the Blob.
  const blob = await (await expoFetch(file.uri)).blob();
  return file.mimeType && file.mimeType !== blob.type ? new Blob([blob], { type: file.mimeType }) : blob;
}

async function readBytes(uri: string): Promise<Uint8Array> {
  // expo-file-system File reads file:// and content:// on iOS + Android.
  try {
    const { File } = await import("expo-file-system");
    const f = new File(uri);
    const bytes = await f.bytes();
    if (bytes && bytes.length) return bytes;
  } catch {}
  const buf = await (await expoFetch(uri)).arrayBuffer();
  return new Uint8Array(buf);
}

const enc = (s: string) => new TextEncoder().encode(s);

// Native: build the multipart body byte-by-byte so no FormData/Blob implementation
// (RN vs expo/fetch) can mangle the file content.
async function nativeMultipart(opts: UploadOptions): Promise<{ body: Uint8Array; boundary: string }> {
  const boundary = "----tipstream" + Math.random().toString(16).slice(2) + Date.now().toString(16);
  const chunks: Uint8Array[] = [];
  for (const [k, v] of Object.entries(opts.fields ?? {})) {
    chunks.push(enc(`--${boundary}\r\nContent-Disposition: form-data; name="${k}"\r\n\r\n${v}\r\n`));
  }
  for (const [field, file] of Object.entries(opts.files)) {
    const name = fileNameFor(file).replace(/["\r\n]/g, "");
    const type = file.mimeType || "application/octet-stream";
    chunks.push(enc(`--${boundary}\r\nContent-Disposition: form-data; name="${field}"; filename="${name}"\r\nContent-Type: ${type}\r\n\r\n`));
    chunks.push(await readBytes(file.uri));
    chunks.push(enc("\r\n"));
  }
  chunks.push(enc(`--${boundary}--\r\n`));
  const total = chunks.reduce((n, c) => n + c.length, 0);
  const body = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) { body.set(c, off); off += c.length; }
  return { body, boundary };
}

export async function uploadForm(url: string, opts: UploadOptions): Promise<Response> {
  if (Platform.OS !== "web") {
    const { body, boundary } = await nativeMultipart(opts);
    return expoFetch(url, {
      method: opts.method ?? "POST",
      body: body as any,
      headers: { ...opts.headers, "Content-Type": `multipart/form-data; boundary=${boundary}` },
      signal: opts.signal,
    }) as unknown as Promise<Response>;
  }
  const form = new FormData();
  for (const [k, v] of Object.entries(opts.fields ?? {})) form.append(k, v);
  for (const [field, file] of Object.entries(opts.files)) {
    form.append(field, await toFormDataPart(file), fileNameFor(file));
  }
  return fetch(url, { method: opts.method ?? "POST", body: form, headers: opts.headers, signal: opts.signal });
}
