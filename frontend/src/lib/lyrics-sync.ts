import type { LyricLine } from './types';

/**
 * Shared lyric line resolver used by both the HD Stage and Lyrics Drawer
 * so both views stay 100% locked to the exact same line & timestamp.
 */
export function findActiveLyricIndex(lines: LyricLine[], syncedTime: number): number {
  if (!lines.length) return -1;
  for (let i = 0; i < lines.length; i++) {
    const start = lines[i].start;
    const nextStart = lines[i + 1]?.start ?? (lines[i].end ?? 0) + 4;
    if (start !== null && syncedTime >= start - 0.16 && syncedTime < nextStart - 0.16) {
      return i;
    }
  }
  const firstStart = lines[0]?.start;
  if (firstStart !== null && syncedTime < firstStart - 0.16) {
    return -1;
  }
  return lines.length - 1;
}
