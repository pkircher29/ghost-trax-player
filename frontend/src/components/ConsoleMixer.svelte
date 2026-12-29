<script lang="ts">
  import Icon from './Icon.svelte';
  import type { MixPreset, StemMeters, TrackMeta } from '../lib/types';
  import type { StemKey } from '../lib/audio-engine';

  interface Props {
    track: TrackMeta | null;
    playing: boolean;
    hasNextInQueue: boolean;
    queueCount: number;
    preset: MixPreset;
    volumes: { music: number; vocals: number; harmony: number };
    muted: { music: boolean; vocals: boolean; harmony: boolean };
    solo: { music: boolean; vocals: boolean; harmony: boolean };
    masterVolume: number;
    masterMuted: boolean;
    semitones: number;
    syncOffsetMs: number;
    meters: StemMeters;
    onTogglePlay: () => void;
    onStop: () => void;
    onSkip: (deltaSec: number) => void;
    onPlayNext: () => void;
    onApplyPreset: (p: MixPreset) => void;
    onVolumeChange: (stem: StemKey, v: number) => void;
    onToggleMute: (stem: StemKey) => void;
    onToggleSolo: (stem: StemKey) => void;
    onMasterVolumeChange: (v: number) => void;
    onToggleMasterMute: () => void;
    onSetSemitones: (semi: number) => void;
    onSetSyncOffset: (ms: number) => void;
    onToggleFavorite: () => void;
  }

  let {
    track,
    playing,
    hasNextInQueue,
    queueCount,
    preset,
    volumes,
    muted,
    solo,
    masterVolume,
    masterMuted,
    semitones,
    syncOffsetMs,
    meters,
    onTogglePlay,
    onStop,
    onSkip,
    onPlayNext,
    onApplyPreset,
    onVolumeChange,
    onToggleMute,
    onToggleSolo,
    onMasterVolumeChange,
    onToggleMasterMute,
    onSetSemitones,
    onSetSyncOffset,
    onToggleFavorite,
  }: Props = $props();

  let musicVuCanvas = $state<HTMLCanvasElement | null>(null);
  let vocalVuCanvas = $state<HTMLCanvasElement | null>(null);
  let harmonyVuCanvas = $state<HTMLCanvasElement | null>(null);
  let masterSpecCanvas = $state<HTMLCanvasElement | null>(null);

  function drawLedMeter(
    canvas: HTMLCanvasElement | null,
    rms: number,
    peak: number,
    baseColor: string,
    dimmed: boolean
  ) {
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const segs = 16;
    const gap = 2;
    const segW = (w - gap * (segs - 1)) / segs;
    const litCount = dimmed ? 0 : Math.round(rms * segs);
    const peakIdx = dimmed || peak < 0.04 ? -1 : Math.min(segs - 1, Math.floor(peak * segs));

    for (let i = 0; i < segs; i++) {
      const x = i * (segW + gap);
      const isLit = i < litCount;
      const isPeak = i === peakIdx;

      let color = baseColor;
      if (i >= segs - 2) {
        color = '#f43fa0'; // peak clip magenta
      } else if (i >= segs - 4) {
        color = '#ffb020'; // -6dB amber caution
      }

      if (isLit || isPeak) {
        ctx.fillStyle = color;
        ctx.globalAlpha = isPeak && !isLit ? 0.92 : 1;
      } else {
        ctx.fillStyle = 'rgba(255, 255, 255, 0.075)';
        ctx.globalAlpha = 1;
      }
      ctx.beginPath();
      ctx.roundRect(x, 1, segW, h - 2, 1.4);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  $effect(() => {
    drawLedMeter(musicVuCanvas, meters.music.rms, meters.music.peak, '#22f089', !track);
    drawLedMeter(
      vocalVuCanvas,
      meters.vocals.rms,
      meters.vocals.peak,
      '#38e4ff',
      !track || !track.has_vocals
    );
    if (track?.has_harmony) {
      drawLedMeter(harmonyVuCanvas, meters.harmony.rms, meters.harmony.peak, '#f43fa0', false);
    }

    // Mini 16-bar master spectrum meter
    const mc = masterSpecCanvas;
    if (mc) {
      const ctx = mc.getContext('2d');
      if (ctx) {
        const w = mc.width;
        const h = mc.height;
        ctx.clearRect(0, 0, w, h);
        const bars = 16;
        const gap = 2;
        const bw = (w - gap * (bars - 1)) / bars;
        for (let i = 0; i < bars; i++) {
          const val = Math.min(1, meters.master.spectrum[i * 2] ?? 0);
          const bh = Math.max(2, val * (h - 2));
          ctx.fillStyle = val > 0.85 ? '#f43fa0' : i > 10 ? '#38e4ff' : '#22f089';
          ctx.globalAlpha = val > 0.03 ? 0.9 : 0.22;
          ctx.beginPath();
          ctx.roundRect(i * (bw + gap), h - bh, bw, bh, 1.2);
          ctx.fill();
        }
        ctx.globalAlpha = 1;
      }
    }
  });

  let keyLabel = $derived(semitones > 0 ? `+${semitones} st` : `${semitones} st`);
  let syncLabel = $derived(syncOffsetMs > 0 ? `+${syncOffsetMs} ms` : `${syncOffsetMs} ms`);
</script>

<section class="console" aria-label="Playback and Stem Mixer Console">
  <div class="console-grid">
    <!-- Zone 1: Transport & Track Identity -->
    <div class="zone transport-zone">
      <div class="transport-btns">
        <button
          class="t-btn"
          onclick={() => onSkip(-5)}
          disabled={!track}
          title="Rewind 5 seconds (Left arrow)"
          aria-label="Rewind 5 seconds"
        >
          <Icon name="skip-back" size={15} />
        </button>

        <button
          class={['play-hero', playing && 'playing']}
          onclick={onTogglePlay}
          disabled={!track}
          title={playing ? 'Pause (Space)' : 'Play (Space)'}
          aria-label={playing ? 'Pause' : 'Play'}
        >
          <Icon name={playing ? 'pause' : 'play'} size={19} />
        </button>

        <button
          class="t-btn"
          onclick={onStop}
          disabled={!track}
          title="Stop and rewind to start"
          aria-label="Stop"
        >
          <Icon name="stop" size={13} />
        </button>

        <button
          class="t-btn"
          onclick={() => onSkip(5)}
          disabled={!track}
          title="Forward 5 seconds (Right arrow)"
          aria-label="Forward 5 seconds"
        >
          <Icon name="skip-forward" size={15} />
        </button>

        <button
          class="t-btn next-btn"
          onclick={onPlayNext}
          disabled={!hasNextInQueue}
          title="Play next song in Queue"
          aria-label="Play next in queue"
        >
          <Icon name="next" size={14} />
          {#if queueCount > 0}
            <span class="q-dot mono">{queueCount}</span>
          {/if}
        </button>
      </div>

      <div class="deck-track">
        {#if track}
          <div class="deck-track-text">
            <div class="deck-title" title={track.title}>{track.title}</div>
            <div class="deck-artist" title={track.artist}>{track.artist}</div>
          </div>
          {#if track.song_id !== null}
            <button
              class={['icon-btn fav-btn', track.favorite && 'is-fav']}
              onclick={onToggleFavorite}
              title={track.favorite ? 'Remove from favorites' : 'Save to favorites'}
              aria-label="Toggle favorite"
            >
              <Icon name={track.favorite ? 'heart-filled' : 'heart'} size={15} />
            </button>
          {/if}
        {:else}
          <div class="deck-idle">No track loaded</div>
        {/if}
      </div>
    </div>

    <!-- Zone 2: Multi-Stem Mixer & Real LED VU Meters -->
    <div class="zone mixer-zone">
      <div class="preset-bar" role="group" aria-label="Mix presets">
        <span class="zone-title">Stem Mixer</span>
        <div class="preset-pills">
          <button
            class={['pill', preset === 'karaoke' && 'active']}
            onclick={() => onApplyPreset('karaoke')}
            title="100% Music · 0% Vocals (M to cycle)"
          >
            Karaoke
          </button>
          <button
            class={['pill cyan', preset === 'guide' && 'active']}
            disabled={Boolean(track && !track.has_vocals)}
            onclick={() => onApplyPreset('guide')}
            title="100% Music · 25% Guide Vocals"
          >
            Guide 25%
          </button>
          <button
            class={['pill', preset === 'full' && 'active']}
            disabled={Boolean(track && !track.has_vocals)}
            onclick={() => onApplyPreset('full')}
            title="100% Music · 100% Vocals"
          >
            Full Mix
          </button>
          <button
            class={['pill cyan', preset === 'vocals' && 'active']}
            disabled={Boolean(track && !track.has_vocals)}
            onclick={() => onApplyPreset('vocals')}
            title="0% Music · 100% Vocals Solo"
          >
            Vocals
          </button>
        </div>
        <div class="db-scale mono" aria-hidden="true">
          <span>-24</span>
          <span>-12</span>
          <span>-6</span>
          <span>0</span>
        </div>
      </div>

      <div class="faders">
        <!-- Backing Music Channel -->
        <div class={['channel', !track && 'dimmed']}>
          <div class="ch-label">
            <span class="ch-dot mint"></span>
            <span>Music</span>
          </div>

          <div class="ch-switches">
            <button
              class={['ms-btn mute', muted.music && 'on']}
              onclick={() => onToggleMute('music')}
              disabled={!track}
              title="Mute Music stem"
            >
              M
            </button>
            <button
              class={['ms-btn solo', solo.music && 'on']}
              onclick={() => onToggleSolo('music')}
              disabled={!track}
              title="Solo Music stem"
            >
              S
            </button>
          </div>

          <div class="fader-track-wrap">
            <input
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={volumes.music}
              disabled={!track}
              class="fader mint"
              style="--pct: {Math.round(volumes.music * 100)}%"
              oninput={(e) => onVolumeChange('music', parseFloat(e.currentTarget.value))}
              aria-label="Music volume"
            />
          </div>

          <span class="ch-val mono">{Math.round(volumes.music * 100)}%</span>

          <canvas
            bind:this={musicVuCanvas}
            width="104"
            height="10"
            class="vu-meter"
            aria-hidden="true"
          ></canvas>
        </div>

        <!-- Guide Vocals Channel -->
        <div class={['channel', (!track || !track.has_vocals) && 'dimmed']}>
          <div class="ch-label">
            <span class="ch-dot cyan"></span>
            <span>Vocals</span>
          </div>

          <div class="ch-switches">
            <button
              class={['ms-btn mute', muted.vocals && 'on']}
              onclick={() => onToggleMute('vocals')}
              disabled={!track || !track.has_vocals}
              title="Mute Vocals stem"
            >
              M
            </button>
            <button
              class={['ms-btn solo', solo.vocals && 'on']}
              onclick={() => onToggleSolo('vocals')}
              disabled={!track || !track.has_vocals}
              title="Solo Vocals stem"
            >
              S
            </button>
          </div>

          <div class="fader-track-wrap">
            <input
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={volumes.vocals}
              disabled={!track || !track.has_vocals}
              class="fader cyan"
              style="--pct: {Math.round(volumes.vocals * 100)}%"
              oninput={(e) => onVolumeChange('vocals', parseFloat(e.currentTarget.value))}
              aria-label="Guide vocals volume"
            />
          </div>

          <span class="ch-val mono">
            {#if track && !track.has_vocals}
              N/A
            {:else}
              {Math.round(volumes.vocals * 100)}%
            {/if}
          </span>

          <canvas
            bind:this={vocalVuCanvas}
            width="104"
            height="10"
            class="vu-meter"
            aria-hidden="true"
          ></canvas>
        </div>

        <!-- Optional Harmony Channel -->
        {#if track?.has_harmony}
          <div class="channel">
            <div class="ch-label">
              <span class="ch-dot magenta"></span>
              <span>Harmony</span>
            </div>

            <div class="ch-switches">
              <button
                class={['ms-btn mute', muted.harmony && 'on']}
                onclick={() => onToggleMute('harmony')}
                title="Mute Harmony stem"
              >
                M
              </button>
              <button
                class={['ms-btn solo', solo.harmony && 'on']}
                onclick={() => onToggleSolo('harmony')}
                title="Solo Harmony stem"
              >
                S
              </button>
            </div>

            <div class="fader-track-wrap">
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={volumes.harmony}
                class="fader magenta"
                style="--pct: {Math.round(volumes.harmony * 100)}%"
                oninput={(e) => onVolumeChange('harmony', parseFloat(e.currentTarget.value))}
                aria-label="Harmony volume"
              />
            </div>

            <span class="ch-val mono">{Math.round(volumes.harmony * 100)}%</span>

            <canvas
              bind:this={harmonyVuCanvas}
              width="104"
              height="10"
              class="vu-meter"
              aria-hidden="true"
            ></canvas>
          </div>
        {/if}
      </div>
    </div>

    <!-- Zone 3: Key Shift, CD+G Sync & Master Output -->
    <div class="zone master-zone">
      <div class="dsp-grid">
        <div class="dsp-control">
          <span class="dsp-label">Key Shift</span>
          <div class={['stepper', semitones !== 0 && 'engaged']}>
            <button
              class="step-btn"
              onclick={() => onSetSemitones(Math.max(-6, semitones - 1))}
              disabled={semitones <= -6}
              title="Lower key 1 semitone ([)"
              aria-label="Lower pitch one semitone"
            >
              −
            </button>
            <button
              class="step-val mono"
              onclick={() => onSetSemitones(0)}
              title="Click to reset key to 0 semitones"
            >
              {keyLabel}
            </button>
            <button
              class="step-btn"
              onclick={() => onSetSemitones(Math.min(6, semitones + 1))}
              disabled={semitones >= 6}
              title="Raise key 1 semitone (])"
              aria-label="Raise pitch one semitone"
            >
              +
            </button>
          </div>
        </div>

        <div class="dsp-control">
          <span class="dsp-label">CD+G Sync</span>
          <div class={['stepper amber', syncOffsetMs !== 0 && 'engaged']}>
            <button
              class="step-btn"
              onclick={() => onSetSyncOffset(Math.max(-500, syncOffsetMs - 25))}
              disabled={syncOffsetMs <= -500}
              title="Delay lyrics 25ms"
              aria-label="Decrease lyric sync offset"
            >
              −
            </button>
            <button
              class="step-val mono"
              onclick={() => onSetSyncOffset(0)}
              title="Click to reset CD+G sync to 0 ms"
            >
              {syncLabel}
            </button>
            <button
              class="step-btn"
              onclick={() => onSetSyncOffset(Math.min(500, syncOffsetMs + 25))}
              disabled={syncOffsetMs >= 500}
              title="Advance lyrics 25ms"
              aria-label="Increase lyric sync offset"
            >
              +
            </button>
          </div>
        </div>
      </div>

      <div class="master-row">
        <button
          class={['icon-btn sm', masterMuted && 'muted-on']}
          onclick={onToggleMasterMute}
          title={masterMuted ? 'Unmute Master' : 'Mute Master'}
          aria-label="Toggle master mute"
        >
          <Icon name={masterMuted || masterVolume === 0 ? 'volume-mute' : 'volume'} size={15} />
        </button>

        <input
          type="range"
          min="0"
          max="1"
          step="0.01"
          value={masterMuted ? 0 : masterVolume}
          class="fader neutral master-fader"
          style="--pct: {Math.round((masterMuted ? 0 : masterVolume) * 100)}%"
          oninput={(e) => onMasterVolumeChange(parseFloat(e.currentTarget.value))}
          aria-label="Master output volume"
        />

        <canvas
          bind:this={masterSpecCanvas}
          width="68"
          height="22"
          class="master-spec"
          aria-hidden="true"
        ></canvas>
      </div>
    </div>
  </div>
</section>

<style>
  .console {
    container-type: inline-size;
    container-name: console;
    flex-shrink: 0;
    min-height: 124px;
    background: linear-gradient(180deg, #131823 0%, var(--bg-panel) 100%);
    border-top: 1px solid var(--border-default);
    box-shadow: var(--bevel-top);
    overflow: hidden;
  }

  .console-grid {
    display: grid;
    grid-template-columns: 236px minmax(0, 1fr) 252px;
    min-height: 124px;
  }

  .zone {
    padding: 12px 15px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 10px;
    min-width: 0;
    overflow: hidden;
  }

  .zone + .zone {
    border-left: 1px solid var(--border-subtle);
  }

  /* Zone 1: Transport */
  .transport-btns {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 5px;
  }

  .t-btn {
    position: relative;
    width: 34px;
    height: 34px;
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    border: 1px solid var(--border-default);
    box-shadow: var(--bevel-top);
    color: var(--text-secondary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out),
      border-color var(--dur-fast) var(--ease-out),
      transform var(--dur-fast) var(--ease-out);
  }

  .t-btn:hover:not(:disabled) {
    background: var(--bg-surface-hover);
    border-color: var(--border-strong);
    color: var(--text-primary);
  }

  .t-btn:active:not(:disabled) {
    transform: scale(0.95);
  }

  .play-hero {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--accent-mint);
    border: 1px solid rgba(255, 255, 255, 0.35);
    box-shadow:
      0 0 24px -4px var(--accent-mint-glow),
      inset 0 1px 0 rgba(255, 255, 255, 0.45);
    color: var(--text-inverse);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    transition: filter var(--dur-fast) var(--ease-out),
      transform var(--dur-fast) var(--ease-out),
      box-shadow var(--dur-med) var(--ease-out);
  }

  .play-hero:not(.playing) {
    padding-left: 2px;
  }

  .play-hero:hover:not(:disabled) {
    filter: brightness(1.08);
    box-shadow:
      0 0 30px -2px rgba(34, 240, 137, 0.45),
      inset 0 1px 0 rgba(255, 255, 255, 0.5);
  }

  .play-hero:active:not(:disabled) {
    transform: scale(0.94);
  }

  .q-dot {
    position: absolute;
    top: -4px;
    right: -4px;
    min-width: 15px;
    height: 15px;
    padding: 0 3px;
    border-radius: 99px;
    background: var(--accent-magenta);
    color: #fff;
    font-size: 9.5px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .deck-track {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-width: 0;
  }

  .deck-track-text {
    min-width: 0;
    flex: 1;
  }

  .deck-title {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .deck-artist {
    font-size: 12px;
    color: var(--text-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .deck-idle {
    font-size: 12.5px;
    color: var(--text-muted);
  }

  .fav-btn.is-fav {
    color: var(--accent-magenta);
  }

  /* Zone 2: Stem Mixer */
  .preset-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }

  .zone-title {
    font-family: var(--font-display);
    font-size: 12px;
    font-weight: 600;
    color: var(--text-secondary);
    white-space: nowrap;
    flex-shrink: 0;
  }

  .preset-pills {
    display: flex;
    align-items: center;
    gap: 4px;
    flex: 1;
    min-width: 0;
  }

  .pill {
    height: 24px;
    padding: 0 9px;
    border-radius: var(--radius-pill);
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    font-size: 11.5px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
    flex-shrink: 0;
    transition: background-color var(--dur-fast) var(--ease-out),
      border-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .pill:hover:not(:disabled) {
    color: var(--text-primary);
    border-color: var(--border-default);
  }

  .pill.active {
    background: var(--accent-mint-soft);
    border-color: var(--accent-mint-border);
    color: var(--accent-mint);
  }

  .pill.cyan.active {
    background: var(--accent-cyan-soft);
    border-color: var(--accent-cyan-border);
    color: var(--accent-cyan);
  }

  .db-scale {
    width: 104px;
    flex-shrink: 0;
    display: flex;
    justify-content: space-between;
    font-size: 9px;
    color: var(--text-muted);
    padding: 0 2px;
    opacity: 0.85;
  }

  .faders {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }

  .channel {
    display: grid;
    grid-template-columns: 68px 46px minmax(0, 1fr) 36px 104px;
    align-items: center;
    gap: 9px;
  }

  .channel.dimmed {
    opacity: 0.45;
  }

  .ch-label {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    font-weight: 500;
    color: var(--text-primary);
    white-space: nowrap;
  }

  .ch-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
  }

  .ch-dot.mint {
    background: var(--accent-mint);
    box-shadow: 0 0 8px var(--accent-mint-glow);
  }

  .ch-dot.cyan {
    background: var(--accent-cyan);
    box-shadow: 0 0 8px rgba(56, 228, 255, 0.4);
  }

  .ch-dot.magenta {
    background: var(--accent-magenta);
    box-shadow: 0 0 8px rgba(244, 63, 160, 0.4);
  }

  .ch-switches {
    display: flex;
    gap: 3px;
  }

  .ms-btn {
    width: 21px;
    height: 21px;
    border-radius: 4px;
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    color: var(--text-muted);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out),
      border-color var(--dur-fast) var(--ease-out);
  }

  .ms-btn:hover:not(:disabled) {
    color: var(--text-primary);
    border-color: var(--border-strong);
  }

  .ms-btn.mute.on {
    background: var(--accent-magenta-soft);
    border-color: var(--accent-magenta-border);
    color: var(--accent-magenta);
  }

  .ms-btn.solo.on {
    background: var(--accent-amber-soft);
    border-color: rgba(255, 176, 32, 0.45);
    color: var(--accent-amber);
  }

  .fader-track-wrap {
    display: flex;
    align-items: center;
    min-width: 0;
  }

  /* Custom machined hardware fader */
  .fader {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    min-width: 0;
    height: 6px;
    border-radius: 99px;
    background: linear-gradient(
      90deg,
      var(--fader-color, var(--accent-mint)) 0%,
      var(--fader-color, var(--accent-mint)) var(--pct, 0%),
      var(--bg-void) var(--pct, 0%),
      var(--bg-void) 100%
    );
    border: 1px solid var(--border-default);
    box-shadow: var(--bevel-recessed);
    outline: none;
    cursor: pointer;
  }

  .fader.mint {
    --fader-color: var(--accent-mint);
  }

  .fader.cyan {
    --fader-color: var(--accent-cyan);
  }

  .fader.magenta {
    --fader-color: var(--accent-magenta);
  }

  .fader.neutral {
    --fader-color: #c8d3e6;
  }

  .fader::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 15px;
    height: 20px;
    border-radius: 4px;
    background: linear-gradient(180deg, #323b4f 0%, #1d2332 50%, #262e40 100%);
    border: 1px solid rgba(255, 255, 255, 0.24);
    box-shadow:
      0 2px 6px rgba(0, 0, 0, 0.65),
      inset 0 1px 0 rgba(255, 255, 255, 0.22);
    cursor: grab;
    transition: border-color var(--dur-fast) var(--ease-out),
      transform var(--dur-fast) var(--ease-out);
  }

  .fader::-webkit-slider-thumb:hover {
    border-color: var(--fader-color, var(--accent-mint));
  }

  .fader::-webkit-slider-thumb:active {
    cursor: grabbing;
    transform: scale(1.06);
  }

  .ch-val {
    font-size: 11px;
    color: var(--text-secondary);
    text-align: right;
  }

  .vu-meter {
    width: 104px;
    height: 10px;
    display: block;
    background: var(--bg-void);
    border-radius: 3px;
    padding: 1px 2px;
    border: 1px solid var(--border-subtle);
  }

  /* Zone 3: DSP & Master */
  .dsp-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }

  .dsp-control {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .dsp-label {
    font-size: 11px;
    font-weight: 500;
    color: var(--text-muted);
    white-space: nowrap;
  }

  .stepper {
    display: grid;
    grid-template-columns: 22px minmax(0, 1fr) 22px;
    align-items: center;
    height: 30px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    box-shadow: var(--bevel-recessed);
    overflow: hidden;
  }

  .stepper.engaged {
    border-color: var(--accent-cyan-border);
    background: rgba(56, 228, 255, 0.06);
  }

  .stepper.amber.engaged {
    border-color: rgba(255, 176, 32, 0.42);
    background: rgba(255, 176, 32, 0.07);
  }

  .step-btn {
    height: 100%;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .step-btn:hover:not(:disabled) {
    background: var(--bg-surface);
    color: var(--text-primary);
  }

  .step-val {
    height: 100%;
    font-size: 11px;
    font-weight: 600;
    color: var(--text-primary);
    text-align: center;
    padding: 0 2px;
    white-space: nowrap;
  }

  .stepper.engaged .step-val {
    color: var(--accent-cyan);
  }

  .stepper.amber.engaged .step-val {
    color: var(--accent-amber);
  }

  .master-row {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }

  .icon-btn.sm {
    width: 28px;
    height: 28px;
    flex-shrink: 0;
  }

  .icon-btn.muted-on {
    color: var(--accent-magenta);
  }

  .master-fader {
    flex: 1;
  }

  .master-spec {
    width: 68px;
    height: 22px;
    flex-shrink: 0;
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    border-radius: 4px;
    padding: 2px;
  }

  /* Container-responsive layout so console NEVER clips when Lyrics Drawer opens or at 1024px */
  @container console (max-width: 880px) {
    .console-grid {
      grid-template-columns: 204px minmax(0, 1fr) 216px;
    }
    .zone {
      padding: 11px 11px;
    }
    .t-btn {
      width: 30px;
      height: 30px;
    }
    .play-hero {
      width: 40px;
      height: 40px;
    }
    .zone-title {
      display: none;
    }
    .pill {
      padding: 0 7px;
      font-size: 11px;
    }
    .db-scale {
      width: 72px;
    }
    .channel {
      grid-template-columns: 58px 44px minmax(0, 1fr) 33px 72px;
      gap: 6px;
    }
    .vu-meter {
      width: 72px;
    }
    .master-spec {
      width: 52px;
    }
  }

  @container console (max-width: 820px) {
    .db-scale {
      display: none;
    }
  }

  @container console (max-width: 720px) {
    .console-grid {
      grid-template-columns: 186px minmax(0, 1fr) 196px;
    }
    .db-scale,
    .vu-meter {
      display: none;
    }
    .channel {
      grid-template-columns: 56px 44px minmax(0, 1fr) 34px;
    }
    .master-spec {
      display: none;
    }
  }
</style>
