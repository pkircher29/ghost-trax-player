<script lang="ts">
  import Icon from './Icon.svelte';
  import type { FolderItem, MixPreset, PlayerSettings } from '../lib/types';

  interface Props {
    open: boolean;
    folders: FolderItem[];
    settings: PlayerSettings;
    version: string;
    isDesktop: boolean;
    onClose: () => void;
    onBrowseFolder: () => void;
    onAddFolderPath: (path: string) => void;
    onRemoveFolder: (path: string) => void;
    onUpdateSettings: (patch: Partial<PlayerSettings>) => void;
    onRescanAll: () => void;
    onCleanMissing: () => void;
  }

  let {
    open,
    folders,
    settings,
    version,
    isDesktop,
    onClose,
    onBrowseFolder,
    onAddFolderPath,
    onRemoveFolder,
    onUpdateSettings,
    onRescanAll,
    onCleanMissing,
  }: Props = $props();

  let tab = $state<'folders' | 'playback' | 'shortcuts'>('folders');
  let manualPath = $state('');

  function submitPath(e: SubmitEvent) {
    e.preventDefault();
    const trimmed = manualPath.trim();
    if (!trimmed) return;
    onAddFolderPath(trimmed);
    manualPath = '';
  }

  const shortcuts = [
    ['Space', 'Play / Pause'],
    ['← / →', 'Seek −5s / +5s'],
    ['↑ / ↓', 'Seek −30s / +30s'],
    ['[ / ]', 'Key Shift −1 / +1 semitone'],
    ['0', 'Reset Key Shift to 0 st'],
    ['M', 'Cycle Mix Preset (Karaoke → Guide → Full → Vocals)'],
    ['F', 'Toggle Stage Fullscreen'],
    ['P', 'Pop out 2nd-Monitor Stage Window'],
    ['L', 'Toggle Synced Lyrics Drawer'],
    ['B', 'Toggle Library Sidebar'],
    ['O', 'Open Karaoke .zip File'],
    ['/', 'Focus Library Search'],
    ['Esc', 'Exit Fullscreen / Close Dialog'],
  ];
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="backdrop" onclick={onClose}>
    <div
      class="modal"
      role="dialog"
      tabindex="-1"
      aria-modal="true"
      aria-label="GhostTrax Player Settings"
      onclick={(e) => e.stopPropagation()}
    >
      <header class="modal-head">
        <div class="head-title">
          <Icon name="settings" size={16} />
          <h2>Settings</h2>
        </div>
        <button class="icon-btn sm" onclick={onClose} aria-label="Close settings">
          <Icon name="x" size={16} />
        </button>
      </header>

      <div class="modal-tabs" role="tablist">
        <button
          role="tab"
          aria-selected={tab === 'folders'}
          class={['mtab', tab === 'folders' && 'active']}
          onclick={() => (tab = 'folders')}
        >
          <Icon name="folder" size={14} />
          <span>Library Folders</span>
        </button>
        <button
          role="tab"
          aria-selected={tab === 'playback'}
          class={['mtab', tab === 'playback' && 'active']}
          onclick={() => (tab = 'playback')}
        >
          <Icon name="sliders" size={14} />
          <span>Playback &amp; Stage</span>
        </button>
        <button
          role="tab"
          aria-selected={tab === 'shortcuts'}
          class={['mtab', tab === 'shortcuts' && 'active']}
          onclick={() => (tab = 'shortcuts')}
        >
          <Icon name="keyboard" size={14} />
          <span>Shortcuts &amp; About</span>
        </button>
      </div>

      <div class="modal-body">
        {#if tab === 'folders'}
          <div class="section">
            <div class="section-row">
              <div>
                <h3>Scanned Karaoke Folders</h3>
                <p class="desc">
                  GhostTrax indexes karaoke <code>.zip</code> archives and can optionally bundle loose <code>.cdg</code> + <code>.mp3</code> pairs.
                </p>
              </div>
              {#if isDesktop}
                <button class="btn-primary" onclick={onBrowseFolder}>
                  <Icon name="folder-plus" size={15} />
                  <span>Browse Folder…</span>
                </button>
              {/if}
            </div>

            <form class="path-form" onsubmit={submitPath}>
              <input
                type="text"
                class="path-input mono"
                bind:value={manualPath}
                placeholder="Paste folder path, e.g. D:\Karaoke\Library"
                aria-label="Karaoke folder path"
              />
              <button type="submit" class="btn-surface">Add &amp; Scan</button>
            </form>

            <div class="folder-list">
              {#if folders.length === 0}
                <div class="folder-empty">No library folders configured yet.</div>
              {:else}
                {#each folders as f (f.path)}
                  <div class="folder-row">
                    <div class="folder-info">
                      <Icon name="folder" size={15} />
                      <span class="folder-path mono">{f.path}</span>
                      {#if !f.exists}
                        <span class="missing-tag">Missing</span>
                      {/if}
                    </div>
                    <button
                      class="icon-btn sm danger"
                      onclick={() => onRemoveFolder(f.path)}
                      title="Remove folder from scan list"
                      aria-label="Remove {f.path}"
                    >
                      <Icon name="trash" size={14} />
                    </button>
                  </div>
                {/each}
              {/if}
            </div>

            <div class="toggle-row">
              <div>
                <div class="toggle-title">Auto-zip loose CDG + MP3 pairs</div>
                <div class="toggle-sub">
                  Bundles loose pairs into a <code>processed/</code> subfolder during scans.
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.auto_zip}
                onchange={(e) => onUpdateSettings({ auto_zip: e.currentTarget.checked })}
              />
            </div>

            <div class="maintenance-row">
              <button class="btn-surface" onclick={onRescanAll}>
                <Icon name="refresh" size={14} />
                <span>Rescan All Folders</span>
              </button>
              <button class="btn-surface" onclick={onCleanMissing}>
                <Icon name="trash" size={14} />
                <span>Clean Missing Entries</span>
              </button>
            </div>
          </div>
        {:else if tab === 'playback'}
          <div class="section">
            <div class="toggle-row">
              <div>
                <div class="toggle-title">Audio-reactive ambient stage glow</div>
                <div class="toggle-sub">
                  Subtle phosphor halo behind the karaoke monitor that breathes with the backing track.
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.ambient_glow}
                onchange={(e) => onUpdateSettings({ ambient_glow: e.currentTarget.checked })}
              />
            </div>

            <div class="toggle-row">
              <div>
                <div class="toggle-title">Auto-advance Up-Next queue</div>
                <div class="toggle-sub">
                  Automatically starts the next queued singer when the current song ends.
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.autoplay_queue}
                onchange={(e) => onUpdateSettings({ autoplay_queue: e.currentTarget.checked })}
              />
            </div>

            <div class="toggle-row">
              <div>
                <div class="toggle-title">Default Stem Mix Preset</div>
                <div class="toggle-sub">
                  Starting balance whenever you launch GhostTrax Player.
                </div>
              </div>
              <select
                class="pref-select"
                value={settings.default_preset}
                onchange={(e) =>
                  onUpdateSettings({ default_preset: e.currentTarget.value as MixPreset })}
              >
                <option value="karaoke">Karaoke (Music 100% · Vocals 0%)</option>
                <option value="guide">Guide 25% (Music 100% · Vocals 25%)</option>
                <option value="full">Full Mix (Music 100% · Vocals 100%)</option>
                <option value="vocals">Vocals Solo</option>
              </select>
            </div>
          </div>
        {:else}
          <div class="section">
            <div class="shortcuts-grid">
              {#each shortcuts as [key, label]}
                <div class="sc-row">
                  <kbd class="sc-key mono">{key}</kbd>
                  <span class="sc-label">{label}</span>
                </div>
              {/each}
            </div>

            <div class="about-strip">
              <img src="/icon-512.png" alt="GhostTrax" class="about-icon" />
              <div class="about-text">
                <div class="about-name">GhostTrax Player <span class="mono">v{version}</span></div>
                <div class="about-sub">
                  Free, open-source MIT CD+G &amp; multi-stem karaoke studio player. Zero license gates, zero FFmpeg required.
                </div>
              </div>
            </div>
          </div>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: rgba(4, 5, 9, 0.76);
    backdrop-filter: blur(8px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }

  .modal {
    width: min(640px, 100%);
    max-height: min(620px, 88vh);
    display: flex;
    flex-direction: column;
    border-radius: var(--radius-xl);
    background: var(--bg-panel);
    border: 1px solid var(--border-strong);
    box-shadow:
      0 28px 70px rgba(0, 0, 0, 0.78),
      var(--bevel-top);
    overflow: hidden;
  }

  .modal-head {
    padding: 14px 16px 14px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid var(--border-subtle);
  }

  .head-title {
    display: flex;
    align-items: center;
    gap: 9px;
    color: var(--text-primary);
  }

  .head-title h2 {
    margin: 0;
    font-family: var(--font-display);
    font-size: 16px;
    font-weight: 700;
  }

  .modal-tabs {
    display: flex;
    gap: 6px;
    padding: 10px 16px;
    background: var(--bg-chassis);
    border-bottom: 1px solid var(--border-subtle);
  }

  .mtab {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    height: 32px;
    padding: 0 12px;
    border-radius: var(--radius-sm);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--text-secondary);
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out);
  }

  .mtab:hover {
    color: var(--text-primary);
  }

  .mtab.active {
    background: var(--bg-surface);
    color: var(--accent-mint);
    box-shadow: var(--bevel-top);
  }

  .modal-body {
    flex: 1;
    overflow-y: auto;
    padding: 18px 20px 22px;
  }

  .section {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .section-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 14px;
  }

  h3 {
    margin: 0 0 4px;
    font-family: var(--font-display);
    font-size: 14px;
    font-weight: 600;
  }

  .desc {
    margin: 0;
    font-size: 12.5px;
    color: var(--text-secondary);
  }

  .desc code,
  .toggle-sub code {
    font-family: var(--font-mono);
    font-size: 11.5px;
    color: var(--accent-cyan);
  }

  .path-form {
    display: flex;
    gap: 8px;
  }

  .path-input {
    flex: 1;
    height: 34px;
    padding: 0 11px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    color: var(--text-primary);
    font-size: 12.5px;
  }

  .path-input:focus {
    outline: none;
    border-color: var(--accent-cyan-border);
  }

  .folder-list {
    border-radius: var(--radius-md);
    background: var(--bg-void);
    border: 1px solid var(--border-subtle);
    overflow: hidden;
  }

  .folder-empty {
    padding: 18px;
    text-align: center;
    font-size: 12.5px;
    color: var(--text-muted);
  }

  .folder-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 9px 12px;
    border-bottom: 1px solid var(--border-subtle);
  }

  .folder-row:last-child {
    border-bottom: none;
  }

  .folder-info {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    color: var(--text-secondary);
  }

  .folder-path {
    font-size: 12px;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .missing-tag {
    font-size: 10.5px;
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--accent-magenta-soft);
    color: var(--accent-magenta);
  }

  .toggle-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 11px 14px;
    border-radius: var(--radius-md);
    background: var(--bg-elevated);
    border: 1px solid var(--border-subtle);
  }

  .toggle-row input[type='checkbox'] {
    width: 18px;
    height: 18px;
    accent-color: var(--accent-mint);
    cursor: pointer;
    flex-shrink: 0;
  }

  .toggle-title {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-primary);
  }

  .toggle-sub {
    font-size: 12px;
    color: var(--text-secondary);
    margin-top: 2px;
  }

  .pref-select {
    height: 32px;
    padding: 0 10px;
    border-radius: var(--radius-sm);
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    color: var(--text-primary);
    font-size: 12.5px;
  }

  .maintenance-row {
    display: flex;
    gap: 8px;
  }

  .shortcuts-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px 14px;
  }

  .sc-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 6px 10px;
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    border: 1px solid var(--border-subtle);
  }

  .sc-key {
    font-size: 11px;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 4px;
    background: var(--bg-void);
    border: 1px solid var(--border-default);
    color: var(--accent-mint);
    flex-shrink: 0;
  }

  .sc-label {
    font-size: 12px;
    color: var(--text-secondary);
    text-align: right;
  }

  .about-strip {
    margin-top: 6px;
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 14px;
    border-radius: var(--radius-md);
    background: var(--bg-chassis);
    border: 1px solid var(--border-default);
  }

  .about-icon {
    width: 44px;
    height: 44px;
    border-radius: 10px;
    outline: 1px solid rgba(255, 255, 255, 0.12);
    flex-shrink: 0;
  }

  .about-name {
    font-family: var(--font-display);
    font-size: 14.5px;
    font-weight: 700;
    color: var(--text-primary);
  }

  .about-name span {
    font-size: 12px;
    color: var(--accent-mint);
    margin-left: 6px;
  }

  .about-sub {
    font-size: 12px;
    color: var(--text-secondary);
    margin-top: 3px;
  }

  .icon-btn.sm {
    width: 28px;
    height: 28px;
  }

  .icon-btn.danger:hover {
    color: #ff6b81;
  }
</style>
