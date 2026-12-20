<script>
  import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from '@lucide/svelte'

  let { api, model, previews, selected = $bindable() } = $props()
  let row = $derived(model.entries.find(item => item.sample === selected))
  let variants = $derived(model.entries.filter(item => item.char === row.char))
  let chars = $derived(model.entries.filter(item => item.variant === 1))
  let zoom = $state(false)
  const vector = item => previews[item.sample]
    ? `data:image/svg+xml,${encodeURIComponent(previews[item.sample])}`
    : `${api}/source/${item.selected_svg}?v=${model.revision}`
  function step(n) {
    selected = model.entries[(model.entries.indexOf(row)+n+model.entries.length)%model.entries.length].sample
  }
</script>

<div class="inspector">
  <div class="glyphhead">
    <button class="icon" aria-label="Previous sample" onclick={() => step(-1)}><ChevronLeft size={18}/></button>
    <strong>{row.char}</strong>
    <button class="icon" aria-label="Next sample" onclick={() => step(1)}><ChevronRight size={18}/></button>
    Page {row.page} · Variant {row.variant} of {variants.length}
    <button class="icon" aria-pressed={zoom} onclick={() => zoom=!zoom}>
      {#if zoom}<ZoomOut size={17}/>{:else}<ZoomIn size={17}/>{/if}2×
    </button>
  </div>
  <div class={['pair', {zoom}]}>
    <figure>
      <img src={`${api}/source/${selected}.png?v=${model.revision}`} alt="Original scan crop"/>
      <figcaption>Source scan</figcaption>
    </figure>
    <figure>
      <img src={vector(row)} alt="Traced vector"/>
      <figcaption>{previews[selected] ? 'Draft outline' : 'Vector outline'}</figcaption>
    </figure>
  </div>
  <h3>Variants</h3>
  <div class="variants">
    {#each variants as item (item.sample)}
      <button aria-pressed={row === item} aria-label={`Variant ${item.variant}`} onclick={() => selected=item.sample}>
        <img src={vector(item)} alt=""/>{item.variant}
      </button>
    {/each}
  </div>
  <h3>Characters &amp; ligatures</h3>
  <div class="chars">
    {#each chars as item (item.char)}
      <button aria-pressed={row.char===item.char} onclick={() => selected=item.sample}>{item.char}</button>
    {/each}
  </div>
</div>
