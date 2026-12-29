<script lang="ts">
  import { formatTime, type WaveformData } from '../lib/types';

  interface Props {
    currentTime: number;
    duration: number;
    waveform: WaveformData | null;
    disabled: boolean;
    showVocalTrace: boolean;
    onSeek: (seconds: number) => void;
  }

  let {
    currentTime,
    duration,
    waveform,
    disabled,
    showVocalTrace,
    onSeek,
  }: Props = $props();

  let wrapEl = $state<HTMLDivElement | null>(null);
  let canvasEl = $state<HTMLCanvasElement | null>(null);
  let canvasW = $state(600);
  let hovering = $state(false);
  let hoverRatio = $state(0);
  let dragging = $state(false);
  let showRemaining = $state(false);

  let progress = $derived(duration > 0 ? Math.max(0, Math.min(1, currentTime / duration)) : 0);

  $effect(() => {
    const el = wrapEl;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      for (const e of entries) {
        canvasW = Math.max(120, Math.floor(e.contentRect.width));
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  });

  // Draw crisp dual-layer hardware waveform (Backing Mint + optional Vocal Cyan activity trace)
  $effect(() => {
    const canvas = canvasEl;
    const w = canvasW;
    const wf = waveform;
    const prog = progress;
    const hov = hovering ? hoverRatio : -1;
    const vocalOn = showVocalTrace;
    if (!canvas) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const h = 44;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);

    // Subtle baseline hairline
    const midY = h * 0.54;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.06)';
    ctx.fillRect(0, midY, w, 1);

    const bars = Math.max(60, Math.min(200, Math.floor(w / 4)));
    const barGap = 1.5;
    const barW = Math.max(1.5, (w - barGap * (bars - 1)) / bars);

    const musicBins = wf?.music ?? null;
    const vocalBins = vocalOn ? (wf?.vocals ?? null) : null;

    for (let i = 0; i < bars; i++) {
      const ratio = i / Math.max(1, bars - 1);
      const x = i * (barW + barGap);
      let amp = 0.08;
      if (musicBins && musicBins.length > 0) {
        const idx = Math.min(musicBins.length - 1, Math.floor(ratio * musicBins.length));
        amp = Math.max(0.08, musicBins[idx]);
      }

      const played = ratio <= prog;
      const underHover = hov >= 0 && ((ratio <= hov && ratio > prog) || (ratio >= hov && ratio < prog));

      const topH = amp * (midY - 4);
      const botH = amp * (h - midY - 4);

      // Backing music bar
      if (played) {
        ctx.fillStyle = '#22f089';
      } else if (underHover) {
        ctx.fillStyle = 'rgba(34, 240, 137, 0.42)';
      } else {
        ctx.fillStyle = 'rgba(130, 146, 178, 0.28)';
      }
      ctx.beginPath();
      ctx.roundRect(x, midY - topH, barW, Math.max(2, topH), 1);
      ctx.fill();

      // Subtle mirror reflection below baseline
      ctx.fillStyle = played ? 'rgba(34, 240, 137, 0.34)' : 'rgba(130, 146, 178, 0.14)';
      ctx.fillRect(x, midY + 1, barW, Math.max(1, botH));

      // Subtle Cyan Vocal Activity Contour along the top edge when track has guide vocals
      if (vocalBins && vocalBins.length > 0) {
        const vIdx = Math.min(vocalBins.length - 1, Math.floor(ratio * vocalBins.length));
        const vAmp = vocalBins[vIdx];
        if (vAmp > 0.16) {
          const vH = vAmp * (midY - 7);
          ctx.fillStyle = played ? 'rgba(56, 228, 255, 0.62)' : 'rgba(56, 228, 255, 0.24)';
          ctx.fillRect(x, midY - vH, barW, 2);
        }
      }
    }

    // Hover hairline guide
    if (hov >= 0 && !disabled) {
      const hx = Math.round(hov * w);
      ctx.fillStyle = 'rgba(255, 255, 255, 0.32)';
      ctx.fillRect(hx, 2, 1, h - 4);
    }

    // Playhead needle
    if (!disabled && duration > 0) {
      const px = Math.max(1, Math.min(w - 2, prog * w));
      ctx.fillStyle = '#22f089';
      ctx.shadowColor = 'rgba(34, 240, 137, 0.85)';
      ctx.shadowBlur = 8;
      ctx.fillRect(px - 1, 1, 2, h - 2);
      ctx.shadowBlur = 0;
    }
  });

  function ratioFromEvent(e: PointerEvent): number {
    if (!wrapEl) return 0;
    const rect = wrapEl.getBoundingClientRect();
    return Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
  }

  function handlePointerDown(e: PointerEvent) {
    if (disabled || duration <= 0 || !wrapEl) return;
    dragging = true;
    wrapEl.setPointerCapture(e.pointerId);
    const r = ratioFromEvent(e);
    hoverRatio = r;
    onSeek(r * duration);
  }

  function handlePointerMove(e: PointerEvent) {
    if (disabled || duration <= 0) return;
    const r = ratioFromEvent(e);
    hoverRatio = r;
    if (dragging) {
      onSeek(r * duration);
    }
  }

  function handlePointerUp(e: PointerEvent) {
    if (!dragging || !wrapEl) return;
    dragging = false;
    wrapEl.releasePointerCapture(e.pointerId);
  }
