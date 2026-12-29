/**
 * Redbook CD+G (Compact Disc + Graphics) 60fps decoder for HTML5 Canvas.
 *
 * Matches GhostTrax's Python `cdg_player_lib.py` / OpenKJ specification bit-for-bit:
 *   - 24-byte packets, 300 packets/second
 *   - 300x216 indexed 16-color screen (50 cols x 18 rows of 6x12 tiles)
 *   - 12px top/bottom & 6px left/right border frame
 *   - Checkpoints every 1500 packets (5 seconds) for 0ms instant seeking
 *   - Zero per-frame allocations when writing into RGBA Uint8ClampedArray
 */

export const PACKET_SIZE = 24;
export const TILE_WIDTH = 6;
export const TILE_HEIGHT = 12;
export const SCREEN_TILE_COLS = 50;
export const SCREEN_TILE_ROWS = 18;
export const CDG_WIDTH = SCREEN_TILE_COLS * TILE_WIDTH; // 300
export const CDG_HEIGHT = SCREEN_TILE_ROWS * TILE_HEIGHT; // 216
export const PACKETS_PER_SECOND = 300;
const CHECKPOINT_INTERVAL = 1500; // every 5 seconds
const TILE_MASKS = [0x20, 0x10, 0x08, 0x04, 0x02, 0x01] as const;

interface CdgCheckpoint {
  currentIdx: number;
  screen: Uint8Array;
  palette: Uint8Array; // 16 * 3 RGB
  borderColorIdx: number;
  hOffset: number;
  vOffset: number;
  lastCmdWasMemPreset: boolean;
}

const DEFAULT_PALETTE = new Uint8Array([
  0, 0, 0,
  255, 255, 255,
  0, 0, 255,
  128, 128, 128,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
]);

export class CdgDecoder {
  readonly data: Uint8Array;
  readonly numPackets: number;
  readonly duration: number;

  private currentIdx = -1;
  private screen = new Uint8Array(CDG_WIDTH * CDG_HEIGHT);
  private palette = new Uint8Array(16 * 3);
  private borderColorIdx = 0;
  private hOffset = 0;
  private vOffset = 0;
  private lastCmdWasMemPreset = false;
  private checkpoints = new Map<number, CdgCheckpoint>();
  private rgbaBuffer = new Uint8ClampedArray(CDG_WIDTH * CDG_HEIGHT * 4);
  private dirty = true;

  constructor(data: Uint8Array) {
    this.data = data;
    this.numPackets = Math.floor(data.length / PACKET_SIZE);
    this.duration = this.numPackets / PACKETS_PER_SECOND;
    this.resetState();
  }

  private resetState(): void {
    this.currentIdx = -1;
    this.screen.fill(0);
    this.palette.set(DEFAULT_PALETTE);
    this.borderColorIdx = 0;
    this.hOffset = 0;
    this.vOffset = 0;
    this.lastCmdWasMemPreset = false;
    this.dirty = true;
  }

  private saveCheckpoint(): CdgCheckpoint {
    return {
      currentIdx: this.currentIdx,
      screen: new Uint8Array(this.screen),
      palette: new Uint8Array(this.palette),
      borderColorIdx: this.borderColorIdx,
      hOffset: this.hOffset,
      vOffset: this.vOffset,
      lastCmdWasMemPreset: this.lastCmdWasMemPreset,
    };
  }

  private loadCheckpoint(cp: CdgCheckpoint): void {
    this.currentIdx = cp.currentIdx;
    this.screen.set(cp.screen);
    this.palette.set(cp.palette);
    this.borderColorIdx = cp.borderColorIdx;
    this.hOffset = cp.hOffset;
    this.vOffset = cp.vOffset;
    this.lastCmdWasMemPreset = cp.lastCmdWasMemPreset;
    this.dirty = true;
  }

  private decodeColor(low: number, high: number, outIndex: number): void {
    let red = 0;
    if (low & 0x20) red += 8;
    if (low & 0x10) red += 4;
    if (low & 0x08) red += 2;
    if (low & 0x04) red += 1;

    let green = 0;
    if (low & 0x02) green += 8;
    if (low & 0x01) green += 4;
    if (high & 0x20) green += 2;
    if (high & 0x10) green += 1;

    let blue = 0;
    if (high & 0x08) blue += 8;
    if (high & 0x04) blue += 4;
    if (high & 0x02) blue += 2;
    if (high & 0x01) blue += 1;

    const p = outIndex * 3;
    this.palette[p] = red * 17;
    this.palette[p + 1] = green * 17;
    this.palette[p + 2] = blue * 17;
  }

