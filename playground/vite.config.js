import { execFile } from 'node:child_process'
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import { parse } from 'opentype.js/dist/opentype.mjs'

const root = fileURLToPath(new URL('..', import.meta.url))
const busy = new Set()

function projects(metadata = false) {
  const result = []
  for (const dir of readdirSync(root, { withFileTypes: true })) {
    if (!dir.isDirectory() || dir.name.startsWith('.') || dir.name === 'playground') continue
    const path = join(root, dir.name)
    const dist = join(path, 'dist')
    if (!existsSync(dist)) continue
    const manifest = join(path, 'playground.json')
    const config = existsSync(manifest) ? JSON.parse(readFileSync(manifest, 'utf8')) : {}
    const files = readdirSync(dist).filter(file => /\.ttf$/i.test(file)).sort()
    const font = files.includes(config.variable) ? config.variable : config.font ?? files[0]
    if (!files.includes(font)) continue
    let weight
    if (metadata) {
      const data = readFileSync(join(dist, font))
      const { tables } = parse(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength))
      const axis = tables.fvar?.axes.find(axis => axis.tag === 'wght')
      if (axis) {
        const presets = tables.fvar.instances.map(instance => ({
          label: instance.name?.en ?? String(instance.coordinates.wght),
          value: instance.coordinates.wght
        }))
        weight = { min: axis.minValue, max: axis.maxValue, regular: axis.defaultValue, presets }
      }
    }
    result.push({
      id: dir.name, name: config.name ?? dir.name, font, adapter: config.adapter === true, weight,
      previous: existsSync(join(dist, 'previous', font))
    })
  }
  return result
}

function adapter(id, action, input) {
  return new Promise((resolve, reject) => {
    const child = execFile('uv', ['run', '--python', '3.13', 'build.py', '--playground', action],
      { cwd: join(root, id), maxBuffer: 8 * 1024 * 1024 },
      (error, stdout, stderr) => {
        if (error) reject(new Error(stderr.trim().split('\n').at(-1) || error.message))
        else resolve(stdout)
      })
    child.stdin.on('error', () => {})
    child.stdin.end(input || '{}')
  })
}

async function api(req, res) {
  const send = (data, type = 'application/json') => {
    res.setHeader('Content-Type', type)
    res.setHeader('Cache-Control', 'no-store')
    res.end(data)
  }
  try {
    const [, id, action, file] = req.url.split('?')[0].split('/').map(decodeURIComponent)
    const fonts = projects(!action && id === 'fonts')
    if (!action && id === 'fonts') return send(JSON.stringify(fonts))
    const project = fonts.find(item => item.id === id)
    if (!project) throw Error('Unknown font project')
    const dist = join(root, id, 'dist')
    if (action === 'instance' && /^\d{1,4}$/.test(file)) {
      const data = await new Promise((resolve, reject) => {
        execFile('uv', ['run', '--python', '3.13', join(root, 'playground/instance.py'), join(dist, project.font), file],
          { encoding: 'buffer', maxBuffer: 32 * 1024 * 1024 },
          (error, out, err) => error ? reject(new Error(err.toString().trim().split('\n').at(-1) || error.message)) : resolve(out))
      })
      return send(data, 'font/ttf')
    }
    if (action === 'font' || (action === 'previous' && project.previous)) {
      return send(readFileSync(join(dist, action === 'font' ? '.' : 'previous', project.font)), 'font/ttf')
    }
    if (!project.adapter) throw Error('No editing adapter')
    if (action === 'source' && /^[\w-]+\.(png|svg)$/.test(file)) {
      return send(readFileSync(join(dist, 'sources', file)), file.endsWith('.png') ? 'image/png' : 'image/svg+xml')
    }
    if (action === 'state') return send(await adapter(id, action))
    if (!['save', 'draft'].includes(action) || req.method !== 'POST' ||
        req.headers.origin !== `http://${req.headers.host}` ||
        req.headers['content-type'] !== 'application/json') throw Error('Invalid local request')
    let body = ''
    for await (const chunk of req) {
      body += chunk
      if (body.length > 64000) throw Error('Too many edits')
    }
    if (busy.has(id)) throw Error('A save is already in progress')
    if (action === 'save') busy.add(id)
    try {
      send(await adapter(id, action, body))
    } finally {
      if (action === 'save') busy.delete(id)
    }
  } catch (error) {
    res.statusCode = 400
    send(JSON.stringify({ error: error.message }))
  }
}

export default defineConfig({
  server: { host: '127.0.0.1', cors: false },
  plugins: [svelte(), {
    name: 'local-font-projects',
    configureServer(server) { server.middlewares.use('/api', api) }
  }]
})
