<script>
  import { onMount } from 'svelte'
  import { PenTool, ChevronDown, Download, Columns2, FileUp, Check, X } from '@lucide/svelte'
  import Workspace from './Workspace.svelte'
  import { presets } from './presets.js'

  let projects = $state.raw([])
  let project = $state.raw()
  let compare = $state(false)
  let reference = $state('')
  let busy = $state(false)
  let dirty = $state(false)
  let text = $state(presets['Personal note'])
  let size = $state(36)
  let leading = $state(1.55)
  let features = $state({ calt: true, liga: true, kern: true })
  let savedReference = $state(false)
  let error = $state('')
  let upload

  onMount(async () => {
    try {
      const response = await fetch('/api/fonts')
      if (!response.ok) throw Error('Start the local Vite server with npm run dev.')
      projects = await response.json()
      const last = localStorage.getItem('project')
      project = projects.find(p => p.id === last) ?? projects[0]
      if (!project) error = 'Build a TTF in a sibling project’s dist/ folder, then refresh this page.'
    } catch (e) { error = e.message }
  })

  function select(event) {
    if (!dirty || confirm('Discard unsaved changes and switch fonts?')) {
      project = projects.find(item => item.id === event.currentTarget.value)
      localStorage.setItem('project', project.id)
      compare = dirty = false
      savedReference = false
      reference = error = ''
    }
    event.currentTarget.value = project.id
  }

  async function loadReference(event) {
    const file = event.currentTarget.files[0]
    if (!file) return
    event.currentTarget.value = ''
    try {
      const face = await new FontFace('Uploaded', await file.arrayBuffer()).load()
      if (upload) document.fonts.delete(upload)
      document.fonts.add(face)
      upload = face
      reference = file.name
      error = ''
    } catch { error = 'Unable to open this font. Choose a valid TTF or OTF.' }
  }
</script>

<header>
  <div class="bar">
    <div class="brand"><span><PenTool size={21}/></span>Font Playground</div>
    {#if project}
      <label class="picker">
        {project.name}<ChevronDown size={16}/>
        <select aria-label="Font project" value={project.id} onchange={select} disabled={busy}>
          {#each projects as item (item.id)}<option value={item.id}>{item.name}</option>{/each}
        </select>
      </label>
      <div class="actions">
        <button aria-pressed={compare} onclick={() => compare = !compare}>
          <Columns2 size={16}/>Compare
        </button>
        <a class="primary" href={`/api/${encodeURIComponent(project.id)}/font`} download={project.font}>
          <Download size={16}/>Download<span class="wide">{project.weight ? ' variable' : ' font'}</span>
        </a>
      </div>
    {/if}
  </div>
</header>
<main>
  {#if error}<p role="alert">{error}</p>{/if}
  {#if project}
    {#if compare}
      <div class="comparebar">
        <Columns2 size={17}/> Compare with
        {#if reference}
          <strong>{reference}</strong>
          <button class="icon" aria-label="Remove reference" onclick={() => reference = ''}><X size={16}/></button>
        {:else if project.previous}
          <label class="preset">{savedReference ? 'Saved build' : 'Previous build'}<ChevronDown size={15}/>
            <select aria-label="Comparison build" bind:value={savedReference}>
              <option value={false}>Previous build</option>
              <option value={true}>Saved build</option>
            </select>
          </label>
        {:else}
          <strong>saved build</strong>
        {/if}
        <label class="link"><FileUp size={15}/>Load local font<input type="file" accept=".ttf,.otf" onchange={loadReference}/></label>
        <button class="icon" aria-label="Close comparison" onclick={() => compare = false}><Check size={17}/>Done</button>
      </div>
    {/if}
    {#key project.id}
      <Workspace {project} {compare} {reference} {savedReference} bind:busy bind:dirty bind:text bind:size bind:leading bind:features
        onsave={() => {
          project = {...project, previous: true}
          projects = projects.map(item => item.id === project.id ? project : item)
          reference = ''
          savedReference = false
          compare = true
        }}/>
    {/key}
  {/if}
</main>
