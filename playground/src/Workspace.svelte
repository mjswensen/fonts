<script>
  import { onMount } from 'svelte'
  import { Type, Grid2x2, RotateCcw, ChevronDown, NotebookText, AlignLeft, AlignCenter,
    AlignRight, SlidersHorizontal, Save, PencilLine, Check, LoaderCircle } from '@lucide/svelte'
  import Inspector from './Inspector.svelte'
  import { presets } from './presets.js'
  import { parse } from 'opentype.js/dist/opentype.mjs'

  let { project, compare, reference, savedReference, busy = $bindable(), dirty = $bindable(),
    text = $bindable(), size = $bindable(), leading = $bindable(), features = $bindable(), onsave } = $props()
  let api = $derived(`/api/${encodeURIComponent(project.id)}`)
  let preset = $derived(Object.keys(presets).find(key => presets[key] === text) ?? 'Custom text')
  let align = $state('left')
  let lines = $state(true)
  let tab = $state('text')
  const labels = { calt: 'Contextual alternates', liga: 'Ligatures', kern: 'Kerning' }
  let settings = $derived(Object.entries(features).map(([key, on]) => `"${key}" ${+on}`).join(', '))
  let model = $state.raw()
  let spacing = $state({})
  let traces = $state({})
  let previews = $state.raw({})
  let selected = $state('')
  let error = $state('')
  let message = $state('')
  let current = $state('')
  let draft = $state('')
  let previous = $state('')
  let axis = $derived(project.weight)
  let weight = $derived(axis?.regular ?? 400)
  let comparisonWeight = $derived(axis?.regular ?? 400)
  let savedOutlines = $state.raw()
  let draftOutlines = $state.raw()
  let draftEntries = $state.raw()
  let applied = $state(false)
  let timer, serial = 0
  const faces = {}
  const controls = ['sigma', 'inset']
  let original = $derived({ ...model?.profile, ...model?.overrides[selected] })
  let values = $derived(traces[selected] ?? original)
  let inspecting = $derived(tab === 'glyph' && !compare)
  let missing = $derived(model ? [...new Set([...text].filter(c => !/\s/.test(c) && !model.entries.some(row => row.char === c)))].join(' ') : '')

  async function loadFace(key, source, requestId) {
    const data = await fetch(source).then(response => response.arrayBuffer())
    const face = await new FontFace(`${key}${++serial}`, data).load()
    if (requestId !== undefined && requestId !== generation) return ''
    if (axis && project.adapter && key !== 'Previous') {
      const outlines = parse(data)
      if (key === 'Saved') savedOutlines = outlines
      else draftOutlines = outlines
    }
    if (faces[key]) document.fonts.delete(faces[key])
    document.fonts.add(face)
    faces[key] = face
    return face.family
  }

  async function request(action, body) {
    const response = await fetch(`${api}/${action}`, body ? {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    } : {})
    const data = await response.json()
    if (!response.ok) throw Error(data.error)
    return data
  }

  async function refresh(saved) {
    const stamp = Date.now()
    current = await loadFace('Saved', `${api}/font?v=${stamp}`)
    if (project.previous || saved) previous = await loadFace('Previous', `${api}/previous?v=${stamp}`)
    if (project.adapter) {
      model = saved ?? await request('state')
      spacing = {...model.spacing}
      selected ||= model.entries[0].sample
    }
  }

  onMount(() => {
    refresh().catch(e => error = e.message)
    return () => {
      clearTimeout(timer)
      generation++
      for (const face of Object.values(faces)) document.fonts.delete(face)
    }
  })

  let generation = 0
  function changes() {
    return { revision: model.revision, spacing, traces }
  }

  function schedule() {
    clearTimeout(timer)
    const id = ++generation
    dirty = Boolean(Object.keys(traces).length || Object.keys(spacing).some(k => spacing[k] !== model.spacing[k]))
    applied = false
    message = error = ''
    if (!dirty) {
      draft = ''
      previews = {}
      return
    }
    message = 'Preparing preview…'
    timer = setTimeout(async () => {
      try {
        const result = await request('draft', changes())
        if (id !== generation) return
        const family = await loadFace('Draft', `data:font/ttf;base64,${result.font}`, id)
        if (id !== generation) return
        draft = family
        draftEntries = result.entries
        previews = result.previews
        message = 'Unsaved preview'
        applied = true
      } catch (e) {
        if (id === generation) { error = e.message; message = '' }
      }
    }, 320)
  }

  function tune(key, value) {
    if (controls.includes(key)) {
      const next = { sigma: values.sigma, inset: values.inset, [key]: value }
      if (controls.every(k => next[k] === original[k])) delete traces[selected]
      else traces[selected] = next
    } else spacing[key] = value
    schedule()
  }

  function reset() {
    size = 36
    leading = 1.55
    weight = comparisonWeight = axis?.regular ?? 400
    features = { calt: true, liga: true, kern: true }
    align = 'left'
    lines = true
    if (model) {
      spacing = {...model.spacing}
      traces = {}
      schedule()
    }
  }

  async function save() {
    busy = true
    message = 'Saving and rebuilding…'
    try {
      const result = await request('save', changes())
      await refresh(result)
      draft = ''
      previews = {}
      traces = {}
      dirty = false
      message = 'Saved and validated'
      onsave()
    } catch (e) {
      error = e.message
      message = ''
    } finally { busy = false }
  }
</script>

<svelte:window onbeforeunload={event => { if (dirty) event.preventDefault() }} />

