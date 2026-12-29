<script lang="ts">
  export type IconName =
    | 'play'
    | 'pause'
    | 'stop'
    | 'skip-back'
    | 'skip-forward'
    | 'next'
    | 'volume'
    | 'volume-mute'
    | 'search'
    | 'folder-plus'
    | 'folder'
    | 'upload'
    | 'stage'
    | 'fullscreen'
    | 'lyrics'
    | 'settings'
    | 'heart'
    | 'heart-filled'
    | 'queue'
    | 'plus'
    | 'trash'
    | 'refresh'
    | 'arrow-up'
    | 'arrow-down'
    | 'sliders'
    | 'x'
    | 'check'
    | 'disc'
    | 'mic'
    | 'music'
    | 'sparkles'
    | 'keyboard'
    | 'sidebar';

  interface Props {
    name: IconName;
    size?: number;
    strokeWidth?: number;
  }

  let { name, size = 16, strokeWidth = 1.75 }: Props = $props();
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width={strokeWidth}
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
  style="flex-shrink: 0"
>
  {#if name === 'play'}
    <polygon points="6 4 20 12 6 20 6 4" fill="currentColor" stroke="none" />
  {:else if name === 'pause'}
    <rect x="6" y="4" width="4.5" height="16" rx="1.2" fill="currentColor" stroke="none" />
    <rect x="13.5" y="4" width="4.5" height="16" rx="1.2" fill="currentColor" stroke="none" />
  {:else if name === 'stop'}
    <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none" />
  {:else if name === 'skip-back'}
    <path d="M11 17l-5-5 5-5" />
    <path d="M18 17l-5-5 5-5" />
  {:else if name === 'skip-forward'}
    <path d="M6 17l5-5-5-5" />
    <path d="M13 17l5-5-5-5" />
  {:else if name === 'next'}
    <polygon points="5 5 15 12 5 19 5 5" fill="currentColor" stroke="none" />
    <line x1="19" y1="5" x2="19" y2="19" stroke-width="2.2" />
  {:else if name === 'volume'}
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
    <path d="M15.5 8.5a5 5 0 0 1 0 7" />
    <path d="M18.8 5.8a9 9 0 0 1 0 12.4" />
  {:else if name === 'volume-mute'}
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
    <line x1="22" y1="9" x2="16" y2="15" />
    <line x1="16" y1="9" x2="22" y2="15" />
  {:else if name === 'search'}
    <circle cx="11" cy="11" r="7.2" />
    <line x1="20.5" y1="20.5" x2="16.2" y2="16.2" />
  {:else if name === 'folder-plus'}
    <path d="M3 7a2 2 0 0 1 2-2h4.2l2 2.2H19a2 2 0 0 1 2 2v8.8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
    <line x1="12" y1="11" x2="12" y2="16" />
    <line x1="9.5" y1="13.5" x2="14.5" y2="13.5" />
  {:else if name === 'folder'}
    <path d="M3 7a2 2 0 0 1 2-2h4.2l2 2.2H19a2 2 0 0 1 2 2v8.8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
  {:else if name === 'upload'}
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
    <polyline points="17 8 12 3 7 8" />
    <line x1="12" y1="3" x2="12" y2="15" />
  {:else if name === 'stage'}
    <rect x="2" y="4" width="15" height="11" rx="2" />
    <path d="M7 19h5" />
    <path d="M9.5 15v4" />
    <path d="M16 4h4a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-4" />
  {:else if name === 'fullscreen'}
    <polyline points="15 3 21 3 21 9" />
    <polyline points="9 21 3 21 3 15" />
    <line x1="21" y1="3" x2="14" y2="10" />
    <line x1="3" y1="21" x2="10" y2="14" />
  {:else if name === 'lyrics'}
    <line x1="4" y1="6" x2="20" y2="6" />
    <line x1="4" y1="11" x2="16" y2="11" />
    <line x1="4" y1="16" x2="18" y2="16" />
    <circle cx="19" cy="18" r="2" />
  {:else if name === 'settings'}
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09c-.66 0-1.25.4-1.51 1z" />
  {:else if name === 'heart'}
    <path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.3l7.8-7.8 1-1.1a5.5 5.5 0 0 0 0-7.8z" />
  {:else if name === 'heart-filled'}
    <path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.3l7.8-7.8 1-1.1a5.5 5.5 0 0 0 0-7.8z" fill="currentColor" stroke="currentColor" />
  {:else if name === 'queue'}
    <line x1="4" y1="6" x2="15" y2="6" />
    <line x1="4" y1="12" x2="15" y2="12" />
    <line x1="4" y1="18" x2="11" y2="18" />
    <polygon points="16 14 21 17 16 20 16 14" fill="currentColor" stroke="none" />
  {:else if name === 'plus'}
    <line x1="12" y1="5" x2="12" y2="19" />
    <line x1="5" y1="12" x2="19" y2="12" />
  {:else if name === 'trash'}
    <polyline points="3 6 5 6 21 6" />
    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
    <path d="M10 11v6" />
    <path d="M14 11v6" />
    <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
  {:else if name === 'refresh'}
    <polyline points="23 4 23 10 17 10" />
    <path d="M20.5 15a9 9 0 1 1-2.6-9.5L23 10" />
  {:else if name === 'arrow-up'}
    <polyline points="18 15 12 9 6 15" />
  {:else if name === 'arrow-down'}
    <polyline points="6 9 12 15 18 9" />
  {:else if name === 'sliders'}
    <line x1="4" y1="21" x2="4" y2="14" />
    <line x1="4" y1="10" x2="4" y2="3" />
    <line x1="12" y1="21" x2="12" y2="12" />
    <line x1="12" y1="8" x2="12" y2="3" />
    <line x1="20" y1="21" x2="20" y2="16" />
    <line x1="20" y1="12" x2="20" y2="3" />
    <circle cx="4" cy="12" r="2" />
    <circle cx="12" cy="10" r="2" />
    <circle cx="20" cy="14" r="2" />
  {:else if name === 'x'}
    <line x1="18" y1="6" x2="6" y2="18" />
    <line x1="6" y1="6" x2="18" y2="18" />
  {:else if name === 'check'}
    <polyline points="20 6 9 17 4 12" />
  {:else if name === 'disc'}
    <circle cx="12" cy="12" r="9.5" />
    <circle cx="12" cy="12" r="2.8" />
  {:else if name === 'mic'}
    <rect x="9" y="2" width="6" height="11" rx="3" />
    <path d="M5 10a7 7 0 0 0 14 0" />
    <line x1="12" y1="17" x2="12" y2="22" />
    <line x1="8" y1="22" x2="16" y2="22" />
  {:else if name === 'music'}
    <path d="M9 18V5l12-2v13" />
    <circle cx="6" cy="18" r="3" />
    <circle cx="18" cy="16" r="3" />
  {:else if name === 'sparkles'}
    <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9Z" />
  {:else if name === 'keyboard'}
    <rect x="2" y="5" width="20" height="14" rx="2" />
    <line x1="6" y1="9" x2="6.01" y2="9" />
    <line x1="10" y1="9" x2="10.01" y2="9" />
    <line x1="14" y1="9" x2="14.01" y2="9" />
    <line x1="18" y1="9" x2="18.01" y2="9" />
    <line x1="8" y1="15" x2="16" y2="15" />
  {:else if name === 'sidebar'}
    <rect x="3" y="4" width="18" height="16" rx="2" />
    <line x1="9" y1="4" x2="9" y2="20" />
  {/if}
</svg>