  private applyTile(off: number, xor: boolean): void {
    const color0 = this.data[off + 4] & 0x0f;
    const color1 = this.data[off + 5] & 0x0f;
    const tileRow = this.data[off + 6] & 0x1f;
    const tileCol = this.data[off + 7] & 0x3f;

    if (tileRow >= SCREEN_TILE_ROWS || tileCol >= SCREEN_TILE_COLS) return;

    const baseX = tileCol * TILE_WIDTH;
    const baseY = tileRow * TILE_HEIGHT;

    for (let row = 0; row < TILE_HEIGHT; row++) {
      const byte = this.data[off + 8 + row];
      const rowStart = (baseY + row) * CDG_WIDTH + baseX;
      for (let col = 0; col < TILE_WIDTH; col++) {
        const c = byte & TILE_MASKS[col] ? color1 : color0;
        if (xor) {
          this.screen[rowStart + col] ^= c;
        } else {
          this.screen[rowStart + col] = c;
        }
      }
    }
  }

  private applyBorder(color: number): void {
    // Top 12 rows & bottom 12 rows
    this.screen.fill(color, 0, 12 * CDG_WIDTH);
    this.screen.fill(color, (CDG_HEIGHT - 12) * CDG_WIDTH, CDG_HEIGHT * CDG_WIDTH);
    // Left 6 cols & right 6 cols of active rows
    for (let y = 12; y < CDG_HEIGHT - 12; y++) {
      const start = y * CDG_WIDTH;
      this.screen.fill(color, start, start + 6);
      this.screen.fill(color, start + CDG_WIDTH - 6, start + CDG_WIDTH);
    }
  }

  private applyScroll(off: number, copy: boolean): void {
    const color = this.data[off + 4] & 0x0f;
    const hScroll = this.data[off + 5] & 0x3f;
    const vScroll = this.data[off + 6] & 0x3f;
    const hCmd = (hScroll & 0x30) >> 4;
    const hOffset = hScroll & 0x07;
    const vCmd = (vScroll & 0x30) >> 4;
    const vOffset = vScroll & 0x0f;

    if (hCmd === 2) {
      // shift left 6px
      const tmp = new Uint8Array(6);
      for (let y = 0; y < CDG_HEIGHT; y++) {
        const rowOff = y * CDG_WIDTH;
        if (copy) tmp.set(this.screen.subarray(rowOff, rowOff + 6));
        this.screen.copyWithin(rowOff, rowOff + 6, rowOff + CDG_WIDTH);
        if (copy) {
          this.screen.set(tmp, rowOff + CDG_WIDTH - 6);
        } else {
          this.screen.fill(color, rowOff + CDG_WIDTH - 6, rowOff + CDG_WIDTH);
        }
      }
    } else if (hCmd === 1) {
      // shift right 6px
      const tmp = new Uint8Array(6);
      for (let y = 0; y < CDG_HEIGHT; y++) {
        const rowOff = y * CDG_WIDTH;
        if (copy) tmp.set(this.screen.subarray(rowOff + CDG_WIDTH - 6, rowOff + CDG_WIDTH));
        this.screen.copyWithin(rowOff + 6, rowOff, rowOff + CDG_WIDTH - 6);
        if (copy) {
          this.screen.set(tmp, rowOff);
        } else {
          this.screen.fill(color, rowOff, rowOff + 6);
        }
      }
    }

    const twelveRows = 12 * CDG_WIDTH;
    if (vCmd === 2) {
      // shift up 12px
      const tmp = copy ? new Uint8Array(this.screen.subarray(0, twelveRows)) : null;
      this.screen.copyWithin(0, twelveRows, CDG_HEIGHT * CDG_WIDTH);
      if (tmp) {
        this.screen.set(tmp, (CDG_HEIGHT - 12) * CDG_WIDTH);
      } else {
        this.screen.fill(color, (CDG_HEIGHT - 12) * CDG_WIDTH);
      }
    } else if (vCmd === 1) {
      // shift down 12px
      const tmp = copy ? new Uint8Array(this.screen.subarray((CDG_HEIGHT - 12) * CDG_WIDTH)) : null;
      this.screen.copyWithin(twelveRows, 0, (CDG_HEIGHT - 12) * CDG_WIDTH);
      if (tmp) {
        this.screen.set(tmp, 0);
      } else {
        this.screen.fill(color, 0, twelveRows);
      }
    }

    this.hOffset = Math.min(hOffset, 5);
    this.vOffset = Math.min(vOffset, 11);
  }

  private findBestCheckpoint(minExclusive: number, maxInclusive: number): CdgCheckpoint | null {
    let bestKey = -1;
    for (const k of this.checkpoints.keys()) {
      if (k > minExclusive && k <= maxInclusive && k > bestKey) {
        bestKey = k;
      }
    }
    return bestKey !== -1 ? (this.checkpoints.get(bestKey) ?? null) : null;
  }