{#snippet slider(label, value, min, max, step, unit, update)}
  <label class="slider">
    <span>{label}<output>{value}{unit}</output></span>
    <input type="range" aria-label={label} {min} {max} {step} {value} style:--fill={`${100*(value-min)/(max-min)}%`}
      oninput={e => update(e.currentTarget.valueAsNumber)} />
  </label>
{/snippet}

<div class="layout">
  <section class="paper" style:--size={`${size}px`} style:--leading={`${size*leading}px`}
    style:--align={align} style:--features={settings}>
    <div class="tools">
      <button class={{chosen:!inspecting}} disabled={compare} onclick={() => tab = 'text'}><Type size={17}/>Text preview</button>
      {#if model && !compare}
        <button class={{chosen:inspecting}} onclick={() => tab = 'glyph'}><Grid2x2 size={16}/>Glyph inspector</button>
      {/if}
      {#if !inspecting}
        <label class="preset">
          {preset}<ChevronDown size={15}/>
          <select aria-label="Text sample" value={preset} onchange={e => text = presets[e.currentTarget.value]}>
            {#if preset === 'Custom text'}<option disabled>Custom text</option>{/if}
            {#each Object.keys(presets) as key (key)}<option>{key}</option>{/each}
          </select>
        </label>
      {/if}
    </div>
    {#if inspecting}
      <Inspector {api} {model} {previews} bind:selected {weight}
        outlines={draft ? draftOutlines : savedOutlines} entries={draft ? draftEntries : model.entries}/>
    {:else}
      <div class={['writing', {lines,compare,parallel:compare && axis && !reference}]}>
        {#if compare}
          <div class="caption">{reference || (previous && !savedReference ? 'Previous build' : 'Saved build')}
            {#if axis && !reference} · {comparisonWeight}{/if}
          </div>
          <textarea class="sample" readonly aria-label="Reference text preview" value={text}
            style:font-family={reference ? 'Uploaded' : previous && !savedReference ? previous : current}
            style:font-variation-settings={axis && !reference ? `"wght" ${comparisonWeight}` : 'normal'}></textarea>
          <div class="caption">{draft ? 'Draft' : 'Current build'}{axis ? ` · ${weight}` : ''} · editable</div>
        {/if}
        <textarea aria-label="Editable text preview" class="sample" spellcheck="false" placeholder="Write something here…"
          style:font-family={draft || current} style:font-variation-settings={axis ? `"wght" ${weight}` : 'normal'} bind:value={text}></textarea>
      </div>
      <div class="foot">
        <PencilLine size={15}/> {Array.from(text).length} characters
        <div class="align">
          {#each [['left',AlignLeft], ['center',AlignCenter], ['right',AlignRight]] as [key, Icon] (key)}
            <button class="icon" aria-label={`Align ${key}`} aria-pressed={align===key} onclick={() => align=key}><Icon size={17}/></button>
          {/each}
        </div>
        <button class="icon" aria-pressed={lines} onclick={() => lines=!lines}><NotebookText size={16}/>Guides</button>
      </div>
      {#if missing}<p class="warning">Fallback characters: {missing}</p>{/if}
    {/if}
  </section>

  <aside>
    <div class="heading"><SlidersHorizontal size={17}/>{inspecting ? 'Glyph settings' : 'Preview settings'}
      <button class="icon" disabled={busy} onclick={reset}><RotateCcw size={14}/>Reset</button>
    </div>
    <fieldset disabled={busy}>
      {#if axis}
        <section class="weights">
          {@render slider('Weight',weight,axis.min,axis.max,1,'',v => weight=v)}
          <div class="presets">
            {#each axis.presets as preset (preset.value)}
              <button aria-pressed={weight===preset.value} onclick={() => weight=preset.value}>{preset.label}</button>
            {/each}
          </div>
          {#if compare && !reference}
            {@render slider('Reference weight',comparisonWeight,axis.min,axis.max,1,'',v => comparisonWeight=v)}
          {/if}
          {#if !dirty}
            <a class="link" href={`${api}/instance/${weight}`} download={`${project.id}-${weight}.ttf`}>
              Export static TTF · {weight}
            </a>
          {:else}
            <p>Save the build to export this weight.</p>
          {/if}
        </section>
      {/if}
      {#if inspecting}
        <section>
          <h3>Trace · {selected}</h3>
          {@render slider('Smoothing',values.sigma,0.7,3,0.05,' px',v => tune('sigma',v))}
          {@render slider('Edge inset',values.inset,0.3,2,0.05,' px',v => tune('inset',v))}
          <p>Adjusts only this variant. A smaller inset keeps more ink.</p>
        </section>
      {:else}
        <section>
          {@render slider('Font size',size,14,80,1,' px',v => size=v)}
          {@render slider('Line height',leading,1.1,2.2,0.05,'×',v => leading=v)}
        </section>
        <section>
          <h3>OpenType</h3>
          {#each Object.entries(labels) as [tag,label] (tag)}
            <label class="toggle">{label}<input type="checkbox" role="switch" bind:checked={features[tag]}/></label>
          {/each}
        </section>
      {/if}
      {#if model}
        <section>
          <h3>Font spacing</h3>
          {@render slider('Side bearing',spacing.bearing,0,16,1,' px',v => tune('bearing',v))}
          {@render slider('Word space',spacing.space,60,190,1,' px',v => tune('space',v))}
        </section>
        <div class="save">
          <button class="primary" disabled={!dirty || !applied || busy} onclick={save}>
            {#if busy}<LoaderCircle size={16}/>{:else if message==='Saved and validated'}<Check size={16}/>{:else}<Save size={16}/>{/if}
            Save build
          </button>
          <p role="status">{message || 'Only spacing and trace edits are saved.'}</p>
        </div>
      {/if}
    </fieldset>
    {#if error}<p role="alert">{error}</p>{/if}
  </aside>
</div>
