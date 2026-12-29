<script lang="ts">
  import Icon from './Icon.svelte';
  import type { StageFilter, StageMode, TrackMeta } from '../lib/types';

  interface Props {
    track: TrackMeta | null;
    playing: boolean;
    stageMode: StageMode;
    stageFilter: StageFilter;
    stagePopupOpen: boolean;
    lyricsOpen: boolean;
    sidebarOpen: boolean;
    hasLyrics: boolean;
    hasGtx: boolean;
    onToggleSidebar: () => void;
    onOpenZip: () => void;
    onSetStageMode: (mode: StageMode) => void;
    onSetStageFilter: (filter: StageFilter) => void;
    onToggleLyrics: () => void;
    onToggleStagePopup: () => void;
    onToggleFullscreen: () => void;
    onOpenSettings: () => void;
  }

  let {
    track,
    playing,
    stageMode,
    stageFilter,
    stagePopupOpen,
    lyricsOpen,
    sidebarOpen,
    hasLyrics,
    hasGtx,
    onToggleSidebar,
    onOpenZip,
    onSetStageMode,
    onSetStageFilter,
    onToggleLyrics,
    onToggleStagePopup,
    onToggleFullscreen,
    onOpenSettings,
  }: Props = $props();
</script>

<header class="topbar">
  <div class="left">
    <button
      class={['icon-btn', sidebarOpen && 'active']}
      onclick={onToggleSidebar}
      title="Toggle library sidebar (B)"
      aria-label="Toggle library sidebar"
    >
      <Icon name="sidebar" size={16} />
    </button>

    <div class="brand">
      <img src="/icon-512.png" alt="GhostTrax" class="brand-icon" />
      <div class="brand-text">
        <span class="brand-name">GhostTrax</span>
        <span class="brand-sub">Player</span>
      </div>
    </div>

    {#if track}
      <div class="divider"></div>
      <div class="now-pill">
        <span class={['live-dot', playing && 'playing']}></span>
        {#if track.track_code}
          <span class="code mono">{track.track_code}</span>
        {/if}
        <span class="track-title">{track.title}</span>
        <span class="track-sep">—</span>
        <span class="track-artist">{track.artist}</span>
      </div>
    {/if}
  </div>

  <div class="right">
    {#if hasGtx}
      <div class="seg" role="group" aria-label="Stage render mode">
        <button
          class={['seg-btn', stageMode === 'cdg' && 'active']}
          onclick={() => onSetStageMode('cdg')}
          title="Classic 300×216 Redbook CD+G graphics"
        >
          CD+G
        </button>
        <button
          class={['seg-btn cyan', stageMode === 'hd' && 'active']}
          onclick={() => onSetStageMode('hd')}
          title="Crisp vector HD Lyrics synced from GhostTrax .gtx"
        >
          HD Lyrics
        </button>
      </div>
    {/if}

    {#if stageMode === 'cdg'}
      <div class="seg" role="group" aria-label="CD+G scaling filter">
        <button
          class={['seg-btn', stageFilter === 'smooth' && 'active']}
          onclick={() => onSetStageFilter('smooth')}
          title="Smooth upscaled CD+G graphics"
        >
          Smooth
        </button>
        <button
          class={['seg-btn', stageFilter === 'crisp' && 'active']}
          onclick={() => onSetStageFilter('crisp')}
          title="Pixel-exact retro CD+G scaling"
        >
          Crisp
        </button>
      </div>
    {/if}

    <button class="btn-surface open-btn" onclick={onOpenZip} title="Open karaoke .zip file (O)">
      <Icon name="upload" size={14} />
      <span>Open .zip</span>
    </button>

    <div class="divider"></div>

    <button
      class={['btn-ghost', lyricsOpen && 'active']}
      onclick={onToggleLyrics}
      disabled={!hasLyrics && !lyricsOpen}
      title="Toggle synced lyrics drawer (L)"
    >
      <Icon name="lyrics" size={15} />
      <span>Lyrics</span>
    </button>

    <button
      class={['btn-ghost stage-btn', stagePopupOpen && 'stage-live']}
      onclick={onToggleStagePopup}
      title="Pop out 2nd-monitor Stage display (P)"
    >
      <Icon name="stage" size={15} />
      <span>{stagePopupOpen ? 'Stage Live' : 'Pop-Out'}</span>
    </button>

    <button
      class="icon-btn"
      onclick={onToggleFullscreen}
      title="Fullscreen stage (F)"
      aria-label="Toggle fullscreen"
    >
      <Icon name="fullscreen" size={15} />
    </button>

    <button
      class="icon-btn"
      onclick={onOpenSettings}
      title="Settings & keyboard shortcuts (,)"
      aria-label="Open settings"
    >
      <Icon name="settings" size={16} />
    </button>
  </div>
</header>

<style>
  .topbar {
    height: var(--topbar-h);
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 0 14px;
    background: var(--bg-panel);
    border-bottom: 1px solid var(--border-default);
    box-shadow: var(--bevel-top);
  }

  .left,
  .right {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }

  .left {
    flex: 1;
  }

  .right {
    flex-shrink: 0;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 9px;
    flex-shrink: 0;
    padding-right: 4px;
  }

  .brand-icon {
    width: 30px;
    height: 30px;
    border-radius: 7px;
    outline: 1px solid rgba(255, 255, 255, 0.12);
    outline-offset: -1px;
    object-fit: cover;
    display: block;
  }

  .brand-text {
    display: flex;
    align-items: baseline;
    gap: 5px;
  }

  .brand-name {
    font-family: var(--font-display);
    font-weight: 700;
    font-size: 15.5px;
    letter-spacing: -0.02em;
    color: var(--text-primary);
  }

  .brand-sub {
    font-family: var(--font-display);
    font-weight: 500;
    font-size: 13px;
    color: var(--accent-mint);
  }

  .divider {
    width: 1px;
    height: 20px;
    background: var(--border-default);
    margin: 0 2px;
    flex-shrink: 0;
  }

  .now-pill {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
    padding: 5px 10px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    box-shadow: var(--bevel-recessed);
    max-width: 440px;
  }

  .live-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--text-muted);
    flex-shrink: 0;
    transition: background-color 180ms var(--ease-out), box-shadow 180ms var(--ease-out);
  }

  .live-dot.playing {
    background: var(--accent-mint);
    box-shadow: 0 0 8px var(--accent-mint);
  }

  .code {
    font-size: 11px;
    font-weight: 600;
    color: var(--accent-mint);
    background: var(--accent-mint-soft);
    padding: 1px 6px;
    border-radius: var(--radius-xs);
    flex-shrink: 0;
  }

  .track-title {
    font-size: 12.5px;
    font-weight: 600;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .track-sep {
    color: var(--text-muted);
    flex-shrink: 0;
  }

  .track-artist {
    font-size: 12.5px;
    color: var(--text-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    flex-shrink: 2;
  }

  .seg {
    display: inline-flex;
    padding: 2px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    box-shadow: var(--bevel-recessed);
  }

  .seg-btn {
    height: 28px;
    padding: 0 10px;
    border-radius: 4px;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .seg-btn:hover {
    color: var(--text-primary);
  }

  .seg-btn.active {
    background: var(--bg-surface-hover);
    color: var(--text-primary);
    box-shadow: var(--bevel-top);
  }

  .seg-btn.cyan.active {
    background: var(--accent-cyan-soft);
    color: var(--accent-cyan);
  }

  .stage-btn.stage-live {
    background: var(--accent-magenta-soft);
    border-color: var(--accent-magenta-border);
    color: var(--accent-magenta);
  }

  @media (max-width: 1120px) {
    .track-sep,
    .track-artist {
      display: none;
    }
    .open-btn span {
      display: none;
    }
  }
</style>
