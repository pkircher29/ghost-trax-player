<script lang="ts">
  import Icon from './Icon.svelte';
  import {
    formatDurationCompact,
    formatTime,
    type LibraryStats,
    type QueueItem,
    type ScanStatus,
    type Song,
    type SortMode,
  } from '../lib/types';

  interface Props {
    songs: Song[];
    stats: LibraryStats;
    queue: QueueItem[];
    currentTrackRef: string | null;
    playing: boolean;
    searchQuery: string;
    sortMode: SortMode;
    filterVocals: boolean;
    activeTab: 'library' | 'queue' | 'favorites';
    scanStatus: ScanStatus;
    autoplayQueue: boolean;
    searchInputRef?: HTMLInputElement | null;
    onTabChange: (tab: 'library' | 'queue' | 'favorites') => void;
    onSearchChange: (q: string) => void;
    onSortChange: (sort: SortMode) => void;
    onToggleVocalsFilter: () => void;
    onPlaySong: (song: Song) => void;
    onEnqueueSong: (song: Song) => void;
    onToggleFavorite: (song: Song) => void;
    onAddFolder: () => void;
    onRescan: () => void;
    onCleanMissing: () => void;
    onPlayQueueIndex: (index: number) => void;
    onRemoveQueueIndex: (index: number) => void;
    onMoveQueueItem: (from: number, to: number) => void;
    onUpdateSinger: (uid: string, singer: string) => void;
    onClearQueue: () => void;
    onToggleAutoplayQueue: () => void;
  }

  let {
    songs,
    stats,
    queue,
    currentTrackRef,
    playing,
    searchQuery,
    sortMode,
    filterVocals,
    activeTab,
    scanStatus,
    autoplayQueue,
    searchInputRef = $bindable(null),
    onTabChange,
    onSearchChange,
    onSortChange,
    onToggleVocalsFilter,
    onPlaySong,
    onEnqueueSong,
    onToggleFavorite,
    onAddFolder,
    onRescan,
    onCleanMissing,
    onPlayQueueIndex,
    onRemoveQueueIndex,
    onMoveQueueItem,
    onUpdateSinger,
    onClearQueue,
    onToggleAutoplayQueue,
  }: Props = $props();

  let scanPercent = $derived(
    scanStatus.total > 0 ? Math.min(100, Math.round((scanStatus.scanned / scanStatus.total) * 100)) : 0
  );
</script>

