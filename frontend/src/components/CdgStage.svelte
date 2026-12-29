<script lang="ts">
  import Icon from './Icon.svelte';
  import { CDG_HEIGHT, CDG_WIDTH, CdgDecoder } from '../lib/cdg-decoder';
  import { findActiveLyricIndex } from '../lib/lyrics-sync';
  import type {
    LyricsPayload,
    StageFilter,
    StageMode,
    TrackMeta,
  } from '../lib/types';

  interface Props {
    track: TrackMeta | null;
    decoder: CdgDecoder | null;
    lyrics: LyricsPayload | null;
    currentTime: number;
    duration: number;
    syncOffsetMs: number;
    playing: boolean;
    loading: boolean;
    stageMode: StageMode;
    stageFilter: StageFilter;
    ambientGlow: boolean;
    bassEnergy: number;
    spectrum: Float32Array;
    stagePopupOpen: boolean;
    hasLibraryTracks: boolean;
    upNext: { title: string; artist: string; singer: string } | null;
    isPopupWindow?: boolean;
    onTogglePlay?: () => void;
    onToggleFullscreen?: () => void;
    onOpenZip?: () => void;
    onAddFolder?: () => void;
    onPlayFirst?: () => void;
  }

  let {
    track,
    decoder,
    lyrics,
    currentTime,
    duration,
    syncOffsetMs,
    playing,
    loading,
    stageMode,
    stageFilter,
    ambientGlow,
    bassEnergy,
    spectrum,
    stagePopupOpen,
    hasLibraryTracks,
    upNext,
    isPopupWindow = false,
    onTogglePlay,
    onToggleFullscreen,
    onOpenZip,
    onAddFolder,
    onPlayFirst,
  }: Props = $props();

  let cdgCanvas = $state<HTMLCanvasElement | null>(null);
  let specCanvas = $state<HTMLCanvasElement | null>(null);
  let imageData: ImageData | null = null;
  let lastDecoderRef: CdgDecoder | null = null;

  let syncedTime = $derived(Math.max(0, currentTime + syncOffsetMs / 1000));
  let showHdLyrics = $derived(stageMode === 'hd' && Boolean(lyrics?.has_gtx && lyrics.lines.length > 0));

  // Render CD+G frame whenever time or decoder updates
  $effect(() => {
    const canvas = cdgCanvas;
    const dec = decoder;
    const t = syncedTime;
    if (!canvas || !dec || showHdLyrics) return;

    const ctx = canvas.getContext('2d', { alpha: false });
    if (!ctx) return;

    if (!imageData) {
      imageData = ctx.createImageData(CDG_WIDTH, CDG_HEIGHT);
    }

    const forceDraw = lastDecoderRef !== dec;
    lastDecoderRef = dec;

    const { rgba, changed } = dec.renderToRgba(t);
    if (changed || forceDraw) {
      imageData.data.set(rgba);
      ctx.putImageData(imageData, 0, 0);
    }
  });

  // Subtle live bottom spectrum ribbon in HD Lyrics mode
  $effect(() => {
    const canvas = specCanvas;
    const spec = spectrum;
    if (!canvas || !showHdLyrics) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const bars = 32;
    const gap = 4;
    const barW = (w - gap * (bars - 1)) / bars;
    for (let i = 0; i < bars; i++) {
      const v = Math.min(1, spec[i] ?? 0);
      const bh = Math.max(2, v * (h - 2));
      const x = i * (barW + gap);
      const grad = ctx.createLinearGradient(0, h - bh, 0, h);
      grad.addColorStop(0, i % 3 === 0 ? 'rgba(56, 228, 255, 0.72)' : 'rgba(34, 240, 137, 0.72)');
      grad.addColorStop(1, 'rgba(34, 240, 137, 0.12)');
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.roundRect(x, h - bh, barW, bh, 2);
      ctx.fill();
    }
  });

  // Compute active line index + countdown for HD Lyrics mode using shared resolver
  let hdState = $derived.by(() => {
    if (!lyrics || !lyrics.lines.length) {
      return { activeIdx: -1, prevLine: null, activeLine: null, nextLine: null, countdown: 0, isIntro: true };
    }
    const lines = lyrics.lines;
    const t = syncedTime;
    const firstStart = lines[0]?.start ?? 0;
    const activeIdx = findActiveLyricIndex(lines, t);

    if (activeIdx === -1) {
      const remaining = firstStart - t;
      const countdown = remaining <= 4.0 && remaining > 0 ? Math.ceil(remaining) : 0;
      return {
        activeIdx: -1,
        prevLine: null,
        activeLine: null,
        nextLine: lines[0] ?? null,
        countdown,
        isIntro: true,
      };
    }

    return {
      activeIdx,
      prevLine: activeIdx > 0 ? lines[activeIdx - 1] : null,
      activeLine: lines[activeIdx],
      nextLine: activeIdx + 1 < lines.length ? lines[activeIdx + 1] : null,
      countdown: 0,
      isIntro: false,
    };
  });

  function wordFillPercent(start: number, end: number, t: number): number {
    if (t <= start) return 0;
    if (t >= end || end <= start) return 100;
    return Math.round(((t - start) / (end - start)) * 100);
  }

  let showUpNextBanner = $derived(
    Boolean(upNext && track && duration > 20 && currentTime > duration - 14 && currentTime < duration)
  );

  let glowOpacity = $derived(ambientGlow && track ? 0.28 + Math.min(0.45, bassEnergy * 0.65) : 0);
  let glowScale = $derived(ambientGlow && track ? 1 + Math.min(0.08, bassEnergy * 0.12) : 1);
