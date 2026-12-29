export interface Song {
  id: number;
  path: string;
  prefix: string;
  song_id: string;
  track_code: string;
  artist: string;
  title: string;
  duration: number;
  has_vocals: boolean;
  has_harmony: boolean;
  has_gtx: boolean;
  has_lyrics: boolean;
  favorite: boolean;
  play_count: number;
  last_played: string | null;
  added_at: string | null;
}

export interface LibraryStats {
  total: number;
  with_vocals: number;
  with_harmony: number;
  with_gtx: number;
  favorites: number;
  total_duration: number;
}

export interface TrackMeta {
  track_ref: string;
  song_id: number | null;
  artist: string;
  title: string;
  prefix: string;
  catalog_id: string;
  track_code: string;
  duration: number;
  has_cdg: boolean;
  has_music: boolean;
  has_vocals: boolean;
  has_harmony: boolean;
  has_gtx: boolean;
  has_lyrics: boolean;
  favorite: boolean;
  filename: string;
  cdg_size?: number;
  available_stems?: string[];
}

export interface LyricWord {
  text: string;
  start: number;
  end: number;
  singer?: string | null;
}

export interface LyricLine {
  text: string;
  start: number | null;
  end: number | null;
  words: LyricWord[];
}

export interface LyricsPayload {
  has_gtx: boolean;
  duet_mode: boolean;
  look_settings: Record<string, string>;
  lines: LyricLine[];
  plain_text: string;
}

export interface FolderItem {
  path: string;
  exists: boolean;
  name: string;
}

export interface ScanStatus {
  running: boolean;
  scanned: number;
  total: number;
  current_file: string;
  zips_added: number;
  pairs_zipped: number;
  folders: string[];
  error: string | null;
}

export type StageMode = 'cdg' | 'hd';
export type StageFilter = 'smooth' | 'crisp';
export type MixPreset = 'karaoke' | 'guide' | 'full' | 'vocals' | 'custom';
export type SortMode = 'artist' | 'title' | 'code' | 'recent' | 'added' | 'plays' | 'duration';

export interface PlayerSettings {
  auto_zip: boolean;
  stage_filter: StageFilter;
  stage_mode: StageMode;
  ambient_glow: boolean;
  default_preset: MixPreset;
  sync_offset_ms: number;
  autoplay_queue: boolean;
}

export interface QueueItem {
  uid: string;
  song: Song;
  singer: string;
}

export interface StemMeters {
  music: { rms: number; peak: number };
  vocals: { rms: number; peak: number };
  harmony: { rms: number; peak: number };
  master: { rms: number; peak: number; bass: number; spectrum: Float32Array };
}

export interface WaveformData {
  music: Float32Array;
  vocals: Float32Array | null;
}

export type StageBroadcastMessage =
  | { type: 'stage-hello' }
  | { type: 'stage-bye' }
  | {
      type: 'load-track';
      trackRef: string;
      meta: TrackMeta;
      lyrics: LyricsPayload | null;
    }
  | {
      type: 'sync';
      time: number;
      playing: boolean;
      syncOffsetMs: number;
      stageMode: StageMode;
      stageFilter: StageFilter;
      ambientGlow: boolean;
      bassEnergy: number;
      upNext: { title: string; artist: string; singer: string } | null;
    }
  | { type: 'clear-track' };

export function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '00:00';
  const total = Math.floor(seconds);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function formatDurationCompact(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return '0m';
  const mins = Math.round(seconds / 60);
  if (mins < 60) return `${mins}m`;
  const h = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem > 0 ? `${h}h ${rem}m` : `${h}h`;
}
