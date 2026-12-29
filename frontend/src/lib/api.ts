import type {
  FolderItem,
  LibraryStats,
  LyricsPayload,
  PlayerSettings,
  ScanStatus,
  Song,
  SortMode,
  TrackMeta,
} from './types';

interface PyWebViewApi {
  pick_folder: () => Promise<{ cancelled: boolean; path?: string }>;
  pick_zip_file: () => Promise<{
    cancelled: boolean;
    track_ref?: string;
    meta?: TrackMeta;
    error?: string;
  }>;
  open_stage_window: () => Promise<{ open: boolean; already_open?: boolean }>;
  close_stage_window: () => Promise<{ open: boolean }>;
  toggle_fullscreen: () => Promise<{ ok: boolean }>;
  toggle_stage_fullscreen: () => Promise<{ ok: boolean }>;
  reveal_song: (songId: number) => Promise<{ ok: boolean; error?: string }>;
  open_external: (url: string) => Promise<{ ok: boolean }>;
}

declare global {
  interface Window {
    pywebview?: {
      api?: PyWebViewApi;
    };
  }
}

export function getDesktopApi(): PyWebViewApi | null {
  return window.pywebview?.api ?? null;
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((data as { error?: string }).error || `Request failed (${res.status})`);
  }
  return data as T;
}

export async function getHealth(): Promise<{
  ok: boolean;
  version: string;
  desktop: boolean;
  stats: LibraryStats;
}> {
  return fetchJson('/api/health');
}

export async function getInitialTrack(): Promise<TrackMeta | null> {
  const res = await fetchJson<{ track: TrackMeta | null }>('/api/initial-track');
  return res.track;
}

export async function getLibrary(params: {
  q?: string;
  sort?: SortMode;
  favorites?: boolean;
  vocals?: boolean;
  recent?: boolean;
  limit?: number;
}): Promise<{ songs: Song[]; count: number; stats: LibraryStats }> {
  const sp = new URLSearchParams();
  if (params.q) sp.set('q', params.q);
  if (params.sort) sp.set('sort', params.sort);
  if (params.favorites) sp.set('favorites', '1');
  if (params.vocals) sp.set('vocals', '1');
  if (params.recent) sp.set('recent', '1');
  if (params.limit) sp.set('limit', String(params.limit));
  return fetchJson(`/api/library?${sp.toString()}`);
}

export async function toggleFavorite(songId: number): Promise<Song> {
  const res = await fetchJson<{ song: Song }>(`/api/songs/${songId}/favorite`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });
  return res.song;
}

export async function recordPlay(songId: number): Promise<Song> {
  const res = await fetchJson<{ song: Song }>(`/api/songs/${songId}/played`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });
  return res.song;
}

export async function getTrackMeta(trackRef: string): Promise<TrackMeta> {
  return fetchJson(`/api/tracks/${encodeURIComponent(trackRef)}/meta`);
}

export async function getTrackCdg(trackRef: string): Promise<Uint8Array> {
  const res = await fetch(`/api/tracks/${encodeURIComponent(trackRef)}/cdg`);
  if (!res.ok) throw new Error(`Failed to fetch CD+G (${res.status})`);
  return new Uint8Array(await res.arrayBuffer());
}

export async function getTrackLyrics(trackRef: string): Promise<LyricsPayload> {
  return fetchJson(`/api/tracks/${encodeURIComponent(trackRef)}/lyrics`);
}

export function getStemAudioUrl(trackRef: string, stem: 'music' | 'vocals' | 'harmony'): string {
  return `/api/tracks/${encodeURIComponent(trackRef)}/audio/${stem}`;
}

export async function uploadZipFile(file: File): Promise<{ track_ref: string; meta: TrackMeta }> {
  const buf = await file.arrayBuffer();
  const res = await fetchJson<{ ok: boolean; track_ref: string; meta: TrackMeta }>(
    '/api/open-upload',
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/octet-stream',
        'X-Filename': encodeURIComponent(file.name),
      },
      body: buf,
    }
  );
  return { track_ref: res.track_ref, meta: res.meta };
}

export async function getFolders(): Promise<FolderItem[]> {
  const res = await fetchJson<{ folders: FolderItem[] }>('/api/folders');
  return res.folders;
}

export async function addFolder(path: string, scan = true): Promise<{ added: boolean; path: string; scan: ScanStatus | null }> {
  return fetchJson('/api/folders', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path, scan }),
  });
}

export async function removeFolder(path: string): Promise<{ removed: boolean }> {
  return fetchJson('/api/folders', {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path }),
  });
}

export async function triggerScan(folder?: string, moveToProcessed?: boolean): Promise<ScanStatus> {
  return fetchJson('/api/library/scan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ...(folder ? { folder } : {}),
      ...(moveToProcessed !== undefined ? { move_to_processed: moveToProcessed } : {}),
    }),
  });
}

export async function getScanStatus(): Promise<ScanStatus> {
  return fetchJson('/api/library/scan/status');
}

export async function cleanMissing(): Promise<{ removed: number; stats: LibraryStats }> {
  return fetchJson('/api/library/clean', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });
}

export async function getSettings(): Promise<PlayerSettings> {
  const res = await fetchJson<{ settings: PlayerSettings }>('/api/settings');
  return res.settings;
}

export async function saveSettings(patch: Partial<PlayerSettings>): Promise<PlayerSettings> {
  const res = await fetchJson<{ settings: PlayerSettings }>('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  return res.settings;
}