</script>

<section
  class={['stage-well', isPopupWindow && 'popup']}
  aria-label="Karaoke Stage"
>
  {#if ambientGlow && track}
    <div
      class="ambient-aura"
      style="opacity: {glowOpacity}; transform: scale({glowScale});"
      aria-hidden="true"
    ></div>
  {/if}

  {#if !track}
    <div class="idle-frame">
      <span class="corner tl" aria-hidden="true"></span>
      <span class="corner tr" aria-hidden="true"></span>
      <span class="corner bl" aria-hidden="true"></span>
      <span class="corner br" aria-hidden="true"></span>

      <div class="idle-stage">
        <div class="idle-emblem">
          <img src="/icon-512.png" alt="GhostTrax Player" class="idle-logo" />
        </div>

        {#if isPopupWindow}
          <h1 class="idle-title">GhostTrax Stage</h1>
          <p class="idle-copy">
            Connected to console · waiting for the next track to start.
          </p>
          <div class="idle-specs mono">
            <span>Double-click or press F for Fullscreen</span>
          </div>
        {:else}
          <h1 class="idle-title">Ready for the stage</h1>
          <p class="idle-copy">
            Drop any MP3+CDG or GhostTrax <code class="mono">.zip</code> anywhere in this window, or choose a track from your library.
          </p>
          <div class="idle-actions">
            {#if hasLibraryTracks && onPlayFirst}
              <button class="btn-primary" onclick={onPlayFirst}>
                <Icon name="play" size={14} />
                <span>Play First Track</span>
              </button>
            {/if}
            {#if onOpenZip}
              <button class="btn-surface" onclick={onOpenZip}>
                <Icon name="upload" size={14} />
                <span>Open .zip</span>
              </button>
            {/if}
            {#if onAddFolder}
              <button class="btn-surface" onclick={onAddFolder}>
                <Icon name="folder-plus" size={14} />
                <span>Add Folder</span>
              </button>
            {/if}
          </div>
          <div class="idle-specs mono">
            <span>300×216 Redbook CD+G</span>
            <span>·</span>
            <span>Sample-Locked Multi-Stem Audio</span>
            <span>·</span>
            <span>Real-Time Key Shift</span>
          </div>
        {/if}
      </div>
    </div>
  {:else}
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class={['monitor-bezel', showHdLyrics && 'hd']}
      onclick={() => onTogglePlay?.()}
      ondblclick={() => onToggleFullscreen?.()}
      title={isPopupWindow ? 'Double-click for fullscreen' : 'Click to play/pause · Double-click for fullscreen'}
    >
      {#if showHdLyrics}
        <div class="hd-stage">
          <div class="hd-top-meta">
            <span class="hd-code mono">{track.track_code || 'HD'}</span>
            <span class="hd-song">{track.title}</span>
            <span class="hd-sep">·</span>
            <span class="hd-artist">{track.artist}</span>
          </div>

          <div class="hd-center">
            {#if hdState.isIntro}
              <div class="hd-intro-card">
                <div class="hd-intro-artist">{track.artist}</div>
                <div class="hd-intro-title">{track.title}</div>
                {#if hdState.countdown > 0}
                  <div class="countdown-dots" aria-label="Vocals starting in {hdState.countdown}">
                    {#each [4, 3, 2, 1] as beat}
                      <span class={['c-dot', hdState.countdown <= beat && 'lit']}></span>
                    {/each}
                  </div>
                {:else if hdState.nextLine}
                  <div class="hd-intro-cue">Next: {hdState.nextLine.text}</div>
                {/if}
              </div>
            {:else}
              <div class="hd-line prev">
                {hdState.prevLine?.text ?? ''}
              </div>

              <div class="hd-line current">
                {#if hdState.activeLine}
                  {#each hdState.activeLine.words as word, wIdx}
                    <span
                      class="hd-word"
                      style="--fill: {wordFillPercent(word.start, word.end, syncedTime)}%"
                    >{word.text}</span>{#if wIdx < hdState.activeLine.words.length - 1}{' '}{/if}
                  {/each}
                {/if}
              </div>

              <div class="hd-line next">
                {hdState.nextLine?.text ?? ''}
              </div>
            {/if}
          </div>

          <canvas
            bind:this={specCanvas}
            width="640"
            height="42"
            class="hd-spectrum"
            aria-hidden="true"
          ></canvas>
        </div>
      {:else}
        <canvas
          bind:this={cdgCanvas}
          width={CDG_WIDTH}
          height={CDG_HEIGHT}
          class={['cdg-canvas', stageFilter === 'crisp' && 'crisp']}
        ></canvas>
      {/if}

      {#if loading}
        <div class="stage-overlay">
          <div class="spinner"></div>
          <span>Loading stems &amp; CD+G…</span>
        </div>
      {:else if !playing && currentTime === 0 && !isPopupWindow}
        <div class="play-hint">
          <Icon name="play" size={24} />
        </div>
      {/if}

      {#if stagePopupOpen && !isPopupWindow}
        <div class="popup-badge">
          <span class="p-dot"></span>
          <span>Stage Window Live</span>
        </div>
      {/if}

      {#if showUpNextBanner && upNext}
        <div class="up-next-banner">
          <span class="un-label mono">UP NEXT</span>
          <span class="un-song">{upNext.title} — {upNext.artist}</span>
          {#if upNext.singer}
            <span class="un-singer">Singer: {upNext.singer}</span>
          {/if}
        </div>
      {/if}
    </div>
  {/if}
</section>

<style>
  .stage-well {
    position: relative;
    flex: 1;
    min-height: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px 20px;
    background: radial-gradient(circle at 50% 42%, #101522 0%, var(--bg-void) 76%);
    overflow: hidden;
  }

  .stage-well.popup {
    padding: 12px;
    background: #040508;
  }

  .ambient-aura {
    position: absolute;
    width: 74%;
    height: 76%;
    border-radius: 50%;
    background: radial-gradient(
      ellipse at center,
      rgba(34, 240, 137, 0.28) 0%,
      rgba(56, 228, 255, 0.16) 44%,
      transparent 72%
    );
    filter: blur(54px);
    pointer-events: none;
    transition: opacity 90ms linear, transform 90ms linear;
  }

  .monitor-bezel {
    position: relative;
    z-index: 1;
    height: 100%;
    max-width: 100%;
    aspect-ratio: 300 / 216;
    border-radius: var(--radius-xl);
    background: #000000;
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow:
      0 26px 68px -16px rgba(0, 0, 0, 0.9),
      0 0 0 1px rgba(0, 0, 0, 0.95),
      inset 0 1px 0 rgba(255, 255, 255, 0.09);
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }

  .monitor-bezel.hd {
    aspect-ratio: 16 / 10;
    width: min(100%, 960px);
    height: auto;
    max-height: 100%;
    background: radial-gradient(circle at 50% 28%, #111829 0%, #070910 86%);
  }

  .stage-well.popup .monitor-bezel {
    width: 100%;
    height: 100%;
    aspect-ratio: auto;
    border-radius: 8px;
    border-color: rgba(255, 255, 255, 0.06);
  }

  .cdg-canvas {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
    image-rendering: auto;
  }

  .cdg-canvas.crisp {
    image-rendering: pixelated;
    image-rendering: crisp-edges;
  }

  /* HD Vector Lyrics Stage */
  .hd-stage {
    width: 100%;
    height: 100%;
    padding: 22px 34px 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    text-align: center;
  }

  .hd-top-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12.5px;
    color: var(--text-secondary);
    opacity: 0.88;
  }

  .hd-code {
    font-size: 11px;
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--accent-cyan-soft);
    color: var(--accent-cyan);
    font-weight: 600;
  }

  .hd-song {
    color: var(--text-primary);
    font-weight: 600;
  }

  .hd-sep {
    color: var(--text-muted);
  }

  .hd-center {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 18px;
    width: 100%;
    max-width: 780px;
  }

  .hd-intro-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }

  .hd-intro-artist {
    font-family: var(--font-display);
    font-size: clamp(16px, 2.2vw, 22px);
    color: var(--accent-cyan);
    font-weight: 500;
  }

  .hd-intro-title {
    font-family: var(--font-display);
    font-size: clamp(26px, 3.8vw, 44px);
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--text-primary);
    line-height: 1.15;
  }

  .hd-intro-cue {
    margin-top: 8px;
    font-size: 15px;
    color: var(--text-secondary);
  }

  .countdown-dots {
    display: flex;
    gap: 12px;
    margin-top: 12px;
  }

  .c-dot {
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.18);
    transition: background-color 120ms var(--ease-out),
      transform 120ms var(--ease-out),
      box-shadow 120ms var(--ease-out);
  }

  .c-dot.lit {
    background: var(--accent-mint);
    border-color: var(--accent-mint);
    box-shadow: 0 0 14px var(--accent-mint);
    transform: scale(1.15);
  }

  .hd-line {
    font-family: var(--font-display);
    line-height: 1.25;
    min-height: 1.3em;
    max-width: 100%;
  }

  .hd-line.prev {
    font-size: clamp(15px, 1.9vw, 21px);
    color: rgba(154, 166, 190, 0.42);
    font-weight: 500;
  }

  .hd-line.current {
    font-size: clamp(24px, 3.2vw, 38px);
    font-weight: 700;
    letter-spacing: -0.015em;
    color: rgba(241, 245, 252, 0.88);
    text-shadow: 0 4px 20px rgba(0, 0, 0, 0.65);
  }

  .hd-line.next {
    font-size: clamp(17px, 2.1vw, 23px);
    color: rgba(154, 166, 190, 0.72);
    font-weight: 500;
  }

  .hd-word {
    display: inline;
    background: linear-gradient(
      90deg,
      var(--accent-mint) 0%,
      var(--accent-mint) var(--fill),
      rgba(241, 245, 252, 0.92) var(--fill),
      rgba(241, 245, 252, 0.92) 100%
    );
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }

  .hd-spectrum {
    width: 100%;
    max-width: 560px;
    height: 36px;
    opacity: 0.75;
    pointer-events: none;
  }

  .stage-overlay {
    position: absolute;
    inset: 0;
    background: rgba(6, 7, 11, 0.78);
    backdrop-filter: blur(6px);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    color: var(--text-primary);
    font-size: 13.5px;
    font-weight: 500;
  }

  .spinner {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 2.5px solid rgba(255, 255, 255, 0.14);
    border-top-color: var(--accent-mint);
    animation: spin 0.75s linear infinite;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  .play-hint {
    position: absolute;
    width: 64px;
    height: 64px;
    border-radius: 50%;
    background: rgba(11, 13, 19, 0.78);
    border: 1px solid var(--accent-mint-border);
    box-shadow: 0 0 28px var(--accent-mint-glow);
    color: var(--accent-mint);
    display: flex;
    align-items: center;
    justify-content: center;
    padding-left: 3px;
    pointer-events: none;
  }

  .popup-badge {
    position: absolute;
    top: 12px;
    right: 12px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: var(--radius-pill);
    background: rgba(11, 13, 19, 0.82);
    border: 1px solid var(--accent-magenta-border);
    color: var(--accent-magenta);
    font-size: 11.5px;
    font-weight: 600;
    pointer-events: none;
  }

  .p-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent-magenta);
    box-shadow: 0 0 8px var(--accent-magenta);
  }

  .up-next-banner {
    position: absolute;
    bottom: 14px;
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 7px 14px;
    border-radius: var(--radius-pill);
    background: rgba(11, 13, 19, 0.88);
    border: 1px solid var(--accent-magenta-border);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.65);
    white-space: nowrap;
    max-width: 90%;
    pointer-events: none;
  }

  .un-label {
    font-size: 10px;
    font-weight: 700;
    color: var(--accent-magenta);
    background: var(--accent-magenta-soft);
    padding: 2px 6px;
    border-radius: 4px;
  }

  .un-song {
    font-size: 12.5px;
    font-weight: 600;
    color: var(--text-primary);
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .un-singer {
    font-size: 12px;
    color: var(--accent-cyan);
    font-weight: 500;
  }

  /* Recessed Studio Frame for Idle State */
  .idle-frame {
    position: relative;
    z-index: 1;
    width: min(100%, 740px);
    height: min(100%, 460px);
    border-radius: var(--radius-xl);
    background: radial-gradient(circle at 50% 34%, rgba(34, 240, 137, 0.055), rgba(8, 10, 16, 0.65) 68%);
    border: 1px solid var(--border-subtle);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.045);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }

  .corner {
    position: absolute;
    width: 14px;
    height: 14px;
    border-color: rgba(34, 240, 137, 0.28);
    border-style: solid;
    pointer-events: none;
  }

  .corner.tl {
    top: 12px;
    left: 12px;
    border-width: 1.5px 0 0 1.5px;
    border-top-left-radius: 4px;
  }

  .corner.tr {
    top: 12px;
    right: 12px;
    border-width: 1.5px 1.5px 0 0;
    border-top-right-radius: 4px;
  }

  .corner.bl {
    bottom: 12px;
    left: 12px;
    border-width: 0 0 1.5px 1.5px;
    border-bottom-left-radius: 4px;
  }

  .corner.br {
    bottom: 12px;
    right: 12px;
    border-width: 0 1.5px 1.5px 0;
    border-bottom-right-radius: 4px;
  }

  .idle-stage {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    max-width: 520px;
  }

  .idle-emblem {
    width: 82px;
    height: 82px;
    border-radius: 20px;
    padding: 6px;
    background: linear-gradient(145deg, #171d2c, #0c0f17);
    border: 1px solid rgba(255, 255, 255, 0.12);
    box-shadow:
      0 20px 44px -10px rgba(0, 0, 0, 0.85),
      0 0 42px -12px rgba(34, 240, 137, 0.28);
    margin-bottom: 18px;
  }

  .idle-logo {
    width: 100%;
    height: 100%;
    border-radius: 14px;
    object-fit: cover;
    display: block;
  }

  .idle-title {
    margin: 0 0 8px;
    font-family: var(--font-display);
    font-size: 25px;
    font-weight: 700;
    letter-spacing: -0.025em;
    color: var(--text-primary);
  }

  .idle-copy {
    margin: 0 0 22px;
    font-size: 13.5px;
    color: var(--text-secondary);
    line-height: 1.55;
    max-width: 420px;
  }

  .idle-copy code {
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--bg-surface);
    color: var(--accent-mint);
    font-size: 12px;
  }

  .idle-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 10px;
    margin-bottom: 20px;
  }

  .idle-specs {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
    font-size: 11px;
    color: var(--text-muted);
  }
</style>
