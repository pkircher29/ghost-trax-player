<script lang="ts">
  import Icon from './Icon.svelte';
  import { findActiveLyricIndex } from '../lib/lyrics-sync';
  import { formatTime, type LyricsPayload } from '../lib/types';

  interface Props {
    lyrics: LyricsPayload | null;
    currentTime: number;
    syncOffsetMs: number;
    onSeek: (seconds: number) => void;
    onClose: () => void;
  }

  let { lyrics, currentTime, syncOffsetMs, onSeek, onClose }: Props = $props();

  let scrollEl = $state<HTMLDivElement | null>(null);
  let syncedTime = $derived(Math.max(0, currentTime + syncOffsetMs / 1000));

  let activeIdx = $derived.by(() => {
    if (!lyrics || !lyrics.has_gtx || !lyrics.lines.length) return -1;
    return findActiveLyricIndex(lyrics.lines, syncedTime);
  });

  // Auto-scroll active lyric line into center smoothly
  $effect(() => {
    const idx = activeIdx;
    const container = scrollEl;
    if (idx < 0 || !container) return;
    const activeNode = container.querySelector<HTMLElement>(`[data-line-idx="${idx}"]`);
    if (activeNode) {
      activeNode.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  });
</script>

<aside class="lyrics-drawer" aria-label="Synced Lyrics">
  <header class="drawer-head">
    <div class="head-left">
      <Icon name="lyrics" size={15} />
      <span class="head-title">Lyrics</span>
      {#if lyrics?.has_gtx}
        <span class="sync-tag mono">Synced</span>
      {/if}
    </div>
    <button class="icon-btn sm" onclick={onClose} aria-label="Close lyrics drawer">
      <Icon name="x" size={15} />
    </button>
  </header>

  <div bind:this={scrollEl} class="drawer-body">
    {#if !lyrics || lyrics.lines.length === 0}
      <div class="empty">
        <p>No text lyrics bundled in this karaoke package.</p>
        <p class="sub">Classic CD+G graphics still render directly on the main stage.</p>
      </div>
    {:else}
      {#each lyrics.lines as line, idx (idx)}
        <button
          data-line-idx={idx}
          class={[
            'lyric-line',
            idx === activeIdx && 'current',
            activeIdx >= 0 && idx < activeIdx && 'past',
          ]}
          disabled={line.start === null}
          onclick={() => {
            if (line.start !== null) onSeek(line.start);
          }}
          title={line.start !== null ? `Jump to ${formatTime(line.start)}` : undefined}
        >
          {#if line.start !== null}
            <span class="ts mono">{formatTime(line.start)}</span>
          {/if}
          <span class="text">
            {#if line.words.length > 0 && idx === activeIdx}
              {#each line.words as word, wIdx}
                <span
                  class={[
                    'word',
                    syncedTime >= word.start && 'sung',
                    syncedTime >= word.start && syncedTime <= word.end + 0.08 && 'now',
                  ]}
                >{word.text}</span>{#if wIdx < line.words.length - 1}{' '}{/if}
              {/each}
            {:else}
              {line.text}
            {/if}
          </span>
        </button>
      {/each}
    {/if}
  </div>
</aside>

<style>
  .lyrics-drawer {
    width: var(--lyrics-w);
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    background: var(--bg-panel);
    border-left: 1px solid var(--border-default);
    min-height: 0;
  }

  .drawer-head {
    height: 44px;
    flex-shrink: 0;
    padding: 0 12px 0 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid var(--border-subtle);
  }

  .head-left {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--text-primary);
  }

  .head-title {
    font-family: var(--font-display);
    font-size: 13.5px;
    font-weight: 600;
  }

  .sync-tag {
    font-size: 10px;
    font-weight: 600;
    padding: 1px 6px;
    border-radius: 4px;
    background: var(--accent-cyan-soft);
    color: var(--accent-cyan);
  }

  .icon-btn.sm {
    width: 28px;
    height: 28px;
  }

  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 12px 10px 32px;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .lyric-line {
    width: 100%;
    text-align: left;
    display: flex;
    align-items: baseline;
    gap: 10px;
    padding: 7px 10px;
    border-radius: var(--radius-sm);
    border: 1px solid transparent;
    color: var(--text-secondary);
    font-size: 13px;
    line-height: 1.45;
    transition: background-color var(--dur-fast) var(--ease-out),
      color var(--dur-fast) var(--ease-out),
      border-color var(--dur-fast) var(--ease-out);
  }

  .lyric-line:hover:not(:disabled) {
    background: rgba(255, 255, 255, 0.04);
    color: var(--text-primary);
  }

  .lyric-line.past {
    color: var(--text-muted);
  }

  .lyric-line.current {
    background: var(--accent-mint-soft);
    border-color: var(--accent-mint-border);
    color: var(--text-primary);
    font-weight: 600;
  }

  .ts {
    font-size: 10.5px;
    color: var(--text-muted);
    flex-shrink: 0;
  }

  .lyric-line.current .ts {
    color: var(--accent-mint);
  }

  .word.sung {
    color: var(--accent-mint);
  }

  .word.now {
    text-shadow: 0 0 12px var(--accent-mint-glow);
  }

  .empty {
    padding: 36px 16px;
    text-align: center;
    color: var(--text-secondary);
    font-size: 13px;
  }

  .empty .sub {
    color: var(--text-muted);
    font-size: 12px;
  }
</style>
