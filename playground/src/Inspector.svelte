<script>
  import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from '@lucide/svelte'

  let { api, model, previews, outlines, entries, weight, selected = $bindable() } = $props()
  let row = $derived(entries.find(item => item.sample === selected))
  let variants = $derived(entries.filter(item => item.char === row.char))
  let chars = $derived(entries.filter(item => item.variant === 1))
  let zoom = $state(false)
  function vector(item) {
    if (outlines) {
      const glyph = outlines.glyphs.get(outlines.glyphNames.names.indexOf(item.glyph))
      const [x,y,right,bottom] = item.box
      const left = item.ink_bounds[0] - glyph.leftSideBearing * model.em / outlines.unitsPerEm
      const path = glyph.getPath(left, item.baseline, model.em, {variation:{wght:weight}}, outlines)
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${right-x}" height="${bottom-y}">
        <path d="${path.toPathData({flipY:false})}"/></svg>`
      return `data:image/svg+xml,${encodeURIComponent(svg)}`
    }
    return previews[item.sample]
      ? `data:image/svg+xml,${encodeURIComponent(previews[item.sample])}`
      : `${api}/source/${item.selected_svg}?v=${model.revision}`
  }
  function step(n) {
    selected = entries[(entries.indexOf(row)+n+entries.length)%entries.length].sample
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
      <figcaption>{previews[selected] ? 'Draft outline' : 'Vector outline'}{outlines ? ` · ${weight}` : ''}</figcaption>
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
