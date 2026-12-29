<script lang="ts">
  import { onMount } from 'svelte';
  import TopBar from './components/TopBar.svelte';
  import LibrarySidebar from './components/LibrarySidebar.svelte';
  import CdgStage from './components/CdgStage.svelte';
  import WaveformScrubber from './components/WaveformScrubber.svelte';
  import ConsoleMixer from './components/ConsoleMixer.svelte';
  import LyricsDrawer from './components/LyricsDrawer.svelte';
  import SettingsModal from './components/SettingsModal.svelte';
  import StagePopup from './components/StagePopup.svelte';
  import Icon from './components/Icon.svelte';

  import {
    addFolder,
    cleanMissing,
    getDesktopApi,
    getFolders,
    getHealth,
    getInitialTrack,
    getLibrary,
    getScanStatus,
    getSettings,
    getStemAudioUrl,
    getTrackCdg,
    getTrackLyrics,
    getTrackMeta,
    recordPlay,
    removeFolder,
    saveSettings,
    toggleFavorite,
    triggerScan,
    uploadZipFile,
  } from './lib/api';
  import { StemAudioEngine, type StemKey } from './lib/audio-engine';
  import { CdgDecoder } from './lib/cdg-decoder';
  import type {
    FolderItem,
    LibraryStats,
    LyricsPayload,
    MixPreset,
    PlayerSettings,
    QueueItem,
    ScanStatus,
    Song,
    SortMode,
    StageBroadcastMessage,
    StageFilter,
    StageMode,
    StemMeters,
    TrackMeta,
    WaveformData,
  } from './lib/types';

  const isStageRoute =
    typeof window !== 'undefined' && window.location.pathname.startsWith('/stage');

  // Core app state
  let version = $state('2.0.0');
  let isDesktop = $state(false);
  let songs = $state<Song[]>([]);
  let stats = $state<LibraryStats>({
    total: 0,
    with_vocals: 0,
    with_harmony: 0,
    with_gtx: 0,
    favorites: 0,
    total_duration: 0,
  });
  let folders = $state<FolderItem[]>([]);
  let settings = $state<PlayerSettings>({
    auto_zip: true,
    stage_filter: 'smooth',
    stage_mode: 'cdg',
    ambient_glow: true,
    default_preset: 'karaoke',
    sync_offset_ms: 0,
    autoplay_queue: true,
  });
  let scanStatus = $state<ScanStatus>({
    running: false,
    scanned: 0,
    total: 0,
    current_file: '',
    zips_added: 0,
    pairs_zipped: 0,
    folders: [],
    error: null,
  });

  // Navigation & UI panels
  let sidebarOpen = $state(true);
  let lyricsOpen = $state(false);
  let settingsOpen = $state(false);
  let activeTab = $state<'library' | 'queue' | 'favorites'>('library');
  let searchQuery = $state('');
  let sortMode = $state<SortMode>('artist');
  let filterVocals = $state(false);
  let searchInputRef = $state<HTMLInputElement | null>(null);
  let fileInputRef = $state<HTMLInputElement | null>(null);
  let stageWellContainer = $state<HTMLDivElement | null>(null);
  let dragDepth = $state(0);
  let toast = $state<{ text: string; tone: 'info' | 'error' } | null>(null);
  let toastTimer: ReturnType<typeof setTimeout> | null = null;

  // Playback & Mixer state
  const audio = new StemAudioEngine();
  let track = $state<TrackMeta | null>(null);
  let decoder = $state<CdgDecoder | null>(null);
  let lyrics = $state<LyricsPayload | null>(null);
  let waveform = $state<WaveformData | null>(null);
  let loadingTrack = $state(false);
  let playing = $state(false);
  let currentTime = $state(0);
  let duration = $state(0);

  let stageMode = $state<StageMode>('cdg');
  let stageFilter = $state<StageFilter>('smooth');
  let preset = $state<MixPreset>('karaoke');
  let volumes = $state({ music: 1.0, vocals: 0.0, harmony: 0.7 });
  let muted = $state({ music: false, vocals: false, harmony: false });
  let solo = $state({ music: false, vocals: false, harmony: false });
  let masterVolume = $state(0.92);
  let masterMuted = $state(false);
  let semitones = $state(0);
  let syncOffsetMs = $state(0);
  let meters = $state<StemMeters>({
    music: { rms: 0, peak: 0 },
    vocals: { rms: 0, peak: 0 },
    harmony: { rms: 0, peak: 0 },
    master: { rms: 0, peak: 0, bass: 0, spectrum: new Float32Array(32) },
  });

  // Up-Next Singer Queue
  let queue = $state<QueueItem[]>([]);
  let upNextInfo = $derived(
    queue.length > 0
      ? {
          title: queue[0].song.title,
          artist: queue[0].song.artist,
          singer: queue[0].singer.trim(),
        }
      : null
  );

  // Pop-Out 2nd-Monitor Stage Sync
  let stagePopupOpen = $state(false);
  let browserStagePopup: Window | null = null;
  let stageChannel: BroadcastChannel | null = null;
  let loadSeq = 0;

  function showToast(text: string, tone: 'info' | 'error' = 'info') {
    toast = { text, tone };
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast = null;
    }, 3200);
  }

  async function refreshLibrary() {
    try {
      const res = await getLibrary({
        q: searchQuery.trim() || undefined,
        sort: sortMode,
        favorites: activeTab === 'favorites',
        vocals: filterVocals,
      });
      songs = res.songs;
      stats = res.stats;
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function refreshFolders() {
    try {
      folders = await getFolders();
    } catch {
      // ignore
    }
  }

  let scanPollTimer: ReturnType<typeof setInterval> | null = null;
  function beginScanPolling() {
    if (scanPollTimer) return;
    scanPollTimer = setInterval(async () => {
      try {
        const st = await getScanStatus();
        scanStatus = st;
        if (!st.running) {
          if (scanPollTimer) {
            clearInterval(scanPollTimer);
            scanPollTimer = null;
          }
          await refreshLibrary();
          if (st.error) {
            showToast(`Scan error: ${st.error}`, 'error');
          } else if (st.zips_added > 0 || st.pairs_zipped > 0) {
            showToast(
              `Indexed ${st.zips_added} ${st.zips_added === 1 ? 'track' : 'tracks'}${st.pairs_zipped > 0 ? ` (${st.pairs_zipped} pairs zipped)` : ''}`
            );
          }
        }
      } catch {
        if (scanPollTimer) {
          clearInterval(scanPollTimer);
          scanPollTimer = null;
        }
      }
    }, 350);
  }

  async function loadAndPlayTrack(trackRef: string, preMeta?: TrackMeta, autoplay = true) {
    const mySeq = ++loadSeq;
    loadingTrack = true;
    audio.stop();
    playing = false;
    currentTime = 0;

    try {
      const meta = preMeta ?? (await getTrackMeta(trackRef));
      if (mySeq !== loadSeq) return;
      track = meta;
      duration = meta.duration;

      // Fall back to CD+G if current mode is HD but this track has no .gtx
      if (stageMode === 'hd' && !meta.has_gtx) {
        stageMode = 'cdg';
      }

      // Fetch CDG, Lyrics, and decode Audio stems in parallel
      const [cdgBytes, lyricsData, audioInfo] = await Promise.all([
        getTrackCdg(trackRef),
        getTrackLyrics(trackRef).catch(() => null),
        audio.loadStems({
          music: meta.has_music ? getStemAudioUrl(trackRef, 'music') : null,
          vocals: meta.has_vocals ? getStemAudioUrl(trackRef, 'vocals') : null,
          harmony: meta.has_harmony ? getStemAudioUrl(trackRef, 'harmony') : null,
        }),
      ]);

      if (mySeq !== loadSeq) return;
      decoder = new CdgDecoder(cdgBytes);
      lyrics = lyricsData;
      waveform = audioInfo.waveform;
      if (audioInfo.duration > 0) {
        duration = audioInfo.duration;
      }

      // Notify any connected 2nd-monitor stage window (use $state.snapshot to strip Svelte 5 proxies!)
      stageChannel?.postMessage({
        type: 'load-track',
        trackRef,
        meta: $state.snapshot(meta),
        lyrics: $state.snapshot(lyricsData),
      } satisfies StageBroadcastMessage);

      // Reset solo/mute safely when switching to a track without vocal stem
      if (!meta.has_vocals && (preset === 'vocals' || solo.vocals)) {
        applyPreset('karaoke');
      }

      if (meta.song_id !== null) {
        recordPlay(meta.song_id).catch(() => {});
      }

      if (autoplay) {
        await audio.play(0);
        playing = audio.isPlaying;
      }
    } catch (err) {
      if (mySeq === loadSeq) {
        showToast((err as Error).message || 'Failed to load track', 'error');
      }
    } finally {
      if (mySeq === loadSeq) {
        loadingTrack = false;
      }
    }
  }

  async function togglePlay() {
    if (!track || loadingTrack) return;
    if (playing) {
      audio.pause();
      playing = false;
    } else {
      await audio.play();
      playing = audio.isPlaying;
    }
  }

  function stopPlayback() {
    audio.stop();
    playing = false;
    currentTime = 0;
  }

  async function seekTo(seconds: number) {
    if (!track) return;
    const clamped = Math.max(0, Math.min(seconds, duration));
    currentTime = clamped;
    await audio.seek(clamped);
  }

  async function skipBy(delta: number) {
    if (!track) return;
    await seekTo(audio.getCurrentTime() + delta);
  }

  function applyPreset(next: MixPreset) {
    preset = next;
    const vols = audio.applyPreset(next);
    volumes = { ...vols };
    muted = { music: false, vocals: false, harmony: false };
    solo = { music: false, vocals: false, harmony: false };
  }

  function cyclePreset() {
    const order: MixPreset[] =
      track && !track.has_vocals ? ['karaoke'] : ['karaoke', 'guide', 'full', 'vocals'];
    const idx = order.indexOf(preset);
    const next = order[(idx + 1) % order.length];
    applyPreset(next);
    const labels: Record<MixPreset, string> = {
      karaoke: 'Mix: Karaoke (Music Only)',
      guide: 'Mix: Guide Vocals 25%',
      full: 'Mix: Full Mix',
      vocals: 'Mix: Vocals Solo',
      custom: 'Mix: Custom',
    };
    showToast(labels[next]);
  }

  function handleVolumeChange(stem: StemKey, val: number) {
    volumes = { ...volumes, [stem]: val };
    preset = 'custom';
    audio.setStemVolume(stem, val);
  }

  function handleToggleMute(stem: StemKey) {
    const next = !muted[stem];
    muted = { ...muted, [stem]: next };
    audio.setStemMute(stem, next);
  }

  function handleToggleSolo(stem: StemKey) {
    const next = !solo[stem];
    solo = { ...solo, [stem]: next };
    audio.setStemSolo(stem, next);
  }

  function handleMasterVolume(val: number) {
    masterVolume = val;
    if (masterMuted && val > 0) {
      masterMuted = false;
      audio.setMasterMute(false);
    }
    audio.setMasterVolume(val);
  }

  function handleToggleMasterMute() {
    masterMuted = !masterMuted;
    audio.setMasterMute(masterMuted);
  }

  function handleSetSemitones(semi: number) {
    const clamped = Math.max(-6, Math.min(6, semi));
    semitones = clamped;
    audio.setSemitones(clamped);
  }

  async function handleSetSyncOffset(ms: number) {
    syncOffsetMs = Math.max(-500, Math.min(500, ms));
    await updateSettingsPatch({ sync_offset_ms: syncOffsetMs });
  }

  async function updateSettingsPatch(patch: Partial<PlayerSettings>) {
    settings = { ...settings, ...patch };
    if (patch.stage_filter) stageFilter = patch.stage_filter;
    if (patch.stage_mode) stageMode = patch.stage_mode;
    try {
      settings = await saveSettings(patch);
    } catch {
      // keep optimistic UI update
    }
  }

  async function handleOpenZip() {
    const desktop = getDesktopApi();
    if (desktop) {
      const res = await desktop.pick_zip_file();
      if (res.cancelled) return;
      if (res.error) {
        showToast(res.error, 'error');
        return;
      }
      if (res.track_ref) {
        await loadAndPlayTrack(res.track_ref, res.meta, true);
      }
      return;
    }
    fileInputRef?.click();
  }

  async function handleFileInputChange(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    await openDroppedZip(file);
  }

  async function openDroppedZip(file: File) {
    try {
      showToast(`Opening ${file.name}…`);
      const { track_ref, meta } = await uploadZipFile(file);
      await loadAndPlayTrack(track_ref, meta, true);
    } catch (err) {
      showToast((err as Error).message || 'Could not open karaoke ZIP', 'error');
    }
  }

  async function handleAddFolderBrowse() {
    const desktop = getDesktopApi();
    if (desktop) {
      const res = await desktop.pick_folder();
      if (res.cancelled || !res.path) return;
      await handleAddFolderPath(res.path);
      return;
    }
    settingsOpen = true;
  }

  async function handleAddFolderPath(path: string) {
    try {
      const res = await addFolder(path, true);
      await refreshFolders();
      if (res.scan) {
        scanStatus = res.scan;
        if (res.scan.running) {
          beginScanPolling();
        } else {
          await refreshLibrary();
        }
      }
      showToast(`Scanning ${path}`);
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function handleRemoveFolder(path: string) {
    try {
      await removeFolder(path);
      await refreshFolders();
      showToast('Folder removed from scan list');
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function handleRescanAll() {
    if (folders.length === 0) {
      await handleAddFolderBrowse();
      return;
    }
    try {
      scanStatus = await triggerScan();
      if (scanStatus.running) {
        beginScanPolling();
      } else {
        await refreshLibrary();
      }
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function handleCleanMissing() {
    try {
      const res = await cleanMissing();
      stats = res.stats;
      await refreshLibrary();
      showToast(
        res.removed > 0
          ? `Cleaned ${res.removed} missing ${res.removed === 1 ? 'entry' : 'entries'}`
          : 'Library is already clean'
      );
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function handleToggleFavoriteSong(song: Song) {
    try {
      const updated = await toggleFavorite(song.id);
      songs = songs.map((s) => (s.id === updated.id ? updated : s));
      if (track && track.song_id === updated.id) {
        track = { ...track, favorite: updated.favorite };
      }
      if (activeTab === 'favorites' && !updated.favorite) {
        songs = songs.filter((s) => s.id !== updated.id);
      }
      const lib = await getLibrary({
        q: searchQuery.trim() || undefined,
        sort: sortMode,
        favorites: activeTab === 'favorites',
        vocals: filterVocals,
      });
      stats = lib.stats;
    } catch (err) {
      showToast((err as Error).message, 'error');
    }
  }

  async function handleToggleFavoriteCurrent() {
    if (!track || track.song_id === null) return;
    const match = songs.find((s) => s.id === track!.song_id);
    if (match) {
      await handleToggleFavoriteSong(match);
    } else {
      const updated = await toggleFavorite(track.song_id);
      track = { ...track, favorite: updated.favorite };
    }
  }

  // Queue operations
  function enqueueSong(song: Song) {
    queue = [
      ...queue,
      { uid: `${song.id}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`, song, singer: '' },
    ];
    showToast(`Queued "${song.title}" (#${queue.length})`);
  }

  async function playQueueIndex(index: number) {
    const item = queue[index];
    if (!item) return;
    queue = queue.filter((_, i) => i !== index);
    await loadAndPlayTrack(String(item.song.id), undefined, true);
  }

  function removeQueueIndex(index: number) {
    queue = queue.filter((_, i) => i !== index);
  }

  function moveQueueItem(from: number, to: number) {
    if (to < 0 || to >= queue.length) return;
    const next = [...queue];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    queue = next;
  }

  function updateQueueSinger(uid: string, singer: string) {
    queue = queue.map((q) => (q.uid === uid ? { ...q, singer } : q));
  }

  async function playNextInQueue() {
    if (queue.length === 0) return;
    await playQueueIndex(0);
  }

  // Pop-Out 2nd Monitor Stage Window
  async function handleToggleStagePopup() {
    const desktop = getDesktopApi();
    if (desktop) {
      if (stagePopupOpen) {
        await desktop.close_stage_window();
        stagePopupOpen = false;
      } else {
        await desktop.open_stage_window();
        stagePopupOpen = true;
      }
      return;
    }

    if (browserStagePopup && !browserStagePopup.closed) {
      browserStagePopup.close();
      browserStagePopup = null;
      stagePopupOpen = false;
      return;
    }
    browserStagePopup = window.open(
      '/stage',
      'ghosttrax-stage',
      'width=1024,height=720,menubar=no,toolbar=no,location=no,status=no'
    );
    if (browserStagePopup) {
      stagePopupOpen = true;
    } else {
      showToast('Pop-up blocked by browser — allow pop-ups for Stage window', 'error');
    }
  }

  async function handleToggleFullscreen() {
    if (document.fullscreenElement) {
      await document.exitFullscreen().catch(() => {});
      return;
    }
    if (stageWellContainer) {
      await stageWellContainer.requestFullscreen().catch(async () => {
        const desktop = getDesktopApi();
        await desktop?.toggle_fullscreen();
      });
      return;
    }
    const desktop = getDesktopApi();
    await desktop?.toggle_fullscreen();
  }

  // Search debounce
  let searchTimer: ReturnType<typeof setTimeout> | null = null;
  function handleSearchChange(val: string) {
    searchQuery = val;
    if (searchTimer) clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      refreshLibrary();
    }, 110);
  }

  // Global drag-and-drop handlers
  function onDragEnter(e: DragEvent) {
    if (e.dataTransfer?.types.includes('Files')) {
      e.preventDefault();
      dragDepth++;
    }
  }

  function onDragOver(e: DragEvent) {
    if (e.dataTransfer?.types.includes('Files')) {
      e.preventDefault();
    }
  }

  function onDragLeave(e: DragEvent) {
    if (e.dataTransfer?.types.includes('Files')) {
      e.preventDefault();
      dragDepth = Math.max(0, dragDepth - 1);
    }
  }

  async function onDrop(e: DragEvent) {
    e.preventDefault();
    dragDepth = 0;
    const files = e.dataTransfer?.files;
    if (!files || files.length === 0) return;
    const zip = Array.from(files).find((f) => f.name.toLowerCase().endsWith('.zip')) ?? files[0];
    if (zip) {
      await openDroppedZip(zip);
    }
  }

  onMount(() => {
    if (isStageRoute) return;

    // BroadcastChannel for 2nd-monitor Pop-Out Stage
    const bc = new BroadcastChannel('ghosttrax-stage-sync');
    stageChannel = bc;
    bc.onmessage = (ev: MessageEvent<StageBroadcastMessage>) => {
      const msg = ev.data;
      if (msg?.type === 'stage-hello') {
        stagePopupOpen = true;
        if (track) {
          bc.postMessage({
            type: 'load-track',
            trackRef: track.track_ref,
            meta: $state.snapshot(track),
            lyrics: $state.snapshot(lyrics),
          } satisfies StageBroadcastMessage);
        }
      } else if (msg?.type === 'stage-bye') {
        stagePopupOpen = false;
      }
    };

    // Auto-advance queue when track finishes
    audio.onEnded(() => {
      playing = false;
      if (settings.autoplay_queue && queue.length > 0) {
        playNextInQueue();
      }
    });

    // Initial bootstrap
    (async () => {
      try {
        const [health, cfg, flds, initial, scan] = await Promise.all([
          getHealth(),
          getSettings(),
          getFolders(),
          getInitialTrack(),
          getScanStatus(),
        ]);
        version = health.version;
        isDesktop = health.desktop || Boolean(getDesktopApi());
        stats = health.stats;
        settings = cfg;
        stageFilter = cfg.stage_filter;
        stageMode = cfg.stage_mode;
        syncOffsetMs = cfg.sync_offset_ms;
        applyPreset(cfg.default_preset || 'karaoke');
        folders = flds;
        scanStatus = scan;
        if (scan.running) beginScanPolling();

        await refreshLibrary();
        if (initial) {
          await loadAndPlayTrack(initial.track_ref, initial, true);
        }
      } catch (err) {
        showToast((err as Error).message || 'Could not reach local GhostTrax backend', 'error');
      }
    })();

    // 60fps animation loop for playhead, live VU meters, spectrum, and stage broadcast
    let rafId = 0;
    let lastSyncPush = 0;
    const loop = (now: number) => {
      if (audio.isPlaying) {
        currentTime = audio.getCurrentTime();
      }
      const sampled = audio.sampleMeters();
      meters = sampled;

      if (stagePopupOpen && now - lastSyncPush > 32) {
        lastSyncPush = now;
        bc.postMessage({
          type: 'sync',
          time: currentTime,
          playing,
          syncOffsetMs,
          stageMode,
          stageFilter,
          ambientGlow: settings.ambient_glow,
          bassEnergy: sampled.master.bass,
          upNext: $state.snapshot(upNextInfo),
        } satisfies StageBroadcastMessage);
      }
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);

    // Keyboard shortcuts
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput =
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable);

      if (e.key === 'Escape') {
        if (settingsOpen) {
          settingsOpen = false;
        } else if (document.fullscreenElement) {
          document.exitFullscreen().catch(() => {});
        } else if (inInput && target) {
          target.blur();
        }
        return;
      }

      if (inInput) return;

      if (e.code === 'Space') {
        e.preventDefault();
        togglePlay();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        skipBy(-5);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        skipBy(5);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        skipBy(30);
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        skipBy(-30);
      } else if (e.key === 'm' || e.key === 'M') {
        e.preventDefault();
        cyclePreset();
      } else if (e.key === 'f' || e.key === 'F') {
        e.preventDefault();
        handleToggleFullscreen();
      } else if (e.key === 'p' || e.key === 'P') {
        e.preventDefault();
        handleToggleStagePopup();
      } else if (e.key === 'l' || e.key === 'L') {
        e.preventDefault();
        if (track?.has_lyrics || lyricsOpen) lyricsOpen = !lyricsOpen;
      } else if (e.key === 'b' || e.key === 'B') {
        e.preventDefault();
        sidebarOpen = !sidebarOpen;
      } else if (e.key === 'o' || e.key === 'O') {
        e.preventDefault();
        handleOpenZip();
      } else if (e.key === ',') {
        e.preventDefault();
        settingsOpen = !settingsOpen;
      } else if (e.key === '/') {
        e.preventDefault();
        sidebarOpen = true;
        if (activeTab === 'queue') activeTab = 'library';
        requestAnimationFrame(() => searchInputRef?.focus());
      } else if (e.key === '[') {
        e.preventDefault();
        handleSetSemitones(semitones - 1);
      } else if (e.key === ']') {
        e.preventDefault();
        handleSetSemitones(semitones + 1);
      } else if (e.key === '0') {
        e.preventDefault();
        handleSetSemitones(0);
      }
    };

    window.addEventListener('keydown', onKeyDown);

    return () => {
      cancelAnimationFrame(rafId);
      if (scanPollTimer) clearInterval(scanPollTimer);
      window.removeEventListener('keydown', onKeyDown);
      bc.close();
      audio.dispose();
    };
  });
</script>

{#if isStageRoute}
  <StagePopup />
{:else}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="shell"
    ondragenter={onDragEnter}
    ondragover={onDragOver}
    ondragleave={onDragLeave}
    ondrop={onDrop}
  >
    <input
      bind:this={fileInputRef}
      type="file"
      accept=".zip"
      class="sr-file"
      onchange={handleFileInputChange}
    />

    <TopBar
      {track}
      {playing}
      {stageMode}
      {stageFilter}
      {stagePopupOpen}
      {lyricsOpen}
      {sidebarOpen}
      hasLyrics={Boolean(track?.has_lyrics)}
      hasGtx={Boolean(track?.has_gtx)}
      onToggleSidebar={() => (sidebarOpen = !sidebarOpen)}
      onOpenZip={handleOpenZip}
      onSetStageMode={(m) => {
        stageMode = m;
        updateSettingsPatch({ stage_mode: m });
      }}
      onSetStageFilter={(f) => {
        stageFilter = f;
        updateSettingsPatch({ stage_filter: f });
      }}
      onToggleLyrics={() => (lyricsOpen = !lyricsOpen)}
      onToggleStagePopup={handleToggleStagePopup}
      onToggleFullscreen={handleToggleFullscreen}
      onOpenSettings={() => (settingsOpen = true)}
    />

    <div class="workspace">
      {#if sidebarOpen}
        <LibrarySidebar
          {songs}
          {stats}
          {queue}
          currentTrackRef={track?.track_ref ?? null}
          {playing}
          {searchQuery}
          {sortMode}
          {filterVocals}
          {activeTab}
          {scanStatus}
          autoplayQueue={settings.autoplay_queue}
          bind:searchInputRef
          onTabChange={(t) => {
            activeTab = t;
            if (t !== 'queue') refreshLibrary();
          }}
          onSearchChange={handleSearchChange}
          onSortChange={(s) => {
            sortMode = s;
            refreshLibrary();
          }}
          onToggleVocalsFilter={() => {
            filterVocals = !filterVocals;
            refreshLibrary();
          }}
          onPlaySong={(s) => loadAndPlayTrack(String(s.id), undefined, true)}
          onEnqueueSong={enqueueSong}
          onToggleFavorite={handleToggleFavoriteSong}
          onAddFolder={handleAddFolderBrowse}
          onRescan={handleRescanAll}
          onCleanMissing={handleCleanMissing}
          onPlayQueueIndex={playQueueIndex}
          onRemoveQueueIndex={removeQueueIndex}
          onMoveQueueItem={moveQueueItem}
          onUpdateSinger={updateQueueSinger}
          onClearQueue={() => (queue = [])}
          onToggleAutoplayQueue={() =>
            updateSettingsPatch({ autoplay_queue: !settings.autoplay_queue })}
        />
      {/if}

      <main class="deck">
        <div bind:this={stageWellContainer} class="stage-host">
          <CdgStage
            {track}
            {decoder}
            {lyrics}
            {currentTime}
            {duration}
            {syncOffsetMs}
            {playing}
            loading={loadingTrack}
            {stageMode}
            {stageFilter}
            ambientGlow={settings.ambient_glow}
            bassEnergy={meters.master.bass}
            spectrum={meters.master.spectrum}
            {stagePopupOpen}
            hasLibraryTracks={songs.length > 0}
            upNext={upNextInfo}
            onTogglePlay={togglePlay}
            onToggleFullscreen={handleToggleFullscreen}
            onOpenZip={handleOpenZip}
            onAddFolder={handleAddFolderBrowse}
            onPlayFirst={() => {
              if (songs[0]) loadAndPlayTrack(String(songs[0].id), undefined, true);
            }}
          />
        </div>

        <WaveformScrubber
          {currentTime}
          {duration}
          {waveform}
          disabled={!track || loadingTrack}
          showVocalTrace={Boolean(track?.has_vocals)}
          onSeek={seekTo}
        />

        <ConsoleMixer
          {track}
          {playing}
          hasNextInQueue={queue.length > 0}
          queueCount={queue.length}
          {preset}
          {volumes}
          {muted}
          {solo}
          {masterVolume}
          {masterMuted}
          {semitones}
          {syncOffsetMs}
          {meters}
          onTogglePlay={togglePlay}
          onStop={stopPlayback}
          onSkip={skipBy}
          onPlayNext={playNextInQueue}
          onApplyPreset={applyPreset}
          onVolumeChange={handleVolumeChange}
          onToggleMute={handleToggleMute}
          onToggleSolo={handleToggleSolo}
          onMasterVolumeChange={handleMasterVolume}
          onToggleMasterMute={handleToggleMasterMute}
          onSetSemitones={handleSetSemitones}
          onSetSyncOffset={handleSetSyncOffset}
          onToggleFavorite={handleToggleFavoriteCurrent}
        />
      </main>

      {#if lyricsOpen}
        <LyricsDrawer
          {lyrics}
          {currentTime}
          {syncOffsetMs}
          onSeek={seekTo}
          onClose={() => (lyricsOpen = false)}
        />
      {/if}
    </div>

    <SettingsModal
      open={settingsOpen}
      {folders}
      {settings}
      {version}
      {isDesktop}
      onClose={() => (settingsOpen = false)}
      onBrowseFolder={handleAddFolderBrowse}
      onAddFolderPath={handleAddFolderPath}
      onRemoveFolder={handleRemoveFolder}
      onUpdateSettings={updateSettingsPatch}
      onRescanAll={handleRescanAll}
      onCleanMissing={handleCleanMissing}
    />

    {#if dragDepth > 0}
      <div class="drop-curtain">
        <div class="drop-box">
          <div class="drop-icon">
            <Icon name="upload" size={28} />
          </div>
          <div class="drop-title">Drop karaoke .zip to play immediately</div>
          <div class="drop-sub">Supports standard MP3+CDG and GhostTrax multi-stem packages</div>
        </div>
      </div>
    {/if}

    {#if toast}
      <div class={['toast', toast.tone === 'error' && 'error']} role="status">
        {toast.text}
      </div>
    {/if}
  </div>
{/if}

<style>
  .shell {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    background: var(--bg-chassis);
    position: relative;
  }

  .sr-file {
    display: none;
  }

  .workspace {
    flex: 1;
    min-height: 0;
    display: flex;
    overflow: hidden;
  }

  .deck {
    flex: 1;
    min-width: 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .stage-host {
    flex: 1;
    min-height: 0;
    display: flex;
  }

  .stage-host:fullscreen {
    background: #040508;
  }

  .drop-curtain {
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(6, 7, 11, 0.84);
    backdrop-filter: blur(8px);
    display: flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
  }

  .drop-box {
    padding: 34px 48px;
    border-radius: var(--radius-xl);
    background: var(--bg-panel);
    border: 2px dashed var(--accent-mint);
    box-shadow: 0 0 50px -10px var(--accent-mint-glow);
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }

  .drop-icon {
    width: 56px;
    height: 56px;
    border-radius: 14px;
    background: var(--accent-mint-soft);
    color: var(--accent-mint);
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .drop-title {
    font-family: var(--font-display);
    font-size: 18px;
    font-weight: 700;
    color: var(--text-primary);
  }

  .drop-sub {
    font-size: 13px;
    color: var(--text-secondary);
  }

  .toast {
    position: fixed;
    top: 64px;
    right: 18px;
    z-index: 45;
    padding: 8px 14px;
    border-radius: var(--radius-pill);
    background: var(--bg-surface-hover);
    border: 1px solid var(--accent-mint-border);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.65);
    color: var(--text-primary);
    font-size: 12.5px;
    font-weight: 500;
    pointer-events: none;
  }

  .toast.error {
    border-color: var(--accent-magenta-border);
    color: #ff8fb8;
  }
</style>