</script>

<div class="scrubber-strip">
  <span class="time mono">{formatTime(currentTime)}</span>

  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <div
    bind:this={wrapEl}
    class={['wave-wrap', disabled && 'disabled']}
    role="slider"
    tabindex={disabled ? -1 : 0}
    aria-label="Track position"
    aria-valuemin={0}
    aria-valuemax={Math.round(duration)}
    aria-valuenow={Math.round(currentTime)}
    onpointerenter={() => (hovering = true)}
    onpointerleave={() => {
      hovering = false;
      dragging = false;
    }}
    onpointerdown={handlePointerDown}
    onpointermove={handlePointerMove}
    onpointerup={handlePointerUp}
  >
    <canvas bind:this={canvasEl} class="wave-canvas"></canvas>

    {#if hovering && !disabled && duration > 0}
      <div
        class="hover-tip mono"
        style="left: {Math.max(4, Math.min(96, hoverRatio * 100))}%"
      >
        {formatTime(hoverRatio * duration)}
      </div>
    {/if}
  </div>

  <button
    class="time right mono"
    onclick={() => (showRemaining = !showRemaining)}
    title="Click to toggle total / remaining time"
    disabled={disabled}
  >
    {#if showRemaining && duration > 0}
      -{formatTime(Math.max(0, duration - currentTime))}
    {:else}
      {formatTime(duration)}
    {/if}
  </button>
</div>

<style>
  .scrubber-strip {
    height: 54px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 0 18px;
    background: var(--bg-chassis);
    border-top: 1px solid var(--border-default);
    border-bottom: 1px solid var(--border-subtle);
  }

  .time {
    width: 48px;
    flex-shrink: 0;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    text-align: left;
  }

  .time.right {
    text-align: right;
    color: var(--text-muted);
    transition: color var(--dur-fast) var(--ease-out);
  }

  .time.right:hover:not(:disabled) {
    color: var(--text-primary);
  }

  .wave-wrap {
    position: relative;
    flex: 1;
    height: 44px;
    cursor: pointer;
    display: flex;
    align-items: center;
  }

  .wave-wrap.disabled {
    cursor: default;
    opacity: 0.45;
  }

  .wave-canvas {
    width: 100%;
    height: 44px;
    display: block;
  }

  .hover-tip {
    position: absolute;
    top: -22px;
    transform: translateX(-50%);
    padding: 2px 6px;
    border-radius: 4px;
    background: var(--bg-surface-hover);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    font-size: 10.5px;
    font-weight: 600;
    pointer-events: none;
    white-space: nowrap;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.55);
  }
</style>