<aside class="sidebar" aria-label="Library and Queue">
  <div class="tabs" role="tablist">
    <button
      role="tab"
      aria-selected={activeTab === 'library'}
      class={['tab', activeTab === 'library' && 'active']}
      onclick={() => onTabChange('library')}
    >
      <span>Library</span>
      <span class="badge mono">{stats.total}</span>
    </button>
    <button
      role="tab"
      aria-selected={activeTab === 'queue'}
      class={['tab', activeTab === 'queue' && 'active']}
      onclick={() => onTabChange('queue')}
    >
      <span>Queue</span>
      <span class={['badge mono', queue.length > 0 && 'accent']}>{queue.length}</span>
    </button>
    <button
      role="tab"
      aria-selected={activeTab === 'favorites'}
      class={['tab', activeTab === 'favorites' && 'active']}
      onclick={() => onTabChange('favorites')}
    >
      <span>Favorites</span>
      <span class="badge mono">{stats.favorites}</span>
    </button>
  </div>

  {#if activeTab !== 'queue'}
    <div class="controls">
      <div class="search-wrap">
        <span class="search-icon">
          <Icon name="search" size={14} />
        </span>
        <input
          bind:this={searchInputRef}
          type="text"
          class="search-input"
          placeholder="Search song, artist, or code..."
          value={searchQuery}
          oninput={(e) => onSearchChange(e.currentTarget.value)}
          aria-label="Search karaoke library"
        />
        {#if searchQuery}
          <button
            class="clear-btn"
            onclick={() => onSearchChange('')}
            aria-label="Clear search"
          >
            <Icon name="x" size={13} />
          </button>
        {:else}
          <kbd class="kbd-hint mono">/</kbd>
        {/if}
      </div>

      <div class="filter-row">
        <button
          class={['chip', filterVocals && 'active']}
          onclick={onToggleVocalsFilter}
          title="Only show tracks with a separate Guide Vocal stem"
        >
          <span class="led cyan"></span>
          <span>Guide Vocals</span>
        </button>

        <div class="sort-wrap">
          <select
            class="sort-select"
            value={sortMode}
            onchange={(e) => onSortChange(e.currentTarget.value as SortMode)}
            aria-label="Sort songs"
          >
            <option value="artist">Artist A–Z</option>
            <option value="title">Title A–Z</option>
            <option value="code">Catalog Code</option>
            <option value="recent">Recently Played</option>
            <option value="plays">Most Sung</option>
            <option value="duration">Longest</option>
          </select>
        </div>
      </div>
    </div>
  {:else}
    <div class="queue-header">
      <label class="auto-toggle">
        <input
          type="checkbox"
          checked={autoplayQueue}
          onchange={onToggleAutoplayQueue}
        />
        <span>Auto-advance queue</span>
      </label>
      {#if queue.length > 0}
        <button class="clear-queue-btn" onclick={onClearQueue}>Clear all</button>
      {/if}
    </div>
  {/if}

  {#if scanStatus.running}
    <div class="scan-banner">
      <div class="scan-top">
        <span class="scan-label">Scanning library…</span>
        <span class="mono scan-pct">{scanStatus.scanned}/{scanStatus.total}</span>
      </div>
      <div class="scan-bar">
        <div class="scan-fill" style="width: {scanPercent}%"></div>
      </div>
      {#if scanStatus.current_file}
        <div class="scan-file">{scanStatus.current_file}</div>
      {/if}
    </div>
  {/if}

  <div class="list" role="list">
    {#if activeTab === 'queue'}
      {#if queue.length === 0}
        <div class="empty-state">
          <div class="empty-icon">
            <Icon name="queue" size={24} />
          </div>
          <p class="empty-title">Queue is empty</p>
          <p class="empty-sub">
            Hover any song in your Library and click <strong>+</strong> to line up singers for your set.
          </p>
        </div>
      {:else}
        {#each queue as item, idx (item.uid)}
          <div class="queue-row" role="listitem">
            <span class="q-num mono">{idx + 1}</span>
            <div class="q-main">
              <button class="q-title-btn" onclick={() => onPlayQueueIndex(idx)}>
                <span class="row-title">{item.song.title}</span>
                <span class="row-artist">{item.song.artist}</span>
              </button>
              <input
                type="text"
                class="singer-input"
                placeholder="Add singer name…"
                value={item.singer}
                oninput={(e) => onUpdateSinger(item.uid, e.currentTarget.value)}
                aria-label="Singer name for {item.song.title}"
              />
            </div>
            <div class="q-actions">
              <button
                class="mini-btn"
                disabled={idx === 0}
                onclick={() => onMoveQueueItem(idx, idx - 1)}
                title="Move up"
                aria-label="Move up"
              >
                <Icon name="arrow-up" size={13} />
              </button>
              <button
                class="mini-btn"
                disabled={idx === queue.length - 1}
                onclick={() => onMoveQueueItem(idx, idx + 1)}
                title="Move down"
                aria-label="Move down"
              >
                <Icon name="arrow-down" size={13} />
              </button>
              <button
                class="mini-btn danger"
                onclick={() => onRemoveQueueIndex(idx)}
                title="Remove from queue"
                aria-label="Remove from queue"
              >
                <Icon name="x" size={13} />
              </button>
            </div>
          </div>
        {/each}
      {/if}
    {:else if songs.length === 0}
      <div class="empty-state">
        <div class="empty-icon">
          <Icon name={activeTab === 'favorites' ? 'heart' : 'disc'} size={24} />
        </div>
        {#if activeTab === 'favorites'}
          <p class="empty-title">No favorites yet</p>
          <p class="empty-sub">Click the heart on any track to bookmark your go-to songs.</p>
        {:else if searchQuery || filterVocals}
          <p class="empty-title">No matching tracks</p>
          <p class="empty-sub">Try clearing your search or stem filter.</p>
        {:else}
          <p class="empty-title">Your karaoke library is empty</p>
          <p class="empty-sub">Add a folder of MP3+CDG or GhostTrax .zip tracks to get started.</p>
          <button class="btn-primary empty-cta" onclick={onAddFolder}>
            <Icon name="folder-plus" size={15} />
            <span>Add Karaoke Folder</span>
          </button>
        {/if}
      </div>
    {:else}
      {#each songs as song (song.id)}
        <div class={['song-row', currentTrackRef === String(song.id) && 'active']} role="listitem">
          <button
            class="song-main"
            onclick={() => onPlaySong(song)}
            title="Play {song.artist} — {song.title}"
          >
            <div class="song-badge">
              {#if currentTrackRef === String(song.id) && playing}
                <div class="eq-bars" aria-label="Playing">
                  <span></span><span></span><span></span>
                </div>
              {:else if song.track_code}
                <span class="code-pill mono">{song.track_code}</span>
              {:else}
                <span class="code-pill mono muted">CDG</span>
              {/if}
            </div>

            <div class="song-meta">
              <div class="row-title">{song.title}</div>
              <div class="row-artist">{song.artist}</div>
            </div>

            <div class="song-right">
              <div class="stem-leds" title="Available stems & features">
                <span class="led mint" title="Backing Music"></span>
                {#if song.has_vocals}
                  <span class="led cyan" title="Guide Vocals stem"></span>
                {/if}
                {#if song.has_harmony}
                  <span class="led magenta" title="Harmony stem"></span>
                {/if}
                {#if song.has_gtx}
                  <span class="hd-tag mono" title="Synced HD Lyrics (.gtx)">HD</span>
                {/if}
              </div>
              <span class="dur mono">{song.duration > 0 ? formatTime(song.duration) : '--:--'}</span>
            </div>
          </button>

          <div class="row-actions">
            <button
              class="mini-btn"
              onclick={() => onEnqueueSong(song)}
              title="Add to Up-Next Queue"
              aria-label="Add {song.title} to queue"
            >
              <Icon name="plus" size={14} />
            </button>
            <button
              class={['mini-btn', song.favorite && 'fav']}
              onclick={() => onToggleFavorite(song)}
              title={song.favorite ? 'Remove favorite' : 'Add to favorites'}
              aria-label="Toggle favorite for {song.title}"
            >
              <Icon name={song.favorite ? 'heart-filled' : 'heart'} size={13} />
            </button>
          </div>
        </div>
      {/each}
    {/if}
  </div>

  <footer class="sidebar-footer">
    <div class="footer-stats mono">
      <span>{stats.total} {stats.total === 1 ? 'track' : 'tracks'}</span>
      <span class="dot">·</span>
      <span>{formatDurationCompact(stats.total_duration)}</span>
    </div>
    <div class="footer-actions">
      <button class="footer-btn" onclick={onAddFolder} title="Add karaoke folder">
        <Icon name="folder-plus" size={14} />
        <span>Folder</span>
      </button>
      <button
        class="icon-btn sm"
        onclick={onRescan}
        disabled={scanStatus.running}
        title="Rescan library folders"
        aria-label="Rescan library"
      >
        <Icon name="refresh" size={14} />
      </button>
      <button
        class="icon-btn sm"
        onclick={onCleanMissing}
        title="Remove missing files from database"
        aria-label="Clean missing tracks"
      >
        <Icon name="trash" size={14} />
      </button>
    </div>
  </footer>
</aside>

<style>
  .sidebar {
    width: var(--sidebar-w);
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    background: var(--bg-panel);
    border-right: 1px solid var(--border-default);
    min-height: 0;
  }

  .tabs {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 4px;
    padding: 10px 10px 8px;
    border-bottom: 1px solid var(--border-subtle);
  }

  .tab {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 32px;
    border-radius: var(--radius-sm);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .tab:hover {
    color: var(--text-primary);
    background: rgba(255, 255, 255, 0.03);
  }

  .tab.active {
    background: var(--bg-surface);
    color: var(--text-primary);
    box-shadow: var(--bevel-top);
  }

  .badge {
    font-size: 10.5px;
    padding: 1px 5px;
    border-radius: var(--radius-pill);
    background: rgba(255, 255, 255, 0.06);
    color: var(--text-muted);
  }

  .tab.active .badge {
    color: var(--text-secondary);
  }

  .badge.accent {
    background: var(--accent-magenta-soft);
    color: var(--accent-magenta);
  }

  .controls {
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    border-bottom: 1px solid var(--border-subtle);
  }

  .search-wrap {
    position: relative;
    display: flex;
    align-items: center;
  }

  .search-icon {
    position: absolute;
    left: 10px;
    color: var(--text-muted);
    pointer-events: none;
    display: flex;
  }

  .search-input {
    width: 100%;
    height: 36px;
    padding: 0 32px 0 32px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    box-shadow: var(--bevel-recessed);
    color: var(--text-primary);
    font-size: 13px;
    transition: border-color var(--dur-fast) var(--ease-out);
  }

  .search-input::placeholder {
    color: var(--text-muted);
  }

  .search-input:focus {
    outline: none;
    border-color: var(--accent-cyan-border);
  }

  .kbd-hint {
    position: absolute;
    right: 8px;
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--bg-elevated);
    border: 1px solid var(--border-default);
    font-size: 10.5px;
    color: var(--text-muted);
    pointer-events: none;
  }

  .clear-btn {
    position: absolute;
    right: 6px;
    width: 24px;
    height: 24px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 4px;
    color: var(--text-secondary);
  }

  .clear-btn:hover {
    background: var(--bg-surface);
    color: var(--text-primary);
  }

  .filter-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 28px;
    padding: 0 10px;
    border-radius: var(--radius-pill);
    background: var(--bg-elevated);
    border: 1px solid var(--border-subtle);
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      border-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .chip:hover {
    border-color: var(--border-default);
    color: var(--text-primary);
  }

  .chip.active {
    background: var(--accent-cyan-soft);
    border-color: var(--accent-cyan-border);
    color: var(--accent-cyan);
  }

  .sort-select {
    height: 28px;
    padding: 0 8px;
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    border: 1px solid var(--border-subtle);
    color: var(--text-secondary);
    font-size: 12px;
    cursor: pointer;
  }

  .sort-select:hover {
    border-color: var(--border-default);
    color: var(--text-primary);
  }

  .queue-header {
    padding: 10px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid var(--border-subtle);
  }

  .auto-toggle {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    color: var(--text-secondary);
    cursor: pointer;
  }

  .auto-toggle input {
    accent-color: var(--accent-mint);
  }

  .clear-queue-btn {
    font-size: 12px;
    color: var(--text-muted);
    padding: 3px 8px;
    border-radius: 4px;
  }

  .clear-queue-btn:hover {
    background: var(--bg-surface);
    color: var(--accent-magenta);
  }

  .scan-banner {
    padding: 8px 12px;
    background: var(--bg-elevated);
    border-bottom: 1px solid var(--border-default);
  }

  .scan-top {
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    margin-bottom: 5px;
  }

  .scan-label {
    color: var(--accent-mint);
    font-weight: 500;
  }

  .scan-pct {
    color: var(--text-secondary);
  }

  .scan-bar {
    height: 3px;
    border-radius: 99px;
    background: var(--bg-void);
    overflow: hidden;
  }

  .scan-fill {
    height: 100%;
    background: var(--accent-mint);
    transition: width 160ms linear;
  }

  .scan-file {
    margin-top: 4px;
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .list {
    flex: 1;
    overflow-y: auto;
    min-height: 0;
  }

  .song-row {
    position: relative;
    display: flex;
    align-items: center;
    border-bottom: 1px solid var(--border-subtle);
    transition: background-color var(--dur-fast) var(--ease-out);
  }

  .song-row:hover {
    background: rgba(255, 255, 255, 0.032);
  }

  .song-row.active {
    background: linear-gradient(90deg, rgba(34, 240, 137, 0.11), rgba(34, 240, 137, 0.02));
  }

  .song-row.active::before {
    content: '';
    position: absolute;
    left: 0;
    top: 4px;
    bottom: 4px;
    width: 3px;
    border-radius: 0 3px 3px 0;
    background: var(--accent-mint);
    box-shadow: 0 0 10px var(--accent-mint-glow);
  }

  .song-main {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 6px 9px 12px;
    text-align: left;
  }

  .song-badge {
    width: 60px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .code-pill {
    display: inline-block;
    min-width: 54px;
    max-width: 64px;
    text-align: center;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    padding: 2px 5px;
    border-radius: var(--radius-xs);
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    font-size: 10.5px;
    font-weight: 500;
    color: var(--text-secondary);
  }

  .song-row.active .code-pill {
    color: var(--accent-mint);
    border-color: var(--accent-mint-border);
    background: var(--accent-mint-soft);
  }

  .code-pill.muted {
    color: var(--text-muted);
  }

  .eq-bars {
    display: flex;
    align-items: flex-end;
    gap: 2.5px;
    height: 15px;
  }

  .eq-bars span {
    width: 3px;
    border-radius: 1.5px;
    background: var(--accent-mint);
    animation: eqPulse 0.9s ease-in-out infinite alternate;
  }

  .eq-bars span:nth-child(1) {
    height: 60%;
    animation-delay: 0s;
  }

  .eq-bars span:nth-child(2) {
    height: 100%;
    animation-delay: 0.22s;
  }

  .eq-bars span:nth-child(3) {
    height: 45%;
    animation-delay: 0.44s;
  }

  @keyframes eqPulse {
    from {
      transform: scaleY(0.32);
    }
    to {
      transform: scaleY(1);
    }
  }

  .song-meta {
    flex: 1;
    min-width: 0;
  }

  .row-title {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .song-row.active .row-title {
    color: var(--accent-mint);
  }

  .row-artist {
    font-size: 12px;
    color: var(--text-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-top: 1px;
  }

  .song-right {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 3px;
    flex-shrink: 0;
  }

  .stem-leds {
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .led {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    display: inline-block;
  }

  .led.mint {
    background: var(--accent-mint);
    box-shadow: 0 0 6px rgba(34, 240, 137, 0.45);
  }

  .led.cyan {
    background: var(--accent-cyan);
    box-shadow: 0 0 6px rgba(56, 228, 255, 0.45);
  }

  .led.magenta {
    background: var(--accent-magenta);
    box-shadow: 0 0 6px rgba(244, 63, 160, 0.45);
  }

  .hd-tag {
    font-size: 9px;
    font-weight: 700;
    padding: 0 4px;
    border-radius: 3px;
    background: var(--accent-cyan-soft);
    color: var(--accent-cyan);
    line-height: 13px;
  }

  .dur {
    font-size: 11px;
    color: var(--text-muted);
  }

  .row-actions {
    display: flex;
    align-items: center;
    gap: 2px;
    padding-right: 8px;
    opacity: 0.45;
    transition: opacity var(--dur-fast) var(--ease-out);
  }

  .song-row:hover .row-actions,
  .song-row:focus-within .row-actions {
    opacity: 1;
  }

  .mini-btn {
    width: 26px;
    height: 26px;
    border-radius: 5px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out),
      transform var(--dur-fast) var(--ease-out);
  }

  .mini-btn:hover:not(:disabled) {
    background: var(--bg-surface-hover);
    color: var(--text-primary);
  }

  .mini-btn:active:not(:disabled) {
    transform: scale(0.92);
  }

  .mini-btn.fav {
    color: var(--accent-magenta);
  }

  .mini-btn.danger:hover:not(:disabled) {
    color: #ff6b81;
  }

  /* Queue rows */
  .queue-row {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 10px 10px 10px 12px;
    border-bottom: 1px solid var(--border-subtle);
  }

  .q-num {
    width: 20px;
    height: 20px;
    border-radius: 5px;
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    color: var(--accent-magenta);
    font-size: 11px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-top: 2px;
    flex-shrink: 0;
  }

  .q-main {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }

  .q-title-btn {
    text-align: left;
    display: flex;
    flex-direction: column;
  }

  .q-title-btn:hover .row-title {
    color: var(--accent-mint);
  }

  .singer-input {
    width: 100%;
    height: 26px;
    padding: 0 8px;
    border-radius: 4px;
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    color: var(--text-primary);
    font-size: 12px;
  }

  .singer-input::placeholder {
    color: var(--text-muted);
  }

  .singer-input:focus {
    outline: none;
    border-color: var(--accent-magenta-border);
  }

  .q-actions {
    display: flex;
    align-items: center;
    gap: 1px;
    flex-shrink: 0;
  }

  .empty-state {
    padding: 44px 24px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }

  .empty-icon {
    width: 48px;
    height: 48px;
    border-radius: 12px;
    background: var(--bg-elevated);
    border: 1px solid var(--border-default);
    color: var(--text-muted);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 4px;
  }

  .empty-title {
    margin: 0;
    font-family: var(--font-display);
    font-size: 14.5px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .empty-sub {
    margin: 0;
    font-size: 12.5px;
    color: var(--text-secondary);
    max-width: 240px;
    line-height: 1.5;
  }

  .empty-cta {
    margin-top: 8px;
  }

  .sidebar-footer {
    height: 44px;
    flex-shrink: 0;
    padding: 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: var(--bg-chassis);
    border-top: 1px solid var(--border-default);
  }

  .footer-stats {
    font-size: 11.5px;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .footer-actions {
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .footer-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 28px;
    padding: 0 9px;
    border-radius: 5px;
    background: var(--bg-elevated);
    border: 1px solid var(--border-default);
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .footer-btn:hover {
    background: var(--bg-surface-hover);
    color: var(--text-primary);
  }

  .icon-btn.sm {
    width: 28px;
    height: 28px;
  }

  @media (max-width: 1100px) {
    .sidebar {
      width: 286px;
    }
    .song-badge {
      width: 56px;
    }
    .code-pill {
      min-width: 50px;
      font-size: 10px;
    }
  }
</style>
