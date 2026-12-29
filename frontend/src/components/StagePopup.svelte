<script lang="ts">
  import { onMount } from 'svelte';
  import CdgStage from './CdgStage.svelte';
  import { getDesktopApi, getTrackCdg } from '../lib/api';
  import { CdgDecoder } from '../lib/cdg-decoder';
  import type {
    LyricsPayload,
    StageBroadcastMessage,
    StageFilter,
    StageMode,
    TrackMeta,
  } from '../lib/types';

  let track = $state<TrackMeta | null>(null);
  let decoder = $state<CdgDecoder | null>(null);
  let lyrics = $state<LyricsPayload | null>(null);
  let loading = $state(false);

  let playing = $state(false);
  let baseTime = 0;
  let basePerf = 0;
  let currentTime = $state(0);
  let syncOffsetMs = $state(0);
  let stageMode = $state<StageMode>('cdg');
  let stageFilter = $state<StageFilter>('smooth');
  let ambientGlow = $state(true);
  let bassEnergy = $state(0);
  let upNext = $state<{ title: string; artist: string; singer: string } | null>(null);
  const emptySpectrum = new Float32Array(32);

  let loadedRef: string | null = null;

  async function toggleFullscreen() {
    const desktop = getDesktopApi();
    if (desktop) {
      await desktop.toggle_stage_fullscreen();
      return;
    }
    if (!document.fullscreenElement) {
      await document.documentElement.requestFullscreen().catch(() => {});
    } else {
      await document.exitFullscreen().catch(() => {});
    }
  }

  onMount(() => {
    document.title = 'GhostTrax Stage';
    const channel = new BroadcastChannel('ghosttrax-stage-sync');

    channel.onmessage = async (ev: MessageEvent<StageBroadcastMessage>) => {
      const msg = ev.data;
      if (!msg) return;

      if (msg.type === 'clear-track') {
        track = null;
        decoder = null;
        lyrics = null;
        loadedRef = null;
        playing = false;
        currentTime = 0;
      } else if (msg.type === 'load-track') {
        track = msg.meta;
        lyrics = msg.lyrics;
        if (loadedRef !== msg.trackRef) {
          loadedRef = msg.trackRef;
          loading = true;
          try {
            const cdgBytes = await getTrackCdg(msg.trackRef);
            if (loadedRef === msg.trackRef) {
              decoder = new CdgDecoder(cdgBytes);
            }
          } finally {
            loading = false;
          }
        }
      } else if (msg.type === 'sync') {
        baseTime = msg.time;
        basePerf = performance.now();
        currentTime = msg.time;
        playing = msg.playing;
        syncOffsetMs = msg.syncOffsetMs;
        stageMode = msg.stageMode;
        stageFilter = msg.stageFilter;
        ambientGlow = msg.ambientGlow;
        bassEnergy = msg.bassEnergy;
        upNext = msg.upNext;
      }
    };

    channel.postMessage({ type: 'stage-hello' } satisfies StageBroadcastMessage);

    let rafId = 0;
    const tick = () => {
      if (playing) {
        currentTime = baseTime + (performance.now() - basePerf) / 1000;
      }
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'f' || e.key === 'F') {
        e.preventDefault();
        toggleFullscreen();
      } else if (e.key === 'Escape' && document.fullscreenElement) {
        document.exitFullscreen().catch(() => {});
      }
    };
    const onUnload = () => {
      channel.postMessage({ type: 'stage-bye' } satisfies StageBroadcastMessage);
      channel.close();
    };

    window.addEventListener('keydown', onKey);
    window.addEventListener('beforeunload', onUnload);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('beforeunload', onUnload);
      onUnload();
    };
  });
</script>

<main class="popup-shell">
  <CdgStage
    {track}
    {decoder}
    {lyrics}
    {currentTime}
    duration={track?.duration ?? 0}
    {syncOffsetMs}
    {playing}
    {loading}
    {stageMode}
    {stageFilter}
    {ambientGlow}
    {bassEnergy}
    spectrum={emptySpectrum}
    stagePopupOpen={false}
    hasLibraryTracks={false}
    {upNext}
    isPopupWindow={true}
    onToggleFullscreen={toggleFullscreen}
  />
</main>

<style>
  .popup-shell {
    width: 100%;
    height: 100%;
    display: flex;
    background: #040508;
  }
</style>