  /** Advance or rewind decoder state to `targetIdx` (0-based packet index). Returns true if visual state changed. */
  seekToPacket(targetIdx: number): boolean {
    if (this.numPackets === 0) return false;
    const clamped = Math.max(0, Math.min(targetIdx, this.numPackets - 1));
    if (clamped === this.currentIdx && !this.dirty) return false;

    if (clamped < this.currentIdx) {
      const cp = this.findBestCheckpoint(-1, clamped);
      if (cp) {
        this.loadCheckpoint(cp);
      } else {
        this.resetState();
      }
    } else {
      const cp = this.findBestCheckpoint(this.currentIdx, clamped);
      if (cp) {
        this.loadCheckpoint(cp);
      }
    }

    let changed = this.dirty;
    for (let idx = this.currentIdx + 1; idx <= clamped; idx++) {
      const off = idx * PACKET_SIZE;
      const cmd = this.data[off] & 0x3f;
      if (cmd === 9) {
        const instruction = this.data[off + 1] & 0x3f;
        switch (instruction) {
          case 1: {
            // Memory preset
            const color = this.data[off + 4] & 0x0f;
            const repeat = this.data[off + 5] & 0x0f;
            if (!(this.lastCmdWasMemPreset && repeat)) {
              this.screen.fill(color);
              changed = true;
            }
            this.lastCmdWasMemPreset = true;
            break;
          }
          case 2: {
            // Border preset
            this.borderColorIdx = this.data[off + 4] & 0x0f;
            this.applyBorder(this.borderColorIdx);
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 6: {
            // Tile block normal
            this.applyTile(off, false);
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 38: {
            // Tile block XOR
            this.applyTile(off, true);
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 20: {
            // Scroll preset
            this.applyScroll(off, false);
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 24: {
            // Scroll copy
            this.applyScroll(off, true);
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 30: {
            // Load color table low (0-7)
            for (let i = 0; i < 8; i++) {
              this.decodeColor(this.data[off + 4 + i * 2], this.data[off + 5 + i * 2], i);
            }
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          case 31: {
            // Load color table high (8-15)
            for (let i = 0; i < 8; i++) {
              this.decodeColor(this.data[off + 4 + i * 2], this.data[off + 5 + i * 2], i + 8);
            }
            this.lastCmdWasMemPreset = false;
            changed = true;
            break;
          }
          default: {
            this.lastCmdWasMemPreset = false;
            break;
          }
        }
      }

      if (idx > 0 && idx % CHECKPOINT_INTERVAL === 0 && !this.checkpoints.has(idx)) {
        this.currentIdx = idx;
        this.checkpoints.set(idx, this.saveCheckpoint());
      }
    }

    this.currentIdx = clamped;
    this.dirty = changed;
    return changed;
  }

  /** Render current decoded state into the reusable 300x216x4 RGBA buffer. */
  renderToRgba(timeSeconds: number): { rgba: Uint8ClampedArray; changed: boolean } {
    const packetIdx = Math.max(0, Math.floor(timeSeconds * PACKETS_PER_SECOND));
    const changed = this.seekToPacket(packetIdx);
    if (!changed) {
      return { rgba: this.rgbaBuffer, changed: false };
    }

    const out = this.rgbaBuffer;
    const pal = this.palette;
    const borderP = this.borderColorIdx * 3;
    const bR = pal[borderP];
    const bG = pal[borderP + 1];
    const bB = pal[borderP + 2];

    const hOff = this.hOffset;
    const vOff = this.vOffset;

    let dst = 0;
    for (let y = 0; y < CDG_HEIGHT; y++) {
      if (y < 12 || y >= CDG_HEIGHT - 12) {
        for (let x = 0; x < CDG_WIDTH; x++) {
          out[dst] = bR;
          out[dst + 1] = bG;
          out[dst + 2] = bB;
          out[dst + 3] = 255;
          dst += 4;
        }
      } else {
        const srcRow = Math.min(CDG_HEIGHT - 1, y + vOff) * CDG_WIDTH;
        // Left 6px border
        for (let x = 0; x < 6; x++) {
          out[dst] = bR;
          out[dst + 1] = bG;
          out[dst + 2] = bB;
          out[dst + 3] = 255;
          dst += 4;
        }
        // Active 288px window
        for (let x = 6; x < 294; x++) {
          const ci = this.screen[srcRow + x + hOff] * 3;
          out[dst] = pal[ci];
          out[dst + 1] = pal[ci + 1];
          out[dst + 2] = pal[ci + 2];
          out[dst + 3] = 255;
          dst += 4;
        }
        // Right 6px border
        for (let x = 294; x < CDG_WIDTH; x++) {
          out[dst] = bR;
          out[dst + 1] = bG;
          out[dst + 2] = bB;
          out[dst + 3] = 255;
          dst += 4;
        }
      }
    }

    this.dirty = false;
    return { rgba: out, changed: true };
  }
}
